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
| **`1.69 MiB`** (`1,772,496` B)<br>**815× smaller** than Blender `1.3 GiB` | **`0 DT_NEEDED`**<br>No Blender, Mesa, glibc, or GPU | **`119.0 ms`** vs WB `777.9 ms` (**6.5×**) / Cycles `1spp` `662.3 ms` (**5.6×**)<br>**`93.0 MiB`** vs `549.8` / `412.8 MiB` (**83% / 77% less RAM**) | **7/7 crates AnTT `proved = True`**<br>`308 #[total]` · `0 axioms` · `AST ≡ VM` |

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

![Cold-start render time comparison: ratshade vs Headless Blender 3.6.23 (Workbench, EEVEE, Cycles CPU)](docs/images/bench_blender_compare.svg)

![Triangle scaling curve, v1.1.0 throughput gains, and standalone proved crate benchmarks](docs/images/bench_scaling_crates.svg)

- **Binary footprint** (verified static PIE ELFs vs Blender `/usr/blender` = `1.3 GiB` / `1,445,122,303` B): `v1.1.0` = **`1.69 MiB` (`1,772,496` B, 815× smaller)**; `v1.0.0` = `1.34 MiB` (`1,404,928` B, 1,028×); `v0.3.0` = `926.4 KiB` (`948,592` B, 1,523×); `v0.2` = `677,832` B (2,132×); `v0.1` = `457,488` B (3,158×).
- **`v1.1.0` vs `v1.0.0` & new throughput modes** (same host, `1w+7r` median for `v1.0.0` vs `v1.1.0`, `1w+5r` for daemon/batch): `--batch --jobs 4` vs `--jobs 1` (4 OBJ meshes `800×600`): `661.90 → 309.66 ms` (**-53.2%, 2.14×**); `DamagedHelmet.glb` PBR `1200×900` (`-t 1`): `3,187.20 → 2,810.17 ms` (**-11.8%, 1.13×**), (`-t 0`): `793.59 → 760.21 ms` (**-4.2%, 1.04×**); `stanford-bunny` clay `1200×900` (`-t 1`): `422.04 → 382.64 ms` (**-9.3%, 1.10×**); `--serve-jsonl` (20× `bunny` clay `800×600`): **`2,379.88 → 2,162.65 ms`** total / **`118.46 → 107.83 ms`** per-call median (**-9.1%, 1.10×**); `DamagedHelmet_52_zst.blend` PBR `1200×900` (`-t 0`): `816.22 → 785.57 ms` (**-3.8%, 1.04×**); `torus_500k` clay `1200×900` (`-t 0`): `419.68 → 408.08 ms` (**-2.8%, 1.03×**).
- **Standalone proved crate throughput (`//bench:crate_bench` `v1.1.0`, `442,928` B, `1w+5i`)**: `zstd_dec` BoomBox (4t) **`1,495.8 MiB/s`** (7.35 ms); `img_dec` BMP 1024² **`854.9 MiB/s`** (4.68 ms), TGA raw 1024² **`382.1 MiB/s`** (10.47 ms), PNG 800×600 **`263.7 MiB/s`** (6.94 ms), JPEG SOF0 2048² **`55.8 MiB/s`** (286.83 ms), HDR `StinsonBeach` 1024×512 **`46.8 MiB/s`** (42.72 ms), JPEG SOF2 2048² **`30.1 MiB/s`** (531.62 ms); `png_out` RGBA8 2048² **`42.1 MiB/s`** (380.39 ms), RGB8 2048² **`36.9 MiB/s`** (325.13 ms).
- **Fair multi-engine methodology**:
  - `bench/blender_render.py` uses native `obj.data.shade_smooth()` (**`0.4 ms`** setup even at 2M tris — fixing an earlier Python `for poly` loop that unfairly added up to `1.85 s` on high-poly OBJ/PLY Blender runs).
  - CPU baselines run on the same AMD EPYC 7K62 (`800×600` RGB PNG, `threads_mode = 'AUTO'`): Blender 3.6.23 **Workbench** (`AA=OFF` and `AA=8`, `show_cavity = False`, Mesa `llvmpipe` LLVM 17.0.6 via `Xvfb`), **EEVEE** (`1spp` and `16spp`, `use_shadow = False` and `use_gtao = False`, `llvmpipe`), and **Cycles CPU** (`1spp` minimal 1-bounce no denoise, plus realistic `16spp` 4-bounce + OIDN).
  - **Where Blender wins**: on a persistent GPU process (Tesla T4 headless EGL), Blender 5.2 Workbench/EEVEE render at **`39–178 ms/frame`** (see Reality Check below), and on 2M-triangle cold starts minimal `1spp` Cycles CPU edges out `ratshade` (**`1,033.1 ms` vs `1,224.8 ms`**). `ratshade` is built for stateless, zero-GPU/zero-Mesa CPU cold-start CI and low-RAM containers.
