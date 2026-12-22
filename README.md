# ratshade

[![CI](https://github.com/ay27/ratshade/actions/workflows/ci.yml/badge.svg)](https://github.com/ay27/ratshade/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/ay27/ratshade?label=release)](https://github.com/ay27/ratshade/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Static PIE](https://img.shields.io/badge/ELF-0%20DT__NEEDED-0ea5e9)](https://github.com/ay27/ratshade/releases/tag/v1.1.0)
[![AnTT Verified](https://img.shields.io/badge/AnTT-proved%20%3D%20True%20%C2%B7%200%20axioms-10b981)](#formal-verification-status-antt)

**A zero-dependency, formally verified Linux 3D engineering diagnostic mesh renderer & provably terminating Shader DSL, written in [Rattle](https://github.com/anthropics/rattle).**

![ratshade diagnostic render modes: PBR, wireframe, island ID, and UV layout](docs/images/hero_banner.jpg)

| Binary Footprint | Runtime Deps | Cold-Start (`stanford-bunny`) | Formal Proof |
| :---: | :---: | :---: | :---: |
| **`1.69 MiB`** (`1,772,496` B)<br>**815× smaller** than Blender `1.3 GiB` | **`0 DT_NEEDED`**<br>No Blender, Mesa, glibc, or GPU | **`81.9 ms`** vs `722.7 ms`<br>**8.8× faster** than Cycles CPU 1spp (`v0.1`) | **7/7 crates AnTT `proved = True`**<br>`308 #[total]` · `0 axioms` · `AST ≡ VM` |

`ratshade` targets headless servers, CI asset pipelines, and AI coding agents that need fast, deterministic, crash-free diagnostic renders of `.obj`, `.ply`, `.stl`, `.glb`, `.gltf`, `.blend` (Blender 2.8–3.6, 4.5, and 5.x — uncompressed, Gzip, or seekable Zstd), and **Binary FBX 7.1–7.7 (`.fbx`)** meshes — with packed or external PNG/JPEG/BMP/TGA/**Radiance `.hdr` (RGBE)** textures, PBR materials, `ALPHA_BLEND` transparency, RGBA8 transparent PNG output, orthographic & explicit camera framing, 4-view/6-view/turntable/UV-atlas layouts, per-object inspection/filtering, depth-buffer SSAO, and 11 built-in Shader DSL v0.2 presets — without installing Blender, Mesa, or GPU drivers.

> Status: **v1.1.0 (`x86_64-linux`) — all 7 crates + `crate_bench` AnTT-verified (113 unit tests, 11/11 live MCP tests, 308 `#[total]` functions, 0 axioms, 0 `unproved`)**, compiled to a **1.69 MiB (`1,772,496` B)** statically linked `x86_64-linux` PIE ELF with zero dynamic dependencies (`DT_NEEDED`), persistent `--serve-jsonl` daemon, parallel `--batch --jobs`, reusable GitHub Action ([`action.yml`](action.yml)), and standalone Bazel crates (`MODULE.bazel` `1.1.0`).
> See [`docs/SHOWCASE.md`](docs/SHOWCASE.md) for architecture diagrams, standalone crate benchmarks, and Shader DSL recipes. License: MIT.

---

## Quick Start (Prebuilt Linux Binary)

Download the single proved static `x86_64-linux` binary from [Releases](https://github.com/ay27/ratshade/releases) (no Blender, Mesa, glibc, or GPU drivers needed):

```sh
# One-line installer (downloads latest release & verifies SHA-256)
curl -fsSL https://raw.githubusercontent.com/ay27/ratshade/main/install.sh | sh

# Or render right away:
./ratshade scene.blend --out pbr.png
./ratshade model.fbx --bg transparent --ortho --size 1200x900 --out cutout.png
./ratshade model.glb --views 6 --size 1200x800 --ssaa 2 --out six.png
./ratshade model.glb --turntable 8 --size 1200x800 --out turn.png
./ratshade model.glb -s uv_layout --size 1024x1024 --out uv.png
./ratshade scene.obj --list-objects --stats-json -
./ratshade mesh.obj -s wireframe --stats-json stats.json --out wire.png
```

| `DamagedHelmet` (Blender 5.2 `.blend`, PBR 4-view `2048×2048`) | `DamagedHelmet` (Blender 5.2 `.blend`, PBR `1600×1200 --ssaa 2`) |
| :---: | :---: |
| ![DamagedHelmet 4-view PBR render](docs/images/damaged_helmet_4view.jpg) | ![DamagedHelmet PBR render](docs/images/damaged_helmet_pbr.jpg) |
| `BoomBox` (Blender 5.2 `.blend`, PBR `1600×1200 --ssaa 2`) | `DamagedHelmet` (`.glb`, wireframe `1600×1200 --ssaa 2`) |
| ![BoomBox PBR render](docs/images/boombox_pbr.jpg) | ![DamagedHelmet wireframe render](docs/images/damaged_helmet_wireframe.jpg) |

---

## Highlights

- **Zero runtime dependencies**: Single static `x86_64-linux` PIE ELF (**1.69 MiB / `1,772,496` B**; **815× smaller** than headless Blender 3.6.23 at `1.3 GiB`, zero `DT_NEEDED`).
- **7 mesh/scene formats**: `.obj`, `.ply` (ASCII/Binary LE), `.stl` (Binary/ASCII), `.glb`, unpacked `.gltf` (multi-buffer `.bin`, `data:;base64,`, external images), `.blend` (Blender 2.8–3.6, 4.5, 5.x with raw/Gzip/seekable Zstd, `LargeBHead8`, `AttributeStorage`, shader node graphs, `--use-blend-camera`, Collection Instances, packed + `//...` textures), and **Binary FBX 7.1–7.7 (`.fbx`)** (32/64-bit record headers, raw/zlib arrays via `img_dec::decompress_zlib`, `GlobalSettings` axis normalization to `+Y` up, `Model`/`Geometry`/`Material`/`Texture`/`Video` connections, embedded & external relative textures).
- **5 texture formats**: PNG (CT 0/2/3/4/6, 1/2/4/8/16-bit), Baseline (`SOF0`) & Progressive (`SOF2`) JPEG, BMP, TGA (raw + RLE), and **Radiance `.hdr` (RGBE)** with flat & adaptive RLE decoding and Reinhard tone mapping.
- **Diagnostic framing, transparency & scene inspection**: `--bg transparent` (RGBA8 PNG `color_type = 6` with linear Porter-Duff `ALPHA_BLEND` compositing and alpha-weighted SSAA 2×), `--ortho`, `--camera <ex,ey,ez:tx,ty,tz[:ux,uy,uz]>`, `--views <1|4|6|uv>`, `--turntable <2..=16>`, `--list-objects`, `--only-object <name>`, solid & vertical gradient backdrops (`--bg`/`--bg-gradient`), depth-buffer SSAO, and pixel-locked `ratshade diff`.
- **11 Shader DSL v0.2 presets (`.rsl`)**: `clay`, `wireframe`, `backface`, `normal`, `uv_checker`, `depth`, `pbr`, `albedo`, **`material_id`**, **`island_id`**, and **`uv_layout`** — pure, loop-free fragment language compiled to a strictly-forward register bytecode VM with formal AST≡VM equivalence proved in AnTT.
- **Daemon, parallel batch, MCP & CI Action**: Persistent `--serve-jsonl` daemon (`ping`, `quit`, `list_params`, `list_objects`, `stats`/`inspect`, `diff`, `render`), deterministic cross-job parallel `--batch --jobs <1..=64>`, zero-dependency MCP server v1.1.0 (`integrations/mcp/ratshade_mcp.py`), and reusable GitHub Action ([`action.yml`](action.yml)).
- **Machine-checked guarantees (AnTT)**: Every crate builds and passes `rattle_test` with `proved = True` (default) — no `proved = False`, no `unproved`, and zero custom axioms. Standalone library crates (`zstd_dec`, `img_dec`, `png_out`, `shader_dsl`) expose `//visibility:public` in Bazel (`MODULE.bazel` `1.1.0`).

---

## Formal Verification Status (AnTT)

All 7 crates, all 7 test suites (**113 unit tests**), and `//bench:crate_bench` pass full AnTT theorem checking and typing (`bazel build //:ratshade //:ratshade_o3 //bench:crate_bench && bazel test //crates/...`).

| Crate | Purpose | Machine-Checked AnTT Properties |
|---|---|---|
| [`crates/zstd_dec`](crates/zstd_dec/README.md) | Pure Rattle RFC 8878 Zstandard decompressor (raw/RLE/compressed blocks, FSE + Huffman 1/4-stream, multi-frame & parallel seekable frames) | **38 `#[total]`** functions covering 100% of single-threaded decode (`types`, `bitstream`, `fse`, `huffman`, `decode`); bounds/overflow-safe decoding with `start < next ≤ input.len()` frame progression; `proved = True` (6 tests) |
| [`crates/img_dec`](crates/img_dec/README.md) | Pure Rattle PNG (0/2/3/4/6, 1/2/4/8/16-bit, `PLTE`+`tRNS`), Baseline (`SOF0`) / Progressive (`SOF2`) JPEG, BMP, TGA (raw+RLE), **Radiance `.hdr` (RGBE)**, and public `decompress_zlib` / Gzip/CRC32 decompressor | **86 `#[total]`** functions covering 100% of non-test decoders & `decode_image`; `valid_image` (`pixels.len() ≡ width * height * 4`, `width ≤ 16384`, `height ≤ 16384`); RFC 1950/1951/1952 DEFLATE + Adler-32 + CRC-32 (9 tests) |
| [`crates/png_out`](crates/png_out/README.md) | Pure Rattle RGB8 & **RGBA8** PNG encoder (adaptive None/Sub/Up/Paeth row filter + LZ77 + Fixed-Huffman DEFLATE with stored fallback, CRC32 + Adler32) | `#[total]` on **`encode_rgb_png`**, **`encode_rgba_png`**, generalized `filter_scanlines` (`bpp = 3 \| 4`), DEFLATE, and checksum helpers; valid PNG signature/IHDR header (`color_type = 2 \| 6`) and `InvalidDimensions` rejection (13 tests) |
| [`crates/shader_dsl`](crates/shader_dsl/README.md) | `.rsl` v0.2 lexer, parser (`param` uniforms), type checker/specializer, reference AST evaluator, flat bytecode VM (`Instr::ToBool`), `FragCtx.{material_id, island_id}` | **Formal AST≡VM equivalence proved in AnTT** (zero axioms): `compile` guarantees `denote_vm result ctx ≡ denote_ast ast.now ctx` for every `valid_typed_ast` and `FragCtx` (`#[total] eval_ast_vm_equiv`); `#[total]` on `Program::{uses_input, uses_front_facing, uses_island_id}`, `eval_ast`, `eval_vm`, `compile` (10 tests) |
| `crates/mesh_io` | OBJ, PLY, STL, JSON, glTF 2.0 `.glb`/`.gltf`, Blender `.blend` (2.8–5.x), **Binary FBX 7.1–7.7 (`.fbx`)**, object metadata (`object_names`/`triangle_objects`), `filter_mesh_by_object`, `compute_diagnostics` | **20 `#[total]`** functions in `stats.rt` (incl. `compute_stats`, `compute_diagnostics`, **`compute_triangle_islands`**, iterative bottom-up merge sorts), `#[total]` parser helpers; `valid_mesh` on all loaders including `parse_fbx` & `parse_fbx_with_options` (34 tests) |
| `crates/rasterizer` | Auto-framing perspective & **ortho** cameras, 32×32 tile rasterizer, early backface culling & incremental edge stepping, **`RgbaFramebuffer`**, `ALPHA_BLEND` Porter-Duff `over`, SSAO (alpha-preserving), `FourView`/`SixView`/`Turntable`/`UvLayout`, `render_diff` | `valid_fb` (`pixels.len() ≡ width * height * 3`) and **`valid_rgba_fb`** (`pixels.len() ≡ width * height * 4`) across RGB/RGBA entrypoints; length/dimension preservation on `blit_tile`, `blit_region`, `apply_ssao`, and `build_diff_heatmap` (22 tests) |
| `crates/cli` | CLI driver (`ratshade 1.1.0`), 11 v0.2 presets, `--param`/`--list-params`, `--bg` (incl. `transparent`)/`--bg-gradient`, `--ortho`/`--camera`/`--views`/`--turntable`, `--list-objects`/`--only-object`, `--fail-on`, `diff`, `--batch --jobs N`, **`--serve-jsonl`** daemon | Full end-to-end AnTT verdict on `ratshade`, `ratshade_o3`, and `cli_test` calling all verified library crates (19 tests) |

> **Scope & limits**: `.blend` does not evaluate unapplied modifiers, Geometry Nodes, armature/shape-key deformations, complex procedural shader trees, or linked external `.blend` libraries. `.fbx` supports **Binary FBX 7.1–7.7** only (ASCII `; FBX` is rejected).

---

## Benchmarks vs Headless Blender 3.6.23

> Note: The Blender comparison tables below are the previously verified `v0.1`–`v0.3` baseline measurements on Linux `x86_64` (**AMD EPYC 7K62**, 32 vCPUs / 16 physical cores). Verified `v1.1.0` vs `v1.0.0` deltas are summarized right below and in [`docs/SHOWCASE.md`](docs/SHOWCASE.md).

Cold-start wall-clock time (process launch to PNG written on disk), **1 warmup + 3 timed runs (median reported)**:

![Cold-start render time comparison: ratshade vs Headless Blender 3.6.23 Cycles CPU](docs/images/bench_blender_compare.svg)

![Triangle scaling curve, v1.1.0 throughput gains, and standalone proved crate benchmarks](docs/images/bench_scaling_crates.svg)

- **Binary footprint** (verified static PIE ELFs vs Blender `/usr/blender` = `1.3 GiB` / `1,444,908,738` B): `v1.1.0` = **`1.69 MiB` (`1,772,496` B, 815× smaller)**; `v1.0.0` = `1.34 MiB` (`1,404,928` B, 1,028×); `v0.3.0` = `926.4 KiB` (`948,592` B, 1,523×); `v0.2` = `677,832` B (2,132×); `v0.1` = `457,488` B (3,158×).
- **`v1.1.0` vs `v1.0.0` measured runtime & throughput (`1w+7i` median, AMD EPYC 7K62 32c)**: `DamagedHelmet.glb` PBR `1200×900` (`-t 1`): `3,179.92 → 2,809.52 ms` (**-11.6%, 1.13×**), (`-t 0`): `798.70 → 757.73 ms` (**-5.1%, 1.05×**); `stanford-bunny` clay `1200×900` (`-t 1`): `423.04 → 384.49 ms` (**-9.1%, 1.10×**); `DamagedHelmet_52_zst.blend` PBR (`-t 0`): `825.00 → 787.96 ms` (**-4.5%, 1.05×**); `--serve-jsonl` (20× `bunny` clay `800×600`): `106.20 ms` median vs `119.23 ms` cold subprocess (**-10.4%, 1.12×**); `--batch --jobs 4` vs `--jobs 1` (4 real meshes `800×600`): `778.74 ms` vs `1,072.23 ms` (**-27.4%, 1.38×**). Max pixel delta vs `v1.0.0` across all 8 renders is `1/255` (1-ULP edge-stepping rounding).
- **Blender mode note**: `BLENDER_WORKBENCH` failed headless on the host due to missing `libEGL.so.1`, so headless Blender comparisons use **Cycles CPU** (`use_denoising = False`, `threads_mode = 'AUTO'`, 800x600 RGB PNG; `max_bounces = 1` for clay OBJ/PLY, `max_bounces = 2, glossy_bounces = 2` for PBR GLB).
- **OBJ/PLY clay models** (measured on v0.1 `ratshade_o3`): `stanford-bunny.obj`, `nefertiti.obj`, `armadillo.obj`, and `xyzrgb_dragon.obj` from `alecjacobson/common-3d-test-models`, plus synthetic `torus_500k.ply` generated via `bench/gen_mesh.py`.

| Model | File | Tris | `ratshade` clay 1t | `ratshade` clay auto | `ratshade` wire auto | `ratshade` 4-view (800x800) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 2.3 MiB | 69,451 | 144.4 ms | **81.9 ms** | 80.1 ms | 214.0 ms | 722.7 ms | 741.0 ms | **8.8x** |
| `nefertiti` | 3.5 MiB | 99,938 | 186.5 ms | **111.9 ms** | 110.5 ms | 276.8 ms | 754.0 ms | 775.6 ms | **6.7x** |
| `armadillo` | 4.4 MiB | 99,976 | 190.4 ms | **114.7 ms** | 112.2 ms | 300.0 ms | 756.9 ms | 781.2 ms | **6.6x** |
| `xyzrgb_dragon` | 11.3 MiB | 249,882 | 343.1 ms | **246.9 ms** | 245.0 ms | 618.3 ms | 944.9 ms | 964.4 ms | **3.8x** |
| `torus_500k` | 11.0 MiB | 500,556 | 496.8 ms | **325.6 ms** | 320.5 ms | 914.7 ms | 1.18 s | 1.20 s | **3.6x** |

- **Khronos glTF 2.0 `.glb` PBR models** (measured on proved v0.2 `ratshade_o3`, `677,832` B, with parallel texture decoding): `BoxTextured`, `DamagedHelmet`, `Avocado`, and `BoomBox` from `KhronosGroup/glTF-Sample-Assets`.

| Model | File | Tris | Embedded Textures | `ratshade` pbr 1t | `ratshade` pbr auto | `ratshade` 4-view (800x800) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured` | 5.8 KiB | 12 | 1× 256×256 PNG (indexed `ct=3`) | 751.1 ms | **93.6 ms** | 255.9 ms | 751.5 ms | 784.0 ms | **8.0x** |
| `DamagedHelmet` | 3.6 MiB | 15,452 | 5× 2048×2048 JPEG (`SOF0` + `SOF2`) | 2.21 s | **653.4 ms** | 843.2 ms | 915.7 ms | 957.7 ms | **1.4x** |
| `Avocado` | 7.8 MiB | 682 | 3× 2048×2048 PNG (RGB `ct=2`) | 999.6 ms | **252.1 ms** | 384.2 ms | 828.6 ms | 854.4 ms | **3.3x** |
| `BoomBox` | 10.1 MiB | 6,036 | 4× 2048×2048 PNG (RGB `ct=2`) | 1.08 s | **302.6 ms** | 437.2 ms | 875.8 ms | 910.9 ms | **2.9x** |

> Parallelizing `img_dec` across `--threads` via `std::thread::join` cut `DamagedHelmet` cold-start from **1.71 s → 653.4 ms** (**2.6x faster**), `Avocado` from **513.9 → 252.1 ms**, and `BoomBox` from **650.5 → 302.6 ms** — beating Blender Cycles 1spp on all 4 models. At high resolution with `--ssaa 2` (`1600×1200`, 3200×2400 internal samples): `BoxTextured` **963.9 ms**, `Avocado` **1.05 s**, `BoomBox` **1.08 s**, `DamagedHelmet` **1.34 s** (`wireframe` **835.0 ms**), and `DamagedHelmet` `2048×2048 --views 4 --ssaa 2` **4.12 s**.

- **Blender `.blend` files (3.6.23 / 4.5.5 LTS / 5.2.6 LTS)** (measured on proved v0.3 `ratshade_o3`, `932,232` B prior to `ShaderNodeGroup` / RG-normal extension, auto `--up z` and `--shader pbr`, `800×600` cold-start):

| Model | File | Format | `ratshade` 1t | `ratshade` auto | Blender 3.6 Cycles 1spp | Speedup vs 1spp |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `DamagedHelmet_36_raw` | 5.50 MiB | 3.6 uncompressed | 2.22 s | **658.6 ms** | 766.5 ms | **1.16x** |
| `DamagedHelmet_36_zst` | 3.56 MiB | 3.6 seekable Zstd | 2.24 s | **665.6 ms** | 773.3 ms | **1.16x** |
| `DamagedHelmet_36_gz` | 3.56 MiB | 3.6 Gzip | 2.33 s | **766.9 ms** | — | — |
| `DamagedHelmet_45_zst` | 3.52 MiB | 4.5 seekable Zstd | 2.23 s | **671.0 ms** | — | — |
| `DamagedHelmet_52_raw` | 5.07 MiB | 5.2 `LargeBHead8` raw | 2.22 s | **663.9 ms** | — | — |
| `DamagedHelmet_52_zst` | 3.52 MiB | 5.2 `LargeBHead8` Zstd | 2.23 s | **669.1 ms** | — | — |
| `BoomBox_52_zst` | 10.18 MiB | 5.2 `LargeBHead8` Zstd | 1.11 s | **324.5 ms** | — | — |
| `BoxTextured_36_ext` | 0.08 MiB | 3.6 Zstd + `//textures/` | 763.3 ms | **102.4 ms** | 617.1 ms | **6.03x** |
| `BoxTextured_52_ext` | 0.09 MiB | 5.2 Zstd + `//textures/` | 768.7 ms | **108.5 ms** | — | — |
| `complex_52` | 0.57 MiB | 5.2 dual parented | 284.5 ms | **68.5 ms** | — | — |

> Seekable parallel Zstd adds only **5–7 ms** over uncompressed `.blend` reads. Rendered `DamagedHelmet_36_{raw,zst,gz}` PNGs are SHA-256 identical, and `DamagedHelmet_{45_zst,52_raw,52_zst}` PNGs are SHA-256 identical. At HD `1600×1200 --ssaa 2`: `DamagedHelmet_52_zst` **1.38 s**, `BoomBox_52_zst` **1.14 s**, `BoxTextured_52_ext` **972 ms**, `complex_52` **607 ms**, and `DamagedHelmet_52_zst` `2048×2048 --views 4 --ssaa 2` **4.22 s**.

Reproduce the benchmark:

```sh
./bench/fetch_models.sh bench/fixtures
python3 bench/bench_compare.py \
  --ratshade bazel-bin/crates/cli/ratshade_o3 \
  --blender /usr/local/bin/blender \
  --blender-dir /usr/blender \
  --blender-script bench/blender_render.py \
  --fixtures-dir bench/fixtures \
  --out-dir out/bench
python3 bench/plot_benchmarks.py   # regenerate docs/images/bench_*.svg charts
```

---

## Shader DSL (`.rsl` v0.2) Preview

See [`docs/SHADER_DSL.md`](docs/SHADER_DSL.md) for the full v0.2 specification and [`shaders/`](shaders/) for all **11** built-in parameterized presets (`clay`, `wireframe`, `backface`, `normal`, `uv_checker`, `depth`, `pbr`, `albedo`, `material_id`, `island_id`, `uv_layout`).

```text
// shaders/wireframe.rsl (v0.2)
param key_dir: vec3 = vec3(0.55, 0.78, 0.45);
param wire_width: f32 = 1.25;
param wire_color: vec3 = vec3(0.08, 0.11, 0.16);
param wire_opacity: f32 = 0.78;
param exposure: f32 = 1.0;

let key_n = normalize(key_dir);
let n = normalize(view_normal);
let ndl = clamp(dot(n, key_n), 0.0, 1.0);

let clay = clamp(vec3(0.80, 0.81, 0.83) * (0.28 + 0.68 * ndl) * exposure, 0.0, 1.0);
let edge = wireframe(bary, wire_width);

clamp(mix(clay, wire_color, clamp(edge * wire_opacity, 0.0, 1.0)), 0.0, 1.0)
```

---

## CLI Usage

```sh
ratshade scene.blend --out pbr.png                              # defaults to `--up z --shader pbr` for .blend
ratshade asset.fbx --bg transparent --ortho --out cutout.png    # Binary FBX 7.1-7.7 -> RGBA8 PNG (color_type=6)
ratshade model.glb --views 6 --size 1200x800 --out six.png      # 3x2 six-view diagnostic sheet
ratshade model.glb --turntable 8 --size 1200x800 --out turn.png # 8-angle turntable grid (2..=16)
ratshade model.glb -s uv_layout --size 1024x1024 --out uv.png   # auto-selects `--views uv` atlas wireframe
ratshade scene.obj --camera 2.5,2.0,2.5:0,0.5,0:0,1,0 --out c.png
ratshade scene.obj --list-objects --stats-json -                # list object names & triangle counts
ratshade scene.obj --only-object wheel -s island_id --out w.png # filter single object before stats/gates/render
ratshade model.glb -s material_id --out mats.png                # deterministic per-material ID colors
ratshade scene.blend --bg studio --light-dir -0.65,0.75,0.55 --exposure 1.25 --out relit.png
ratshade scene.blend --bg-gradient #2b313d:#12151b --use-blend-camera --out cam.png
ratshade model.glb -s wireframe --bg light --param wire_color=#c82828 --param wire_width=1.8 --out wire.png
ratshade --list-params -s wireframe                             # print declared `name\ttype` params
ratshade --version                                              # ratshade 1.1.0
ratshade unpacked/scene.gltf --out pbr.png                      # external .bin, data:;base64, & PNG/JPEG/BMP/TGA/.hdr
ratshade part.stl --ssao 0.5 --out part.png                     # binary or ASCII STL with depth-buffer SSAO
ratshade model.gltf --stats-only --stats-json - --fail-on non-manifold,degenerate,missing-textures
ratshade diff a.obj b.obj --size 1200x400 --ortho --ssaa 2 --out diff.png --diff-json diff.json --fail-on-diff 0.01
ratshade --batch manifest.json --jobs 4                         # parallel JSONL batch mode (deterministic order)
ratshade --serve-jsonl --threads 0                              # persistent JSONL daemon (ping/quit/render/stats/diff/list_*)
ratshade --list-presets                                         # lists all 11 built-in presets
```

Installer script (POSIX `sh`, `x86_64-linux` with SHA-256 verification): [`install.sh`](install.sh) (`sh install.sh --version latest --dir ~/.local/bin`).

Exit codes: `0` ok, `1` error, `2` quality/diff gate failed.

### GitHub Action (`action.yml`)

Use [`action.yml`](action.yml) (backed by zero-dependency `scripts/action_mesh_check.py`) to run topology gates and base-vs-head `ratshade diff` triptychs on `.obj`/`.ply`/`.stl`/`.glb`/`.gltf`/`.blend`/`.fbx` changes in CI. See [`docs/SHOWCASE.md`](docs/SHOWCASE.md) for a copy-paste workflow snippet.

### AI Agent & MCP Integration

- **MCP Server (zero-dependency Python 3 stdlib, v1.1.0, persistent `--serve-jsonl` daemon)**: [`integrations/mcp/README.md`](integrations/mcp/README.md) (`ratshade_render`, `ratshade_inspect`, `ratshade_list_objects`, `ratshade_diff`, `ratshade_batch`, `ratshade_list_params`)
- **Agent Skill**: [`integrations/skill/SKILL.md`](integrations/skill/SKILL.md)

### Standalone Bazel Crates (`MODULE.bazel` `1.1.0`)

`zstd_dec`, `img_dec`, `png_out`, and `shader_dsl` export `visibility = ["//visibility:public"]` so downstream Rattle/Bazel projects can depend on `@ratshade//crates/<name>` directly. See [`crates/zstd_dec/README.md`](crates/zstd_dec/README.md), [`crates/img_dec/README.md`](crates/img_dec/README.md), [`crates/png_out/README.md`](crates/png_out/README.md), and [`crates/shader_dsl/README.md`](crates/shader_dsl/README.md).

---

## Building & Testing

`ratshade` uses Bazel (`9.3.1`) with a local checkout of `anthropics/rattle` at `../rattle/rattle` (bootstrapped on `x86_64-linux`):

```sh
bazel build //:ratshade          # proved dev build
bazel build //:ratshade_o3       # proved static O3 ELF
bazel test //crates/...          # all 7 proved test suites (113 unit tests)
```

---

## Synthetic Mesh Generator

Generate deterministic test and benchmark meshes (plus malformed adversarial inputs) with Python 3 stdlib only:

```sh
python3 bench/gen_mesh.py --shape torus --format obj --triangles 100000 --out bench/fixtures/torus_100k.obj
python3 bench/gen_mesh.py --shape torus --format ply-bin --triangles 500000 --out bench/fixtures/torus_500k.ply
python3 bench/gen_mesh.py --malformed --out bench/fixtures/bad.obj
```

---

## Roadmap

- [x] **Phase 0**: Repository scaffold, `.rsl` v0.1 spec, 6 diagnostic shader presets, synthetic benchmark generator, Rattle source bootstrap.
- [x] **Phase 1**: End-to-end pipeline (`mesh_io` -> `shader_dsl` -> `rasterizer` -> `png_out` -> `cli`) producing PNGs and topology JSON.
- [x] **Phase 2**: Full AnTT verification across all 5 crates (`png_out`, `shader_dsl`, `mesh_io`, `rasterizer`, `cli`) and proved static `ratshade_o3` ELF (`457,488` bytes).
- [x] **Phase 3 (Benchmarks & Diagnostics UX)**: Complex public 3D models vs headless Blender 3.6.23 Cycles CPU, camera-relative lighting, `--up <axis>`.
- [x] **v0.2 (GLB + Textures + PBR)**: Pure-Rattle `img_dec` (PNG + `SOF0`/`SOF2` JPEG), `.glb` loader with parallel decode, PBR/albedo (`677,832` B proved static ELF).
- [x] **v0.3.0 (Blender `.blend` + Release)**: Pure-Rattle `zstd_dec`, Gzip, `.blend` (2.8–5.x), prebuilt static-PIE Release (`948,592` B, zero `DT_NEEDED`).
- [x] **v0.4.0 (Compression, FX & Formats)**: Adaptive PNG filtering + LZ77/Fixed-Huffman DEFLATE, `ALPHA_BLEND`, SSAO, TGA/BMP, `.stl`, unpacked `.gltf`, `--use-blend-camera`, Collection Instances (`1,120,304` B, 62/62 tests).
- [x] **v0.5.0 (CI Gates, Diff, Batch & MCP)**: Extended `MeshDiagnostics`, `--stats-only`/`--fail-on`, `ratshade diff`, `--batch` JSONL, MCP server & Agent Skill (`1,263,120` B, 73/73 tests + 8/8 live MCP tests).
- [x] **v0.6.0 (AnTT AST≡VM Proof, Total Stats & Crate Docs)**: Zero-axiom AnTT proof of `shader_dsl` AST≡VM equivalence, `#[total]` `mesh_io/stats.rt`, standalone crate READMEs & `//bench:crate_bench` (`1,258,552` B, 77/77 tests).
- [x] **v1.0.0 (`x86_64-linux`)**: Shader DSL v0.2 `param` uniforms, backdrops (`--bg`/`--bg-gradient`), lighting shortcuts, `--param`/`--list-params`/`--version`, `install.sh`, MCP v1.0.0, CI, `MAX_IMAGE_DIM=16384` (`1,404,928` B, 89/89 tests + 9/9 live MCP tests).
- [x] **v1.1.0 (`x86_64-linux`)**: Binary FBX 7.1–7.7 (`.fbx`), Radiance `.hdr` (RGBE) & `decompress_zlib`, RGBA8 transparent PNG (`--bg transparent`, `color_type = 6`), `--ortho`, `--camera`, `--views 6`/`uv`, `--turntable 2..=16`, `--list-objects`/`--only-object`, 11 presets (`material_id`, `island_id`, `uv_layout`), `--batch --jobs N`, persistent `--serve-jsonl` daemon, MCP v1.1.0 (`ratshade_list_objects`), reusable GitHub Action (`action.yml`), [`docs/SHOWCASE.md`](docs/SHOWCASE.md), CI `v7` (Node 24), standalone Bazel crates (`MODULE.bazel` `1.1.0`), and expanded `#[total]` proofs (`zstd_dec` 38, `img_dec` 86, `png_out` RGBA8, `mesh_io` islands; **113 unit tests**, 0 axioms).
- [ ] **Future / Upstream-Tracked**: ASCII FBX, WebP texture decoding, and multi-platform (`aarch64-linux` / Apple Silicon macOS) release binaries once upstream Rattle target support lands.

See [`docs/ROADMAP.md`](docs/ROADMAP.md) for the full milestone breakdown.

---

## License

MIT License. See [`LICENSE`](LICENSE).
