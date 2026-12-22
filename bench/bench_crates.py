#!/usr/bin/env python3
"""Standalone benchmark harness for `zstd_dec`, `img_dec`, and `png_out` (Python 3 stdlib only)."""

from __future__ import annotations

import argparse
import json
import pathlib
import platform
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from typing import Any


def fmt_bytes(num: int) -> str:
    val = float(num)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if val < 1024.0 or unit == "GiB":
            return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{num} B"


def fmt_ms(ms: float) -> str:
    return f"{ms / 1000.0:.2f} s" if ms >= 1000.0 else f"{ms:.2f} ms"


def detect_cpu_model() -> str:
    cpuinfo = pathlib.Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("model name"):
                parts = line.split(":", 1)
                if len(parts) == 2:
                    return parts[1].strip()
    return platform.processor() or platform.machine()


def run_bench(cmd: list[str]) -> dict[str, Any]:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"command failed (rc={proc.returncode}): {' '.join(cmd)}\n"
            f"stderr:\n{proc.stderr.strip()}"
        )
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError(f"empty stdout from: {' '.join(cmd)}")
    return json.loads(lines[-1])


def is_zstd_magic(path: pathlib.Path) -> bool:
    try:
        with path.open("rb") as f:
            hdr = f.read(4)
        return hdr == b"\x28\xb5\x2f\xfd"
    except OSError:
        return False


def make_synth_rgb_rows(width: int, height: int) -> list[bytes]:
    rows: list[bytes] = []
    state = 0x9E3779B9
    for y in range(height):
        yg = (y * 255 // (height - 1)) if height > 1 else 0
        row = bytearray(width * 3)
        for x in range(width):
            xg = (x * 255 // (width - 1)) if width > 1 else 0
            state ^= (state << 13) & 0xFFFFFFFF
            state ^= (state >> 17) & 0xFFFFFFFF
            state ^= (state << 5) & 0xFFFFFFFF
            checker = 0 if (((x >> 4) ^ (y >> 4)) & 1) == 0 else 20
            grain = state & 0x07
            off = x * 3
            row[off] = (xg + checker + grain) & 0xFF
            row[off + 1] = (yg + grain) & 0xFF
            row[off + 2] = ((xg ^ yg) + checker) & 0xFF
        rows.append(bytes(row))
    return rows


def png_chunk(ctype: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)


def write_synth_png(path: pathlib.Path, width: int, height: int) -> None:
    raw = bytearray()
    for row in make_synth_rgb_rows(width, height):
        raw.append(0)  # Filter None
        raw.extend(row)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(bytes(raw), level=6))
        + png_chunk(b"IEND", b"")
    )
    path.write_bytes(data)


def write_synth_bmp24(path: pathlib.Path, width: int, height: int) -> None:
    rows = make_synth_rgb_rows(width, height)
    stride = ((width * 3 + 3) // 4) * 4
    pad = bytes(stride - width * 3)
    img_bytes = bytearray()
    for y in range(height - 1, -1, -1):  # bottom-up BGR
        row = rows[y]
        for x in range(width):
            off = x * 3
            img_bytes.append(row[off + 2])
            img_bytes.append(row[off + 1])
            img_bytes.append(row[off])
        img_bytes.extend(pad)
    pixel_off = 14 + 40
    file_size = pixel_off + len(img_bytes)
    bmp_hdr = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, pixel_off)
    dib_hdr = struct.pack(
        "<IIIHHIIIIII",
        40,
        width,
        height,
        1,
        24,
        0,
        len(img_bytes),
        2835,
        2835,
        0,
        0,
    )
    path.write_bytes(bmp_hdr + dib_hdr + bytes(img_bytes))


