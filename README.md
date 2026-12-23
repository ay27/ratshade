# ratshade

[![CI](https://github.com/ay27/ratshade/actions/workflows/ci.yml/badge.svg)](https://github.com/ay27/ratshade/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/ay27/ratshade?label=release)](https://github.com/ay27/ratshade/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Static PIE](https://img.shields.io/badge/ELF-0%20DT__NEEDED-0ea5e9)](https://github.com/ay27/ratshade/releases/tag/v1.1.0)
[![AnTT Verified](https://img.shields.io/badge/AnTT-proved%20%3D%20True%20%C2%B7%200%20axioms-10b981)](#formal-verification-status-antt)

**A zero-dependency, formally verified Linux 3D engineering diagnostic mesh renderer & provably terminating Shader DSL, written in [Rattle](https://github.com/anthropics/rattle).**

![ratshade diagnostic render modes: PBR, wireframe, island ID, and UV layout](docs/images/hero_banner.jpg)

| Binary Footprint | Runtime Deps | Speed & Peak RAM (`stanford-bunny`) | Formal Proof |
| :---: | :---: | :---: | :---: |
| **`1.69 MiB`** (`1,772,496` B)<br>**815× smaller** than Blender `1.3 GiB` | **`0 DT_NEEDED`**<br>No Blender, Mesa, glibc, or GPU | **`119.8 ms`** vs `722.7 ms` (**6.0× faster**)<br>**`95.3 MiB`** vs `410.7 MiB` (**76.8% less RAM**) | **7/7 crates AnTT `proved = True`**<br>`308 #[total]` · `0 axioms` · `AST ≡ VM` |

`ratshade` targets headless servers, CI asset pipelines, and AI coding agents that need fast, deterministic, crash-free diagnostic renders of `.obj`, `.ply`, `.stl`, `.glb`, `.gltf`, `.blend` (Blender 2.8–3.6, 4.5, and 5.x — uncompressed, Gzip, or seekable Zstd), and **Binary FBX 7.1–7.7 (`.fbx`)** meshes — with packed or external PNG/JPEG/BMP/TGA/**Radiance `.hdr` (RGBE)** textures, PBR materials, `ALPHA_BLEND` transparency, RGBA8 transparent PNG output, orthographic & explicit camera framing, 4-view/6-view/turntable/UV-atlas layouts, per-object inspection/filtering, depth-buffer SSAO, and 11 built-in Shader DSL v0.2 presets — without installing Blender, Mesa, or GPU drivers.

> Status: **v1.1.0 (`x86_64-linux`) — all 7 crates + `crate_bench` AnTT-verified (113 unit tests, 11/11 live MCP tests, 308 `#[total]` functions, 0 axioms, 0 `unproved`)**, compiled to a **1.69 MiB (`1,772,496` B)** statically linked `x86_64-linux` PIE ELF with zero dynamic dependencies (`DT_NEEDED`), persistent `--serve-jsonl` daemon, parallel `--batch --jobs`, reusable GitHub Action ([`action.yml`](action.yml)), and standalone Bazel crates (`MODULE.bazel` `1.1.0`).
> See [`docs/SHOWCASE.md`](docs/SHOWCASE.md) for architecture diagrams, standalone crate benchmarks, and Shader DSL recipes. License: MIT.

---

## Quick Start (Prebuilt Linux Binary)

Download the single proved static `x86_64-linux` binary from [Releases](https://github.com/ay27/ratshade/releases) (no Blender, Mesa, glibc, or GPU drivers needed):

```sh
# One-line installer (downloads latest release & verifies SHA-256)
curl -fsSL https://raw.githubusercontent.com/ay27/ratshade/main/install.sh | sh

# Or run directly via ~1.7 MiB FROM scratch Docker image (Linux / macOS / ARM):
docker run --rm -v "$PWD:/work" ghcr.io/ay27/ratshade scene.blend -o pbr.png

# Or render right away:
./ratshade scene.blend --out pbr.png
./ratshade model.fbx --bg transparent --ortho --size 1200x900 --out cutout.png
./ratshade model.glb --views 6 --size 1200x800 --ssaa 2 --out six.png
./ratshade model.glb --turntable 8 --size 1200x800 --out turn.png
./ratshade model.glb -s uv_layout --size 1024x1024 --out uv.png
./ratshade scene.obj --list-objects --stats-json -
./ratshade mesh.obj -s wireframe --stats-json stats.json --out wire.png
```

![ratshade 360 turntable cycling through pbr, wireframe, normal, and island_id presets on DamagedHelmet.glb](docs/images/demo_turntable.gif)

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

> All Blender comparison tables and charts below were measured with the **single proved `v1.1.0` static ELF (`1.69 MiB` / `1,772,496` B, `0 DT_NEEDED`)** on Linux `x86_64` (**AMD EPYC 7K62**, 32 vCPUs / 16 physical cores), **`1 warmup + 5 timed runs (median)`**. Full per-crate tables live in [`docs/SHOWCASE.md`](docs/SHOWCASE.md).

![Cold-start render time comparison: ratshade vs Headless Blender 3.6.23 Cycles CPU](docs/images/bench_blender_compare.svg)

![Triangle scaling curve, v1.1.0 throughput gains, and standalone proved crate benchmarks](docs/images/bench_scaling_crates.svg)

- **Binary footprint** (verified static PIE ELFs vs Blender `/usr/blender` = `1.3 GiB` / `1,445,122,303` B): `v1.1.0` = **`1.69 MiB` (`1,772,496` B, 815× smaller)**; `v1.0.0` = `1.34 MiB` (`1,404,928` B, 1,028×); `v0.3.0` = `926.4 KiB` (`948,592` B, 1,523×); `v0.2` = `677,832` B (2,132×); `v0.1` = `457,488` B (3,158×).
- **`v1.1.0` vs `v1.0.0` & new throughput modes** (same host, `1w+7r` median for `v1.0.0` vs `v1.1.0`, `1w+5r` for daemon/batch): `--batch --jobs 4` vs `--jobs 1` (4 OBJ meshes `800×600`): `661.90 → 309.66 ms` (**-53.2%, 2.14×**); `DamagedHelmet.glb` PBR `1200×900` (`-t 1`): `3,187.20 → 2,810.17 ms` (**-11.8%, 1.13×**), (`-t 0`): `793.59 → 760.21 ms` (**-4.2%, 1.04×**); `stanford-bunny` clay `1200×900` (`-t 1`): `422.04 → 382.64 ms` (**-9.3%, 1.10×**); `--serve-jsonl` (20× `bunny` clay `800×600`): **`2,379.88 → 2,162.65 ms`** total / **`118.46 → 107.83 ms`** per-call median (**-9.1%, 1.10×**); `DamagedHelmet_52_zst.blend` PBR `1200×900` (`-t 0`): `816.22 → 785.57 ms` (**-3.8%, 1.04×**); `torus_500k` clay `1200×900` (`-t 0`): `419.68 → 408.08 ms` (**-2.8%, 1.03×**).
- **Standalone proved crate throughput (`//bench:crate_bench` `v1.1.0`, `442,928` B, `1w+5i`)**: `zstd_dec` BoomBox (4t) **`1,495.8 MiB/s`** (7.35 ms); `img_dec` BMP 1024² **`854.9 MiB/s`** (4.68 ms), TGA raw 1024² **`382.1 MiB/s`** (10.47 ms), PNG 800×600 **`263.7 MiB/s`** (6.94 ms), JPEG SOF0 2048² **`55.8 MiB/s`** (286.83 ms), HDR `StinsonBeach` 1024×512 **`46.8 MiB/s`** (42.72 ms), JPEG SOF2 2048² **`30.1 MiB/s`** (531.62 ms); `png_out` RGBA8 2048² **`42.1 MiB/s`** (380.39 ms), RGB8 2048² **`36.9 MiB/s`** (325.13 ms).
- **Blender mode note**: `BLENDER_WORKBENCH` failed headless on the host due to missing `libEGL.so.1`, so headless Blender comparisons use **Cycles CPU** (`use_denoising = False`, `threads_mode = 'AUTO'`, 800×600 RGB PNG; `max_bounces = 1` for clay OBJ/PLY, `max_bounces = 2, glossy_bounces = 2` for PBR `.glb`/`.blend`).
- **OBJ/PLY clay models** (measured on `v1.1.0` `ratshade_o3`, render-only without `--stats-json` to match `1t`/Blender; with `--stats-json` full edge-sort topology diagnostics: `bunny` 164.6 ms, `nefertiti` 212.7 ms, `armadillo` 224.3 ms, `dragon` 477.9 ms, `torus_500k` 682.5 ms): `stanford-bunny.obj`, `nefertiti.obj`, `armadillo.obj`, and `xyzrgb_dragon.obj` from `alecjacobson/common-3d-test-models`, plus synthetic `torus_500k.ply` generated via `bench/gen_mesh.py`.

| Model | File | Tris | `ratshade` clay 1t | `ratshade` clay auto | `ratshade` wire auto | `ratshade` 4-view (800×800) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 2.3 MiB | 69,451 | 214.3 ms | **119.8 ms** | 92.2 ms | 294.4 ms | 722.7 ms | 743.3 ms | **6.0×** |
| `nefertiti` | 3.5 MiB | 99,938 | 254.3 ms | **146.9 ms** | 121.8 ms | 354.5 ms | 755.7 ms | 778.6 ms | **5.1×** |
| `armadillo` | 4.4 MiB | 99,976 | 247.9 ms | **147.5 ms** | 121.8 ms | 379.3 ms | 758.8 ms | 781.2 ms | **5.1×** |
| `xyzrgb_dragon` | 11.3 MiB | 249,882 | 386.3 ms | **273.7 ms** | 246.8 ms | 690.0 ms | 947.2 ms | 965.6 ms | **3.5×** |
| `torus_500k` | 11.0 MiB | 500,556 | 582.6 ms | **362.6 ms** | 338.8 ms | 1.19 s | 1.18 s | 1.20 s | **3.3×** |

- **Khronos glTF 2.0 `.glb` PBR models** (measured on `v1.1.0` `ratshade_o3` with parallel texture decoding): `BoxTextured`, `DamagedHelmet`, `Avocado`, and `BoomBox` from `KhronosGroup/glTF-Sample-Assets`.

| Model | File | Tris | Embedded Textures | `ratshade` pbr 1t | `ratshade` pbr auto | `ratshade` 4-view (800×800) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured` | 5.8 KiB | 12 | 1× 256×256 PNG (indexed `ct=3`) | 873.9 ms | **136.0 ms** | 289.6 ms | 751.1 ms | 785.3 ms | **5.5×** |
| `DamagedHelmet` | 3.6 MiB | 15,452 | 5× 2048×2048 JPEG (`SOF0` + `SOF2`) | 2.17 s | **673.7 ms** | 856.6 ms | 921.2 ms | 958.3 ms | **1.4×** |
| `Avocado` | 7.7 MiB | 682 | 3× 2048×2048 PNG (RGB `ct=2`) | 869.1 ms | **278.8 ms** | 404.7 ms | 831.5 ms | 855.2 ms | **3.0×** |
| `BoomBox` | 10.1 MiB | 6,036 | 4× 2048×2048 PNG (RGB `ct=2`) | 1.04 s | **320.1 ms** | 476.5 ms | 873.8 ms | 910.2 ms | **2.7×** |

> Parallelizing `img_dec` across `--threads` via `std::thread::join` speeds up `DamagedHelmet` `pbr` from **2.17 s → 673.7 ms** (**3.2×**), `Avocado` from **869.1 → 278.8 ms**, and `BoomBox` from **1.04 s → 320.1 ms** — beating Blender Cycles 1spp on all 4 models. At high resolution with `--ssaa 2` (`1600×1200`, `1w+3r` median): `BoxTextured` **1.05 s**, `Avocado` **903.6 ms**, `BoomBox` **1.06 s**, `DamagedHelmet` **1.41 s** (`wireframe` **812.3 ms**), and `DamagedHelmet` `2048×2048 --views 4 --ssaa 2` **3.55 s**.

- **Blender `.blend` files (3.6.23 / 4.5.5 LTS / 5.2.6 LTS)** (measured on `v1.1.0` `ratshade_o3`, auto `--up z` and `--shader pbr`, `800×600` cold-start):

| Model | File | Format | `ratshade` 1t | `ratshade` auto | Blender 3.6 Cycles 1spp | Speedup vs 1spp |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `DamagedHelmet_36_raw` | 5.50 MiB | 3.6 uncompressed | 2.18 s | **688.1 ms** | 749.4 ms | **1.09×** |
| `DamagedHelmet_36_zst` | 3.56 MiB | 3.6 seekable Zstd | 2.19 s | **699.3 ms** | 749.7 ms | **1.07×** |
| `DamagedHelmet_36_gz` | 3.56 MiB | 3.6 Gzip | 2.28 s | **795.5 ms** | — | — |
| `DamagedHelmet_45_zst` | 3.52 MiB | 4.5 seekable Zstd | 2.19 s | **701.6 ms** | — | — |
| `DamagedHelmet_52_raw` | 5.07 MiB | 5.2 `LargeBHead8` raw | 2.17 s | **691.4 ms** | — | — |
| `DamagedHelmet_52_zst` | 3.52 MiB | 5.2 `LargeBHead8` Zstd | 2.19 s | **701.2 ms** | — | — |
| `BoomBox_52_zst` | 10.18 MiB | 5.2 `LargeBHead8` Zstd | 1.06 s | **342.8 ms** | — | — |
| `BoxTextured_36_ext` | 0.08 MiB | 3.6 Zstd + `//textures/` | 870.7 ms | **134.6 ms** | 611.3 ms | **4.54×** |
| `BoxTextured_52_ext` | 0.09 MiB | 5.2 Zstd + `//textures/` | 869.9 ms | **137.9 ms** | — | — |
| `complex_52` | 0.57 MiB | 5.2 dual parented | 229.0 ms | **80.2 ms** | — | — |

> Seekable parallel Zstd adds only **9.8–11.2 ms** over uncompressed `.blend` reads. Rendered `DamagedHelmet_36_{raw,zst,gz}` PNGs are SHA-256 identical, and `DamagedHelmet_{45_zst,52_raw,52_zst}` PNGs are SHA-256 identical. At HD `1600×1200 --ssaa 2` (`1w+3r` median): `DamagedHelmet_52_zst` **1.47 s**, `BoomBox_52_zst` **1.09 s**, `BoxTextured_52_ext` **1.12 s**, `complex_52` **444.8 ms**, and `DamagedHelmet_52_zst` `2048×2048 --views 4 --ssaa 2` **3.60 s**.

- **Peak RSS memory vs Headless Blender 3.6.23 Cycles CPU** (`v1.1.0` `ratshade_o3`, `800×600`, `--threads 0`, `os.wait4` `ru_maxrss`, `1w+3r` median; full 13-model table in [`docs/SHOWCASE.md`](docs/SHOWCASE.md)):

| Model | Kind | `ratshade` Peak RSS | Blender Peak RSS | Memory Saved |
| --- | --- | ---: | ---: | ---: |
| `BoxTextured.glb` | `.glb` PBR | **64.2 MiB** | 420.0 MiB | **-84.7% (6.55×)** |
| `BoxTextured_36_ext.blend` | `.blend` Zstd | **70.0 MiB** | 396.0 MiB | **-82.3% (5.66×)** |
| `stanford-bunny.obj` | `.obj` clay | **95.3 MiB** | 410.7 MiB | **-76.8% (4.31×)** |
| `armadillo.obj` | `.obj` clay | **105.8 MiB** | 421.9 MiB | **-74.9% (3.99×)** |
| `nefertiti.obj` | `.obj` clay | **104.7 MiB** | 413.7 MiB | **-74.7% (3.95×)** |
| `Avocado.glb` | `.glb` PBR | **155.2 MiB** | 594.0 MiB | **-73.9% (3.83×)** |
| `BoomBox.glb` | `.glb` PBR | **179.9 MiB** | 662.9 MiB | **-72.9% (3.69×)** |
| `xyzrgb_dragon.obj` | `.obj` clay | **167.0 MiB** | 491.2 MiB | **-66.0% (2.94×)** |
| `DamagedHelmet.glb` | `.glb` PBR | **235.4 MiB** | 606.6 MiB | **-61.2% (2.58×)** |
| `DamagedHelmet_36_raw.blend` | `.blend` raw | **250.1 MiB** | 595.2 MiB | **-58.0% (2.38×)** |
| `DamagedHelmet_36_zst.blend` | `.blend` Zstd | **259.1 MiB** | 600.9 MiB | **-56.9% (2.32×)** |
| `torus_500k.ply` | `.ply` clay (500k tris) | **272.3 MiB** | 600.4 MiB | **-54.6% (2.21×)** |
| `torus_2m.ply` *(synthetic)* | `.ply` clay (2M tris) | **870.8 MiB** | 931.9 MiB | **-6.6% (1.07×)** |

> Across all 12 standard public assets, `ratshade` uses **54.6%–84.7% less peak RAM (2.21×–6.55×)** than headless Blender 3.6.23 Cycles CPU; on the 2M-triangle synthetic `torus_2m.ply` (generated via `bench/gen_mesh.py`), it still uses less RAM (`870.8` vs `931.9 MiB`) while rendering **2.29×** faster (`1.22 s` vs `2.80 s`).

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

Use [`uses: ay27/ratshade@v1`](action.yml) (backed by zero-dependency `scripts/action_mesh_check.py`) to run topology gates and base-vs-head `ratshade diff` triptychs on `.obj`/`.ply`/`.stl`/`.glb`/`.gltf`/`.blend`/`.fbx` changes in CI. See [`docs/SHOWCASE.md`](docs/SHOWCASE.md) for a copy-paste workflow snippet.

### AI Agent & MCP Integration

- **MCP Server (zero-dependency Python 3 stdlib, v1.1.0, persistent `--serve-jsonl` daemon)**: [`integrations/mcp/README.md`](integrations/mcp/README.md) (`ratshade_render`, `ratshade_inspect`, `ratshade_list_objects`, `ratshade_diff`, `ratshade_batch`, `ratshade_list_params`)
  - One-line `uvx` launch (auto-downloads & SHA-256-verifies `ratshade-linux-x86_64` on `x86_64` Linux): `uvx --from git+https://github.com/ay27/ratshade.git#subdirectory=integrations/mcp ratshade-mcp`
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
