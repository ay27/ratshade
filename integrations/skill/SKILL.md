---
name: ratshade
description: Headless, zero-dependency 3D mesh diagnostic renderer, topology gate, visual A/B diff tool, batch processor, and persistent JSONL daemon for .obj, .ply, .stl, .glb, .gltf, .blend, and Binary FBX 7.1-7.7 (.fbx) assets.
---

# ratshade Skill

Use `ratshade` (`v1.1.0`) whenever you need fast, deterministic, headless inspection, rendering, quality gating, or comparison of 3D assets without installing Blender, Mesa, or GPU drivers.

Supported input formats: `.obj`, `.ply`, `.stl`, `.glb`, `.gltf`, `.blend` (uncompressed, Gzip, or seekable Zstd), and **Binary FBX 7.1–7.7 (`.fbx`)**. Supported texture formats: PNG, JPEG (`SOF0`/`SOF2`), BMP, TGA, and **Radiance `.hdr` (RGBE)**.

## When to Use

- Visual QA of generated or modified 3D meshes and scenes (single view, 4-view, 6-view, turntable grid, or 2D UV atlas)
- Transparent RGBA8 cutouts (`--bg transparent`, PNG `color_type = 6`) for compositing and docs
- Orthographic technical views (`--ortho`) and explicit camera poses (`--camera`)
- Per-object inspection and isolation in multi-object `.obj`, `.glb`/`.gltf`, `.blend`, and `.fbx` scenes (`--list-objects`, `--only-object`)
- Fast geometry/UV/material/texture diagnostics (`--stats-only --stats-json -`) before committing or shipping assets
- CI quality gates that fail on non-manifold geometry, open boundaries, degenerate triangles, flipped winding/normals, missing UVs, missing textures, or excessive island/poly counts (`--fail-on`)
- Pixel-aligned visual and geometric regression diffs between two mesh revisions (`ratshade diff`)
- Cross-job parallel batch processing (`--batch manifest.json --jobs N`) or persistent daemon integration (`--serve-jsonl`)

## Key CLI Commands

### Render

```sh
# Defaults: --shader pbr for .glb/.gltf/.blend (plus --up z for .blend), clay otherwise (incl. .fbx)
ratshade scene.blend --out pbr.png
ratshade asset.fbx --bg transparent --ortho --size 1024x768 --out cutout.png
ratshade model.glb --views 6 --size 1200x800 --ssaa 2 --out six.png
ratshade model.glb --turntable 8 --size 1200x800 --out turn.png
ratshade model.glb -s uv_layout --size 1024x1024 --out uv.png   # auto-selects --views uv
ratshade model.obj --camera 2.5,2.0,2.5:0,0.5,0:0,1,0 --ortho --out cam.png
ratshade scene.obj --list-objects --stats-json -
ratshade scene.obj --only-object wheel -s island_id --out wheel_islands.png
ratshade mesh.obj --shader wireframe --bg light --param wire_color=#c82828 --param wire_width=1.8 --stats-json stats.json --out wire.png
ratshade scene.blend --bg studio --light-dir -0.65,0.75,0.55 --exposure 1.25 --out relit.png
ratshade --list-params -s wireframe
```

Useful render flags: `--out <path|->`, `--shader <preset|file.rsl>`, `--size <WxH>`, `--views <1|4|6|uv>`, `--turntable <2..=16>` (exclusive with `--views`), `--ortho`, `--camera <ex,ey,ez:tx,ty,tz[:ux,uy,uz]>` (single view), `--list-objects`, `--only-object <name>`, `--up <y|z|x|-y|-z|-x>`, `--ssaa <1|2>`, `--yaw <deg>`, `--pitch <deg>`, `--fov <1..179>`, `--use-blend-camera`, `--ssao <0..1>`, `--no-ssao`, `--bg <color|preset>`, `--bg-gradient <top>:<bottom>`, `--light-dir <x,y,z>`, `--ambient <f32>`, `--exposure <f32>`, `--param <key=val>` (repeatable; takes precedence over lighting shortcuts), `--list-params`, `--list-presets`, `--version`, `--threads <N>` (`0` = auto).

Backdrop presets for `--bg`: `dark` (`#181a20`), `light` (`#f2f4f8`), `white` (`#ffffff`), `black` (`#000000`), `gray` (`#808080`), `studio` (vertical gradient `#2b313d` -> `#12151b`), and `transparent` (RGBA8 PNG `color_type = 6`; incompatible with `--bg-gradient` and `diff`). Solid colors also accept `#RRGGBB`, `#RGB`, and `R,G,B` (`0..=255`). `--bg-gradient <top>:<bottom>` accepts solid colors on both sides (not `studio` or `transparent`).

### Inspect & Quality Gates

```sh
# Print full JSON diagnostics to stdout without rendering pixels
ratshade model.glb --stats-only --stats-json -

# Filter to a single object before diagnostics/gates
ratshade scene.fbx --only-object body --stats-only --stats-json - \
  --fail-on non-manifold,boundary,degenerate,flipped-normals,missing-uvs,max-islands=1

ratshade scene.gltf --stats-only --stats-json - \
  --fail-on missing-textures,max-tris=100000
```

Supported `--fail-on` rules:

