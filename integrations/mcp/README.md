# ratshade MCP Server

Zero-dependency stdio JSON-RPC 2.0 [MCP](https://modelcontextprotocol.io/) server wrapping the `ratshade` CLI. Uses Python 3 standard library only.

## Requirements

- Python 3.8+
- A compiled `ratshade` executable (Linux `x86_64` static binary or local Bazel build)

## Binary Resolution

`ratshade_mcp.py` resolves the `ratshade` binary in order:

1. `RATSHADE_BIN` environment variable (must point to an executable file; fails immediately if invalid)
2. `ratshade` on `PATH`
3. `<repo_root>/bazel-bin/crates/cli/ratshade_o3`

Optional environment variable:

- `RATSHADE_TIMEOUT_SEC`: per-command subprocess timeout in seconds (default: `300`)

## Exposed Tools

| Tool | Purpose | Key Arguments |
| --- | --- | --- |
| `ratshade_render` | Render a mesh/scene to PNG and return topology diagnostics (+ optional base64 PNG) | `input` (req), `out`, `shader`, `size`, `views` (`1`\|`4`), `up`, `ssaa` (`1`\|`2`), `yaw`, `pitch`, `fov`, `use_blend_camera`, `ssao`, `no_ssao`, `fail_on`, `threads`, `return_image` (default `true`) |
| `ratshade_inspect` | Run `--stats-only --stats-json -` without rasterizing pixels | `input` (req), `fail_on`, `threads` |
| `ratshade_diff` | Render pixel-aligned `A \| B \| heatmap` triptych and return RGB/depth/silhouette diff metrics (+ optional base64 PNG) | `mesh_a` (req), `mesh_b` (req), `out`, `shader`, `size`, `up`, `ssaa`, `yaw`, `pitch`, `fov`, `ssao`, `no_ssao`, `fail_on_diff`, `threads`, `return_image` (default `true`) |
| `ratshade_batch` | Run `--batch <manifest.json>` and return parsed JSONL `records` and `summary` | `jobs` (req array), `defaults`, `threads` |

Exit code handling:

- `0` (pass) and `2` (CI quality/diff gate failed) return `isError: false` so agents receive structured diagnostics, violations, and rendered images directly.
- `1` (runtime/parse error), missing binary, or launch failure return `isError: true`.

## MCP Client Configuration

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

Stub mode (runs locally without Bazel or a Linux binary):

```sh
python3 integrations/mcp/test_mcp.py
```

Live end-to-end mode against a real `ratshade` binary:

```sh
python3 integrations/mcp/test_mcp.py --ratshade-bin bazel-bin/crates/cli/ratshade_o3
```