- **OBJ/PLY clay models** (cold-start `800×600`, `1w+5r` median; `1w+3r` for secondary `AA=8`/`EEVEE`/`torus_1m..2m` `16spp+OIDN`; `ratshade` omits `--stats-json` to match Blender. Per-mode `1t`, `wire`, `4-view`, and `--stats-json` numbers live in [`docs/SHOWCASE.md`](docs/SHOWCASE.md)):

| Model | Tris | `ratshade` auto | WB `AA=OFF` | EEVEE `1spp` (no-shadow) | Cycles `1spp` | Cycles `16spp+OIDN` | vs WB | vs Cycles `1spp` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 69,451 | **119.0 ms** | 777.9 ms | 1.58 s | 662.3 ms | 1.11 s | **6.54×** | **5.57×** |
| `nefertiti` | 99,938 | **147.8 ms** | 797.4 ms | 1.60 s | 670.9 ms | 1.11 s | **5.39×** | **4.54×** |
| `armadillo` | 99,976 | **149.6 ms** | 805.0 ms | 1.60 s | 674.1 ms | 1.11 s | **5.38×** | **4.51×** |
| `xyzrgb_dragon` | 249,882 | **273.0 ms** | 883.7 ms | 1.72 s | 732.8 ms | 1.16 s | **3.24×** | **2.68×** |
| `torus_500k` | 500,556 | **363.5 ms** | 920.7 ms | 1.84 s | 743.5 ms | 1.19 s | **2.53×** | **2.05×** |
| `torus_1m` *(synth)* | 1,000,000 | **648.5 ms** | 1.11 s | 2.06 s | 839.8 ms | 1.29 s | **1.72×** | **1.30×** |
| `torus_2m` *(synth)* | 1,999,396 | **1.22 s** | 1.49 s | 2.65 s | **1.03 s** | 1.49 s | **1.22×** | **0.84×** |

- **Khronos glTF 2.0 `.glb` PBR models** (`v1.1.0` `ratshade_o3` with parallel texture decoding; `1t`/`4-view` & HD `--ssaa 2` numbers in [`docs/SHOWCASE.md`](docs/SHOWCASE.md)):

| Model | Tris | Embedded Textures | `ratshade` pbr auto | WB `AA=OFF` (TEX)* | EEVEE `1spp` (no-shadow) | Cycles `1spp` | Cycles `16spp+OIDN` | vs WB | vs Cycles `1spp` |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured` | 12 | 1× 256×256 PNG (`ct=3`) | **132.3 ms** | 967.1 ms | 1.71 s | 753.3 ms | 1.26 s | **7.31×** | **5.69×** |
| `Avocado` | 682 | 3× 2048×2048 PNG (`ct=2`) | **277.2 ms** | 1.05 s | 2.00 s | 831.6 ms | 1.28 s | **3.80×** | **3.00×** |
| `BoomBox` | 6,036 | 4× 2048×2048 PNG (`ct=2`) | **325.0 ms** | 1.03 s | 2.09 s | 876.9 ms | 1.38 s | **3.17×** | **2.70×** |
| `DamagedHelmet` | 15,452 | 5× 2048×2048 JPG (`SOF0`+`SOF2`) | **671.7 ms** | 1.05 s | 2.04 s | 923.9 ms | 1.45 s | **1.56×** | **1.38×** |

> \*On multi-texture glTF `Principled BSDF` graphs (e.g. `DamagedHelmet.glb`), Blender Workbench `TEXTURE` mode displays only one active texture slot, while EEVEE and Cycles render full PBR. Parallelizing `img_dec` across `--threads` speeds up `DamagedHelmet` `pbr` from **2.17 s → 671.7 ms** (**3.2×**). At high resolution with `--ssaa 2` (`1600×1200`, `1w+3r` median): `BoxTextured` **1.05 s**, `Avocado` **903.6 ms**, `BoomBox` **1.06 s**, `DamagedHelmet` **1.41 s** (`wireframe` **812.3 ms**), and `DamagedHelmet` `2048×2048 --views 4 --ssaa 2` **3.55 s**.

- **Blender `.blend` files (3.6.23 / 4.5.5 LTS / 5.2.6 LTS)** (auto `--up z` and `--shader pbr`, `800×600` cold-start):

| Model | File | Format | `ratshade` auto | WB `AA=OFF` | EEVEE `1spp` (no-shadow) | Cycles `1spp` | Cycles `16spp+OIDN` | vs WB | vs Cycles `1spp` |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `DamagedHelmet_36_raw` | 5.50 MiB | 3.6 uncompressed | **688.1 ms** | — | — | 749.4 ms | — | — | **1.09×** |
| `DamagedHelmet_36_zst` | 3.56 MiB | 3.6 seekable Zstd | **699.7 ms** | 884.2 ms | 1.87 s | 756.0 ms | 1.28 s | **1.26×** | **1.08×** |
| `DamagedHelmet_36_gz` | 3.56 MiB | 3.6 Gzip | **795.5 ms** | — | — | — | — | — | — |
| `DamagedHelmet_45_zst` | 3.52 MiB | 4.5 seekable Zstd | **701.6 ms** | — | — | — | — | — | — |
| `DamagedHelmet_52_raw` | 5.07 MiB | 5.2 `LargeBHead8` raw | **691.4 ms** | — | — | — | — | — | — |
| `DamagedHelmet_52_zst` | 3.52 MiB | 5.2 `LargeBHead8` Zstd | **701.2 ms** | — | — | — | — | — | — |
| `BoomBox_52_zst` | 10.18 MiB | 5.2 `LargeBHead8` Zstd | **342.8 ms** | — | — | — | — | — | — |
| `BoxTextured_36_ext` | 0.08 MiB | 3.6 Zstd + `//textures/` | **141.0 ms** | 838.0 ms | 1.57 s | 613.6 ms | 1.11 s | **5.94×** | **4.35×** |
| `BoxTextured_52_ext` | 0.09 MiB | 5.2 Zstd + `//textures/` | **137.9 ms** | — | — | — | — | — | — |
| `complex_52` | 0.57 MiB | 5.2 dual parented | **80.2 ms** | — | — | — | — | — | — |