- `non-manifold` (`non_manifold`) — fail if `non_manifold_edges > 0`
- `boundary` (`open-edges`, `non-watertight`) — fail if `boundary_edges > 0`
- `degenerate` — fail if `degenerate_triangles > 0`
- `flipped-normals` (`flipped-winding`) — fail if `flipped_winding_edges > 0` or `inverted_normal_triangles > 0`
- `missing-uvs` or `missing-uvs=<ratio>` — fail if missing UV triangle ratio exceeds threshold (`0.0` default)
- `missing-textures` — fail if `missing_texture_refs > 0`
- `max-tris=<N>` — fail if `triangle_count > N`
- `max-verts=<N>` — fail if `vertex_count > N`
- `max-islands=<N>` (`max-components=<N>`) — fail if `connected_components > N`

### Visual & Depth Diff

```sh
# Produces [A | B | heatmap] triptych: added=magenta, removed=cyan, surface/depth delta=blue->yellow->red
ratshade diff v1.obj v2.obj \
  --size 1200x400 --ssaa 2 --ortho \
  --out diff.png --diff-json diff.json \
  --fail-on-diff 0.01
```

Use `--diff-json -` to stream diff metrics JSON to stdout. `diff` does not support `--bg transparent`, explicit `--camera`, or multi-view layouts.

### Batch Processing & Persistent Daemon

```sh
ratshade --batch manifest.json --threads 0 --jobs 4
ratshade --serve-jsonl --threads 0
```

Manifest accepts either a top-level array `[...]` of job objects or `{ "defaults": { ... }, "jobs": [ ... ] }`. Both `defaults` and per-job entries support `bg` (incl. `"transparent"`), `bg_gradient`, `light_dir`, `ambient`, `exposure`, `params` (merged over `defaults.params`), `ortho`, `camera`, `views` (`1|4|6|"1"|"4"|"6"|"uv"`), `turntable` (`2..=16`), and `only_object`.

`--jobs <1..=64>` executes batch jobs concurrently while flushing JSONL records strictly in input order (`id`, `index`, `status`, `input`, `out`, `vertices`, `triangles`, `png_bytes`, `violations`, `error`), ending with a final summary line (`summary: true`, `total`, `ok`, `gate_failed`, `error`).

`--serve-jsonl` reads one JSON request per line from `stdin` and writes one JSON response per line to `stdout` (preserving `"id"` and recovering from bad JSON/missing files/gate failures). Supported actions: `ping`, `quit`, `list_params`, `list_objects`, `stats`/`inspect`, `diff`, and `render` (default).

## Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | Success (all requested checks/gates passed) |
| `1` | Error (bad arguments, unreadable/invalid input, shader/IO error, or >=1 batch `error`) |
| `2` | Quality or diff gate failed (diagnostics/diff/batch output is valid; treat as structured failure data, not a crash) |

## Built-in Shader Presets (11)

| Preset | Description | Notes |
| --- | --- | --- |
| `clay` | Studio three-point clay shading | Default for `.obj`, `.ply`, `.stl`, `.fbx`; default SSAO `0.35` |
| `wireframe` | Clay shading with anti-aliased barycentric wireframe overlay | Best for topology and triangle density inspection |
| `backface` | Winding orientation check (front blue, back red) | Spots inverted faces and open interiors |
| `normal` | World/shading normal mapped to RGB | Spots shading discontinuities and flipped normals |
| `uv_checker` | 16x16 UV checkerboard with out-of-`[0,1]` orange highlight | Spots stretched, missing, or out-of-range UVs |
| `depth` | Normalized linear depth (near bright, far dark) with subtle wireframe | Useful for occlusion and silhouette checks |
| `pbr` | Cook-Torrance GGX PBR with studio lighting and ACES tone mapping | Default for `.glb`, `.gltf`, `.blend`; default SSAO `0.35` |
| `albedo` | Unlit sRGB `baseColor` inspection | Isolates texture colors from lighting |
| `material_id` | Deterministic golden-angle HSV palette per material ID | Params: `light_dir`, `ambient`, `exposure`, `shading` |
| `island_id` | Deterministic golden-angle HSV palette per connected-component island | Lazily computes islands via `compute_triangle_islands` |
| `uv_layout` | 2D UV atlas wireframe with out-of-`[0,1]` highlight | Auto-selects `--views uv`; params: `wire_color`, `wire_width`, `fill_color`, `oob_color` |

Pass a `.rsl` file path to `--shader` to run a custom Shader DSL v0.2 script. Use `--list-params -s <preset|file.rsl>` to inspect declared `param` names and types (`f32`, `vec2`, `vec3`, `vec4`, `bool`).

## MCP Integration

For tool-calling agents, see `integrations/mcp/ratshade_mcp.py` (`v1.1.0`, persistent `--serve-jsonl` daemon with CLI fallback). Exposed tools: `ratshade_render`, `ratshade_inspect`, `ratshade_list_objects`, `ratshade_diff`, `ratshade_batch` (use `parallel_jobs` for `--jobs`), and `ratshade_list_params`. Configure `RATSHADE_BIN` if `ratshade` is not on `PATH` or at `bazel-bin/crates/cli/ratshade_o3`.
