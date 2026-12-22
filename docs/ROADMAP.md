# ratshade Roadmap

**Vision:** A zero-dependency, formally verified (AnTT), deterministic `x86_64-linux` 3D engineering diagnostic mesh renderer and provably terminating Shader DSL (`.rsl`) for headless servers, CI pipelines, and AI coding agents — no Blender, Mesa, glibc, or GPU drivers required.

---

## Completed Milestones

### v0.1 — Core Pipeline, AnTT Proofs & Benchmarks
- Pure-Rattle end-to-end pipeline: `mesh_io` (OBJ, PLY ASCII + Binary LE) → `shader_dsl` (`.rsl` lexer, parser, typechecker, reference AST evaluator, flat register VM) → `rasterizer` (32×32 multithreaded tile rasterizer, Z-buffer, barycentric wireframe) → `png_out` (stored DEFLATE PNG encoder) → `cli`.
- Full AnTT theorem checking and typing (`proved = True`) across all 5 initial crates (`457,488` B static `ratshade_o3` ELF).
- Complex public 3D model benchmarks vs headless Blender 3.6.23 Cycles CPU (`bench/fetch_models.sh`, `bench/blender_render.py`, `bench/bench_compare.py`).
- Camera-relative lighting (`view_normal` / `view_face_normal`) across all lit presets and `--up <axis>` override.

### v0.2 — glTF 2.0 `.glb`, Textures & PBR
- Pure-Rattle `img_dec`: PNG (color types 0/2/3/4/6, bit depths 1/2/4/8/16, `PLTE`+`tRNS`, non-interlaced) and Baseline (`SOF0`) / Progressive (`SOF2`) JPEG decoder with `valid_image` proof.
- glTF 2.0 `.glb` loader with scene/node TRS & matrix hierarchies, interleaved bufferViews, parallel embedded texture decoding (`parse_glb_with_threads`), bilinear sRGB/linear sampling, TBN normal mapping, and `ALPHA_MASK` cutout.
- Tight 8-corner AABB-projected auto-framing, pre-sampled PBR `FragCtx` inputs, and `pbr` / `albedo` presets (`677,832` B proved static ELF, validated on Khronos `BoxTextured`, `DamagedHelmet`, `Avocado`, and `BoomBox`).

### v0.3.0 — Blender `.blend` (2.8–5.x) & Prebuilt Release
- Pure-Rattle `zstd_dec` (RFC 8878 multi-frame + parallel seekable Zstd) and Gzip/CRC32 decompression in `img_dec`.
- Native `.blend` loader covering Blender 2.8–3.6, 4.5, and 5.x (`LargeBHead8`, `AttributeStorage` with scoped `DATA` pointer lookup, `CustomData`, legacy `MVert`/`MPoly`, `obmat` & recursive TRS/`parentinv`).
- Principled BSDF, `Emission`, `MixShader`, `ShaderNodeGroup` (`NT\0\0`), `VectorMath`, `CombineColor`, `SeparateColor`/`SeparateRGB`, `NormalMap`, `Mix`/`MixRGB`, and glTF `Occlusion` node graphs (including RG-Normal + B-Roughness packed maps), packed + unpacked external (`//...`) textures, and automatic `--up z --shader pbr`.
- Published GitHub Release `v0.3.0`: **926.4 KiB (948,592 B)** static-PIE `x86_64-linux` ELF with zero `DT_NEEDED` (**1,523× smaller** than headless Blender 3.6.23).

### v0.4.0 — Output Compression, Rendering Quality & Format Polish
- **PNG output compression (`crates/png_out`)**:
  - Adaptive PNG scanline filtering (`None` / `Sub` / `Up` / `Paeth`, `bpp = 3`) choosing minimum sum-of-absolute-differences per row.
  - LZ77 (32 KiB hash table, bounded chain) + Fixed-Huffman DEFLATE (`BFINAL=1`, `BTYPE=01`) with automatic fallback to stored DEFLATE when smaller.
  - Verified `#[total]` and `is_png_header` AnTT proofs; `DamagedHelmet` `1600×1200 --ssaa 2` shrinks from ~5.5 MiB to **596.8 KiB (611,078 B, ~9.4× smaller)**.
- **Rendering quality upgrades (`crates/rasterizer`, `crates/cli`)**:
  - `ALPHA_BLEND` back-to-front depth-sorted transparency pass (iterative bottom-up merge sort per tile bin, linear-space alpha blending without Z-buffer writes).
  - Lightweight full-frame depth-buffer SSAO (`--ssao <0..1>` / `--no-ssao`), subtly enabled by default (`0.35`) on lit presets (`clay`, `pbr`) and disabled on diagnostic presets (`albedo`, `normal`, `depth`, `uv_checker`, `backface`, `wireframe`).
