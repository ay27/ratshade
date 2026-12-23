#!/usr/bin/env python3
"""Fair, sequential multi-engine benchmark harness for ratshade vs Blender 3.6/5.x.

Measures cold-start wall-clock time (`time.perf_counter()`) and Peak RSS (`os.wait4`
`ru_maxrss`) across:
  - ratshade (auto threads)
  - Blender Workbench (AA=OFF / AA=8, no cavity) via Xvfb + Mesa llvmpipe
  - Blender EEVEE (1spp / 16spp, shadows & GTAO off) via Xvfb + Mesa llvmpipe
  - Blender Cycles CPU (1spp minimal 1-bounce & 16spp 4-bounce + OIDN)
  - Optional persistent Frame 1 vs Frame 2 (`--second-frame`)
  - Optional GPU headless NVIDIA EGL (Blender 5.x) & Cycles CUDA (Blender 3.6)

Python 3.8+ standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RE_STAGES = re.compile(r"STAGES import_ms=([0-9.]+) smooth_ms=([0-9.]+) render_ms=([0-9.]+)")
RE_FRAMES = re.compile(r"FRAME1_MS=([0-9.]+) FRAME2_MS=([0-9.]+)")

OBJ_PLY_DEFAULTS = [
    ("stanford-bunny", "stanford-bunny.obj", "clay", False),
    ("nefertiti", "nefertiti.obj", "clay", False),
    ("armadillo", "armadillo.obj", "clay", False),
    ("xyzrgb_dragon", "xyzrgb_dragon.obj", "clay", False),
    ("torus_500k", "torus_500k.ply", "clay", False),
    ("torus_1m", "torus_1m.ply", "clay", False),
    ("torus_2m", "torus_2m.ply", "clay", False),
]

GLB_DEFAULTS = [
    ("BoxTextured.glb", "BoxTextured.glb", "pbr", False),
    ("Avocado.glb", "Avocado.glb", "pbr", False),
    ("BoomBox.glb", "BoomBox.glb", "pbr", False),
    ("DamagedHelmet.glb", "DamagedHelmet.glb", "pbr", False),
]

BLEND_DEFAULTS = [
    ("BoxTextured_36_ext.blend", "BoxTextured_36_ext.blend", "blend", True),
    ("DamagedHelmet_36_zst.blend", "DamagedHelmet_36_zst.blend", "blend", True),
]

SUITE2_NAMES = {"stanford-bunny", "xyzrgb_dragon", "torus_500k", "torus_2m", "DamagedHelmet.glb"}
CUDA_NAMES = {"stanford-bunny", "torus_2m", "DamagedHelmet.glb"}


def exit_code_from_wait4(status: int) -> int:
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    return -os.WTERMSIG(status)


def run_timed(cmd: List[str], env: Dict[str, str]) -> Tuple[float, float, str, str]:
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    _, status, ru = os.wait4(proc.pid, 0)
    t1 = time.perf_counter()
    out = proc.stdout.read().decode("utf-8", errors="ignore") if proc.stdout else ""
    err = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    rc = exit_code_from_wait4(status)
    if rc != 0:
        raise RuntimeError(
            "cmd failed rc=%d: %s\nSTDOUT:\n%s\nSTDERR:\n%s"
            % (rc, " ".join(cmd), out[-1200:], err[-1200:])
        )
    return (t1 - t0) * 1000.0, ru.ru_maxrss / 1024.0, out, err


def parse_markers(text: str) -> Tuple[Optional[Dict[str, float]], Optional[Dict[str, float]], str]:
    stages = None
    frames = None
    gpu_info = ""
    for line in text.splitlines():
        m = RE_STAGES.search(line)
        if m:
            stages = {
                "import_ms": float(m.group(1)),
                "smooth_ms": float(m.group(2)),
                "render_ms": float(m.group(3)),
            }
        mf = RE_FRAMES.search(line)
        if mf:
            frames = {
                "frame1_ms": float(mf.group(1)),
                "frame2_ms": float(mf.group(2)),
            }
        if line.startswith("GPU_BACKEND="):
            gpu_info = line.strip()
    return stages, frames, gpu_info


def make_blender_cmd(
    bbin: str,
    script: str,
    model_path: str,
    out_png: str,
    engine: str,
    extra_args: List[str],
    width: int,
    height: int,
    is_blend: bool = False,
    second_frame: bool = False,
    print_stages: bool = False,
) -> List[str]:
    cmd = [bbin, "-b", "--factory-startup"]
    if is_blend:
        cmd.append(model_path)
    cmd.extend([
        "--python-exit-code", "1",
        "--python", script,
        "--",
        model_path,
        out_png,
        "--engine", engine,
        "--width", str(width),
        "--height", str(height),
        "--threads", "0",
    ])
    cmd.extend(extra_args)
    if is_blend:
        cmd.append("--is-blend")
    if second_frame:
        cmd.append("--second-frame")
    if print_stages:
        cmd.append("--print-stages")
    return cmd


def bench_ratshade(
    ratshade: str,
    name: str,
    model_path: str,
    kind: str,
    tmp_dir: Path,
    env: Dict[str, str],
    width: int,
    height: int,
    reps: int,
    save_sample: Optional[str] = None,
) -> Dict[str, Any]:
    out_png = Path(save_sample) if save_sample else (tmp_dir / ("%s_ratshade.png" % name))
    cmd = [ratshade]
    if kind in ("clay", "pbr"):
        cmd.extend(["-s", kind])
    cmd.extend([
        "--size", "%dx%d" % (width, height),
        "--threads", "0",
        "-o", str(out_png),
        model_path,
    ])
    if out_png.exists():
        out_png.unlink()
    run_timed(cmd, env)
    samples_ms: List[float] = []
    samples_rss: List[float] = []
    for _ in range(reps):
        if out_png.exists():
            out_png.unlink()
        ms, rss, _, _ = run_timed(cmd, env)
        samples_ms.append(round(ms, 2))
        samples_rss.append(round(rss, 2))
    res: Dict[str, Any] = {
        "median_ms": round(statistics.median(samples_ms), 2),
        "min_ms": round(min(samples_ms), 2),
        "max_ms": round(max(samples_ms), 2),
        "samples_ms": samples_ms,
        "peak_rss_mib": round(statistics.median(samples_rss), 2),
        "rss_samples_mib": samples_rss,
        "png_bytes": out_png.stat().st_size if out_png.exists() else 0,
    }
    print(
        "  [S1] %-26s %-24s | med=%8.2f ms | rss=%6.1f MiB | png=%7d B"
        % (name, "ratshade_auto", res["median_ms"], res["peak_rss_mib"], res["png_bytes"]),
        flush=True,
    )
    return res


def bench_blender(
    tag: str,
    name: str,
    mode: str,
    bbin: str,
    script: str,
    model_path: str,
    engine: str,
    extra_args: List[str],
    env: Dict[str, str],
    tmp_dir: Path,
    width: int,
    height: int,
    is_blend: bool = False,
    reps: int = 5,
    second_frame: bool = False,
    save_sample: Optional[str] = None,
) -> Dict[str, Any]:
    out_png = Path(save_sample) if save_sample else (tmp_dir / ("%s_%s.png" % (name, mode)))
    warm_cmd = make_blender_cmd(
        bbin, script, model_path, str(out_png), engine, extra_args,
        width, height, is_blend=is_blend, second_frame=second_frame, print_stages=True,
    )
    run_cmd = make_blender_cmd(
        bbin, script, model_path, str(out_png), engine, extra_args,
        width, height, is_blend=is_blend, second_frame=second_frame, print_stages=False,
    )

    if out_png.exists():
        out_png.unlink()
    _, _, w_out, w_err = run_timed(warm_cmd, env)
    stages, _, gpu_info = parse_markers(w_out + "\n" + w_err)

    samples_ms: List[float] = []
    samples_rss: List[float] = []
    f1_samples: List[float] = []
    f2_samples: List[float] = []
    for _ in range(reps):
        if out_png.exists():
            out_png.unlink()
        ms, rss, r_out, r_err = run_timed(run_cmd, env)
        samples_ms.append(round(ms, 2))
        samples_rss.append(round(rss, 2))
        if second_frame:
            _, fr, _ = parse_markers(r_out + "\n" + r_err)
            if fr:
                f1_samples.append(round(fr["frame1_ms"], 2))
                f2_samples.append(round(fr["frame2_ms"], 2))

    res: Dict[str, Any] = {
        "median_ms": round(statistics.median(samples_ms), 2),
        "min_ms": round(min(samples_ms), 2),
        "max_ms": round(max(samples_ms), 2),
        "samples_ms": samples_ms,
        "peak_rss_mib": round(statistics.median(samples_rss), 2),
        "rss_samples_mib": samples_rss,
        "png_bytes": out_png.stat().st_size if out_png.exists() else 0,
        "stages_warmup": stages,
        "gpu_info": gpu_info,
    }
    if second_frame and f1_samples and f2_samples:
        res["frame1_median_ms"] = round(statistics.median(f1_samples), 2)
        res["frame2_median_ms"] = round(statistics.median(f2_samples), 2)
        res["frame1_samples_ms"] = f1_samples
        res["frame2_samples_ms"] = f2_samples
        print(
            "  [%s] %-26s %-26s | wall=%8.2f ms | F1=%7.2f ms | F2=%6.2f ms | rss=%6.1f MiB | %s"
            % (tag, name, mode, res["median_ms"], res["frame1_median_ms"], res["frame2_median_ms"], res["peak_rss_mib"], gpu_info[:48]),
            flush=True,
        )
    else:
        sm = stages["smooth_ms"] if stages else -1.0
        print(
            "  [%s] %-26s %-26s | med=%8.2f ms | smooth=%5.1f ms | rss=%6.1f MiB | png=%7d B"
            % (tag, name, mode, res["median_ms"], sm, res["peak_rss_mib"], res["png_bytes"]),
            flush=True,
        )
    return res


def discover_models(
    fixtures_dir: Path,
    glb_dir: Optional[Path],
    blend_dir: Optional[Path],
) -> List[Tuple[str, str, str, bool]]:
    models: List[Tuple[str, str, str, bool]] = []
    for name, fname, kind, is_blend in OBJ_PLY_DEFAULTS:
        fp = fixtures_dir / fname
        if fp.is_file():
            models.append((name, str(fp), kind, is_blend))
    if glb_dir and glb_dir.is_dir():
        for name, fname, kind, is_blend in GLB_DEFAULTS:
            fp = glb_dir / fname
            if fp.is_file():
                models.append((name, str(fp), kind, is_blend))
    if blend_dir and blend_dir.is_dir():
        for name, fname, kind, is_blend in BLEND_DEFAULTS:
            fp = blend_dir / fname
            if fp.is_file():
                models.append((name, str(fp), kind, is_blend))
    return models


def save_json(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    default_script = Path(__file__).resolve().parent / "blender_render.py"
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ratshade", type=Path, required=True, help="Path to proved ratshade binary")
    p.add_argument("--blender36", type=Path, default=Path("/usr/local/bin/blender"), help="Path to Blender 3.6 binary")
    p.add_argument("--blender52", type=Path, default=None, help="Optional path to Blender 5.x binary for headless NVIDIA EGL")
    p.add_argument("--blender-script", type=Path, default=default_script, help="Path to bench/blender_render.py")
    p.add_argument("--fixtures-dir", type=Path, required=True, help="Directory with OBJ/PLY fixtures")
    p.add_argument("--glb-dir", type=Path, default=None, help="Optional directory with glTF .glb fixtures")
    p.add_argument("--blend-dir", type=Path, default=None, help="Optional directory with Blender .blend fixtures")
    p.add_argument("--out-dir", type=Path, required=True, help="Output directory for JSON and sample PNGs")
    p.add_argument("--width", type=int, default=800)
    p.add_argument("--height", type=int, default=600)
    p.add_argument("--reps", type=int, default=5, help="Timed repetitions for primary modes (secondary modes capped at 3)")
    p.add_argument("--display", default=":94", help="Xvfb display number for CPU Mesa llvmpipe")
    p.add_argument("--with-gpu", action="store_true", help="Run Suite 2B (Blender 5.x EGL) and Suite 2C (Cycles CUDA)")
    p.add_argument("--skip-warm", action="store_true", help="Skip Suite 2A persistent CPU Frame 1/2 measurements")
    p.add_argument("--mesa-egl-icd", default="/usr/share/glvnd/egl_vendor.d/50_mesa.json")
    p.add_argument("--nvidia-egl-icd", default="/usr/share/glvnd/egl_vendor.d/10_nvidia.json")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    out_root = args.out_dir
    tmp_dir = out_root / "tmp"
    sample_dir = out_root / "samples"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    sample_dir.mkdir(parents=True, exist_ok=True)

    models = discover_models(args.fixtures_dir, args.glb_dir, args.blend_dir)
    if not models:
        raise RuntimeError("No benchmark fixture files found in the supplied directories.")

    env_plain = dict(os.environ)
    env_cpu = dict(os.environ)
    env_cpu.update({
        "DISPLAY": args.display,
        "LIBGL_ALWAYS_SOFTWARE": "1",
        "GALLIUM_DRIVER": "llvmpipe",
        "__GLX_VENDOR_LIBRARY_NAME": "mesa",
        "__EGL_VENDOR_LIBRARY_FILENAMES": args.mesa_egl_icd,
    })
    env_nv = dict(os.environ)
    for key in ("DISPLAY", "LIBGL_ALWAYS_SOFTWARE", "GALLIUM_DRIVER", "__GLX_VENDOR_LIBRARY_NAME"):
        env_nv.pop(key, None)
    env_nv["__EGL_VENDOR_LIBRARY_FILENAMES"] = args.nvidia_egl_icd

    primary_reps = max(1, args.reps)
    secondary_reps = max(1, min(3, args.reps))
    sample_names = {"stanford-bunny", "torus_2m", "DamagedHelmet.glb"}

    b36 = str(args.blender36)
    script = str(args.blender_script)
    ratshade = str(args.ratshade)

    t_start = time.perf_counter()
    results: Dict[str, Any] = {
        "meta": {
            "resolution": "%dx%d" % (args.width, args.height),
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "reps_primary": primary_reps,
            "reps_secondary": secondary_reps,
            "models_count": len(models),
        },
        "suite1_cpu_cold": {},
        "suite2_warm_and_gpu": {},
    }

    xvfb = subprocess.Popen(
        ["Xvfb", args.display, "-screen", "0", "1024x768x24", "-nolisten", "tcp"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.8)
    try:
        print("=== SUITE 1: FAIR CPU-vs-CPU COLD START (%d models, %dx%d) ===" % (len(models), args.width, args.height), flush=True)
        for name, path, kind, is_blend in models:
            wb_color = "MATERIAL" if kind == "clay" else "TEXTURE"
            rec: Dict[str, Any] = {"path": path, "kind": kind, "is_blend": is_blend, "modes": {}}

            s_rat = str(sample_dir / ("%s__ratshade.png" % name)) if name in sample_names else None
            rec["modes"]["ratshade_auto"] = bench_ratshade(
                ratshade, name, path, kind, tmp_dir, env_plain, args.width, args.height, primary_reps, save_sample=s_rat,
            )

            s_wb = str(sample_dir / ("%s__b36_wb_aa_off.png" % name)) if name in sample_names else None
            rec["modes"]["b36_wb_aa_off"] = bench_blender(
                "S1", name, "b36_wb_aa_off", b36, script, path, "BLENDER_WORKBENCH",
                ["--wb-aa", "OFF", "--wb-color", wb_color], env_cpu, tmp_dir, args.width, args.height,
                is_blend=is_blend, reps=primary_reps, save_sample=s_wb,
            )

            rec["modes"]["b36_wb_aa8"] = bench_blender(
                "S1", name, "b36_wb_aa8", b36, script, path, "BLENDER_WORKBENCH",
                ["--wb-aa", "8", "--wb-color", wb_color], env_cpu, tmp_dir, args.width, args.height,
                is_blend=is_blend, reps=secondary_reps,
            )

            s_ev1 = str(sample_dir / ("%s__b36_eevee_1_noshadow.png" % name)) if name in sample_names else None
            rec["modes"]["b36_eevee_1_noshadow"] = bench_blender(
                "S1", name, "b36_eevee_1_noshadow", b36, script, path, "BLENDER_EEVEE",
                ["--samples", "1", "--shadows", "off"], env_cpu, tmp_dir, args.width, args.height,
                is_blend=is_blend, reps=secondary_reps, save_sample=s_ev1,
            )

            rec["modes"]["b36_eevee_16_noshadow"] = bench_blender(
                "S1", name, "b36_eevee_16_noshadow", b36, script, path, "BLENDER_EEVEE",
                ["--samples", "16", "--shadows", "off"], env_cpu, tmp_dir, args.width, args.height,
                is_blend=is_blend, reps=secondary_reps,
            )

            s_c1 = str(sample_dir / ("%s__b36_cycles_1spp.png" % name)) if name in sample_names else None
            rec["modes"]["b36_cycles_1spp"] = bench_blender(
                "S1", name, "b36_cycles_1spp", b36, script, path, "CYCLES",
                ["--samples", "1", "--shadows", "on"], env_cpu, tmp_dir, args.width, args.height,
                is_blend=is_blend, reps=primary_reps, save_sample=s_c1,
            )

            s_c16 = str(sample_dir / ("%s__b36_cycles_16spp_oidn.png" % name)) if name in sample_names else None
            c16_reps = secondary_reps if name in ("torus_1m", "torus_2m") else primary_reps
            rec["modes"]["b36_cycles_16spp_oidn"] = bench_blender(
                "S1", name, "b36_cycles_16spp_oidn", b36, script, path, "CYCLES",
                ["--samples", "16", "--bounces", "4", "--denoise", "--shadows", "on"], env_cpu, tmp_dir, args.width, args.height,
                is_blend=is_blend, reps=c16_reps, save_sample=s_c16,
            )

            results["suite1_cpu_cold"][name] = rec
            save_json(out_root / "results_fair_bench.json", results)
            print("  -- elapsed %.1fs after %s --" % (time.perf_counter() - t_start, name), flush=True)

        if not args.skip_warm:
            print("=== SUITE 2A: CPU PERSISTENT FRAME1 vs FRAME2 ===", flush=True)
            for name, path, kind, is_blend in models:
                if name not in SUITE2_NAMES:
                    continue
                wb_color = "MATERIAL" if kind == "clay" else "TEXTURE"
                s2 = results["suite2_warm_and_gpu"].setdefault(name, {"path": path, "kind": kind, "modes": {}})
                s2["modes"]["b36_cpu_wb_aa_off"] = bench_blender(
                    "S2-CPU", name, "b36_cpu_wb_aa_off", b36, script, path, "BLENDER_WORKBENCH",
                    ["--wb-aa", "OFF", "--wb-color", wb_color], env_cpu, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=secondary_reps, second_frame=True,
                )
                s2["modes"]["b36_cpu_eevee_1_noshadow"] = bench_blender(
                    "S2-CPU", name, "b36_cpu_eevee_1_noshadow", b36, script, path, "BLENDER_EEVEE",
                    ["--samples", "1", "--shadows", "off"], env_cpu, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=secondary_reps, second_frame=True,
                )
                ev16_cpu_reps = 1 if name == "torus_2m" else secondary_reps
                s2["modes"]["b36_cpu_eevee_16_noshadow"] = bench_blender(
                    "S2-CPU", name, "b36_cpu_eevee_16_noshadow", b36, script, path, "BLENDER_EEVEE",
                    ["--samples", "16", "--shadows", "off"], env_cpu, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=ev16_cpu_reps, second_frame=True,
                )
                s2["modes"]["b36_cpu_cycles_1spp"] = bench_blender(
                    "S2-CPU", name, "b36_cpu_cycles_1spp", b36, script, path, "CYCLES",
                    ["--samples", "1", "--shadows", "on"], env_cpu, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=secondary_reps, second_frame=True,
                )
                s2["modes"]["b36_cpu_cycles_16spp_oidn"] = bench_blender(
                    "S2-CPU", name, "b36_cpu_cycles_16spp_oidn", b36, script, path, "CYCLES",
                    ["--samples", "16", "--bounces", "4", "--denoise", "--shadows", "on"], env_cpu, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=secondary_reps, second_frame=True,
                )
                save_json(out_root / "results_fair_bench.json", results)
    finally:
        xvfb.terminate()
        try:
            xvfb.wait(timeout=5)
        except Exception:
            xvfb.kill()

    if args.with_gpu:
        if args.blender52 and args.blender52.is_file():
            b52 = str(args.blender52)
            print("=== SUITE 2B: GPU NATIVE HEADLESS EGL (BLENDER 5.x, NO XVFB) ===", flush=True)
            for name, path, kind, is_blend in models:
                if name not in SUITE2_NAMES:
                    continue
                wb_color = "MATERIAL" if kind == "clay" else "TEXTURE"
                s2 = results["suite2_warm_and_gpu"].setdefault(name, {"path": path, "kind": kind, "modes": {}})
                s_wb_gpu = str(sample_dir / ("%s__b52_t4_wb_aa_off.png" % name)) if name in sample_names else None
                s2["modes"]["b52_t4_wb_aa_off"] = bench_blender(
                    "S2-GPU", name, "b52_t4_wb_aa_off", b52, script, path, "BLENDER_WORKBENCH",
                    ["--wb-aa", "OFF", "--wb-color", wb_color], env_nv, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=secondary_reps, second_frame=True, save_sample=s_wb_gpu,
                )
                s2["modes"]["b52_t4_wb_aa8"] = bench_blender(
                    "S2-GPU", name, "b52_t4_wb_aa8", b52, script, path, "BLENDER_WORKBENCH",
                    ["--wb-aa", "8", "--wb-color", wb_color], env_nv, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=max(1, min(2, args.reps)), second_frame=True,
                )
                s2["modes"]["b52_t4_eevee_1_noshadow"] = bench_blender(
                    "S2-GPU", name, "b52_t4_eevee_1_noshadow", b52, script, path, "BLENDER_EEVEE",
                    ["--samples", "1", "--shadows", "off"], env_nv, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=max(1, min(2, args.reps)), second_frame=True,
                )
                s_ev16_gpu = str(sample_dir / ("%s__b52_t4_eevee_16_shadows.png" % name)) if name in sample_names else None
                s2["modes"]["b52_t4_eevee_16_shadows"] = bench_blender(
                    "S2-GPU", name, "b52_t4_eevee_16_shadows", b52, script, path, "BLENDER_EEVEE",
                    ["--samples", "16", "--shadows", "on"], env_nv, tmp_dir, args.width, args.height,
                    is_blend=is_blend, reps=secondary_reps, second_frame=True, save_sample=s_ev16_gpu,
                )
                save_json(out_root / "results_fair_bench.json", results)

        print("=== SUITE 2C: GPU CYCLES CUDA (BLENDER 3.6) ===", flush=True)
        for name, path, kind, is_blend in models:
            if name not in CUDA_NAMES:
                continue
            s2 = results["suite2_warm_and_gpu"].setdefault(name, {"path": path, "kind": kind, "modes": {}})
            s2["modes"]["b36_t4_cycles_cuda_16spp_oidn"] = bench_blender(
                "S2-CUDA", name, "b36_t4_cycles_cuda_16spp_oidn", b36, script, path, "CYCLES",
                ["--device", "CUDA", "--samples", "16", "--bounces", "4", "--denoise", "--shadows", "on"], env_plain,
                tmp_dir, args.width, args.height, is_blend=is_blend, reps=secondary_reps, second_frame=True,
            )
            save_json(out_root / "results_fair_bench.json", results)

    total_s = time.perf_counter() - t_start
    results["meta"]["elapsed_sec"] = round(total_s, 2)
    results["meta"]["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    out_json = out_root / "results_fair_bench.json"
    save_json(out_json, results)
    print("DONE elapsed=%.1fs saved=%s" % (total_s, out_json), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
