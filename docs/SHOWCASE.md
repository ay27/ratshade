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

All Blender comparisons measure **cold-start wall-clock time** (process launch to PNG written on disk) using the **single proved `v1.1.0` static ELF (`1.69 MiB` / `1,772,496` B, `0 DT_NEEDED`)**, **`1 warmup + 5 timed runs (median reported)`**, on Linux `x86_64` with **AMD EPYC 7K62** (`32` vCPUs / `16` physical cores). Because `BLENDER_WORKBENCH` failed headless on the host due to missing `libEGL.so.1`, headless Blender runs use **Cycles CPU** (`use_denoising = False`, `threads_mode = 'AUTO'`, `800×600` RGB PNG; `max_bounces = 1` for clay OBJ/PLY, `max_bounces = 2, glossy_bounces = 2` for PBR `.glb`/`.blend`).

### Static Binary Footprint vs Headless Blender (`1,445,122,303` B / `1.3 GiB`)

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

### OBJ / PLY Clay Models (`v1.1.0` `ratshade_o3`, `1,772,496` B)

> Render-only `clay auto` omits `--stats-json` to match `1t` and Blender. With `--stats-json` (full edge-sort topology diagnostics): `stanford-bunny` `164.6 ms`, `nefertiti` `212.7 ms`, `armadillo` `224.3 ms`, `xyzrgb_dragon` `477.9 ms`, `torus_500k` `682.5 ms`.

| Model | File | Tris | `ratshade` clay 1t | `ratshade` clay auto | `ratshade` wire auto | `ratshade` 4-view (`800×800`) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 2.3 MiB | 69,451 | 214.3 ms | **119.8 ms** | 92.2 ms | 294.4 ms | 722.7 ms | 743.3 ms | **6.0×** |
| `nefertiti` | 3.5 MiB | 99,938 | 254.3 ms | **146.9 ms** | 121.8 ms | 354.5 ms | 755.7 ms | 778.6 ms | **5.1×** |
| `armadillo` | 4.4 MiB | 99,976 | 247.9 ms | **147.5 ms** | 121.8 ms | 379.3 ms | 758.8 ms | 781.2 ms | **5.1×** |
| `xyzrgb_dragon` | 11.3 MiB | 249,882 | 386.3 ms | **273.7 ms** | 246.8 ms | 690.0 ms | 947.2 ms | 965.6 ms | **3.5×** |
| `torus_500k` | 11.0 MiB | 500,556 | 582.6 ms | **362.6 ms** | 338.8 ms | 1.19 s | 1.18 s | 1.20 s | **3.3×** |

### Khronos glTF 2.0 `.glb` PBR Models (`v1.1.0` `ratshade_o3`, `1,772,496` B)

| Model | File | Tris | Embedded Textures | `ratshade` pbr 1t | `ratshade` pbr auto | `ratshade` 4-view (`800×800`) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured` | 5.8 KiB | 12 | 1× 256×256 PNG (`ct=3`) | 873.9 ms | **136.0 ms** | 289.6 ms | 751.1 ms | 785.3 ms | **5.5×** |
| `DamagedHelmet` | 3.6 MiB | 15,452 | 5× 2048×2048 JPEG (`SOF0`+`SOF2`) | 2.17 s | **673.7 ms** | 856.6 ms | 921.2 ms | 958.3 ms | **1.4×** |
| `Avocado` | 7.7 MiB | 682 | 3× 2048×2048 PNG (`ct=2`) | 869.1 ms | **278.8 ms** | 404.7 ms | 831.5 ms | 855.2 ms | **3.0×** |
| `BoomBox` | 10.1 MiB | 6,036 | 4× 2048×2048 PNG (`ct=2`) | 1.04 s | **320.1 ms** | 476.5 ms | 873.8 ms | 910.2 ms | **2.7×** |

Parallel texture decoding via `std::thread::join` cuts `DamagedHelmet` `pbr` from **2.17 s → 673.7 ms** (**3.2× faster**), `Avocado` from **869.1 → 278.8 ms**, and `BoomBox` from **1.04 s → 320.1 ms**. At `1600×1200 --ssaa 2` (`1w+3r` median): `BoxTextured` **1.05 s**, `Avocado` **903.6 ms**, `BoomBox` **1.06 s**, `DamagedHelmet` **1.41 s** (`wireframe` **812.3 ms**), and `DamagedHelmet` `2048×2048 --views 4 --ssaa 2` **3.55 s**.

### Blender `.blend` (3.6.23 / 4.5.5 LTS / 5.2.6 LTS, `v1.1.0` `ratshade_o3`, `1,772,496` B)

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

Seekable parallel Zstd adds only **9.8–11.2 ms** over uncompressed `.blend` reads. Rendered `DamagedHelmet_36_{raw,zst,gz}` and `DamagedHelmet_{45_zst,52_raw,52_zst}` PNGs are SHA-256 identical. At `1600×1200 --ssaa 2` (`1w+3r` median): `DamagedHelmet_52_zst` **1.47 s**, `BoomBox_52_zst` **1.09 s**, `BoxTextured_52_ext` **1.12 s**, `complex_52` **444.8 ms**, and `DamagedHelmet_52_zst` `2048×2048 --views 4 --ssaa 2` **3.60 s**. Adaptive PNG filtering + LZ77/Fixed-Huffman DEFLATE shrinks `DamagedHelmet.glb` `1600×1200 --ssaa 2` output to **596.4 KiB (`610,691` B)** (~9.4× smaller than uncompressed RGB).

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

Measured in-process with `//bench:crate_bench` `v1.1.0` (**`442,928` B**, O3, static `x86_64-linux` ELF, `0 DT_NEEDED`, 308 `#[total]` functions repo-wide) on **`AMD EPYC 7K62 48-Core Processor`**, **`1 warmup + 5 timed runs (median)`**.