- **Image format expansion (`crates/img_dec`)**:
  - Pure-Rattle TGA decoder (uncompressed + RLE, 8/15/16/24/32-bit, color map, orientation flags).
  - Pure-Rattle BMP decoder (24/32-bit, 8-bit paletted, `BI_BITFIELDS` 16/32-bit, bottom-up/top-down).
  - Both prove `valid_image` (`pixels.len() ≡ width * height * 4`, dimensions `≤ 16384`).
- **Mesh format & `.blend` enhancements (`crates/mesh_io`, `crates/cli`)**:
  - `.stl` Binary + ASCII loader (`#[total]` + `valid_mesh`), distinguishing binary files whose 80-byte header begins with `solid `.
  - Unpacked `.gltf` loader with multiple `buffers[]`, external relative `.bin` files, `data:...;base64,` URIs, and external relative texture files (parallel decode).
  - `.blend` `--use-blend-camera` (`Scene.camera` active camera transform, sensor fit, FOV, clipping planes), Collection Instance (`dup_group` + `dupli_ofs`), and common shader nodes (`ShaderNodeMapping`, `ShaderNodeHueSaturation`, `ShaderNodeBrightContrast`, `ShaderNodeValToRGB`).
- **Verification**: All 7 crates `proved = True`, 62/62 tests passing, `ratshade_o3` = `1,120,304` B (1.07 MiB) static-PIE ELF with zero `DT_NEEDED`.

### v0.5.0 — CI Quality Gate, Visual Diff & AI Agent Integration
- **Enhanced `--stats-json` & CI gate (`crates/mesh_io`, `crates/cli`)**:
  - Added `MeshDiagnostics` & `compute_diagnostics`: connected components/islands (iterative DSU), flipped-winding edges, inverted-normal triangles, UV bounds/missing ratio/out-of-unit-box, and material/texture inventory including missing texture refs (with `0x0` placeholders for unresolved `.blend` / unpacked `.gltf` textures).
  - Added `--stats-only`, `--stats-json -` (stdout), and repeatable `--fail-on` rules returning exit code `2` on violations (`0` ok, `1` error).
- **Visual mesh diffing (`crates/rasterizer`, `crates/cli`)**:
  - Added `render_diff` and `ratshade diff <a> <b> --out diff.png --diff-json <path|-> --fail-on-diff <0..1>` rendering a pixel-locked `[Model A | Model B | Delta Heatmap]` triptych (cyan removed, magenta added, blue→yellow→red depth/RGB delta ramp, dimmed ghost on unchanged geometry).
- **Batch mode (`crates/cli`)**:
  - Exported `mesh_io::parse_json` and added `--batch <manifest.json>` single-process runner supporting array or `{defaults, jobs}` manifests and flushed JSONL progress + summary output.
- **AI Agent / MCP wrapper (`integrations/`)**:
  - Zero-dependency pure Python 3 stdio MCP server ([`integrations/mcp/README.md`](../integrations/mcp/README.md)) exposing `ratshade_render`, `ratshade_inspect`, `ratshade_diff`, and `ratshade_batch`, plus standalone Agent Skill ([`integrations/skill/SKILL.md`](../integrations/skill/SKILL.md)) and live test suite `integrations/mcp/test_mcp.py`.
- **Verification**: All 7 crates `proved = True`, 73/73 unit tests + 8/8 live MCP tests passing, `ratshade_o3` = `1,263,120` B (1.20 MiB) static-PIE ELF with zero `DT_NEEDED`.

### v0.6.0 — AnTT Formal Verification Showcase & Standalone Rattle Crates
- **Formal AnTT proof of `shader_dsl` AST≡VM equivalence (`crates/shader_dsl`)**:
  - Added `Instr::ToBool(dst, src)` for exact `&&`/`||` boolean normalization independent of expression typing.
  - Strengthened `valid_typed_ast` with strict topological DAG ordering (`child < idx`) and proved `#[total]` on `eval_node`, `eval_ast`, `compile_into`, `compile`, `eval_vm`, and `eval_ast_vm_equiv`.
  - Tied all pure helpers in `src/types.rt` to deterministic AnTT twins (`specs/Primitives.antt`) using `RattleIeee`, `F64.Plain`, and `Power.powf`, and proved compositional `ExecSegment` compiler correctness (`proofs/Equiv.antt`) establishing `denote_vm (compile ast) ctx ≡ denote_ast ast ctx` for every `valid_typed_ast` and `FragCtx` with zero axioms.
- **Total mesh statistics & diagnostics (`crates/mesh_io`)**:
  - Replaced `sort_unstable_by` in `compute_stats` and `compute_diagnostics` with `#[total]` iterative bottom-up merge sorts (`sort_edges`, `sort_dir_edges`), marked all 19 functions in `stats.rt` as `#[total]`, added termination measures in `proofs/Invariants.antt`, and added boundary-size regression tests (`0, 1, 2, 3, 7, 8, 9, 1000`).
