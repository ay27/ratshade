# ratshade

**A zero-dependency, formally verified Linux 3D engineering diagnostic mesh renderer & provably terminating Shader DSL, written in [Rattle](https://github.com/anthropics/rattle).**

`ratshade` targets headless servers, CI asset pipelines, and AI coding agents that need fast, deterministic, crash-free diagnostic renders of `.obj` and `.ply` meshes (clay, wireframe, backface winding, normals, UV checkerboard, linear depth) without installing Blender, Mesa, or GPU drivers.

> Status: **v0.1 — all 5 crates AnTT-verified**, compiled to a **446.8 KiB (457,488 B)** statically linked `x86_64-linux` PIE ELF with zero dynamic dependencies (`DT_NEEDED`).
> License: MIT.

---

## Highlights

- **Zero runtime dependencies**: Single static `x86_64-linux` PIE ELF (`457,488` bytes) built with Rattle's verified O3 backend — **3,158x smaller** than a headless Blender 3.6.23 installation (`1.3 GiB`).
- **Fast headless diagnostics**: Multithreaded 32x32 CPU tile rasterizer with auto-framing, 4-view contact sheets, pure Rattle PNG output, and JSON topology stats (`--stats-json`).
- **Provably terminating Shader DSL (`.rsl`)**: Pure, loop-free fragment expression language compiled to a strictly-forward flat register bytecode VM with zero FFI and no runtime `mmap`.
- **Machine-checked guarantees (AnTT)**: Every crate builds and passes its `rattle_test` harness with `proved = True` (default) — no `proved = False`, no `unproved`, and no custom axioms.

---

## Formal Verification Status (AnTT)

All 5 crates and all 5 test suites pass full AnTT theorem checking and typing (`bazel build //:ratshade //:ratshade_o3 && bazel test //crates/...`).

| Crate | Purpose | Machine-Checked AnTT Properties |
|---|---|---|
| `crates/png_out` | Pure Rattle PNG encoder (stored DEFLATE + CRC32 + Adler32) | `#[total]` on encoding and checksum helpers; bounds safety; valid PNG signature/IHDR header contract (`is_png_header`) and `InvalidDimensions` rejection |
| `crates/shader_dsl` | `.rsl` lexer, parser, type checker, reference AST evaluator, flat bytecode VM | `valid_typed_ast` on `typecheck`/`parse_and_typecheck`; `valid_program` (in-bounds registers & strictly-forward jumps) on `compile`/`parse_and_compile`; `#[total]` on `eval_vm` and pure helpers; finite RGB in `[0.0, 1.0]` on `sanitize_*`, `eval_ast`, `eval_vm`. **Note:** AST≡VM bit-for-bit equivalence is verified by unit tests across all 6 presets, **not** formally proved in AnTT. |
| `crates/mesh_io` | OBJ & PLY (ASCII + Binary LE) parser and topology statistics | `#[total]` on `parse_obj`, `parse_ply`, derived `PartialEq` (`#![total(derives)]`), and parser helpers; `valid_mesh` (`normals.len() ≡ positions.len()` and every triangle index `< positions.len()`); memory/bounds/overflow safety in `compute_stats` (`compute_stats` is not marked `#[total]` because `sort_unstable_by` has no unconditional totality contract) |
| `crates/rasterizer` | Auto-framing camera, 32x32 tile rasterizer, Z-buffer, barycentric wireframe, `std::thread::join` parallelism | `valid_fb` (`pixels.len() ≡ width * height * 3`) on `fill_framebuffer`, `render_with_camera`, `render_quadrant`, `render`; checked overflow-free pixel/tile indexing and dimension preservation in `blit_tile`/`blit_region` |
| `crates/cli` | CLI driver (`#![dialect(Rust)]`), 6 built-in presets, multi-view sheets, `--stats-json` | Full end-to-end AnTT verdict on `ratshade`, `ratshade_o3`, and `cli_test` calling the verified library crates |

---

## Benchmarks vs Headless Blender 3.6.23

Cold-start wall-clock time (process launch to PNG written on disk), **1 warmup + 3 timed runs (median reported)**, on Linux `x86_64` with **AMD EPYC 7K62** (`32` vCPUs / `16` physical cores).

- **Binary footprint**: proved `ratshade_o3` = **446.8 KiB** (`457,488` bytes, static PIE ELF) vs Blender (`/usr/blender`) = **1.3 GiB** (`1,444,908,738` bytes) — **3,158x smaller**.
- **Blender mode note**: `BLENDER_WORKBENCH` failed headless on the host due to missing `libEGL.so.1`, so headless Blender comparisons use **Cycles CPU** (`use_denoising = False`, `max_bounces = 1`, `threads_mode = 'AUTO'`, 800x600 RGB PNG).
- **Models**: `stanford-bunny.obj`, `nefertiti.obj`, `armadillo.obj`, and `xyzrgb_dragon.obj` from `alecjacobson/common-3d-test-models`, plus synthetic `torus_500k.ply` generated via `bench/gen_mesh.py`.

| Model | File | Tris | `ratshade` clay 1t | `ratshade` clay auto | `ratshade` wire auto | `ratshade` 4-view (800x800) | Blender Cycles 1spp | Blender Cycles 4spp | Speedup vs 1spp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stanford-bunny` | 2.3 MiB | 69,451 | 144.4 ms | **81.9 ms** | 80.1 ms | 214.0 ms | 722.7 ms | 741.0 ms | **8.8x** |
| `nefertiti` | 3.5 MiB | 99,938 | 186.5 ms | **111.9 ms** | 110.5 ms | 276.8 ms | 754.0 ms | 775.6 ms | **6.7x** |
| `armadillo` | 4.4 MiB | 99,976 | 190.4 ms | **114.7 ms** | 112.2 ms | 300.0 ms | 756.9 ms | 781.2 ms | **6.6x** |
| `xyzrgb_dragon` | 11.3 MiB | 249,882 | 343.1 ms | **246.9 ms** | 245.0 ms | 618.3 ms | 944.9 ms | 964.4 ms | **3.8x** |
| `torus_500k` | 11.0 MiB | 500,556 | 496.8 ms | **325.6 ms** | 320.5 ms | 914.7 ms | 1.18 s | 1.20 s | **3.6x** |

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

## Shader DSL (`.rsl`) Preview

See [`docs/SHADER_DSL.md`](docs/SHADER_DSL.md) for the full v0.1 specification and [`shaders/`](shaders/) for all 6 built-in presets (`clay`, `wireframe`, `backface`, `normal`, `uv_checker`, `depth`).

```text
// shaders/wireframe.rsl
let key_dir = normalize(vec3(0.55, 0.78, 0.45));
let n = normalize(normal);
let ndl = clamp(dot(n, key_dir), 0.0, 1.0);

let clay = vec3(0.80, 0.81, 0.83) * (0.28 + 0.68 * ndl);
let edge = wireframe(bary, 1.25);
let line_color = vec3(0.08, 0.11, 0.16);

mix(clay, line_color, edge * 0.78)
```

---

## CLI Usage

```sh
ratshade input.obj --shader clay --out clay.png
ratshade zup_model.obj --up z --shader clay --views 4 --size 800x800 --out sheet.png
ratshade input.ply --shader shaders/backface.rsl --views 4 --size 1024x1024 --out sheet.png
ratshade input.obj --shader wireframe --stats-json stats.json --out wire.png
ratshade --list-presets
```

---

## Building & Testing

`ratshade` uses Bazel (`9.3.1`) with a local checkout of `anthropics/rattle` at `../rattle/rattle` (bootstrapped on `x86_64-linux`):

```sh
bazel build //:ratshade          # proved dev build
bazel build //:ratshade_o3       # proved static O3 ELF
bazel test //crates/...          # all 5 proved test suites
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
- [ ] **Phase 3 (Follow-up)**: Formal AnTT proof of `shader_dsl` AST≡VM equivalence, Agent Skill / MCP wrapper, published GitHub Release binary.
- [ ] **v0.2**: GLB support, texture sampling, screen-space AO.

---

## License

MIT License. See [`LICENSE`](LICENSE).
