# ratshade MCP Server

Zero-dependency stdio JSON-RPC 2.0 [MCP](https://modelcontextprotocol.io/) server (`v1.1.0`) wrapping `ratshade`. Uses Python 3 standard library only.

## Requirements

- Python 3.8+
- A compiled `ratshade` executable (Linux `x86_64` static binary or local Bazel build)

## Binary Resolution & Persistent Daemon

`ratshade_mcp.py` resolves the `ratshade` binary in order:

1. `RATSHADE_BIN` environment variable (must point to an executable file; fails immediately if invalid)
2. `ratshade` on `PATH`
3. `<repo_root>/bazel-bin/crates/cli/ratshade_o3`
4. Cached / auto-downloaded release binary under `${XDG_CACHE_HOME:-~/.cache}/ratshade/v1.1.0/ratshade` (on `x86_64` Linux only, SHA-256 verified against `SHA256SUMS.txt`)

Optional environment variables:

- `RATSHADE_TIMEOUT_SEC`: per-request timeout in seconds (default: `300`)
- `RATSHADE_AUTO_DOWNLOAD`: set to `0` to disable automatic GitHub Release download (default: `1`)
- `RATSHADE_RELEASE_BASE_URL`: override release download base URL (useful for mirrors/tests)

For `ratshade_render`, `ratshade_inspect`, `ratshade_list_objects`, `ratshade_diff`, and `ratshade_list_params`, the server lazily spawns a single thread-safe persistent `<ratshade> --serve-jsonl` daemon:

- Reuses the same worker process across calls (reported in JSON payloads as `worker_pid`).
- Sends one JSONL request per line and reads one JSONL response line with continuous stderr draining.
- Automatically restarts once and retries on mid-session EOF, broken pipe, or crash.
- Cleanly falls back to one-shot CLI subprocesses (`worker_pid: null`) if the target binary rejects or does not implement `--serve-jsonl`.
- Shuts down cleanly via `{"action": "quit"}` on exit.

`ratshade_batch` runs `ratshade --batch <manifest.json> [--threads N] [--jobs M]` via subprocess.

## Supported Formats & Shaders (v1.1.0)

- **Meshes**: `.obj`, `.ply`, `.stl`, `.glb`, `.gltf`, `.blend`, **Binary FBX 7.1–7.7 (`.fbx`)**
- **Textures**: PNG, JPEG (`SOF0`/`SOF2`), BMP, TGA, **Radiance `.hdr` (RGBE)**
- **11 Shader DSL v0.2 presets**: `clay`, `wireframe`, `backface`, `normal`, `uv_checker`, `depth`, `pbr`, `albedo`, `material_id`, `island_id`, `uv_layout` (or path to a custom `.rsl` file)

## Exposed Tools

| Tool | Purpose | Key Arguments |
| --- | --- | --- |
| `ratshade_render` | Render a mesh/scene to RGB8 or transparent RGBA8 PNG and return topology diagnostics (+ optional base64 PNG) | `input` (req), `out`, `shader`, `size`, `views` (`1`\|`4`\|`6`\|`"uv"`), `turntable` (`2..=16`, exclusive with `views`), `ortho`, `camera` (`"ex,ey,ez:tx,ty,tz[:ux,uy,uz]"`), `only_object`, `up`, `ssaa` (`1`\|`2`), `yaw`, `pitch`, `fov`, `use_blend_camera`, `ssao`, `no_ssao`, `bg` (incl. `"transparent"`), `bg_gradient`, `light_dir`, `ambient`, `exposure`, `params`, `fail_on`, `threads`, `return_image` (default `true`) |
| `ratshade_inspect` | Inspect geometry, winding, UVs, materials, and texture references without rasterizing pixels | `input` (req), `only_object`, `up`, `fail_on`, `threads` |
| `ratshade_list_objects` | List object/group names and triangle counts (empty array for `.ply`/`.stl`) | `input` (req), `threads` |
| `ratshade_diff` | Render pixel-aligned `A \| B \| heatmap` triptych and return RGB/depth/silhouette diff metrics (+ optional base64 PNG). Rejects `bg: "transparent"`, `camera`, and multi-view layouts. | `mesh_a` (req), `mesh_b` (req), `out`, `shader`, `size`, `up`, `ssaa`, `yaw`, `pitch`, `fov`, `ortho`, `ssao`, `no_ssao`, `bg` (non-transparent), `bg_gradient`, `light_dir`, `ambient`, `exposure`, `params`, `fail_on_diff`, `threads`, `return_image` (default `true`) |
| `ratshade_batch` | Run `--batch <manifest.json>` and return parsed JSONL `records` and `summary` (supports v1.1 backdrop, lighting, `params` merging, `ortho`, `camera`, `views`, `turntable`, `only_object`) | `jobs` (req array), `defaults`, `threads`, `parallel_jobs` (`1..=64`, mapped to CLI `--jobs`) |
| `ratshade_list_params` | List declared Shader DSL v0.2 parameters | `shader` (optional; defaults to `clay`) |

Note on `ratshade_batch`: `jobs` remains the required array of job objects for backward compatibility, and `parallel_jobs` (`1..=64`) forwards to CLI `--jobs`.

Parameter override notes:

- `bg`: `#RRGGBB`, `#RGB`, `R,G,B` (`0..=255`), or preset (`dark`, `light`, `white`, `black`, `gray`, `studio`, `transparent`). `transparent` emits an RGBA8 PNG (`color_type = 6`) and cannot be combined with `bg_gradient` or `ratshade_diff`.
- `bg_gradient`: `<top>:<bottom>` using solid color syntax (no `studio` or `transparent` inside either stop).
- `light_dir` (`"x,y,z"`), `ambient` (number), and `exposure` (number) map to shader `key_dir`, `ambient`, and `exposure` params. (Note: `material_id` and `island_id` declare `light_dir` instead of `key_dir`.)
- `params`: object mapping parameter names to string, number, or boolean values; takes precedence over lighting shortcuts.

Exit code handling:

- `0` (pass) and `2` (CI quality/diff gate failed) return `isError: false` so agents receive structured diagnostics, violations, and rendered images directly.
- `1` (runtime/parse error), missing binary, or launch failure return `isError: true`.

## MCP Client Configuration

Run directly with `uvx` (zero PyPI dependencies; auto-downloads and SHA-256-verifies `ratshade-linux-x86_64` on `x86_64` Linux):

```json
{
  "mcpServers": {
    "ratshade": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/ay27/ratshade.git#subdirectory=integrations/mcp",
        "ratshade-mcp"
      ]
    }
  }
}
```

Or run the script directly with an explicit binary:

```json
{
  "mcpServers": {
    "ratshade": {
      "command": "python3",
      "args": ["/path/to/ratshade/integrations/mcp/ratshade_mcp.py"],
      "env": {
        "RATSHADE_BIN": "/path/to/ratshade"
      }
    }
  }
}
```

## Testing

Stub mode (runs locally without Bazel or a Linux binary; tests persistent worker reuse, crash auto-restart, and legacy CLI fallback):

```sh
python3 integrations/mcp/test_mcp.py
```

Live end-to-end mode against a real `ratshade` binary:

```sh
python3 integrations/mcp/test_mcp.py --ratshade-bin bazel-bin/crates/cli/ratshade_o3
```