def write_synth_tga24(path: pathlib.Path, width: int, height: int, rle: bool) -> None:
    rows = make_synth_rgb_rows(width, height)
    image_type = 10 if rle else 2
    # Top-down left-to-right descriptor (0x20)
    hdr = struct.pack("<BBBHHBHHHHBB", 0, 0, image_type, 0, 0, 0, 0, 0, width, height, 24, 0x20)
    body = bytearray()
    if not rle:
        for row in rows:
            for x in range(width):
                off = x * 3
                body.append(row[off + 2])
                body.append(row[off + 1])
                body.append(row[off])
    else:
        for row in rows:
            pixels = [
                bytes((row[x * 3 + 2], row[x * 3 + 1], row[x * 3])) for x in range(width)
            ]
            x = 0
            while x < width:
                run_end = x + 1
                while run_end < width and run_end - x < 128 and pixels[run_end] == pixels[x]:
                    run_end += 1
                run_len = run_end - x
                if run_len >= 2:
                    body.append(0x80 | (run_len - 1))
                    body.extend(pixels[x])
                    x = run_end
                else:
                    lit_start = x
                    x += 1
                    while x < width and x - lit_start < 128:
                        if x + 1 < width and pixels[x] == pixels[x + 1]:
                            break
                        x += 1
                    lit_len = x - lit_start
                    body.append(lit_len - 1)
                    for idx in range(lit_start, x):
                        body.extend(pixels[idx])
    path.write_bytes(hdr + bytes(body))


def extract_glb_images(glb_path: pathlib.Path, out_dir: pathlib.Path) -> list[tuple[str, pathlib.Path]]:
    """Extracts embedded PNG/JPEG image payloads from a glTF 2.0 `.glb` using stdlib only."""
    data = glb_path.read_bytes()
    if len(data) < 20:
        return []
    magic, version, total_len = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67 or version != 2 or total_len > len(data):
        return []
    pos = 12
    gltf: dict[str, Any] | None = None
    bin_chunk = b""
    while pos + 8 <= total_len:
        chunk_len, chunk_type = struct.unpack_from("<II", data, pos)
        pos += 8
        if pos + chunk_len > total_len:
            break
        payload = data[pos : pos + chunk_len]
        if chunk_type == 0x4E4F534A:  # JSON
            gltf = json.loads(payload.decode("utf-8"))
        elif chunk_type == 0x004E4942:  # BIN
            bin_chunk = payload
        pos += chunk_len
    if not gltf or not bin_chunk:
        return []

    views = gltf.get("bufferViews", [])
    images = gltf.get("images", [])
    out: list[tuple[str, pathlib.Path]] = []
    for idx, img in enumerate(images):
        bv_idx = img.get("bufferView")
        if bv_idx is None or bv_idx >= len(views):
            continue
        bv = views[bv_idx]
        if bv.get("buffer", 0) != 0:
            continue
        off = int(bv.get("byteOffset", 0))
        length = int(bv.get("byteLength", 0))
        if off + length > len(bin_chunk):
            continue
        raw = bin_chunk[off : off + length]
        mime = img.get("mimeType", "")
        ext = ".png" if mime == "image/png" else ".jpg" if mime == "image/jpeg" else ".bin"
        if ext == ".bin":
            if raw.startswith(b"\x89PNG\r\n\x1a\n"):
                ext = ".png"
            elif raw.startswith(b"\xff\xd8"):
                ext = ".jpg"
            else:
                continue
        label = img.get("name") or f"img{idx}"
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)
        dst = out_dir / f"{glb_path.stem}_{idx}_{safe}{ext}"
        dst.write_bytes(raw)
        out.append((f"{glb_path.stem}:{label}{ext}", dst))
    return out


