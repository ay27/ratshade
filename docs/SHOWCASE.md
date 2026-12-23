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

![Cold-start render time comparison: ratshade vs Headless Blender 3.6.23 (Workbench, EEVEE, Cycles CPU)](images/bench_blender_compare.svg)

All Blender comparisons measure **cold-start wall-clock time** (process launch to PNG written on disk) and **Peak RSS** (`os.wait4` `ru_maxrss`) using the **single proved `v1.1.0` static ELF (`1.69 MiB` / `1,772,496` B, `0 DT_NEEDED`)**, **`1 warmup + 5 timed runs (median)`** (`1w+3r` for secondary `AA=8`, `EEVEE`, and `torus_1m`/`torus_2m` `16spp+OIDN`), on Linux `x86_64` with **AMD EPYC 7K62** (`32` vCPUs / `16` physical cores).

**Fairness fix & multi-engine setup**:
- `bench/blender_render.py` uses native `obj.data.shade_smooth()` (`0.4 ms` setup even at 2M tris), fixing an earlier Python `for poly` loop that unfairly inflated high-poly OBJ/PLY Blender timings (up to `1.85 s` extra on `torus_2m`).
- **Workbench** (`AA=OFF` and `AA=8`, `show_cavity = False`) and **EEVEE** (`1spp` and `16spp`, `use_shadow = False`, `use_gtao = False`) run via `Xvfb` + Mesa `llvmpipe (LLVM 17.0.6, 256 bits)` OpenGL 4.5.
- **Cycles CPU** runs both minimal `1spp` (`max_bounces = 1` clay / `2` PBR, `use_denoising = False`) and realistic `16spp` (`max_bounces = 4`, OIDN enabled).
- **Persistent GPU check**: Blender 5.2.6 LTS headless NVIDIA EGL runs directly on **Tesla T4** (no `Xvfb`), verifying real-world steady-state Frame 2 times vs single-shot cold-start overhead.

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

### OBJ / PLY Clay Models (`v1.1.0` `ratshade_o3`, `1,772,496` B, `800×600` Cold-Start)

> Render-only `ratshade` omits `--stats-json` to match `1t` and Blender. Separate prior single-mode runs for reference: `1t` (`bunny` `214.3`, `nefertiti` `254.3`, `armadillo` `247.9`, `dragon` `386.3`, `torus_500k` `582.6 ms`), `wire auto` (`92.2 / 121.8 / 121.8 / 246.8 / 338.8 ms`), `4-view 800×800` (`294.4 / 354.5 / 379.3 / 690.0 ms / 1.19 s`), and with `--stats-json` (`164.6 / 212.7 / 224.3 / 477.9 / 682.5 ms`).

| Model | Tris | `ratshade` auto | WB `AA=OFF` | WB `AA=8` | EEVEE `1spp` (no-shadow) | EEVEE `16spp` (no-shadow) | Cycles `1spp` | Cycles `16spp+OIDN` | vs WB | vs Cycles `1spp` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 69,451 | **119.0 ms** | 777.9 ms | 974.1 ms | 1.58 s | 2.71 s | 662.3 ms | 1.11 s | **6.54×** | **5.57×** |
| `nefertiti` | 99,938 | **147.8 ms** | 797.4 ms | 1.06 s | 1.60 s | 2.96 s | 670.9 ms | 1.11 s | **5.39×** | **4.54×** |
| `armadillo` | 99,976 | **149.6 ms** | 805.0 ms | 1.07 s | 1.60 s | 2.90 s | 674.1 ms | 1.11 s | **5.38×** | **4.51×** |
| `xyzrgb_dragon` | 249,882 | **273.0 ms** | 883.7 ms | 1.40 s | 1.72 s | 3.98 s | 732.8 ms | 1.16 s | **3.24×** | **2.68×** |
| `torus_500k` | 500,556 | **363.5 ms** | 920.7 ms | 1.86 s | 1.84 s | 6.23 s | 743.5 ms | 1.19 s | **2.53×** | **2.05×** |
| `torus_1m` *(synth)* | 1,000,000 | **648.5 ms** | 1.11 s | 3.06 s | 2.06 s | 9.47 s | 839.8 ms | 1.29 s | **1.72×** | **1.30×** |
| `torus_2m` *(synth)* | 1,999,396 | **1.22 s** | 1.49 s | 5.30 s | 2.65 s | 17.39 s | **1.03 s** | 1.49 s | **1.22×** | **0.84×** |

