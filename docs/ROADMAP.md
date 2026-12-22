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

---

## Planned Milestones

### v0.4 (Completed locally, verified) — Output Compression, Rendering Quality & Format Polish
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
  - Both prove `valid_image` (`pixels.len() ≡ width * height * 4`, dimensions `≤ 8192`).
- **Mesh format & `.blend` enhancements (`crates/mesh_io`, `crates/cli`)**:
  - `.stl` Binary + ASCII loader (`#[total]` + `valid_mesh`), distinguishing binary files whose 80-byte header begins with `solid `.
  - Unpacked `.gltf` loader with multiple `buffers[]`, external relative `.bin` files, `data:...;base64,` URIs, and external relative texture files (parallel decode).
  - `.blend` `--use-blend-camera` (`Scene.camera` active camera transform, sensor fit, FOV, clipping planes), Collection Instance (`dup_group` + `dupli_ofs`), and common shader nodes (`ShaderNodeMapping`, `ShaderNodeHueSaturation`, `ShaderNodeBrightContrast`, `ShaderNodeValToRGB`).
- **Verification**: All 7 crates `proved = True`, 62/62 tests passing, `ratshade_o3` = `1,120,304` B (1.07 MiB) static-PIE ELF with zero `DT_NEEDED`.

### v0.5 — CI Quality Gate, Visual Diff & AI Agent Integration
- **Enhanced `--stats-json` & CI gate**: connected components/islands, flipped-normal checks, UV bounds/missing ratio, texture inventory/missing refs, and `--fail-on <rule>` exit codes.
- **Model diffing**: `ratshade diff <a> <b> --out diff.png` with side-by-side comparison and geometry/normal/pixel delta heatmap.
- **Batch mode**: `--batch <manifest.json>` single-process batch rendering with JSONL progress reporting.
- **AI Agent / MCP wrapper**: lightweight MCP Server / Agent Skill wrapper around the static binary.

### v0.6 — AnTT Formal Verification Showcase & Standalone Rattle Crates
- Formal AnTT proof of `shader_dsl` AST≡VM equivalence (`eval_vm (compile e) ctx ≡ eval_ast e ctx`).
- Prove `#[total]` on `mesh_io::compute_stats` (replacing `sort_unstable_by` with iterative bottom-up merge sort).
- Standalone crate documentation and benchmarks for `zstd_dec`, `img_dec`, and `png_out`.

### v1.0 — Multi-Platform & Shader DSL v0.2
- `aarch64-linux` and Apple Silicon macOS release binaries (tracking upstream Rattle targets) plus an install script.
- Shader DSL v0.2 with `--param key=val` runtime uniforms and configurable lighting/background.