def discover_zstd_assets(fixtures_dir: pathlib.Path) -> list[tuple[str, pathlib.Path]]:
    candidates: list[pathlib.Path] = []
    for rel in (
        "fixtures_blend/BoomBox_52_zst.blend",
        "fixtures_blend/DamagedHelmet_52_zst.blend",
        "fixtures_blend/DamagedHelmet_36_zst.blend",
        "fixtures_blend/BoxTextured_52_ext.blend",
    ):
        p = fixtures_dir / rel
        if p.is_file() and is_zstd_magic(p):
            candidates.append(p)
    if not candidates:
        for pattern in ("*.zst", "*.blend"):
            for p in sorted(fixtures_dir.glob(pattern)):
                if p.is_file() and is_zstd_magic(p) and p not in candidates:
                    candidates.append(p)
    return [(p.name, p) for p in candidates]


def discover_img_assets(
    fixtures_dir: pathlib.Path, work_dir: pathlib.Path
) -> list[tuple[str, pathlib.Path]]:
    assets: list[tuple[str, pathlib.Path]] = []

    # Real embedded JPEGs and PNGs from Khronos glTF assets if available.
    glb_dir = fixtures_dir / "fixtures_glb"
    helmet = glb_dir / "DamagedHelmet.glb"
    if helmet.is_file():
        extracted = extract_glb_images(helmet, work_dir)
        sof_seen: set[str] = set()
        for label, path in extracted:
            if path.suffix == ".jpg":
                data = path.read_bytes()
                tag = "SOF2" if b"\xff\xc2" in data else "SOF0"
                if tag not in sof_seen:
                    sof_seen.add(tag)
                    assets.append((f"{label} ({tag})", path))
            if len(sof_seen) >= 2:
                break

    boombox = glb_dir / "BoomBox.glb"
    if boombox.is_file():
        extracted = extract_glb_images(boombox, work_dir)
        for label, path in extracted:
            if path.suffix == ".png":
                assets.append((f"{label} (PNG)", path))
                break

    # Real rendered PNG from showcase directory if present.
    for rel in (
        "showcase_glb/DamagedHelmet_ratshade_pbr.png",
        "showcase/stanford-bunny_ratshade_clay.png",
    ):
        p = fixtures_dir / rel
        if p.is_file():
            assets.append((f"{p.name} (real PNG)", p))
            break

    # Any standalone PNG/JPEG/BMP/TGA directly inside fixtures_dir.
    for ext in ("*.png", "*.jpg", "*.jpeg", "*.bmp", "*.tga"):
        for p in sorted(fixtures_dir.glob(ext)):
            if p.is_file():
                assets.append((p.name, p))

    # Deterministic stdlib-generated BMP, TGA (raw + RLE), and PNG coverage.
    synth_png = work_dir / "synth_1024x1024.png"
    synth_bmp = work_dir / "synth_1024x1024.bmp"
    synth_tga = work_dir / "synth_1024x1024_raw.tga"
    synth_tga_rle = work_dir / "synth_1024x1024_rle.tga"
    write_synth_png(synth_png, 1024, 1024)
    write_synth_bmp24(synth_bmp, 1024, 1024)
    write_synth_tga24(synth_tga, 1024, 1024, rle=False)
    write_synth_tga24(synth_tga_rle, 1024, 1024, rle=True)
    assets.append(("synth_1024x1024.png (ct=2)", synth_png))
    assets.append(("synth_1024x1024.bmp (24b BI_RGB)", synth_bmp))
    assets.append(("synth_1024x1024_raw.tga (24b type 2)", synth_tga))
    assets.append(("synth_1024x1024_rle.tga (24b type 10)", synth_tga_rle))
    return assets


