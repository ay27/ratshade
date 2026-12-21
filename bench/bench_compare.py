#!/usr/bin/env python3
"""Cold-start benchmark comparing proved `ratshade_o3` against headless Blender CPU."""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import statistics
import subprocess
import sys
import time
from typing import Any


MODELS = [
    ("stanford-bunny", "stanford-bunny.obj"),
    ("nefertiti", "nefertiti.obj"),
    ("armadillo", "armadillo.obj"),
    ("xyzrgb_dragon", "xyzrgb_dragon.obj"),
    ("torus_500k", "torus_500k.ply"),
]


def dir_size_bytes(path: pathlib.Path) -> int:
    if path.is_file():
        return path.stat().st_size
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            fp = pathlib.Path(root) / name
            try:
                if not fp.is_symlink():
                    total += fp.stat().st_size
            except OSError:
                pass
    return total


def run_timed(cmd: list[str], out_png: pathlib.Path, warmup: int, runs: int) -> dict[str, Any]:
    for _ in range(warmup):
        if out_png.exists():
            out_png.unlink()
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if proc.returncode != 0 or not out_png.is_file() or out_png.stat().st_size == 0:
            raise RuntimeError(
                f"warmup failed (rc={proc.returncode}): {' '.join(cmd)}\n"
                f"stderr:\n{proc.stderr[-1500:]}"
            )

    samples_ms: list[float] = []
    for _ in range(runs):
        if out_png.exists():
            out_png.unlink()
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if proc.returncode != 0 or not out_png.is_file() or out_png.stat().st_size == 0:
            raise RuntimeError(
                f"run failed (rc={proc.returncode}): {' '.join(cmd)}\n"
                f"stderr:\n{proc.stderr[-1500:]}"
            )
        samples_ms.append(dt_ms)

    return {
        "samples_ms": [round(x, 2) for x in samples_ms],
        "median_ms": round(statistics.median(samples_ms), 2),
        "min_ms": round(min(samples_ms), 2),
        "max_ms": round(max(samples_ms), 2),
        "png_bytes": out_png.stat().st_size,
    }


def format_bytes_human(num: int) -> str:
    val = float(num)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if val < 1024.0 or unit == "GiB":
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{num} B"


def fmt_ms(ms: float) -> str:
    return f"{ms / 1000.0:.2f} s" if ms >= 1000.0 else f"{ms:.1f} ms"