- **Standalone crate documentation & reproducible benchmarks**:
  - Added standalone READMEs with API references, explicit limits, AnTT guarantees, and measured benchmarks for [`crates/zstd_dec`](../crates/zstd_dec/README.md) (up to **1,446.3 MiB/s**), [`crates/img_dec`](../crates/img_dec/README.md) (up to **954.8 MiB/s** BMP / **264.1 MiB/s** real PNG / **55.5 MiB/s** `SOF0` JPEG / **29.4 MiB/s** `SOF2` JPEG), and [`crates/png_out`](../crates/png_out/README.md) (**31.8–37.0 MiB/s** compressed, **22.3 MiB/s** stored fallback).
  - Added proved static O3 benchmark binary `//bench:crate_bench` (`426,048` B, zero `DT_NEEDED`) and Python 3 stdlib runner `bench/bench_crates.py`.
- **Verification**: All 7 crates + `crate_bench` `proved = True` (0 axioms, 0 `unproved`, 0 `proved = False`), 77/77 unit tests + 8/8 live MCP tests passing, `ratshade_o3` = `1,258,552` B (1.20 MiB) static-PIE ELF with zero `DT_NEEDED`.

### v1.0 (Completed locally, verified — `x86_64-linux`) — Shader DSL v0.2, Lighting/Background & Installer
- **Shader DSL v0.2 (`crates/shader_dsl`, `shaders/`, `docs/SHADER_DSL.md`)**:
  - Added `param <name>: <f32|vec2|vec3|vec4|bool> = <expr>;` declarations, `CompileError::ParamError`, `ParamSpec`, `ParamBinding`, `list_params`, `inspect_params`, `typecheck_with_params`, `parse_and_typecheck_with_params`, and `parse_and_compile_with_params`.
  - Lowered parameters during typechecking to leading `TypedKind::Let` bindings preserving `valid_typed_ast`, keeping the entire zero-axiom AnTT AST≡VM equivalence proof intact with zero changes to `bytecode.rt`, `eval_ast.rt`, `eval_vm.rt`, `specs/`, or `proofs/Equiv.antt`.
  - Upgraded all 8 built-in presets (`clay`, `pbr`, `wireframe`, `backface`, `normal`, `uv_checker`, `depth`, `albedo`) to v0.2 with bit-identical defaults to v0.1.
- **Configurable backdrops (`crates/rasterizer`)**:
  - Added `bg_bottom_{r,g,b}`, `set_solid_bg`, `set_gradient_bg`, and `fill_framebuffer_gradient` (`valid_fb` proved) supporting solid and vertical gradient backdrops across single-view, 4-view (per-quadrant), `ALPHA_BLEND`, and `render_diff`.
- **CLI controls & batch support (`crates/cli`)**:
  - Added `-V`/`--version` (`ratshade 1.0.0`), `--list-params`, repeatable `--param <key=val>` (all 5 types + `#RRGGBB`/`#RGB` `vec3` + `bool` variants), `--bg` (`dark`/`light`/`white`/`black`/`gray`/`studio` or RGB/hex), `--bg-gradient <top>:<bottom>`, `--light-dir`, `--ambient`, `--exposure`, and `--batch` JSON support with `params` merging over `defaults.params`.
- **Installer & MCP v1.0 (`install.sh`, `integrations/`)**:
  - Added POSIX `install.sh` (`--version`, `--dir`, `--repo`, `--help`, SHA-256 verification, clear unsupported-platform message).
  - Upgraded MCP server (`SERVER_VERSION = "1.0.0"`), tests, README, and Agent Skill with `bg`/`bg_gradient`/`light_dir`/`ambient`/`exposure`/`params` and `ratshade_list_params`.
- **High-res decoding, warnings & CLI memory/speed polish (`crates/img_dec`, `crates/mesh_io`, `crates/cli`)**:
  - Raised `MAX_IMAGE_DIM` from `8192` to `16384` and JPEG `MAX_TOTAL_COEFFS` from `64M` to `512M` (AnTT `valid_image` updated to `≤ 16384`).
  - Added explicit `stderr` warnings with image labels and `DecodeError` reasons when `.blend`/`.gltf` texture loading or decoding fails.
  - Scoped early release of raw `mesh_bytes` and added a lightweight `compute_bbox_stats` path skipping full topology diagnostics when `--stats-only`, `--stats-json`, and `--fail-on` are unused.
- **Verification**: All 7 crates + `crate_bench` `proved = True` (0 axioms, 0 `unproved`, 0 `proved = False`), 89/89 unit tests + 9/9 live MCP tests passing, `ratshade_o3` = `1,404,928` B (1.34 MiB) static-PIE ELF with zero `DT_NEEDED`, 3 showcase renders visually verified.

---

## Future / Upstream-Tracked

### Multi-Platform Binaries (deferred pending upstream Rattle targets)
- `aarch64-linux` and Apple Silicon macOS release binaries once upstream Rattle supports those targets.