### Khronos glTF 2.0 `.glb` PBR Models (`v1.1.0` `ratshade_o3`, `1,772,496` B, `800×600` Cold-Start)

| Model | Tris | Embedded Textures | `ratshade` auto | WB `AA=OFF` (TEX)* | WB `AA=8` (TEX)* | EEVEE `1spp` | EEVEE `16spp` | Cycles `1spp` | Cycles `16spp+OIDN` | vs WB | vs Cycles `1spp` |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured` | 12 | 1× 256×256 PNG (`ct=3`) | **132.3 ms** | 967.1 ms | 1.02 s | 1.71 s | 1.91 s | 753.3 ms | 1.26 s | **7.31×** | **5.69×** |
| `Avocado` | 682 | 3× 2048×2048 PNG (`ct=2`) | **277.2 ms** | 1.05 s | 1.11 s | 2.00 s | 2.27 s | 831.6 ms | 1.28 s | **3.80×** | **3.00×** |
| `BoomBox` | 6,036 | 4× 2048×2048 PNG (`ct=2`) | **325.0 ms** | 1.03 s | 1.10 s | 2.09 s | 2.46 s | 876.9 ms | 1.38 s | **3.17×** | **2.70×** |
| `DamagedHelmet` | 15,452 | 5× 2048×2048 JPG (`SOF0`+`SOF2`) | **671.7 ms** | 1.05 s | 1.14 s | 2.04 s | 2.53 s | 923.9 ms | 1.45 s | **1.56×** | **1.38×** |

\*Blender Workbench `TEXTURE` mode displays only one active texture slot on multi-texture glTF `Principled BSDF` graphs (e.g. dark/emissive visor on `DamagedHelmet.glb`), whereas EEVEE and Cycles render full PBR. Parallel texture decoding via `std::thread::join` cuts `DamagedHelmet` `pbr` from **2.17 s → 671.7 ms** (**3.2× faster**). Prior single-thread / 4-view references: `1t` (`873.9 ms / 869.1 ms / 1.04 s / 2.17 s`), `4-view 800×800` (`289.6 / 404.7 / 476.5 / 856.6 ms`). At `1600×1200 --ssaa 2` (`1w+3r` median): `BoxTextured` **1.05 s**, `Avocado` **903.6 ms**, `BoomBox` **1.06 s**, `DamagedHelmet` **1.41 s** (`wireframe` **812.3 ms**), and `DamagedHelmet` `2048×2048 --views 4 --ssaa 2` **3.55 s**.

### Blender `.blend` (3.6.23 / 4.5.5 LTS / 5.2.6 LTS, `v1.1.0` `ratshade_o3`, `1,772,496` B)

| Model | File | Format | `ratshade` auto | WB `AA=OFF` | EEVEE `1spp` | Cycles `1spp` | Cycles `16spp+OIDN` | vs WB | vs Cycles `1spp` |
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

Seekable parallel Zstd adds only **9.8–11.2 ms** over uncompressed `.blend` reads. Rendered `DamagedHelmet_36_{raw,zst,gz}` and `DamagedHelmet_{45_zst,52_raw,52_zst}` PNGs are SHA-256 identical. At `1600×1200 --ssaa 2` (`1w+3r` median): `DamagedHelmet_52_zst` **1.47 s**, `BoomBox_52_zst` **1.09 s**, `BoxTextured_52_ext` **1.12 s**, `complex_52` **444.8 ms**, and `DamagedHelmet_52_zst` `2048×2048 --views 4 --ssaa 2` **3.60 s**. Adaptive PNG filtering + LZ77/Fixed-Huffman DEFLATE shrinks `DamagedHelmet.glb` `1600×1200 --ssaa 2` output to **596.4 KiB (`610,691` B)** (~9.4× smaller than uncompressed RGB).

### Persistent Process (Frame 2) & Discrete GPU (Tesla T4) Reality Check

Measured with `--second-frame` inside a single Blender process (`800×600`, `1w+3r`, `1w+1r` for `torus_2m` CPU `eevee_16`; Blender 5.2.6 LTS uses native headless NVIDIA EGL with zero `Xvfb`). All `b52_t4_*` runs verified `RENDERER=Tesla T4/PCIe/SSE2`; all CPU Workbench/EEVEE runs verified `llvmpipe`.

| Mode (Frame 2 / Cold-Start Wall) | `stanford-bunny` | `xyzrgb_dragon` | `torus_500k` | `torus_2m` | `DamagedHelmet.glb` |
| --- | ---: | ---: | ---: | ---: | ---: |
| B5.2 Tesla T4 GPU · WB `AA=OFF` | **39.5** / 3,477 ms | **40.3** / 3,547 ms | **46.1** / 3,540 ms | **72.9** / 3,872 ms | **38.8** / 3,638 ms |
| B5.2 Tesla T4 GPU · WB `AA=8` | **42.5** / 3,481 ms | **42.5** / 3,560 ms | **48.7** / 3,550 ms | **84.3** / 3,888 ms | **40.2** / 3,625 ms |
| B5.2 Tesla T4 GPU · EEVEE `1spp` (no-shadow) | **63.4** / 3,693 ms | **67.6** / 3,808 ms | **71.9** / 3,798 ms | **100.9** / 4,108 ms | **66.6** / 3,977 ms |
| B5.2 Tesla T4 GPU · EEVEE `16spp` + shadows | **106.8** / 3,788 ms | **114.7** / 3,855 ms | **122.6** / 3,887 ms | **178.4** / 4,217 ms | **110.7** / 4,026 ms |
| B3.6 CPU `llvmpipe` · WB `AA=OFF` | **62.1** / 839 ms | **111.5** / 993 ms | **178.8** / 1,105 ms | **633.1** / 2,133 ms | **51.7** / 1,096 ms |
| B3.6 CPU `llvmpipe` · EEVEE `1spp` (no-shadow) | **588.0** / 2,171 ms | **664.6** / 2,390 ms | **827.4** / 2,672 ms | **1,497.0** / 4,152 ms | **558.5** / 2,610 ms |
| B3.6 CPU `llvmpipe` · EEVEE `16spp` (no-shadow) | **1,749.5** / 4,447 ms | **2,973.4** / 6,868 ms | **5,235.2** / 11,527 ms | **16,392.6** / 33,989 ms | **1,055.2** / 3,586 ms |
| B3.6 CPU · Cycles `1spp` | **68.9** / 731 ms | **81.7** / 818 ms | **114.9** / 857 ms | **268.2** / 1,307 ms | **224.7** / 1,150 ms |
| B3.6 CPU · Cycles `16spp+OIDN` | **505.1** / 1,614 ms | **492.9** / 1,651 ms | **546.2** / 1,743 ms | **713.0** / 2,212 ms | **739.2** / 2,191 ms |
| B3.6 Tesla T4 CUDA · Cycles `16spp+OIDN` | **722.7** / 4,324 ms | — | — | **1,371.4** / 5,769 ms | **887.9** / 4,768 ms |

Note: Blender 3.6 Cycles CUDA `16spp+OIDN` is slower than CPU here because OIDN runs on CPU in Blender 3.6 plus device transfer overhead. On Tesla T4 GPU, Frame 2 Workbench/EEVEE clearly dominate steady-state rendering (`39–178 ms`), while headless EGL cold start carries `~2.3–2.6 s` of Frame 1 GL/shader initialization (`3.5–4.2 s` total wall clock per process).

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

### Peak RSS Memory vs Headless Blender 3.6.23 (`v1.1.0`, `800×600`, `--threads 0`, `os.wait4` `ru_maxrss`, median)

| Model | Kind | `ratshade` | WB `AA=OFF` | WB `AA=8` | EEVEE `1spp` | EEVEE `16spp` | Cycles `1spp` | Cycles `16spp+OIDN` | Saved vs WB | Saved vs C1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `BoxTextured.glb` | `.glb` PBR | **67.2 MiB** | 578.9 MiB | 585.7 MiB | 632.8 MiB | 632.2 MiB | 418.9 MiB | 710.7 MiB | **-88.4%** | **-84.0%** |
| `BoxTextured_36_ext.blend` | `.blend` Zstd | **67.9 MiB** | 549.7 MiB | 561.6 MiB | 597.5 MiB | 601.9 MiB | 398.7 MiB | 692.3 MiB | **-87.6%** | **-83.0%** |
| `stanford-bunny` | `.obj` clay | **93.0 MiB** | 549.8 MiB | 563.3 MiB | 643.0 MiB | 632.2 MiB | 412.8 MiB | 711.8 MiB | **-83.1%** | **-77.5%** |
| `nefertiti` | `.obj` clay | **102.6 MiB** | 569.1 MiB | 574.6 MiB | 666.6 MiB | 668.5 MiB | 417.7 MiB | 710.9 MiB | **-82.0%** | **-75.4%** |
| `armadillo` | `.obj` clay | **113.0 MiB** | 567.6 MiB | 576.6 MiB | 673.6 MiB | 675.5 MiB | 418.3 MiB | 718.5 MiB | **-80.1%** | **-73.0%** |
| `Avocado.glb` | `.glb` PBR | **160.3 MiB** | 730.0 MiB | 747.9 MiB | 866.5 MiB | 877.0 MiB | 598.4 MiB | 891.8 MiB | **-78.0%** | **-73.2%** |
| `BoomBox.glb` | `.glb` PBR | **183.1 MiB** | 741.8 MiB | 757.5 MiB | 916.0 MiB | 922.0 MiB | 658.3 MiB | 921.5 MiB | **-75.3%** | **-72.2%** |
| `xyzrgb_dragon` | `.obj` clay | **172.7 MiB** | 688.8 MiB | 711.6 MiB | 763.9 MiB | 776.3 MiB | 498.6 MiB | 789.7 MiB | **-74.9%** | **-65.4%** |
| `DamagedHelmet.glb` | `.glb` PBR | **232.5 MiB** | 630.6 MiB | 645.1 MiB | 810.4 MiB | 813.2 MiB | 608.6 MiB | 811.1 MiB | **-63.1%** | **-61.8%** |
| `DamagedHelmet_36_zst.blend` | `.blend` Zstd | **254.1 MiB** | 605.4 MiB | 620.3 MiB | 778.2 MiB | 793.4 MiB | 605.2 MiB | 788.1 MiB | **-58.0%** | **-58.0%** |
| `torus_500k` | `.ply` clay (500k) | **269.4 MiB** | 764.9 MiB | 782.6 MiB | 898.9 MiB | 889.0 MiB | 597.9 MiB | 900.1 MiB | **-64.8%** | **-54.9%** |
| `torus_1m` *(synth)* | `.ply` clay (1M) | **465.8 MiB** | 816.4 MiB | 826.8 MiB | 932.6 MiB | 940.4 MiB | 672.1 MiB | 968.3 MiB | **-42.9%** | **-30.7%** |
| `torus_2m` *(synth)* | `.ply` clay (2M) | **873.1 MiB** | 1,020.9 MiB | 1,029.3 MiB | 1,078.7 MiB | 1,083.3 MiB | 930.1 MiB | 1,215.2 MiB | **-14.5%** | **-6.1%** |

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

# Reproduce fair multi-engine benchmarks (Workbench / EEVEE / Cycles CPU + optional GPU)
./bench/fetch_models.sh bench/fixtures
python3 bench/bench_engines.py \
  --ratshade bazel-bin/crates/cli/ratshade_o3 \
  --blender36 /usr/local/bin/blender \
  --blender-script bench/blender_render.py \
  --fixtures-dir bench/fixtures \
  --out-dir out/bench_fair   # add --glb-dir / --blend-dir / --blender52 / --with-gpu as needed

# Reproduce legacy Cycles CPU comparison benchmark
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
