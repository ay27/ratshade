# ratshade Engineering Showcase

**Zero-dependency, formally verified (`AnTT`) headless 3D diagnostic mesh renderer & provably terminating Shader DSL — written in [Rattle](https://github.com/anthropics/rattle).**

Every figure and measurement on this page comes directly from repository documentation, `//bench:crate_bench`, and `bench/bench_compare.py` runs recorded in [`README.md`](../README.md), [`docs/ROADMAP.md`](ROADMAP.md), and the standalone crate READMEs.

| `DamagedHelmet` (Blender 5.2 `.blend`, 4-view `2048×2048`) | `DamagedHelmet` (Blender 5.2 `.blend`, PBR `1600×1200 --ssaa 2`) |
| :---: | :---: |
| ![DamagedHelmet 4-view PBR render](images/damaged_helmet_4view.jpg) | ![DamagedHelmet PBR render](images/damaged_helmet_pbr.jpg) |
| `BoomBox` (Blender 5.2 `.blend`, PBR `1600×1200 --ssaa 2`) | `DamagedHelmet` (`.glb`, wireframe `1600×1200 --ssaa 2`) |
| ![BoomBox PBR render](images/boombox_pbr.jpg) | ![DamagedHelmet wireframe render](images/damaged_helmet_wireframe.jpg) |

---

## 1. Binary Footprint & Cold-Start Comparison vs Headless Blender 3.6.23

![Cold-start render time comparison: ratshade vs Headless Blender 3.6.23 Cycles CPU](images/bench_blender_compare.svg)

All Blender comparisons measure **cold-start wall-clock time** (process launch to PNG written on disk), **1 warmup + 3 timed runs (median reported)**, on Linux `x86_64` with **AMD EPYC 7K62** (`32` vCPUs / `16` physical cores). Because `BLENDER_WORKBENCH` failed headless on the host due to missing `libEGL.so.1`, headless Blender runs use **Cycles CPU** (`use_denoising = False`, `threads_mode = 'AUTO'`, `800×600` RGB PNG; `max_bounces = 1` for clay OBJ/PLY, `max_bounces = 2, glossy_bounces = 2` for PBR GLB).

### Static PIE Binary Footprint vs Headless Blender (`1,444,908,738` B / `1.3 GiB`)

| Milestone | Proved `ratshade_o3` ELF | Size vs Blender 3.6.23 | Verification |
| --- | ---: | ---: | --- |
| v0.1 (OBJ/PLY) | `457,488` B (`446.8 KiB`) | **3,158× smaller** | 5/5 crates `proved = True` |
| v0.2 (`.glb` + PBR) | `677,832` B (`661.9 KiB`) | **2,132× smaller** | +`img_dec`, parallel textures |
| v0.3.0 (`.blend` + Zstd) | `948,592` B (`926.4 KiB`) | **1,523× smaller** | +`zstd_dec`, zero `DT_NEEDED` |
| v0.4.0 (PNG deflate, SSAO, STL/TGA/BMP) | `1,120,304` B (`1.07 MiB`) | — | 7/7 crates (62/62 tests) |
| v0.5.0 (CI gate, diff, batch, MCP) | `1,263,120` B (`1.20 MiB`) | — | 7/7 crates (73/73 tests + 8/8 MCP) |
| v0.6.0 (`AST≡VM` proof, total stats) | `1,258,552` B (`1.20 MiB`) | — | 7/7 crates + `crate_bench` (77/77 + 8/8 MCP) |
| v1.0.0 (`param` uniforms, bg/light, 16K cap) | `1,404,928` B (`1.34 MiB`) | 1,028× smaller | 7/7 crates + `crate_bench` (89/89 + 9/9 MCP) |
| **v1.1.0 (FBX, `.hdr`, RGBA PNG, views/ortho, `serve-jsonl`, totality, Action)** | **`1,772,496` B (`1.69 MiB`)** | **815× smaller** | **7/7 crates + `crate_bench` (113/113 + 11/11 MCP, 308 `#[total]`)** |

### OBJ / PLY Clay Models (measured on v0.1 `ratshade_o3`, `457,488` B)

| Model | File | Tris | `ratshade` clay 1t | `ratshade` clay auto | `ratshade` wire auto | `ratshade` 4-view (`800×800`) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 2.3 MiB | 69,451 | 144.4 ms | **81.9 ms** | 80.1 ms | 214.0 ms | 722.7 ms | 741.0 ms | **8.8×** |
| `nefertiti` | 3.5 MiB | 99,938 | 186.5 ms | **111.9 ms** | 110.5 ms | 276.8 ms | 754.0 ms | 775.6 ms | **6.7×** |
| `armadillo` | 4.4 MiB | 99,976 | 190.4 ms | **114.7 ms** | 112.2 ms | 300.0 ms | 756.9 ms | 781.2 ms | **6.6×** |
| `xyzrgb_dragon` | 11.3 MiB | 249,882 | 343.1 ms | **246.9 ms** | 245.0 ms | 618.3 ms | 944.9 ms | 964.4 ms | **3.8×** |
| `torus_500k` | 11.0 MiB | 500,556 | 496.8 ms | **325.6 ms** | 320.5 ms | 914.7 ms | 1.18 s | 1.20 s | **3.6×** |

### Khronos glTF 2.0 `.glb` PBR Models (measured on proved v0.2 `ratshade_o3`, `677,832` B)

| Model | File | Tris | Embedded Textures | `ratshade` pbr 1t | `ratshade` pbr auto | `ratshade` 4-view (`800×800`) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured` | 5.8 KiB | 12 | 1× 256×256 PNG (`ct=3`) | 751.1 ms | **93.6 ms** | 255.9 ms | 751.5 ms | 784.0 ms | **8.0×** |
| `DamagedHelmet` | 3.6 MiB | 15,452 | 5× 2048×2048 JPEG (`SOF0`+`SOF2`) | 2.21 s | **653.4 ms** | 843.2 ms | 915.7 ms | 957.7 ms | **1.4×** |
| `Avocado` | 7.8 MiB | 682 | 3× 2048×2048 PNG (`ct=2`) | 999.6 ms | **252.1 ms** | 384.2 ms | 828.6 ms | 854.4 ms | **3.3×** |
| `BoomBox` | 10.1 MiB | 6,036 | 4× 2048×2048 PNG (`ct=2`) | 1.08 s | **302.6 ms** | 437.2 ms | 875.8 ms | 910.9 ms | **2.9×** |

Parallel texture decoding via `std::thread::join` reduced `DamagedHelmet` cold-start from **1.71 s → 653.4 ms** (**2.6× faster**), `Avocado` from **513.9 → 252.1 ms**, and `BoomBox` from **650.5 → 302.6 ms**. At `1600×1200 --ssaa 2` (3200×2400 internal samples): `BoxTextured` **963.9 ms**, `Avocado` **1.05 s**, `BoomBox` **1.08 s**, `DamagedHelmet` **1.34 s** (`wireframe` **835.0 ms**), and `DamagedHelmet` `2048×2048 --views 4 --ssaa 2` **4.12 s**.

### Blender `.blend` (3.6.23 / 4.5.5 LTS / 5.2.6 LTS, measured on proved v0.3 `ratshade_o3`, `932,232` B)

| Model | File | Format | `ratshade` 1t | `ratshade` auto | Blender 3.6 Cycles 1spp | Speedup vs 1spp |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `DamagedHelmet_36_raw` | 5.50 MiB | 3.6 uncompressed | 2.22 s | **658.6 ms** | 766.5 ms | **1.16×** |
| `DamagedHelmet_36_zst` | 3.56 MiB | 3.6 seekable Zstd | 2.24 s | **665.6 ms** | 773.3 ms | **1.16×** |
| `DamagedHelmet_36_gz` | 3.56 MiB | 3.6 Gzip | 2.33 s | **766.9 ms** | — | — |
| `DamagedHelmet_45_zst` | 3.52 MiB | 4.5 seekable Zstd | 2.23 s | **671.0 ms** | — | — |
| `DamagedHelmet_52_raw` | 5.07 MiB | 5.2 `LargeBHead8` raw | 2.22 s | **663.9 ms** | — | — |
| `DamagedHelmet_52_zst` | 3.52 MiB | 5.2 `LargeBHead8` Zstd | 2.23 s | **669.1 ms** | — | — |
| `BoomBox_52_zst` | 10.18 MiB | 5.2 `LargeBHead8` Zstd | 1.11 s | **324.5 ms** | — | — |
| `BoxTextured_36_ext` | 0.08 MiB | 3.6 Zstd + `//textures/` | 763.3 ms | **102.4 ms** | 617.1 ms | **6.03×** |
| `BoxTextured_52_ext` | 0.09 MiB | 5.2 Zstd + `//textures/` | 768.7 ms | **108.5 ms** | — | — |
| `complex_52` | 0.57 MiB | 5.2 dual parented | 284.5 ms | **68.5 ms** | — | — |

Seekable parallel Zstd adds only **5–7 ms** over uncompressed `.blend` reads. Adaptive PNG filtering + LZ77/Fixed-Huffman DEFLATE (`png_out`, introduced in v0.4.0) shrinks `DamagedHelmet` `1600×1200 --ssaa 2` output from ~5.5 MiB to **596.8 KiB (`611,078` B, ~9.4× smaller)**.

---

## 2. Formal Verification Architecture (AnTT & Zero-Axiom `AST≡VM`)

Every crate compiles and passes `rattle_test` with `proved = True` (default), **zero `proved = False`**, **zero `.unproved`**, and **zero custom axioms** (`*.verdict.axioms` files are empty).

```mermaid
flowchart LR
    RSL[".rsl v0.2 Shader\n(param uniforms + pure expr)"] --> PARSE["lexer / parser\n(MAX_DEPTH=128, MAX_NODES=16384)"]
    PARSE --> TC["typecheck_with_params\n(lowers param -> DAG Let)"]
    TC --> AST["TypedAst\n(valid_typed_ast:\nmax_locals <= 16384, child < idx)"]
    AST --> EVAL_AST["eval_ast (#[total])\nReference AST Interpreter"]
    AST --> COMP["compile (#[total])\nFlat Register Bytecode"]
    COMP --> PROG["Program (valid_program:\nreg < max_regs,\nstrictly-forward jumps)"]
    PROG --> EVAL_VM["eval_vm (#[total])\n<= code.len() steps, Instr::ToBool"]
    EVAL_AST --> EQ["AnTT Theorem (proofs/Equiv.antt)\neval_ast_vm_equiv: result.0 ≡ result.1\nzero axioms, finite RGB in [0.0, 1.0]"]
    EVAL_VM --> EQ
```

Why this architecture stays clean as `.rsl` evolves:
- `typecheck_with_params` lowers every v0.2 `param` uniform (either its validated override literal or its always-checked default expression) into leading `TypedKind::Let` bindings, preserving `valid_typed_ast`.
- `eval_ast` and `eval_vm` delegate every arithmetic, vector, swizzle, and intrinsic call to shared pure helpers in `types.rt`, tied directly to AnTT specification twins in `specs/Primitives.antt` (`RattleIeee`, `F64.Plain`, `Power.powf`).
- `proofs/Equiv.antt` proves `denote_vm (compile ast) ctx ≡ denote_ast ast ctx` via compositional `ExecSegment` lemmas (`specs/Semantics.antt`), with `Instr::ToBool` ensuring exact short-circuit `&&`/`||` normalization.

### Machine-Checked Properties Across All 7 Crates

| Crate | Standalone? | Key Machine-Checked AnTT Properties |
| --- | :---: | --- |
| [`crates/zstd_dec`](../crates/zstd_dec/README.md) | Yes (`@ratshade//crates/zstd_dec`) | Bounds/overflow-safe bitstream, FSE, Huffman, sequence, and parallel seekable frame decoding; `#![total(derives)]` |
| [`crates/img_dec`](../crates/img_dec/README.md) | Yes (`@ratshade//crates/img_dec`) | `valid_image` (`pixels.len() ≡ width * height * 4`, `width ≤ 16384`, `height ≤ 16384`) across PNG, JPEG (`SOF0`/`SOF2`), BMP, TGA; RFC 1950/1951/1952 DEFLATE + Adler-32 + CRC-32 |
| [`crates/png_out`](../crates/png_out/README.md) | Yes (`@ratshade//crates/png_out`) | `#[total]` across encoding, filtering, DEFLATE, and checksum helpers; `is_png_header` contract (`57 ≤ length bs` + PNG signature); `InvalidDimensions` rejection |
| [`crates/shader_dsl`](../crates/shader_dsl/README.md) | Yes (`@ratshade//crates/shader_dsl`) | Zero-axiom `AST≡VM` equivalence (`eval_ast_vm_equiv`); `#[total]` on `eval_ast`, `eval_vm`, `compile`; `valid_typed_ast`, `valid_program`; finite RGB in `[0.0, 1.0]` |
| `crates/mesh_io` | In-repo | `#[total]` on `parse_obj`, `parse_ply`, `parse_stl`, `compute_stats`, `compute_diagnostics` (iterative bottom-up merge sorts in `stats.rt`); `valid_mesh` triangle index bounds |
| `crates/rasterizer` | In-repo | `valid_fb` (`pixels.len() ≡ width * height * 3`) on solid/gradient fill, single/4-view render, and `render_diff`; length/dimension preservation on `blit_*`, `apply_ssao`, `build_diff_heatmap` |
| `crates/cli` | In-repo | End-to-end AnTT verdict across `ratshade`, `ratshade_o3`, and `cli_test` calling all 6 library crates |

---

## 3. Standalone Proved Crate Benchmarks (`//bench:crate_bench`)

![Triangle scaling curve, v1.1.0 throughput gains, and standalone proved crate benchmarks](images/bench_scaling_crates.svg)

Measured in-process with `//bench:crate_bench` (**`426,048` B / `416.1 KiB`**, O3, static `x86_64-linux` ELF) on **`AMD EPYC 7K62 48-Core Processor`**, **`1 warmup + 5 timed runs (median)`**.

### `zstd_dec` — RFC 8878 Zstandard Decompressor

| Input | Threads | Input Size | Output Size | Median | Throughput |
| --- | ---: | ---: | ---: | ---: | ---: |
| `BoomBox_52_zst.blend` | 1 | 10.18 MiB | 10.99 MiB | **7.77 ms** | 1,413.7 MiB/s |
| `BoomBox_52_zst.blend` | 4 | 10.18 MiB | 10.99 MiB | **7.60 ms** | **1,446.3 MiB/s** |
| `BoomBox_52_zst.blend` | 32 | 10.18 MiB | 10.99 MiB | **8.25 ms** | 1,332.7 MiB/s |
| `DamagedHelmet_52_zst.blend` | 4 | 3.52 MiB | 5.07 MiB | **14.77 ms** | 342.9 MiB/s |
| `DamagedHelmet_36_zst.blend` | 32 | 3.56 MiB | 5.50 MiB | **14.74 ms** | 373.4 MiB/s |
| `BoxTextured_52_ext.blend` | 4 | 87.15 KiB | 511.51 KiB | **1.42 ms** | 352.3 MiB/s |

### `img_dec` — PNG, JPEG (`SOF0`/`SOF2`), BMP & TGA Decoder

| Input | Dims | Input Size | Output RGBA8 | Median | Mpx/s | MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `synth_1024x1024.bmp (24b BI_RGB)` | 1024×1024 | 3.00 MiB | 4.00 MiB | **4.19 ms** | 250.3 Mpx/s | **954.8 MiB/s** |
| `synth_1024x1024_raw.tga (24b type 2)` | 1024×1024 | 3.00 MiB | 4.00 MiB | **10.05 ms** | 104.3 Mpx/s | 398.0 MiB/s |
| `synth_1024x1024_rle.tga (24b type 10)` | 1024×1024 | 2.90 MiB | 4.00 MiB | **11.18 ms** | 93.8 Mpx/s | 357.7 MiB/s |
| `stanford-bunny_ratshade_clay.png` | 800×600 | 1.37 MiB | 1.83 MiB | **6.93 ms** | 69.2 Mpx/s | 264.1 MiB/s |
| `BoomBox:img0.png (PNG)` | 2048×2048 | 3.13 MiB | 16.00 MiB | **162.09 ms** | 25.9 Mpx/s | 98.7 MiB/s |
| `synth_1024x1024.png (ct=2)` | 1024×1024 | 1.99 MiB | 4.00 MiB | **52.58 ms** | 19.9 Mpx/s | 76.1 MiB/s |
| `DamagedHelmet:img0.jpg (SOF0)` | 2048×2048 | 913.70 KiB | 16.00 MiB | **288.36 ms** | 14.6 Mpx/s | 55.5 MiB/s |
| `DamagedHelmet:img1.jpg (SOF2)` | 2048×2048 | 1.24 MiB | 16.00 MiB | **544.30 ms** | 7.7 Mpx/s | 29.4 MiB/s |

### `png_out` — `#[total]` Adaptive-Filter + LZ77/Fixed-Huffman RGB8 PNG Encoder

| Workload | Dims | Raw RGB8 | PNG Output | Ratio | Median | Throughput |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `synth gradient+grain` | 800×600 | 1.37 MiB | 799.95 KiB | 56.9% | **43.15 ms** | 31.8 MiB/s |
| `synth gradient+grain` | 1600×1200 | 5.49 MiB | 2.87 MiB | 52.3% | **155.54 ms** | 35.3 MiB/s |
| `synth gradient+grain` | 2048×2048 | 12.00 MiB | 6.11 MiB | 50.9% | **324.12 ms** | **37.0 MiB/s** |
| `synth noise (stored)` | 800×600 | 1.37 MiB | 1.37 MiB | 100.0% | **61.47 ms** | 22.3 MiB/s |

`v1.1.0` adds `png-rgba` (`crate_bench` = `442,928` B, 0 `DT_NEEDED`, 308 `#[total]` functions across the repo): `800×600` **51.73 ms** (`35.4 MiB/s`, 46.0%), `1600×1200` **182.61 ms** (`40.1 MiB/s`, 41.4%), `2048×2048` **381.33 ms** (`42.0 MiB/s`, 40.1%), `noise` **80.84 ms** (`22.6 MiB/s`), and real Radiance `.hdr` decode (`StinsonBeach.hdr`, `1024×512`, `1.46 MiB`) **42.78 ms** (`12.25 Mpx/s`, `46.75 MiB/s`).

### `v1.1.0` Runtime & Throughput Gains vs `v1.0.0` (`1w+7i` median, AMD EPYC 7K62 32c)

| Workload | `v1.0.0` | `v1.1.0` | Delta |
| --- | ---: | ---: | ---: |
| `DamagedHelmet.glb` PBR `1200×900` (`-t 1`) | 3,179.92 ms | **2,809.52 ms** | **-11.6% (1.13×)** |
| `stanford-bunny` clay `1200×900` (`-t 1`) | 423.04 ms | **384.49 ms** | **-9.1% (1.10×)** |
| `DamagedHelmet.glb` PBR `1200×900` (`-t 0`) | 798.70 ms | **757.73 ms** | **-5.1% (1.05×)** |
| `DamagedHelmet_52_zst.blend` PBR `1200×900` (`-t 0`) | 825.00 ms | **787.96 ms** | **-4.5% (1.05×)** |
| `--serve-jsonl` (20× `bunny` clay `800×600`, `-t 0`) | 2,385.60 ms (cold) | **2,137.81 ms** | **-10.4% (1.12×, ~13 ms saved/call)** |
| `--batch --jobs 4` vs `--jobs 1` (4 meshes `800×600`) | 1,072.23 ms (`-j 1`) | **778.74 ms** (`-j 4`) | **-27.4% (1.38×)** |

---

## 4. Shader DSL (`.rsl` v0.2) Recipes

Custom `.rsl` shaders require zero compiler toolchain, terminate in at most `code.len()` steps, and support runtime parameter overrides via `--param key=val`.

### Triangle Quality Heatmap with Wireframe Overlay (`tri_quality.rsl`)

```rsl
param key_dir: vec3 = vec3(0.50, 0.75, 0.55);
param warn_threshold: f32 = 0.35;
param wire_width: f32 = 1.0;
param exposure: f32 = 1.0;

let q = clamp(tri_quality, 0.0, 1.0);
let t = smoothstep(0.0, warn_threshold, q);
let base = mix(vec3(0.92, 0.18, 0.16), vec3(0.22, 0.78, 0.45), t);

let n = normalize(view_face_normal);
let ndl = clamp(abs(dot(n, normalize(key_dir))), 0.0, 1.0);
let lit = base * (0.35 + 0.65 * ndl) * exposure;

let edge = wireframe(bary, wire_width);
clamp(mix(lit, vec3(0.06, 0.08, 0.11), edge * 0.6), 0.0, 1.0)
```

```sh
ratshade mesh.obj -s tri_quality.rsl --param warn_threshold=0.5 --param wire_width=1.4 --bg studio --out quality.png
```

### Parameterized Clay Studio Turntable (`clay` preset)

```sh
ratshade scene.blend --shader clay --bg-gradient #2b313d:#12151b \
  --light-dir -0.65,0.75,0.55 --ambient 0.22 --exposure 1.15 \
  --views 4 --size 1600x1600 --ssaa 2 --out review.png
```

### Inspecting Parameters & Custom Wireframe Highlight

```sh
ratshade --list-params -s wireframe
ratshade model.glb -s wireframe --bg light --param wire_color=#c82828 --param wire_width=1.8 --out wire.png
```

---

## 5. GitHub Actions Integration (`action.yml`)

Use the reusable composite action to enforce topology QA gates and generate PR visual diff triptychs directly in CI:

```yaml
- uses: ay27/ratshade@v1.1.0
  with:
    base-ref: origin/main
    shader: clay
    size: 800x600
    fail-on: non-manifold,degenerate,missing-textures
    fail-on-diff: "0.02"
    artifact-dir: ratshade-report
```

---

## 6. Reproducible Commands

```sh
# Build proved dev/O3 binaries and benchmark harness
bazel build //:ratshade //:ratshade_o3 //bench:crate_bench

# Run all proved crate test suites (default proved = True)
bazel test --nocache_test_results //crates/...

# Verify zero custom axioms and zero dynamic library dependencies
test -z "$(find bazel-bin/ -name '*.verdict.axioms' -size +0c)"
! readelf -d bazel-bin/crates/cli/ratshade_o3 | grep NEEDED

# Reproduce Blender Cycles CPU comparison benchmark
./bench/fetch_models.sh bench/fixtures
python3 bench/bench_compare.py \
  --ratshade bazel-bin/crates/cli/ratshade_o3 \
  --blender /usr/local/bin/blender \
  --blender-dir /usr/blender \
  --blender-script bench/blender_render.py \
  --fixtures-dir bench/fixtures \
  --out-dir out/bench

# Reproduce standalone crate benchmarks (zstd_dec, img_dec, png_out)
python3 bench/bench_crates.py \
  --bin bazel-bin/bench/crate_bench \
  --fixtures-dir bench/fixtures \
  --warmup 1 --iters 5
```
