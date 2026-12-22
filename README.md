# ratshade

[![CI](https://github.com/ay27/ratshade/actions/workflows/ci.yml/badge.svg)](https://github.com/ay27/ratshade/actions/workflows/ci.yml)

**A zero-dependency, formally verified Linux 3D engineering diagnostic mesh renderer & provably terminating Shader DSL, written in [Rattle](https://github.com/anthropics/rattle).**

`ratshade` targets headless servers, CI asset pipelines, and AI coding agents that need fast, deterministic, crash-free diagnostic renders of `.obj`, `.ply`, `.stl`, `.glb`, `.gltf`, and `.blend` meshes (Blender 2.8–3.6, 4.5, and 5.x — uncompressed, Gzip, or seekable Zstd, with packed or external `//...` PNG/JPEG/BMP/TGA textures, PBR materials, `ALPHA_BLEND` transparency, depth-buffer SSAO, clay, wireframe, backface winding, normals, UV checkerboard, albedo, and linear depth) without installing Blender, Mesa, or GPU drivers.

> Status: **v1.0.0 (`x86_64-linux`) — all 7 crates + `crate_bench` AnTT-verified (89/89 tests, 9/9 live MCP tests)**, compiled to a **1.34 MiB (1,404,928 B)** statically linked `x86_64-linux` PIE ELF with zero dynamic dependencies (`DT_NEEDED`).
> License: MIT.

| `DamagedHelmet` (Blender 5.2 `.blend`, PBR 4-view `2048×2048`) | `DamagedHelmet` (Blender 5.2 `.blend`, PBR `1600×1200 --ssaa 2`) |
| :---: | :---: |
| ![DamagedHelmet 4-view PBR render](docs/images/damaged_helmet_4view.jpg) | ![DamagedHelmet PBR render](docs/images/damaged_helmet_pbr.jpg) |
| `BoomBox` (Blender 5.2 `.blend`, PBR `1600×1200 --ssaa 2`) | `DamagedHelmet` (`.glb`, wireframe `1600×1200 --ssaa 2`) |
| ![BoomBox PBR render](docs/images/boombox_pbr.jpg) | ![DamagedHelmet wireframe render](docs/images/damaged_helmet_wireframe.jpg) |

---

## Quick Start (Prebuilt Linux Binary)

Download the single proved static `x86_64-linux` binary from the [v1.0.0 Release](https://github.com/ay27/ratshade/releases/tag/v1.0.0) (no Blender, Mesa, glibc, or GPU drivers needed):

```sh
# One-line installer (downloads latest release & verifies SHA-256)
curl -fsSL https://raw.githubusercontent.com/ay27/ratshade/main/install.sh | sh

# Or download manually:
curl -fsSL https://github.com/ay27/ratshade/releases/download/v1.0.0/ratshade-linux-x86_64 -o ratshade-linux-x86_64
curl -fsSL https://github.com/ay27/ratshade/releases/download/v1.0.0/SHA256SUMS.txt | sha256sum -c -
chmod +x ratshade-linux-x86_64 && mv ratshade-linux-x86_64 ratshade

./ratshade scene.blend --out pbr.png
./ratshade model.glb --views 4 --size 2048x2048 --ssaa 2 --out sheet.png
./ratshade mesh.obj -s wireframe --stats-json stats.json --out wire.png
```

---

## Highlights

- **Zero runtime dependencies**: Single static `x86_64-linux` PIE ELF (`1,404,928` bytes) built with Rattle's verified O3 backend — **1,028x smaller** than a headless Blender 3.6.23 installation (`1.3 GiB`).
- **Native `.blend` support (Blender 2.8–3.6, 4.5, 5.x)**: Pure-Rattle SDNA + `LargeBHead8` / `AttributeStorage` / `CustomData` / legacy `MVert`/`MPoly` loader, uncompressed + Gzip (`img_dec`) + parallel seekable multi-frame Zstd (`zstd_dec`), `obmat` and recursive TRS/`parentinv` hierarchies, Principled BSDF / `ShaderNodeGroup` / `VectorMath` / `CombineColor` / `SeparateColor` / `NormalMap` / `Mix` / glTF-AO node graphs (including RG-Normal + B-Roughness packed maps), packed PNG/JPEG (parallel decode via `std::thread::join`), and unpacked external relative (`//...`) / absolute texture references with graceful fallback. Defaults automatically to `--up z` and `--shader pbr`.
- **glTF 2.0 `.glb` + PBR out of the box**: Pure-Rattle JSON parser, glTF 2.0 scene/node transform & material loader, **multithreaded** PNG + Baseline (`SOF0`) & Progressive (`SOF2`) JPEG decoding (`std::thread::join`), bilinear sRGB/linear sampling, TBN normal mapping, and `ALPHA_MASK` cutout.
- **Fast headless diagnostics**: Multithreaded 32x32 CPU tile rasterizer with tight 8-corner AABB-projected auto-framing, camera-relative lighting, `--up` axis override, 4-view contact sheets, SSAA 2x, pure Rattle PNG output, and JSON topology stats (`--stats-json`).
- **Provably terminating Shader DSL (`.rsl`)**: Pure, loop-free fragment expression language compiled to a strictly-forward flat register bytecode VM with zero FFI and no runtime `mmap`.
- **Machine-checked guarantees (AnTT)**: Every crate builds and passes its `rattle_test` harness with `proved = True` (default) — no `proved = False`, no `unproved`, and no custom axioms.

---

## Formal Verification Status (AnTT)

All 7 crates, all 7 test suites, and `//bench:crate_bench` pass full AnTT theorem checking and typing (`bazel build //:ratshade //:ratshade_o3 //bench:crate_bench && bazel test //crates/...`).

| Crate | Purpose | Machine-Checked AnTT Properties |
|---|---|---|
| [`crates/zstd_dec`](crates/zstd_dec/README.md) | Pure Rattle RFC 8878 Zstandard decompressor (raw/RLE/compressed blocks, FSE + Huffman 1/4-stream, multi-frame & parallel seekable frames) | Bounds/overflow-safe bitstream, FSE, Huffman, sequence, and parallel seek-frame decoding; full `proved = True` theorem + typing verdict (up to **1,446.3 MiB/s** in `crate_bench`) |
| [`crates/img_dec`](crates/img_dec/README.md) | Pure Rattle PNG (color types 0/2/3/4/6, bit depths 1/2/4/8/16, `PLTE`+`tRNS`, non-interlaced), Baseline (`SOF0`) / Progressive (`SOF2`) JPEG, BMP (8-bit paletted, 24/32-bit `BI_RGB`, 16/32-bit `BI_BITFIELDS`), TGA (uncompressed + RLE, 8/15/16/24/32-bit), and Gzip/CRC32 decompressor | `valid_image` (`pixels.len() ≡ width * height * 4`, `width ≤ 16384`, `height ≤ 16384`); checked arithmetic, bounds-safe bitstream/Huffman/IDCT/RLE decoding, RFC 1950/1951/1952 DEFLATE + Adler-32 + CRC-32 |
| [`crates/png_out`](crates/png_out/README.md) | Pure Rattle PNG encoder (adaptive None/Sub/Up/Paeth row filter + LZ77 + Fixed-Huffman DEFLATE with stored fallback, CRC32 + Adler32) | `#[total]` on encoding, filtering, DEFLATE, and checksum helpers; bounds safety; valid PNG signature/IHDR header contract (`is_png_header`) and `InvalidDimensions` rejection |
| `crates/shader_dsl` | `.rsl` v0.2 lexer, parser (`param` uniforms), type checker/specializer, reference AST evaluator, flat bytecode VM (`Instr::ToBool` for exact `&&`/`\|\|` semantics) | **Formal AST≡VM equivalence proved in AnTT** (zero axioms): `param` declarations lower to leading `TypedKind::Let` bindings preserving `valid_typed_ast`, so `compile` guarantees `denote_vm result ctx ≡ denote_ast ast.now ctx` for every `valid_typed_ast` and `FragCtx` (witnessed by `#[total] eval_ast_vm_equiv`); `#[total]` on `eval_ast`, `eval_vm`, `compile`; `valid_program`; finite RGB in `[0.0, 1.0]` |
| `crates/mesh_io` | OBJ, PLY (ASCII + Binary LE), STL (Binary + ASCII), JSON & glTF 2.0 `.glb`/unpacked `.gltf` (multi-buffer `.bin` + `data:;base64,` + external images), Blender `.blend` (2.8–3.6/4.5/5.x, active `Scene.camera`, Collection Instances, shader nodes, packed + external `//...` textures), public `parse_json`, and extended `compute_diagnostics` | `#[total]` on `parse_obj`, `parse_ply`, `parse_stl`, **`compute_stats`, `compute_diagnostics`, and all 17 helpers in `stats.rt`** (iterative bottom-up merge sorts `sort_edges`/`sort_dir_edges`), derived `PartialEq` (`#![total(derives)]`), and parser helpers; `valid_mesh` on all parsers; memory/bounds/overflow safety (iterative DSU, flipped winding, inverted normals, UV bounds, missing texture refs) |
| `crates/rasterizer` | Auto-framing camera, 32x32 tile rasterizer, Z-buffer, depth-sorted `ALPHA_BLEND`, depth-buffer SSAO, solid & vertical gradient backdrops (`set_solid_bg`/`set_gradient_bg`), pixel-locked `render_diff` triptych & heatmap, bilinear sRGB/linear texturing, TBN normal mapping, `ALPHA_MASK`, barycentric wireframe, `std::thread::join` parallelism | `valid_fb` (`pixels.len() ≡ width * height * 3`) on `fill_framebuffer`, `fill_framebuffer_gradient`, `render_with_camera`, `render_with_camera_and_depth`, `render_quadrant`, `render`, and `render_diff`; length/dimension preservation on `blit_tile`, `blit_region`, `apply_ssao`, and `build_diff_heatmap` |
| `crates/cli` | CLI driver (`#![dialect(Rust)]`), 8 v0.2 presets, `--param`, `--list-params`, `--bg`/`--bg-gradient`, `--light-dir`/`--ambient`/`--exposure`, `--version`, `--stats-only`, `--stats-json <path\|->`, `--fail-on` CI gates, `ratshade diff`, `--batch <manifest.json>` JSONL mode, exit codes `0`/`1`/`2`, `--use-blend-camera`, `--ssao`/`--no-ssao`, early `mesh_bytes` release & lazy `compute_bbox_stats` | Full end-to-end AnTT verdict on `ratshade`, `ratshade_o3`, and `cli_test` calling all verified library crates (89/89 tests total) |

> **`.blend` scope & limits**: Reads stored static mesh geometry and `Principled BSDF` / `Emission` / `MixShader` / `ShaderNodeGroup` (`NT\0\0`) / `VectorMath` / `CombineColor` / `NormalMap` / `SeparateColor` / `SeparateRGB` / `Mix` / `MixRGB` / glTF `Occlusion` node graphs (including RG-Normal + B-Roughness packed maps, packed PNG/JPEG, or external `//...` / absolute files relative to the `.blend` directory, degrading gracefully if missing). Does **not** evaluate unapplied modifiers, Geometry Nodes, armature/shape-key deformations, complex procedural shader trees, or linked external `.blend` libraries.

---

## Benchmarks vs Headless Blender 3.6.23

Cold-start wall-clock time (process launch to PNG written on disk), **1 warmup + 3 timed runs (median reported)**, on Linux `x86_64` with **AMD EPYC 7K62** (`32` vCPUs / `16` physical cores).

- **Binary footprint**: proved `ratshade_o3` = **926.4 KiB** (`948,592` bytes, static PIE ELF) vs Blender (`/usr/blender`) = **1.3 GiB** (`1,444,908,738` bytes) — **1,523x smaller** (v0.2 GLB build was 661.9 KiB / `677,832` B, **2,132x** smaller; v0.1 OBJ/PLY-only build was 446.8 KiB / `457,488` B, **3,158x** smaller).
- **Blender mode note**: `BLENDER_WORKBENCH` failed headless on the host due to missing `libEGL.so.1`, so headless Blender comparisons use **Cycles CPU** (`use_denoising = False`, `threads_mode = 'AUTO'`, 800x600 RGB PNG; `max_bounces = 1` for clay OBJ/PLY, `max_bounces = 2, glossy_bounces = 2` for PBR GLB).
- **OBJ/PLY clay models** (measured on v0.1 `ratshade_o3`): `stanford-bunny.obj`, `nefertiti.obj`, `armadillo.obj`, and `xyzrgb_dragon.obj` from `alecjacobson/common-3d-test-models`, plus synthetic `torus_500k.ply` generated via `bench/gen_mesh.py`.

| Model | File | Tris | `ratshade` clay 1t | `ratshade` clay auto | `ratshade` wire auto | `ratshade` 4-view (800x800) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 2.3 MiB | 69,451 | 144.4 ms | **81.9 ms** | 80.1 ms | 214.0 ms | 722.7 ms | 741.0 ms | **8.8x** |
| `nefertiti` | 3.5 MiB | 99,938 | 186.5 ms | **111.9 ms** | 110.5 ms | 276.8 ms | 754.0 ms | 775.6 ms | **6.7x** |
| `armadillo` | 4.4 MiB | 99,976 | 190.4 ms | **114.7 ms** | 112.2 ms | 300.0 ms | 756.9 ms | 781.2 ms | **6.6x** |
| `xyzrgb_dragon` | 11.3 MiB | 249,882 | 343.1 ms | **246.9 ms** | 245.0 ms | 618.3 ms | 944.9 ms | 964.4 ms | **3.8x** |
| `torus_500k` | 11.0 MiB | 500,556 | 496.8 ms | **325.6 ms** | 320.5 ms | 914.7 ms | 1.18 s | 1.20 s | **3.6x** |

- **Khronos glTF 2.0 `.glb` PBR models** (measured on proved `ratshade_o3`, `677,832` B, with parallel texture decoding): `BoxTextured`, `DamagedHelmet`, `Avocado`, and `BoomBox` from `KhronosGroup/glTF-Sample-Assets`.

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
```

---

## Shader DSL (`.rsl` v0.2) Preview

See [`docs/SHADER_DSL.md`](docs/SHADER_DSL.md) for the full v0.2 specification and [`shaders/`](shaders/) for all 8 built-in parameterized presets (`clay`, `wireframe`, `backface`, `normal`, `uv_checker`, `depth`, `pbr`, `albedo`).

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
ratshade scene.blend --bg studio --light-dir -0.65,0.75,0.55 --exposure 1.25 --out relit.png
ratshade scene.blend --bg-gradient #2b313d:#12151b --use-blend-camera --out cam.png
ratshade model.glb -s wireframe --bg light --param wire_color=#c82828 --param wire_width=1.8 --out wire.png
ratshade model.glb -s normal --bg #10141c --param view_space=true --out normal.png
ratshade --list-params -s wireframe                             # print declared `name\ttype` params
ratshade --version                                              # ratshade 1.0.0
ratshade scene.blend --size 1600x1200 --ssaa 2 --out hd.png     # raw, Gzip, or seekable Zstd; packed or `//` textures
ratshade model.glb --out pbr.png                                # defaults to `pbr` for .glb/.gltf
ratshade unpacked/scene.gltf --out pbr.png                      # external .bin, data:;base64, & PNG/JPEG/BMP/TGA textures
ratshade part.stl --ssao 0.5 --out part.png                     # binary or ASCII STL with depth-buffer SSAO
ratshade model.glb --no-ssao --shader albedo --out albedo.png   # disable SSAO / unlit sRGB baseColor check
ratshade model.glb --views 4 --size 800x800 --out sheet.png
ratshade input.obj --shader clay --out clay.png                 # defaults to `clay` for .obj/.ply
ratshade zup_model.obj --up z --shader clay --views 4 --size 800x800 --out sheet.png
ratshade input.ply --shader shaders/backface.rsl --views 4 --size 1024x1024 --out sheet.png
ratshade input.obj --shader wireframe --stats-json stats.json --out wire.png
ratshade model.gltf --stats-only --stats-json - --fail-on non-manifold,degenerate,missing-textures
ratshade diff a.obj b.obj --size 1200x400 --ssaa 2 --out diff.png --diff-json diff.json --fail-on-diff 0.01
ratshade --batch manifest.json                                  # single-process JSONL batch mode (supports bg/lighting/params)
ratshade --list-presets
```

Installer script (POSIX `sh`, `x86_64-linux` with SHA-256 verification): [`install.sh`](install.sh) (`sh install.sh --version latest --dir ~/.local/bin`).

Exit codes: `0` ok, `1` error, `2` quality/diff gate failed.

### AI Agent & MCP Integration

- **MCP Server (zero-dependency Python 3 stdlib, v1.0.0)**: [`integrations/mcp/README.md`](integrations/mcp/README.md) (`ratshade_render`, `ratshade_inspect`, `ratshade_diff`, `ratshade_batch`, `ratshade_list_params`)
- **Agent Skill**: [`integrations/skill/SKILL.md`](integrations/skill/SKILL.md)

---

## Building & Testing

`ratshade` uses Bazel (`9.3.1`) with a local checkout of `anthropics/rattle` at `../rattle/rattle` (bootstrapped on `x86_64-linux`):

```sh
bazel build //:ratshade          # proved dev build
bazel build //:ratshade_o3       # proved static O3 ELF
bazel test //crates/...          # all 7 proved test suites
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
- [x] **Phase 3 (Benchmarks)**: Complex public 3D models vs headless Blender 3.6.23 Cycles CPU benchmark (`bench/fetch_models.sh`, `bench/blender_render.py`, `bench/bench_compare.py`).
- [x] **Phase 3 (Diagnostics UX)**: Camera-relative lighting (`view_normal` / `view_face_normal`) across all lit presets and `--up <axis>` model up-axis override.
- [x] **v0.2 (GLB + Textures + PBR)**: Pure-Rattle `img_dec` (PNG + Baseline `SOF0` & Progressive `SOF2` JPEG), JSON + glTF 2.0 `.glb` loader with parallel texture decoding (`parse_glb_with_threads`), tight AABB-projected auto-framing, pre-sampled PBR `FragCtx` inputs, `pbr`/`albedo` presets, bilinear sRGB/linear texturing, TBN normal mapping, and `ALPHA_MASK` (`677,832` B proved static ELF, validated on Khronos `BoxTextured`, `DamagedHelmet`, `Avocado`, `BoomBox`).
- [x] **v0.3.0 (Blender `.blend` + Release)**: Pure-Rattle RFC 8878 `zstd_dec` (multi-frame + seekable parallel), Gzip in `img_dec`, `.blend` SDNA + Blender 5.x `LargeBHead8` / `AttributeStorage` (with scoped `DATA` pointer lookup) + 3.4–4.5 `CustomData` + legacy `MVert`/`MPoly`, `obmat` & recursive TRS/`parentinv`, Principled/Emission/MixShader/`ShaderNodeGroup`/`VectorMath`/`CombineColor`/NormalMap/SeparateColor/Mix/glTF-AO shader graphs + RG-Normal/B-Roughness reconstruction, packed + external `//...` textures, auto `--up z` & `--shader pbr`, prebuilt static-PIE Release binary (`948,592` B, zero `DT_NEEDED`).
- [x] **v0.4.0 (Compression, FX & Formats)**: Adaptive PNG filtering + LZ77/Fixed-Huffman DEFLATE (`png_out`, `DamagedHelmet` `1600×1200 --ssaa 2`: ~5.5 MiB → `596.8 KiB`), `ALPHA_BLEND` depth-sorted pass + depth-buffer SSAO (`rasterizer`, `--ssao`/`--no-ssao`), TGA/BMP decoding (`img_dec`), `.stl` & unpacked `.gltf` + `.blend` `--use-blend-camera` / Collection Instances / `Mapping` & color-adjustment nodes (`mesh_io`). Proved `ratshade_o3`: `1,120,304` B, zero `DT_NEEDED`, 7/7 crates (62/62 tests).
- [x] **v0.5.0 (CI Gates, Diff, Batch & MCP)**: Extended `MeshDiagnostics` (islands, flipped winding, inverted normals, UV bounds/missing/out-of-box, texture inventory/missing refs) + `--stats-only` & `--fail-on` exit code `2` (`mesh_io`/`cli`), pixel-locked `ratshade diff` triptych & delta heatmap (`rasterizer`/`cli`), `--batch manifest.json` JSONL runner (`cli`), and pure-Python MCP server + Agent Skill (`integrations/`). Proved `ratshade_o3`: `1,263,120` B, zero `DT_NEEDED`, 7/7 crates (73/73 tests + 8/8 live MCP tests).
- [x] **v0.6.0 (AnTT AST≡VM Proof, Total Stats & Crate Docs)**: Formal zero-axiom AnTT proof of `shader_dsl` AST≡VM equivalence (`eval_vm(compile(ast), ctx) ≡ eval_ast(ast, ctx)` via `Instr::ToBool`, strict DAG `valid_typed_ast`, pure primitive twins, and compositional `ExecSegment` proof), `#[total]` on `mesh_io::compute_stats` / `compute_diagnostics` (19 functions, iterative bottom-up merge sorts), standalone READMEs & proved `//bench:crate_bench` benchmarks for [`zstd_dec`](crates/zstd_dec/README.md), [`img_dec`](crates/img_dec/README.md), and [`png_out`](crates/png_out/README.md). Proved `ratshade_o3`: `1,258,552` B, zero `DT_NEEDED`, 7/7 crates + `crate_bench` (77/77 tests + 8/8 live MCP tests).
- [x] **v1.0.0 (`x86_64-linux`)**: Shader DSL v0.2 `param` uniforms + all 8 presets upgraded (preserving zero-axiom AnTT AST≡VM equivalence proof), configurable solid & vertical gradient backdrops (`--bg`/`--bg-gradient`), lighting shortcuts (`--light-dir`/`--ambient`/`--exposure`), `--param`/`--list-params`/`--version`, batch `params` merging, POSIX [`install.sh`](install.sh), MCP v1.0.0 (`ratshade_list_params`), GitHub Actions CI, `img_dec` `MAX_IMAGE_DIM=16384` / JPEG `MAX_TOTAL_COEFFS=512M`, explicit `.blend`/`.gltf` texture decode warnings, and CLI early `mesh_bytes` release + lazy `compute_bbox_stats`. Proved `ratshade_o3`: `1,404,928` B, zero `DT_NEEDED`, 7/7 crates + `crate_bench` (89/89 tests + 9/9 live MCP tests).
- [ ] **Future / Upstream-Tracked**: Multi-platform (`aarch64-linux` / Apple Silicon macOS) release binaries once upstream Rattle target support lands.

See [`docs/ROADMAP.md`](docs/ROADMAP.md) for the full milestone breakdown.

---

## License

MIT License. See [`LICENSE`](LICENSE).