> Seekable parallel Zstd adds only **9.8–11.2 ms** over uncompressed `.blend` reads. Rendered `DamagedHelmet_36_{raw,zst,gz}` PNGs are SHA-256 identical, and `DamagedHelmet_{45_zst,52_raw,52_zst}` PNGs are SHA-256 identical. At HD `1600×1200 --ssaa 2` (`1w+3r` median): `DamagedHelmet_52_zst` **1.47 s**, `BoomBox_52_zst` **1.09 s**, `BoxTextured_52_ext` **1.12 s**, `complex_52` **444.8 ms**, and `DamagedHelmet_52_zst` `2048×2048 --views 4 --ssaa 2` **3.60 s**.

- **Peak RSS memory vs Headless Blender 3.6.23** (`v1.1.0` `ratshade_o3`, `800×600`, `--threads 0`, `os.wait4` `ru_maxrss`, median; full latency + `AA=8`/`EEVEE` RSS breakdown in [`docs/SHOWCASE.md`](docs/SHOWCASE.md)):

| Model | Kind | `ratshade` | WB `AA=OFF` | Cycles `1spp` | Cycles `16spp+OIDN` | Saved vs WB | Saved vs Cycles `1spp` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured.glb` | `.glb` PBR | **67.2 MiB** | 578.9 MiB | 418.9 MiB | 710.7 MiB | **-88.4%** | **-84.0%** |
| `BoxTextured_36_ext.blend` | `.blend` Zstd | **67.9 MiB** | 549.7 MiB | 398.7 MiB | 692.3 MiB | **-87.6%** | **-83.0%** |
| `stanford-bunny` | `.obj` clay | **93.0 MiB** | 549.8 MiB | 412.8 MiB | 711.8 MiB | **-83.1%** | **-77.5%** |
| `nefertiti` | `.obj` clay | **102.6 MiB** | 569.1 MiB | 417.7 MiB | 710.9 MiB | **-82.0%** | **-75.4%** |
| `armadillo` | `.obj` clay | **113.0 MiB** | 567.6 MiB | 418.3 MiB | 718.5 MiB | **-80.1%** | **-73.0%** |
| `Avocado.glb` | `.glb` PBR | **160.3 MiB** | 730.0 MiB | 598.4 MiB | 891.8 MiB | **-78.0%** | **-73.2%** |
| `BoomBox.glb` | `.glb` PBR | **183.1 MiB** | 741.8 MiB | 658.3 MiB | 921.5 MiB | **-75.3%** | **-72.2%** |
| `xyzrgb_dragon` | `.obj` clay | **172.7 MiB** | 688.8 MiB | 498.6 MiB | 789.7 MiB | **-74.9%** | **-65.4%** |
| `DamagedHelmet.glb` | `.glb` PBR | **232.5 MiB** | 630.6 MiB | 608.6 MiB | 811.1 MiB | **-63.1%** | **-61.8%** |
| `DamagedHelmet_36_zst.blend` | `.blend` Zstd | **254.1 MiB** | 605.4 MiB | 605.2 MiB | 788.1 MiB | **-58.0%** | **-58.0%** |
| `torus_500k` | `.ply` clay (500k) | **269.4 MiB** | 764.9 MiB | 597.9 MiB | 900.1 MiB | **-64.8%** | **-54.9%** |
| `torus_1m` *(synth)* | `.ply` clay (1M) | **465.8 MiB** | 816.4 MiB | 672.1 MiB | 968.3 MiB | **-42.9%** | **-30.7%** |
| `torus_2m` *(synth)* | `.ply` clay (2M) | **873.1 MiB** | 1,020.9 MiB | 930.1 MiB | 1,215.2 MiB | **-14.5%** | **-6.1%** |

> Across the 11 standard assets (up to 500k tris + `.glb`/`.blend`), `ratshade` uses **58.0%–88.4% less peak RAM** than Workbench `AA=OFF` (**54.9%–84.0% less** than Cycles `1spp`). Even on synthetic 1M–2M triangle meshes it stays lower-memory (`873.1` vs `1,020.9` / `930.1 MiB` at 2M tris), though minimal 1spp Cycles CPU is faster on cold start at 2M tris (`1.03 s` vs `1.22 s`).

- **Persistent process (Frame 2) & discrete GPU (Tesla T4) reality check** (Frame 2 pure render / cold-start wall-clock ms, `800×600`, headless NVIDIA EGL for Blender 5.2.6 LTS with no `Xvfb`):

| Mode (Frame 2 / Cold-Start Wall) | `stanford-bunny` | `xyzrgb_dragon` | `torus_500k` | `torus_2m` | `DamagedHelmet.glb` |
| --- | ---: | ---: | ---: | ---: | ---: |
| B5.2 Tesla T4 GPU · WB `AA=OFF` | **39.5** / 3,477 ms | **40.3** / 3,547 ms | **46.1** / 3,540 ms | **72.9** / 3,872 ms | **38.8** / 3,638 ms |
| B5.2 Tesla T4 GPU · EEVEE `16spp` + shadows | **106.8** / 3,788 ms | **114.7** / 3,855 ms | **122.6** / 3,887 ms | **178.4** / 4,217 ms | **110.7** / 4,026 ms |
| B3.6 CPU `llvmpipe` · WB `AA=OFF` | **62.1** / 839 ms | **111.5** / 993 ms | **178.8** / 1,105 ms | **633.1** / 2,133 ms | **51.7** / 1,096 ms |
| B3.6 CPU `llvmpipe` · EEVEE `1spp` (no-shadow) | **588.0** / 2,171 ms | **664.6** / 2,390 ms | **827.4** / 2,672 ms | **1,497.0** / 4,152 ms | **558.5** / 2,610 ms |
| B3.6 CPU · Cycles `1spp` | **68.9** / 731 ms | **81.7** / 818 ms | **114.9** / 857 ms | **268.2** / 1,307 ms | **224.7** / 1,150 ms |
| B3.6 CPU · Cycles `16spp+OIDN` | **505.1** / 1,614 ms | **492.9** / 1,651 ms | **546.2** / 1,743 ms | **713.0** / 2,212 ms | **739.2** / 2,191 ms |
| B3.6 Tesla T4 CUDA · Cycles `16spp+OIDN` | **722.7** / 4,324 ms | — | — | **1,371.4** / 5,769 ms | **887.9** / 4,768 ms |

> Hardware GPU confirms expected steady-state order: Workbench (`39–73 ms`) < EEVEE `16spp`+shadows (`107–178 ms`) << Cycles `16spp+OIDN` (`493–1,371 ms`; Blender 3.6 runs OIDN on CPU). However, headless NVIDIA EGL cold start takes `~3.5–4.2 s` per process (`2.3–2.6 s` GL/shader init on Frame 1), whereas `ratshade` serves single-shot CPU-only renders in `119–672 ms` with `67–233 MiB` RSS.

Reproduce the benchmark:

```sh
./bench/fetch_models.sh bench/fixtures
python3 bench/bench_engines.py \
  --ratshade bazel-bin/crates/cli/ratshade_o3 \
  --blender36 /usr/local/bin/blender \
  --blender-script bench/blender_render.py \
  --fixtures-dir bench/fixtures \
  --out-dir out/bench_fair   # add --glb-dir / --blend-dir / --blender52 / --with-gpu as needed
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