def format_markdown(results: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(
        f"CPU: `{results['cpu_model']}` · `crate_bench` (O3, static) · "
        f"{results['warmup']} warmup + {results['iters']} timed runs (median)"
    )
    lines.append("")

    if results["zstd"]:
        lines.append("### `zstd_dec`")
        lines.append("")
        lines.append("| Input | Threads | Input Size | Output Size | Median | Throughput |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
        for row in results["zstd"]:
            lines.append(
                f"| `{row['label']}` | {row['threads']} | {fmt_bytes(row['input_bytes'])} | "
                f"{fmt_bytes(row['output_bytes'])} | **{fmt_ms(row['median_ms'])}** | "
                f"{row['mib_s']:.1f} MiB/s |"
            )
        lines.append("")

    if results["img"]:
        lines.append("### `img_dec`")
        lines.append("")
        lines.append("| Input | Dims | Input Size | Output RGBA8 | Median | Mpx/s | MiB/s |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for row in results["img"]:
            lines.append(
                f"| `{row['label']}` | {row['width']}x{row['height']} | "
                f"{fmt_bytes(row['input_bytes'])} | {fmt_bytes(row['output_bytes'])} | "
                f"**{fmt_ms(row['median_ms'])}** | {row['mpx_s']:.1f} Mpx/s | "
                f"{row['mib_s']:.1f} MiB/s |"
            )
        lines.append("")

    if results["png"]:
        lines.append("### `png_out`")
        lines.append("")
        lines.append("| Workload | Dims | Raw RGB8 | PNG Output | Ratio | Median | Throughput |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for row in results["png"]:
            lines.append(
                f"| `{row['label']}` | {row['width']}x{row['height']} | "
                f"{fmt_bytes(row['raw_bytes'])} | {fmt_bytes(row['png_bytes'])} | "
                f"{row['ratio'] * 100.0:.1f}% | **{fmt_ms(row['median_ms'])}** | "
                f"{row['mib_s']:.1f} MiB/s |"
            )
        lines.append("")

    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bin", type=pathlib.Path, required=True, help="Path to `crate_bench` binary")
    p.add_argument(
        "--fixtures-dir",
        type=pathlib.Path,
        default=pathlib.Path("bench/fixtures"),
        help="Directory containing fixture assets (supports ../bench_run layout)",
    )
    p.add_argument("--warmup", type=int, default=1)
    p.add_argument("--iters", type=int, default=5)
    p.add_argument("--json-out", type=pathlib.Path, default=None)
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if not args.bin.is_file():
        print(f"error: crate_bench binary not found: {args.bin}", file=sys.stderr)
        return 1

    results: dict[str, Any] = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cpu_model": detect_cpu_model(),
        "warmup": args.warmup,
        "iters": args.iters,
        "bin_bytes": args.bin.stat().st_size,
        "zstd": [],
        "img": [],
        "png": [],
    }

    with tempfile.TemporaryDirectory(prefix="ratshade_crate_bench_") as td:
        work_dir = pathlib.Path(td)

        # 1. zstd_dec
        for label, path in discover_zstd_assets(args.fixtures_dir):
            for threads in ("1", "4", "0"):
                rec = run_bench(
                    [
                        str(args.bin),
                        "zstd",
                        str(path),
                        "--threads",
                        threads,
                        "--warmup",
                        str(args.warmup),
                        "--iters",
                        str(args.iters),
                    ]
                )
                rec["label"] = label
                results["zstd"].append(rec)

        # 2. img_dec
        for label, path in discover_img_assets(args.fixtures_dir, work_dir):
            rec = run_bench(
                [
                    str(args.bin),
                    "img",
                    str(path),
                    "--warmup",
                    str(args.warmup),
                    "--iters",
                    str(args.iters),
                ]
            )
            rec["label"] = label
            results["img"].append(rec)

        # 3. png_out
        for label, mode, w, h in (
            ("synth gradient+grain", "--synth", 800, 600),
            ("synth gradient+grain", "--synth", 1600, 1200),
            ("synth gradient+grain", "--synth", 2048, 2048),
            ("synth noise (stored)", "--synth-noise", 800, 600),
        ):
            rec = run_bench(
                [
                    str(args.bin),
                    "png",
                    mode,
                    str(w),
                    str(h),
                    "--warmup",
                    str(args.warmup),
                    "--iters",
                    str(args.iters),
                ]
            )
            rec["label"] = label
            results["png"].append(rec)

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print(format_markdown(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