def build_markdown_table(results: dict[str, Any]) -> str:
    lines: list[str] = []
    fp = results["footprint"]
    lines.append(
        f"Footprint: `ratshade_o3` = **{format_bytes_human(fp['ratshade_o3_bytes'])}** "
        f"({fp['ratshade_o3_bytes']:,} bytes, static ELF) vs "
        f"Blender (`{fp['blender_dir']}`) = **{format_bytes_human(fp['blender_bytes'])}** "
        f"(**{fp['blender_bytes'] / max(fp['ratshade_o3_bytes'], 1):.0f}x** smaller)"
    )
    lines.append("")
    lines.append(
        "| Model | File | Tris | `ratshade` clay 1t | `ratshade` clay auto | `ratshade` wire auto | `ratshade` 4-view | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |"
    )
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in results["models"]:
        if "error" in row:
            lines.append(f"| `{row['name']}` | {format_bytes_human(row['file_bytes'])} | err | ERROR: {row['error']} | | | | | | |")
            continue
        m = row["modes"]
        rs_auto = m["ratshade_clay_auto"]["median_ms"]
        bl_1 = m["blender_cycles_1spp"]["median_ms"]
        speedup = bl_1 / rs_auto if rs_auto > 0 else 0.0
        lines.append(
            f"| `{row['name']}` | {format_bytes_human(row['file_bytes'])} | "
            f"{row['stats']['triangle_count']:,} | "
            f"{fmt_ms(m['ratshade_clay_1t']['median_ms'])} | "
            f"**{fmt_ms(rs_auto)}** | "
            f"{fmt_ms(m['ratshade_wire_auto']['median_ms'])} | "
            f"{fmt_ms(m['ratshade_4view_auto']['median_ms'])} | "
            f"{fmt_ms(bl_1)} | "
            f"{fmt_ms(m['blender_cycles_4spp']['median_ms'])} | "
            f"**{speedup:.1f}x** |"
        )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ratshade", type=pathlib.Path, required=True)
    p.add_argument("--blender", type=pathlib.Path, default=pathlib.Path("/usr/local/bin/blender"))
    p.add_argument("--blender-dir", type=pathlib.Path, default=pathlib.Path("/usr/blender"))
    p.add_argument("--blender-script", type=pathlib.Path, required=True)
    p.add_argument("--fixtures-dir", type=pathlib.Path, required=True)
    p.add_argument("--out-dir", type=pathlib.Path, required=True)
    p.add_argument("--warmup", type=int, default=1)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--skip-blender", action="store_true")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    showcase_dir = args.out_dir / "showcase"
    showcase_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = args.out_dir / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    blender_ver = subprocess.run(
        [str(args.blender), "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    ).stdout.splitlines()[0] if not args.skip_blender else "skipped"

    results: dict[str, Any] = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "blender_version": blender_ver,
        "warmup": args.warmup,
        "runs": args.runs,
        "footprint": {
            "ratshade_o3_bytes": args.ratshade.stat().st_size,
            "blender_dir": str(args.blender_dir),
            "blender_bytes": dir_size_bytes(args.blender_dir) if args.blender_dir.exists() else 0,
        },
        "models": [],
    }

    for name, filename in MODELS:
        mesh_path = args.fixtures_dir / filename
        if not mesh_path.is_file():
            results["models"].append({"name": name, "file": filename, "file_bytes": 0, "error": "missing fixture"})
            print(f"[SKIP] missing {mesh_path}", flush=True)
            continue

        file_bytes = mesh_path.stat().st_size
        print(f"=== Benchmarking {name} ({format_bytes_human(file_bytes)}) ===", flush=True)
        stats_path = tmp_dir / f"{name}_stats.json"
        modes: dict[str, Any] = {}

        clay_png = showcase_dir / f"{name}_ratshade_clay.png"
        wire_png = showcase_dir / f"{name}_ratshade_wireframe.png"
        view4_png = showcase_dir / f"{name}_ratshade_4view.png"

        try:
            modes["ratshade_clay_1t"] = run_timed(
                [str(args.ratshade), "-s", "clay", "--size", "800x600", "--threads", "1", "-o", str(tmp_dir / f"{name}_1t.png"), str(mesh_path)],
                tmp_dir / f"{name}_1t.png",
                args.warmup,
                args.runs,
            )
            print(f"  ratshade clay 1t:     {fmt_ms(modes['ratshade_clay_1t']['median_ms'])}", flush=True)

            modes["ratshade_clay_auto"] = run_timed(
                [
                    str(args.ratshade),
                    "-s", "clay",
                    "--size", "800x600",
                    "--threads", "0",
                    "--stats-json", str(stats_path),
                    "-o", str(clay_png),
                    str(mesh_path),
                ],
                clay_png,
                args.warmup,
                args.runs,
            )
            print(f"  ratshade clay auto:   {fmt_ms(modes['ratshade_clay_auto']['median_ms'])}", flush=True)

            modes["ratshade_wire_auto"] = run_timed(
                [str(args.ratshade), "-s", "wireframe", "--size", "800x600", "--threads", "0", "-o", str(wire_png), str(mesh_path)],
                wire_png,
                args.warmup,
                args.runs,
            )
            print(f"  ratshade wire auto:   {fmt_ms(modes['ratshade_wire_auto']['median_ms'])}", flush=True)

            modes["ratshade_4view_auto"] = run_timed(
                [str(args.ratshade), "-s", "clay", "--views", "4", "--size", "800x800", "--threads", "0", "-o", str(view4_png), str(mesh_path)],
                view4_png,
                args.warmup,
                args.runs,
            )
            print(f"  ratshade 4view auto:  {fmt_ms(modes['ratshade_4view_auto']['median_ms'])}", flush=True)

            stats = json.loads(stats_path.read_text(encoding="utf-8"))

            if not args.skip_blender:
                b1_png = showcase_dir / f"{name}_blender_cycles_1spp.png"
                b4_png = showcase_dir / f"{name}_blender_cycles_4spp.png"
                modes["blender_cycles_1spp"] = run_timed(
                    [
                        str(args.blender),
                        "--background",
                        "--python-exit-code", "1",
                        "--python", str(args.blender_script),
                        "--",
                        str(mesh_path),
                        str(b1_png),
                        "--width", "800",
                        "--height", "600",
                        "--engine", "CYCLES",
                        "--samples", "1",
                        "--threads", "0",
                    ],
                    b1_png,
                    args.warmup,
                    args.runs,
                )
                print(f"  blender cycles 1spp:  {fmt_ms(modes['blender_cycles_1spp']['median_ms'])}", flush=True)

                modes["blender_cycles_4spp"] = run_timed(
                    [
                        str(args.blender),
                        "--background",
                        "--python-exit-code", "1",
                        "--python", str(args.blender_script),
                        "--",
                        str(mesh_path),
                        str(b4_png),
                        "--width", "800",
                        "--height", "600",
                        "--engine", "CYCLES",
                        "--samples", "4",
                        "--threads", "0",
                    ],
                    b4_png,
                    args.warmup,
                    args.runs,
                )
                print(f"  blender cycles 4spp:  {fmt_ms(modes['blender_cycles_4spp']['median_ms'])}", flush=True)

            results["models"].append({
                "name": name,
                "file": filename,
                "file_bytes": file_bytes,
                "stats": stats,
                "modes": modes,
            })
        except Exception as exc:
            print(f"  [ERROR] {name}: {exc}", file=sys.stderr, flush=True)
            results["models"].append({"name": name, "file": filename, "file_bytes": file_bytes, "error": str(exc)})

    out_json = args.out_dir / "results.json"
    out_json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print("\n" + build_markdown_table(results) + "\n")
    print(f"Wrote {out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