### `zstd_dec` — RFC 8878 Zstandard Decompressor

| Input | Threads | Input Size | Output Size | Median | Throughput |
| --- | ---: | ---: | ---: | ---: | ---: |
| `BoomBox_52_zst.blend` | 1 | 10.18 MiB | 10.99 MiB | **7.52 ms** | 1,461.8 MiB/s |
| `BoomBox_52_zst.blend` | 4 | 10.18 MiB | 10.99 MiB | **7.35 ms** | **1,495.8 MiB/s** |
| `BoomBox_52_zst.blend` | 32 | 10.18 MiB | 10.99 MiB | **8.10 ms** | 1,356.0 MiB/s |
| `DamagedHelmet_52_zst.blend` | 4 | 3.52 MiB | 5.07 MiB | **14.45 ms** | 350.6 MiB/s |
| `DamagedHelmet_36_zst.blend` | 32 | 3.56 MiB | 5.50 MiB | **13.42 ms** | 409.9 MiB/s |
| `BoxTextured_52_ext.blend` | 4 | 87.15 KiB | 511.51 KiB | **1.38 ms** | 362.8 MiB/s |

### `img_dec` — PNG, JPEG (`SOF0`/`SOF2`), BMP, TGA & Radiance `.hdr` Decoder

| Input | Dims | Input Size | Output RGBA8 | Median | Mpx/s | MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `synth_1024x1024.bmp (24b BI_RGB)` | 1024×1024 | 3.00 MiB | 4.00 MiB | **4.68 ms** | 224.1 Mpx/s | **854.9 MiB/s** |
| `synth_1024x1024_raw.tga (24b type 2)` | 1024×1024 | 3.00 MiB | 4.00 MiB | **10.47 ms** | 100.2 Mpx/s | 382.1 MiB/s |
| `synth_1024x1024_rle.tga (24b type 10)` | 1024×1024 | 2.90 MiB | 4.00 MiB | **11.37 ms** | 92.2 Mpx/s | 351.7 MiB/s |
| `stanford-bunny_ratshade_clay.png` | 800×600 | 1.37 MiB | 1.83 MiB | **6.94 ms** | 69.1 Mpx/s | 263.7 MiB/s |
| `BoomBox:img0.png (PNG)` | 2048×2048 | 3.13 MiB | 16.00 MiB | **161.11 ms** | 26.0 Mpx/s | 99.3 MiB/s |
| `synth_1024x1024.png (ct=2)` | 1024×1024 | 1.99 MiB | 4.00 MiB | **53.60 ms** | 19.6 Mpx/s | 74.6 MiB/s |
| `DamagedHelmet:img0.jpg (SOF0)` | 2048×2048 | 913.70 KiB | 16.00 MiB | **286.83 ms** | 14.6 Mpx/s | 55.8 MiB/s |
| `StinsonBeach.hdr (RGBE)` | 1024×512 | 1.40 MiB | 2.00 MiB | **42.72 ms** | 12.3 Mpx/s | 46.8 MiB/s |
| `DamagedHelmet:img1.jpg (SOF2)` | 2048×2048 | 1.24 MiB | 16.00 MiB | **531.62 ms** | 7.9 Mpx/s | 30.1 MiB/s |

### `png_out` — `#[total]` Adaptive-Filter + LZ77/Fixed-Huffman RGB8 / RGBA8 PNG Encoder

| Workload | Dims | Raw Input | PNG Output | Ratio | Median | Throughput |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `RGB8 synth gradient+grain` | 800×600 | 1.37 MiB | 799.95 KiB | 56.9% | **42.30 ms** | 32.5 MiB/s |
| `RGB8 synth gradient+grain` | 1600×1200 | 5.49 MiB | 2.87 MiB | 52.3% | **151.06 ms** | 36.4 MiB/s |
| `RGB8 synth gradient+grain` | 2048×2048 | 12.00 MiB | 6.11 MiB | 50.9% | **325.13 ms** | 36.9 MiB/s |
| `RGB8 synth noise (stored)` | 800×600 | 1.37 MiB | 1.37 MiB | 100.0% | **60.48 ms** | 22.7 MiB/s |
| `RGBA8 synth gradient+grain` | 800×600 | 1.83 MiB | 862.82 KiB | 46.0% | **51.05 ms** | 35.9 MiB/s |
| `RGBA8 synth gradient+grain` | 1600×1200 | 7.32 MiB | 3.03 MiB | 41.4% | **181.98 ms** | 40.3 MiB/s |
| `RGBA8 synth gradient+grain` | 2048×2048 | 16.00 MiB | 6.41 MiB | 40.1% | **380.39 ms** | **42.1 MiB/s** |
| `RGBA8 synth noise (stored)` | 800×600 | 1.83 MiB | 1.83 MiB | 100.0% | **80.85 ms** | 22.7 MiB/s |

