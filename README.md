# ratshade

**A zero-dependency, formally verified Linux 3D engineering diagnostic mesh renderer & provably terminating Shader DSL, written in [Rattle](https://github.com/anthropics/rattle).**

`ratshade` targets headless servers, CI asset pipelines, and AI coding agents that need fast, deterministic, crash-free diagnostic renders of `.obj` and `.ply` meshes (clay, wireframe, backface winding, normals, UV checkerboard, linear depth) without installing Blender, Mesa, or GPU drivers.

> Status: **v0.1 scaffold / in development** (Phase 0: Rattle toolchain bootstrap & repository layout).
> License: MIT.

---

## Goals

- **Zero runtime dependencies**: Single static `x86_64-linux` ELF built with Rattle's verified O3 backend.
- **Fast headless diagnostics**: Multithreaded 32x32 CPU tile rasterizer with auto-framing, 4-view contact sheets, pure Rattle PNG output, and JSON topology stats.
- **Provably terminating Shader DSL (`.rsl`)**: A pure, loop-free fragment expression language compiled to a strictly-forward flat register bytecode VM with zero FFI / no runtime `mmap`.
- **Machine-checked guarantees (AnTT)**: Designed around 4 concrete proof obligations verified by Rattle's proof stack.

---

## Architecture

| Crate | Purpose | Planned Proof Obligation |
|---|---|---|
| `crates/mesh_io` | OBJ & PLY (ASCII + Binary LE) parser and topology statistics | `#[total]` on arbitrary bytes; no OOB/UB; every face index `< vertices.len()` |
| `crates/shader_dsl` | `.rsl` lexer, parser, type checker, reference AST evaluator, flat bytecode VM | Termination (`<= code.len()` steps), in-bounds register access, clamped finite RGB, and `eval_vm(compile(ast), ctx) ≡ eval_ast(ast, ctx)` |
| `crates/rasterizer` | Auto-framing camera, 32x32 tile rasterizer, Z-buffer, barycentric wireframe | Every framebuffer write satisfies `x < width ∧ y < height` |
| `crates/png_out` | Pure Rattle PNG encoder (stored DEFLATE + CRC32 + Adler32) | Well-formed header/chunk bounds with no OOB writes |
| `crates/cli` | CLI driver (`#![dialect(Rust)]`), presets, multi-view sheets, `--stats-json` | Thin driver calling the verified library crates |

---

## Shader DSL (`.rsl`) Preview

See [`docs/SHADER_DSL.md`](docs/SHADER_DSL.md) for the full v0.1 specification and [`shaders/`](shaders/) for all 6 built-in presets.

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

## Planned CLI Usage

```sh
ratshade input.obj --shader clay --out clay.png
ratshade input.ply --shader shaders/backface.rsl --views 4 --size 1024x1024 --out sheet.png
ratshade input.obj --shader wireframe --stats-json stats.json --out wire.png
```

---

## Building

`ratshade` uses Bazel (`9.3.1`) with a local checkout of `anthropics/rattle` at `../rattle/rattle` (bootstrapped on `x86_64-linux`):

```sh
bazel build //:ratshade          # dev build
bazel build //:ratshade_o3       # O3 build
```

---

## Synthetic Mesh Generator

Generate deterministic test and benchmark meshes (plus malformed adversarial inputs) with Python 3 stdlib only:

```sh
python3 bench/gen_mesh.py --shape torus --format obj --triangles 100000 --out bench/fixtures/torus_100k.obj
python3 bench/gen_mesh.py --shape icosphere --format ply-bin --triangles 50000 --out bench/fixtures/sphere_50k.ply
python3 bench/gen_mesh.py --malformed --out bench/fixtures/bad.obj
```

---

## Roadmap

- [x] **Phase 0**: Repository scaffold, `.rsl` v0.1 spec, 6 diagnostic shader presets, synthetic benchmark generator, Rattle source bootstrap.
- [ ] **Phase 1**: End-to-end `--unproved` pipeline (`mesh_io` -> `shader_dsl` -> `rasterizer` -> `png_out` -> `cli`) producing PNGs and topology JSON.
- [ ] **Phase 2**: Incremental AnTT proofs for `shader_dsl`, `mesh_io`, `png_out`, and `rasterizer`, compiled with `proved` + `o3 = True`.
- [ ] **Phase 3**: Benchmarks vs Blender headless / `tobj`, 6-shader visual showcase, Agent Skill / MCP wrapper, static Linux release binary.
- [ ] **v0.2**: GLB support, texture sampling, screen-space AO, multi-view presets.

---

## License

MIT License. See [`LICENSE`](LICENSE).
