---
name: ratshade
description: Headless, zero-dependency 3D mesh diagnostic renderer, topology gate, visual A/B diff tool, and batch processor for .obj, .ply, .stl, .glb, .gltf, and .blend assets.
---

# ratshade Skill

Use `ratshade` whenever you need fast, deterministic, headless inspection, rendering, quality gating, or comparison of 3D assets without installing Blender, Mesa, or GPU drivers.

Supported input formats: `.obj`, `.ply`, `.stl`, `.glb`, `.gltf`, and `.blend` (uncompressed, Gzip, or Zstd).

## When to Use

- Visual QA of generated or modified 3D meshes and Blender scenes (single view or 4-view contact sheets)
- Fast geometry/UV/material/texture diagnostics (`--stats-only --stats-json -`) before committing or shipping assets
- CI quality gates that fail on non-manifold geometry, open boundaries, degenerate triangles, flipped winding/normals, missing UVs, missing textures, or excessive island/poly counts (`--fail-on`)
- Pixel-aligned visual and geometric regression diffs between two mesh revisions (`ratshade diff`)
- Batch rendering and gating across multiple assets in one manifest (`--batch`)

## Key CLI Commands

### Render

```sh
# Defaults: --shader pbr for .glb/.gltf/.blend (plus --up z for .blend), clay otherwise
ratshade scene.blend --out pbr.png
ratshade scene.blend --use-blend-camera --size 1600x1200 --ssaa 2 --out cam.png
ratshade model.glb --views 4 --size 1200x1200 --ssaa 2 --out sheet.png
ratshade mesh.obj --shader wireframe --bg light --param wire_color=#c82828 --param wire_width=1.8 --stats-json stats.json --out wire.png
ratshade scene.blend --bg studio --light-dir -0.65,0.75,0.55 --exposure 1.25 --out relit.png
ratshade --list-params -s wireframe
```

Useful render flags: `--out <path|->`, `--shader <preset|file.rsl>`, `--size <WxH>`, `--views <1|4>`, `--up <y|z|x|-y|-z|-x>`, `--ssaa <1|2>`, `--yaw <deg>`, `--pitch <deg>`, `--fov <1..179>`, `--use-blend-camera`, `--ssao <0..1>`, `--no-ssao`, `--bg <color|preset>`, `--bg-gradient <top>:<bottom>`, `--light-dir <x,y,z>`, `--ambient <f32>`, `--exposure <f32>`, `--param <key=val>` (repeatable; takes precedence over lighting shortcuts), `--list-params`, `--version`, `--threads <N>` (`0` = auto).

Backdrop presets for `--bg`: `dark` (`#181a20`), `light` (`#f2f4f8`), `white` (`#ffffff`), `black` (`#000000`), `gray` (`#808080`), `studio` (vertical gradient `#2b313d` -> `#12151b`). Solid colors also accept `#RRGGBB`, `#RGB`, and `R,G,B` (`0..=255`). `--bg-gradient <top>:<bottom>` accepts solid colors on both sides (not `studio`).

### Inspect & Quality Gates

```sh
# Print full JSON diagnostics to stdout without rendering pixels
ratshade model.glb --stats-only --stats-json -

# Enforce CI quality gates (comma-separated or repeatable --fail-on)
ratshade asset.obj --stats-only --stats-json - \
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
  --size 1200x400 --ssaa 2 \
  --out diff.png --diff-json diff.json \
  --fail-on-diff 0.01
```

Use `--diff-json -` to stream diff metrics JSON to stdout.

### Batch Processing

```sh
ratshade --batch manifest.json --threads 0
```

Manifest accepts either a top-level array `[...]` of job objects or `{ "defaults": { ... }, "jobs": [ ... ] }`:

```json
{
  "defaults": { "size": "640x480", "shader": "clay", "bg": "studio", "params": { "exposure": 1.1 } },
  "jobs": [
    { "id": "render_a", "input": "a.obj", "out": "a.png", "fail_on": "non-manifold,degenerate" },
    { "id": "render_b", "input": "b.obj", "out": "b.png", "shader": "wireframe", "bg": "light", "params": { "wire_color": "#c82828", "wire_width": 1.8 } },
    { "id": "check_c", "input": "c.glb", "stats_only": true, "fail_on": "missing-textures" }
  ]
}
```

Outputs one compact JSONL line per job (`id`, `index`, `status`, `input`, `out`, `vertices`, `triangles`, `png_bytes`, `violations`, `error`) followed by a final summary line (`summary: true`, `total`, `ok`, `gate_failed`, `error`).

## Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | Success (all requested checks/gates passed) |
| `1` | Error (bad arguments, unreadable/invalid input, shader/IO error, or >=1 batch `error`) |
| `2` | Quality or diff gate failed (diagnostics/diff/batch output is valid; treat as structured failure data, not a crash) |

## Built-in Shader Presets

| Preset | Description | Notes |
| --- | --- | --- |
| `clay` | Studio three-point clay shading | Default for `.obj`, `.ply`, `.stl`; default SSAO `0.35` |
| `wireframe` | Clay shading with anti-aliased barycentric wireframe overlay | Best for topology and triangle density inspection |
| `backface` | Winding orientation check (front blue, back red) | Spots inverted faces and open interiors |
| `normal` | World/shading normal mapped to RGB | Spots shading discontinuities and flipped normals |
| `uv_checker` | 16x16 UV checkerboard with out-of-`[0,1]` orange highlight | Spots stretched, missing, or out-of-range UVs |
| `depth` | Normalized linear depth (near bright, far dark) with subtle wireframe | Useful for occlusion and silhouette checks |
| `pbr` | Cook-Torrance GGX PBR with studio lighting and ACES tone mapping | Default for `.glb`, `.gltf`, `.blend`; default SSAO `0.35` |
| `albedo` | Unlit sRGB `baseColor` inspection | Isolates texture colors from lighting |

Pass a `.rsl` file path to `--shader` to run a custom Shader DSL v0.2 script. Use `--list-params -s <preset|file.rsl>` to inspect declared `param` names and types (`f32`, `vec2`, `vec3`, `vec4`, `bool`).

## MCP Integration

For tool-calling agents, see `integrations/mcp/ratshade_mcp.py` (tools: `ratshade_render`, `ratshade_inspect`, `ratshade_diff`, `ratshade_batch`, `ratshade_list_params`). Configure `RATSHADE_BIN` if `ratshade` is not on `PATH` or at `bazel-bin/crates/cli/ratshade_o3`.