### `v1.1.0` Runtime & Parallel Gains vs `v1.0.0` (AMD EPYC 7K62 32c)

| Workload | Baseline | `v1.1.0` | Delta |
| --- | ---: | ---: | ---: |
| `--batch --jobs 4` vs `--jobs 1` (4 OBJ meshes `800×600`) | 661.90 ms (`-j 1`) | **309.66 ms** (`-j 4`) | **-53.2% (2.14×)** |
| `DamagedHelmet.glb` PBR `1200×900` (`-t 1`) | 3,187.20 ms (`v1.0.0`) | **2,810.17 ms** | **-11.8% (1.13×)** |
| `stanford-bunny` clay `1200×900` (`-t 1`) | 422.04 ms (`v1.0.0`) | **382.64 ms** | **-9.3% (1.10×)** |
| `--serve-jsonl` vs cold (20× `bunny` clay `800×600`) | 2,379.88 ms (118.46 ms/call) | **2,162.65 ms** (107.83 ms/call) | **-9.1% (1.10×)** |
| `DamagedHelmet.glb` PBR `1200×900` (`-t 0`) | 793.59 ms (`v1.0.0`) | **760.21 ms** | **-4.2% (1.04×)** |
| `DamagedHelmet_52_zst.blend` PBR `1200×900` (`-t 0`) | 816.22 ms (`v1.0.0`) | **785.57 ms** | **-3.8% (1.04×)** |
| `torus_500k` clay `1200×900` (`-t 0`) | 419.68 ms (`v1.0.0`) | **408.08 ms** | **-2.8% (1.03×)** |

### Peak RSS Memory vs Headless Blender 3.6.23 Cycles CPU (`v1.1.0`, `800×600`, `--threads 0`, `os.wait4` `ru_maxrss`, `1w+3r` median)

| Model | Kind | `ratshade` Time | `ratshade` Peak RSS | Blender Time | Blender Peak RSS | Speedup | Memory Saved |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured.glb` | `.glb` PBR | 137.4 ms | **64.2 MiB** | 752.0 ms | 420.0 MiB | **5.47×** | **-84.7% (6.55×)** |
| `BoxTextured_36_ext.blend` | `.blend` Zstd | 140.3 ms | **70.0 MiB** | 613.0 ms | 396.0 MiB | **4.37×** | **-82.3% (5.66×)** |
| `stanford-bunny.obj` | `.obj` clay | 120.9 ms | **95.3 MiB** | 720.4 ms | 410.7 MiB | **5.96×** | **-76.8% (4.31×)** |
| `armadillo.obj` | `.obj` clay | 150.1 ms | **105.8 MiB** | 759.1 ms | 421.9 MiB | **5.06×** | **-74.9% (3.99×)** |
| `nefertiti.obj` | `.obj` clay | 146.2 ms | **104.7 MiB** | 757.5 ms | 413.7 MiB | **5.18×** | **-74.7% (3.95×)** |
| `Avocado.glb` | `.glb` PBR | 270.2 ms | **155.2 MiB** | 831.5 ms | 594.0 MiB | **3.08×** | **-73.9% (3.83×)** |
| `BoomBox.glb` | `.glb` PBR | 323.7 ms | **179.9 MiB** | 871.3 ms | 662.9 MiB | **2.69×** | **-72.9% (3.69×)** |
| `xyzrgb_dragon.obj` | `.obj` clay | 272.0 ms | **167.0 MiB** | 950.6 ms | 491.2 MiB | **3.49×** | **-66.0% (2.94×)** |
| `DamagedHelmet.glb` | `.glb` PBR | 668.7 ms | **235.4 MiB** | 919.1 ms | 606.6 MiB | **1.37×** | **-61.2% (2.58×)** |
| `DamagedHelmet_36_raw.blend` | `.blend` raw | 686.8 ms | **250.1 MiB** | 740.8 ms | 595.2 MiB | **1.08×** | **-58.0% (2.38×)** |
| `DamagedHelmet_36_zst.blend` | `.blend` Zstd | 705.4 ms | **259.1 MiB** | 747.6 ms | 600.9 MiB | **1.06×** | **-56.9% (2.32×)** |
| `torus_500k.ply` | `.ply` clay (500k tris) | 364.1 ms | **272.3 MiB** | 1,178.2 ms | 600.4 MiB | **3.24×** | **-54.6% (2.21×)** |
| `torus_2m.ply` *(synthetic)* | `.ply` clay (2M tris) | 1,220.1 ms | **870.8 MiB** | 2,795.4 ms | 931.9 MiB | **2.29×** | **-6.6% (1.07×)** |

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
