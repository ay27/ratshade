#!/usr/bin/env python3
"""Minimal stdio JSON-RPC 2.0 MCP server for ratshade (Python 3 stdlib only)."""

from __future__ import annotations

import base64
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_NAME = "ratshade-mcp"
SERVER_VERSION = "1.0.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
DEFAULT_TIMEOUT_SEC = 300.0

VALID_UP_AXES = ("y", "z", "x", "-y", "-z", "-x", "+y", "+z", "+x")
VALID_SHADERS_HINT = (
    "Built-in preset (clay, wireframe, backface, normal, uv_checker, depth, "
    "pbr, albedo) or path to a custom .rsl shader file."
)

FAIL_ON_SCHEMA: Dict[str, Any] = {
    "description": (
        "Quality gate rule string (comma-separated) or list of rule strings. "
        "Supported: non-manifold, boundary, degenerate, flipped-normals, "
        "missing-uvs[=ratio], missing-textures, max-tris=N, max-verts=N, "
        "max-islands=N."
    ),
    "oneOf": [
        {"type": "string"},
        {"type": "array", "items": {"type": "string"}},
    ],
}

PARAMS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "description": (
        "Shader DSL v0.2 parameter overrides mapping parameter names to string, "
        "number, or boolean values (forwarded as repeated --param key=val). "
        "Takes precedence over light_dir, ambient, and exposure shortcuts."
    ),
    "additionalProperties": {
        "oneOf": [
            {"type": "string"},
            {"type": "number"},
            {"type": "boolean"},
        ]
    },
}

COMMON_STYLE_PROPERTIES: Dict[str, Any] = {
    "bg": {
        "type": "string",
        "description": (
            "Backdrop color (#RRGGBB, #RGB, or R,G,B in 0..=255) or named preset "
            "(dark, light, white, black, gray, studio)."
        ),
    },
    "bg_gradient": {
        "type": "string",
        "description": (
            "Vertical backdrop gradient as '<top>:<bottom>' using solid color syntax "
            "(do not use 'studio' inside top or bottom)."
        ),
    },
    "light_dir": {
        "type": "string",
        "description": "Key light direction override as 'x,y,z' (maps to shader key_dir param).",
    },
    "ambient": {
        "type": "number",
        "description": "Ambient lighting override (maps to shader ambient param).",
    },
    "exposure": {
        "type": "number",
        "description": "Exposure multiplier override (maps to shader exposure param).",
    },
    "params": PARAMS_SCHEMA,
}

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "ratshade_render",
        "description": (
            "Render a 3D mesh or scene (.obj, .ply, .stl, .glb, .gltf, .blend) "
            "to PNG and collect mesh topology diagnostics and optional CI gate "
            "results. Exit code 2 (gate failure) returns isError=false with "
            "diagnostic violations and the rendered image."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["input"],
            "additionalProperties": False,
            "properties": {
                "input": {
                    "type": "string",
                    "description": "Path to input mesh/scene file.",
                },
                "out": {
                    "type": "string",
                    "description": "Optional output PNG path. Omit to use a temporary file.",
                },
                "shader": {
                    "type": "string",
                    "description": VALID_SHADERS_HINT,
                },
                "size": {
                    "type": "string",
                    "description": "Image dimensions as WxH (1..=8192), e.g. '800x600'.",
                },
                "views": {
                    "type": "integer",
                    "enum": [1, 4],
                    "description": "Single view (1) or 2x2 four-view sheet (4).",
                },
                "up": {
                    "type": "string",
                    "enum": ["y", "z", "x", "-y", "-z", "-x"],
                    "description": "Model up axis override.",
                },
                "ssaa": {
                    "type": "integer",
                    "enum": [1, 2],
                    "description": "Supersampling anti-aliasing factor (1 or 2).",
                },
                "yaw": {
                    "type": "number",
                    "description": "Camera yaw override in degrees.",
                },
                "pitch": {
                    "type": "number",
                    "description": "Camera pitch override in degrees.",
                },
                "fov": {
                    "type": "number",
                    "description": "Vertical field of view in degrees (strictly 1..179).",
                },
                "use_blend_camera": {
                    "type": "boolean",
                    "description": "Use active camera from .blend file (single view).",
                },
                "ssao": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Depth-buffer SSAO strength in [0, 1].",
                },
                "no_ssao": {
                    "type": "boolean",
                    "description": "Disable SSAO.",
                },
                **COMMON_STYLE_PROPERTIES,
                "fail_on": FAIL_ON_SCHEMA,
                "threads": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Worker threads (0 for auto-detect).",
                },
                "return_image": {
                    "type": "boolean",
                    "default": True,
                    "description": "Return rendered PNG inline as base64 image content.",
                },
            },
        },
    },
    {
        "name": "ratshade_inspect",
        "description": (
            "Inspect mesh geometry, winding, UVs, materials, and texture "
            "references without rendering pixels (--stats-only --stats-json -). "
            "Exit code 2 (gate failure) returns isError=false with diagnostics."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["input"],
            "additionalProperties": False,
            "properties": {
                "input": {
                    "type": "string",
                    "description": "Path to input mesh/scene file.",
                },
                "fail_on": FAIL_ON_SCHEMA,
                "threads": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Worker threads (0 for auto-detect).",
                },
            },
        },
    },
    {
        "name": "ratshade_diff",
        "description": (
            "Render a pixel-aligned A | B | heatmap comparison triptych between "
            "two meshes and return RGB/depth/silhouette diff metrics. Exit code 2 "
            "(diff threshold exceeded) returns isError=false with metrics and "
            "the diff triptych image."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["mesh_a", "mesh_b"],
            "additionalProperties": False,
            "properties": {
                "mesh_a": {
                    "type": "string",
                    "description": "Path to baseline mesh A.",
                },
                "mesh_b": {
                    "type": "string",
                    "description": "Path to candidate mesh B.",
                },
                "out": {
                    "type": "string",
                    "description": "Optional output PNG path. Omit to use a temporary file.",
                },
                "shader": {
                    "type": "string",
                    "description": VALID_SHADERS_HINT,
                },
                "size": {
                    "type": "string",
                    "description": "Triptych dimensions as WxH, e.g. '1200x400'.",
                },
                "up": {
                    "type": "string",
                    "enum": ["y", "z", "x", "-y", "-z", "-x"],
                    "description": "Model up axis override.",
                },
                "ssaa": {
                    "type": "integer",
                    "enum": [1, 2],
                    "description": "Supersampling anti-aliasing factor (1 or 2).",
                },
                "yaw": {
                    "type": "number",
                    "description": "Camera yaw override in degrees.",
                },
                "pitch": {
                    "type": "number",
                    "description": "Camera pitch override in degrees.",
                },
                "fov": {
                    "type": "number",
                    "description": "Vertical field of view in degrees (strictly 1..179).",
                },
                "ssao": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Depth-buffer SSAO strength in [0, 1].",
                },
                "no_ssao": {
                    "type": "boolean",
                    "description": "Disable SSAO.",
                },
                **COMMON_STYLE_PROPERTIES,
                "fail_on_diff": {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Fail gate (exit 2) if changed_ratio exceeds threshold in [0, 1].",
                },
                "threads": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Worker threads (0 for auto-detect).",
                },
                "return_image": {
                    "type": "boolean",
                    "default": True,
                    "description": "Return diff triptych PNG inline as base64 image content.",
                },
            },
        },
    },
    {
        "name": "ratshade_batch",
        "description": (
            "Run a batch manifest of render/inspect jobs via ratshade --batch "
            "and return parsed JSONL job records and summary counts. Jobs and "
            "defaults support v1.0 backdrop, lighting, and shader param fields "
            "(bg, bg_gradient, light_dir, ambient, exposure, params; per-job "
            "params keys merge over defaults.params). Exit code 2 (one or more "
            "gate failures, zero errors) returns isError=false."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["jobs"],
            "additionalProperties": False,
            "properties": {
                "jobs": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": (
                        "List of job objects (each requires 'input'; supports "
                        "bg, bg_gradient, light_dir, ambient, exposure, params)."
                    ),
                },
                "defaults": {
                    "type": "object",
                    "description": (
                        "Optional default options inherited by every job (including "
                        "bg, bg_gradient, light_dir, ambient, exposure, params)."
                    ),
                },
                "threads": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Worker threads (0 for auto-detect).",
                },
            },
        },
    },
    {
        "name": "ratshade_list_params",
        "description": (
            "List declared Shader DSL v0.2 parameters for a built-in shader "
            "preset or custom .rsl shader file via ratshade --list-params."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "shader": {
                    "type": "string",
                    "description": f"{VALID_SHADERS_HINT} Defaults to 'clay' when omitted.",
                },
            },
        },
    },
]


class McpToolError(Exception):
    """Raised for tool input, binary lookup, or subprocess launch failures."""


def log_stderr(message: str) -> None:
    sys.stderr.write(f"[ratshade-mcp] {message}\n")
    sys.stderr.flush()


def is_executable_file(path: str) -> bool:
    return os.path.isfile(path) and os.access(path, os.X_OK)


def resolve_ratshade_bin() -> str:
    """Resolve binary: RATSHADE_BIN -> PATH 'ratshade' -> bazel-bin/.../ratshade_o3."""
    env_bin = os.environ.get("RATSHADE_BIN")
    if env_bin is not None and env_bin.strip() != "":
        candidate = env_bin.strip()
        if not is_executable_file(candidate):
            raise McpToolError(
                f"RATSHADE_BIN is not an executable file: {candidate}"
            )
        return candidate

    path_bin = shutil.which("ratshade")
    if path_bin and is_executable_file(path_bin):
        return path_bin

    repo_root = Path(__file__).resolve().parents[2]
    bazel_bin = repo_root / "bazel-bin" / "crates" / "cli" / "ratshade_o3"
    if is_executable_file(str(bazel_bin)):
        return str(bazel_bin)

    raise McpToolError(
        "ratshade binary not found. Set RATSHADE_BIN, place 'ratshade' on PATH, "
        "or build bazel-bin/crates/cli/ratshade_o3."
    )


def get_timeout_sec() -> float:
    raw = os.environ.get("RATSHADE_TIMEOUT_SEC")
    if not raw:
        return DEFAULT_TIMEOUT_SEC
    try:
        val = float(raw)
    except ValueError:
        return DEFAULT_TIMEOUT_SEC
    if not math.isfinite(val) or val <= 0.0:
        return DEFAULT_TIMEOUT_SEC
    return val


def require_str(args: Dict[str, Any], key: str) -> str:
    val = args.get(key)
    if not isinstance(val, str) or val == "":
        raise McpToolError(f"Argument '{key}' must be a non-empty string.")
    return val


def optional_str(args: Dict[str, Any], key: str) -> Optional[str]:
    val = args.get(key)
    if val is None:
        return None
    if not isinstance(val, str) or val == "":
        raise McpToolError(f"Argument '{key}' must be a non-empty string when provided.")
    return val


def optional_bool(args: Dict[str, Any], key: str, default: bool = False) -> bool:
    val = args.get(key)
    if val is None:
        return default
    if not isinstance(val, bool):
        raise McpToolError(f"Argument '{key}' must be a boolean.")
    return val


def optional_int(
    args: Dict[str, Any],
    key: str,
    minimum: Optional[int] = None,
    allowed: Optional[Tuple[int, ...]] = None,
) -> Optional[int]:
    val = args.get(key)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int):
        raise McpToolError(f"Argument '{key}' must be an integer.")
    if minimum is not None and val < minimum:
        raise McpToolError(f"Argument '{key}' must be >= {minimum}.")
    if allowed is not None and val not in allowed:
        choices = ", ".join(str(x) for x in allowed)
        raise McpToolError(f"Argument '{key}' must be one of: {choices}.")
    return val


def optional_float(
    args: Dict[str, Any],
    key: str,
    minimum: Optional[float] = None,
    maximum: Optional[float] = None,
    strict_bounds: bool = False,
) -> Optional[float]:
    val = args.get(key)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise McpToolError(f"Argument '{key}' must be a finite number.")
    fval = float(val)
    if not math.isfinite(fval):
        raise McpToolError(f"Argument '{key}' must be finite.")
    if minimum is not None:
        if (strict_bounds and fval <= minimum) or (not strict_bounds and fval < minimum):
            op = ">" if strict_bounds else ">="
            raise McpToolError(f"Argument '{key}' must be {op} {minimum}.")
    if maximum is not None:
        if (strict_bounds and fval >= maximum) or (not strict_bounds and fval > maximum):
            op = "<" if strict_bounds else "<="
            raise McpToolError(f"Argument '{key}' must be {op} {maximum}.")
    return fval


def append_fail_on_args(cmd: List[str], fail_on: Any) -> None:
    if fail_on is None:
        return
    if isinstance(fail_on, str):
        if fail_on.strip() == "":
            raise McpToolError("Argument 'fail_on' must not be empty.")
        cmd.extend(["--fail-on", fail_on])
        return
    if isinstance(fail_on, list):
        if not fail_on:
            return
        for idx, item in enumerate(fail_on):
            if not isinstance(item, str) or item.strip() == "":
                raise McpToolError(
                    f"Argument 'fail_on[{idx}]' must be a non-empty string."
                )
            cmd.extend(["--fail-on", item])
        return
    raise McpToolError("Argument 'fail_on' must be a string or array of strings.")


def append_params_args(cmd: List[str], params: Any) -> None:
    if params is None:
        return
    if not isinstance(params, dict):
        raise McpToolError(
            "Argument 'params' must be an object mapping parameter names to scalar values."
        )
    for key, val in params.items():
        if not isinstance(key, str) or key == "" or "=" in key:
            raise McpToolError(
                f"Argument 'params' contains invalid parameter name: {key!r}."
            )
        if isinstance(val, bool):
            formatted = "true" if val else "false"
        elif isinstance(val, (int, float)):
            if not math.isfinite(float(val)):
                raise McpToolError(f"Argument 'params.{key}' must be finite.")
            formatted = str(val)
        elif isinstance(val, str):
            formatted = val
        else:
            raise McpToolError(
                f"Argument 'params.{key}' must be a string, number, or boolean."
            )
        cmd.append(f"--param={key}={formatted}")


def append_common_render_flags(
    cmd: List[str],
    args: Dict[str, Any],
    *,
    allow_views: bool,
    allow_blend_camera: bool,
) -> None:
    shader = optional_str(args, "shader")
    if shader is not None:
        cmd.extend(["--shader", shader])

    size = optional_str(args, "size")
    if size is not None:
        cmd.extend(["--size", size])

    if allow_views:
        views = optional_int(args, "views", allowed=(1, 4))
        if views is not None:
            cmd.extend(["--views", str(views)])

    up = optional_str(args, "up")
    if up is not None:
        if up.lower() not in VALID_UP_AXES:
            raise McpToolError(
                f"Argument 'up' must be one of y, z, x, -y, -z, -x (got {up!r})."
            )
        cmd.append(f"--up={up}")

    ssaa = optional_int(args, "ssaa", allowed=(1, 2))
    if ssaa is not None:
        cmd.extend(["--ssaa", str(ssaa)])

    yaw = optional_float(args, "yaw")
    if yaw is not None:
        cmd.append(f"--yaw={yaw}")

    pitch = optional_float(args, "pitch")
    if pitch is not None:
        cmd.append(f"--pitch={pitch}")

    fov = optional_float(args, "fov", minimum=1.0, maximum=179.0, strict_bounds=True)
    if fov is not None:
        cmd.append(f"--fov={fov}")

    if allow_blend_camera and optional_bool(args, "use_blend_camera", default=False):
        cmd.append("--use-blend-camera")

    ssao = optional_float(args, "ssao", minimum=0.0, maximum=1.0)
    if ssao is not None:
        cmd.append(f"--ssao={ssao}")

    if optional_bool(args, "no_ssao", default=False):
        cmd.append("--no-ssao")

    bg = optional_str(args, "bg")
    if bg is not None:
        cmd.append(f"--bg={bg}")

    bg_gradient = optional_str(args, "bg_gradient")
    if bg_gradient is not None:
        cmd.append(f"--bg-gradient={bg_gradient}")

    light_dir = optional_str(args, "light_dir")
    if light_dir is not None:
        cmd.append(f"--light-dir={light_dir}")

    ambient = optional_float(args, "ambient")
    if ambient is not None:
        cmd.append(f"--ambient={ambient}")

    exposure = optional_float(args, "exposure")
    if exposure is not None:
        cmd.append(f"--exposure={exposure}")

    append_params_args(cmd, args.get("params"))

    threads = optional_int(args, "threads", minimum=0)
    if threads is not None:
        cmd.extend(["--threads", str(threads)])


def run_ratshade(cmd: List[str]) -> subprocess.CompletedProcess[str]:
    timeout_sec = get_timeout_sec()
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise McpToolError(f"ratshade timed out after {timeout_sec:.1f}s.") from exc
    except OSError as exc:
        raise McpToolError(f"failed to launch ratshade: {exc}") from exc


def read_json_file(path: str) -> Tuple[Optional[Any], Optional[str]]:
    if not os.path.isfile(path):
        return None, None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()
    except OSError as exc:
        return None, f"failed to read JSON output: {exc}"
    if raw.strip() == "":
        return None, "JSON output file was empty."
    try:
        return json.loads(raw), None
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON output: {exc}"


def read_png_block(
    path: str, return_image: bool
) -> Tuple[Optional[int], Optional[Dict[str, str]]]:
    if not os.path.isfile(path):
        return None, None
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None, None
    png_bytes = len(data)
    if not return_image or png_bytes == 0:
        return png_bytes, None
    encoded = base64.b64encode(data).decode("ascii")
    return png_bytes, {
        "type": "image",
        "data": encoded,
        "mimeType": "image/png",
    }


def infer_gate_passed(parsed: Optional[Any], exit_code: int) -> Optional[bool]:
    if isinstance(parsed, dict) and isinstance(parsed.get("gate_passed"), bool):
        return parsed["gate_passed"]
    if exit_code == 0:
        return True
    if exit_code == 2:
        return False
    return None


def make_tool_result(
    payload: Dict[str, Any],
    *,
    is_error: bool,
    image_block: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    content: List[Dict[str, Any]] = [
        {"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}
    ]
    if image_block is not None:
        content.append(image_block)
    return {"content": content, "isError": is_error}


def make_error_result(message: str, **extra: Any) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"error": message}
    payload.update(extra)
    return make_tool_result(payload, is_error=True)


def handle_render(args: Dict[str, Any]) -> Dict[str, Any]:
    binary = resolve_ratshade_bin()
    input_path = require_str(args, "input")
    user_out = optional_str(args, "out")
    if user_out == "-":
        raise McpToolError(
            "Argument 'out' cannot be '-' in MCP mode; omit 'out' to return PNG inline."
        )
    return_image = optional_bool(args, "return_image", default=True)

    with tempfile.TemporaryDirectory(prefix="ratshade_mcp_") as tmp_dir:
        stats_path = os.path.join(tmp_dir, "stats.json")
        if user_out is not None:
            out_path = user_out
            reported_out: Optional[str] = user_out
        else:
            out_path = os.path.join(tmp_dir, "render.png")
            reported_out = None

        cmd: List[str] = [binary, "--out", out_path, "--stats-json", stats_path]
        append_common_render_flags(
            cmd, args, allow_views=True, allow_blend_camera=True
        )
        append_fail_on_args(cmd, args.get("fail_on"))
        cmd.append(input_path)

        proc = run_ratshade(cmd)
        diagnostics, json_err = read_json_file(stats_path)
        png_bytes, image_block = read_png_block(out_path, return_image)
        gate_passed = infer_gate_passed(diagnostics, proc.returncode)
        is_error = proc.returncode not in (0, 2)

        payload: Dict[str, Any] = {
            "exit_code": proc.returncode,
            "gate_passed": gate_passed,
            "out_path": reported_out,
            "png_bytes": png_bytes,
            "diagnostics": diagnostics,
            "stderr": proc.stderr,
        }
        if json_err is not None:
            payload["json_error"] = json_err
        return make_tool_result(payload, is_error=is_error, image_block=image_block)


def handle_inspect(args: Dict[str, Any]) -> Dict[str, Any]:
    binary = resolve_ratshade_bin()
    input_path = require_str(args, "input")
    cmd: List[str] = [binary, "--stats-only", "--stats-json", "-"]

    threads = optional_int(args, "threads", minimum=0)
    if threads is not None:
        cmd.extend(["--threads", str(threads)])

    append_fail_on_args(cmd, args.get("fail_on"))
    cmd.append(input_path)

    proc = run_ratshade(cmd)
    diagnostics: Optional[Any] = None
    json_err: Optional[str] = None
    if proc.stdout.strip() != "":
        try:
            diagnostics = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            json_err = f"invalid JSON output on stdout: {exc}"
    elif proc.returncode in (0, 2):
        json_err = "no JSON diagnostics returned on stdout."

    gate_passed = infer_gate_passed(diagnostics, proc.returncode)
    is_error = proc.returncode not in (0, 2) or (json_err is not None and diagnostics is None)

    payload: Dict[str, Any] = {
        "exit_code": proc.returncode,
        "gate_passed": gate_passed,
        "diagnostics": diagnostics,
        "stderr": proc.stderr,
    }
    if json_err is not None:
        payload["json_error"] = json_err
    return make_tool_result(payload, is_error=is_error)


def handle_diff(args: Dict[str, Any]) -> Dict[str, Any]:
    binary = resolve_ratshade_bin()
    mesh_a = require_str(args, "mesh_a")
    mesh_b = require_str(args, "mesh_b")
    user_out = optional_str(args, "out")
    if user_out == "-":
        raise McpToolError(
            "Argument 'out' cannot be '-' in MCP mode; omit 'out' to return PNG inline."
        )
    return_image = optional_bool(args, "return_image", default=True)
    fail_on_diff = optional_float(args, "fail_on_diff", minimum=0.0, maximum=1.0)

    with tempfile.TemporaryDirectory(prefix="ratshade_mcp_") as tmp_dir:
        diff_json_path = os.path.join(tmp_dir, "diff.json")
        if user_out is not None:
            out_path = user_out
            reported_out: Optional[str] = user_out
        else:
            out_path = os.path.join(tmp_dir, "diff.png")
            reported_out = None

        cmd: List[str] = [
            binary,
            "diff",
            "--out",
            out_path,
            "--diff-json",
            diff_json_path,
        ]
        append_common_render_flags(
            cmd, args, allow_views=False, allow_blend_camera=False
        )
        if fail_on_diff is not None:
            cmd.append(f"--fail-on-diff={fail_on_diff}")
        cmd.extend([mesh_a, mesh_b])

        proc = run_ratshade(cmd)
        metrics, json_err = read_json_file(diff_json_path)
        png_bytes, image_block = read_png_block(out_path, return_image)
        gate_passed = infer_gate_passed(metrics, proc.returncode)
        is_error = proc.returncode not in (0, 2)

        payload: Dict[str, Any] = {
            "exit_code": proc.returncode,
            "gate_passed": gate_passed,
            "out_path": reported_out,
            "png_bytes": png_bytes,
            "metrics": metrics,
            "stderr": proc.stderr,
        }
        if json_err is not None:
            payload["json_error"] = json_err
        return make_tool_result(payload, is_error=is_error, image_block=image_block)


def handle_batch(args: Dict[str, Any]) -> Dict[str, Any]:
    binary = resolve_ratshade_bin()
    jobs = args.get("jobs")
    if not isinstance(jobs, list):
        raise McpToolError("Argument 'jobs' must be an array of job objects.")
    for idx, job in enumerate(jobs):
        if not isinstance(job, dict):
            raise McpToolError(f"Argument 'jobs[{idx}]' must be an object.")

    defaults = args.get("defaults")
    if defaults is not None and not isinstance(defaults, dict):
        raise McpToolError("Argument 'defaults' must be an object when provided.")

    manifest: Dict[str, Any] = {"jobs": jobs}
    if defaults is not None:
        manifest["defaults"] = defaults

    threads = optional_int(args, "threads", minimum=0)

    with tempfile.TemporaryDirectory(prefix="ratshade_mcp_") as tmp_dir:
        manifest_path = os.path.join(tmp_dir, "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False)

        cmd: List[str] = [binary, "--batch", manifest_path]
        if threads is not None:
            cmd.extend(["--threads", str(threads)])

        proc = run_ratshade(cmd)

    records: List[Any] = []
    summary: Optional[Dict[str, Any]] = None
    parse_errors: List[str] = []

    for line_no, raw_line in enumerate(proc.stdout.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            msg = f"line {line_no}: {exc}"
            parse_errors.append(msg)
            log_stderr(f"failed to parse batch JSONL {msg}")
            continue
        if isinstance(obj, dict) and obj.get("summary") is True:
            summary = obj
        else:
            records.append(obj)

    is_error = proc.returncode not in (0, 2)
    payload: Dict[str, Any] = {
        "exit_code": proc.returncode,
        "records": records,
        "summary": summary,
        "stderr": proc.stderr,
    }
    if parse_errors:
        payload["parse_errors"] = parse_errors
    return make_tool_result(payload, is_error=is_error)


def handle_list_params(args: Dict[str, Any]) -> Dict[str, Any]:
    binary = resolve_ratshade_bin()
    shader = optional_str(args, "shader")
    cmd: List[str] = [binary, "--list-params"]
    if shader is not None:
        cmd.extend(["-s", shader])

    proc = run_ratshade(cmd)
    params_list: List[Dict[str, str]] = []
    parse_errors: List[str] = []

    if proc.returncode == 0:
        for line_no, raw_line in enumerate(proc.stdout.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            if "\t" not in line:
                parse_errors.append(f"line {line_no}: expected 'name\\ttype', got {line!r}")
                continue
            name, param_type = line.split("\t", 1)
            name = name.strip()
            param_type = param_type.strip()
            if not name or not param_type:
                parse_errors.append(f"line {line_no}: empty parameter name or type")
                continue
            params_list.append({"name": name, "type": param_type})

    is_error = proc.returncode != 0 or bool(parse_errors)
    payload: Dict[str, Any] = {
        "shader": shader if shader is not None else "clay",
        "params": params_list,
        "exit_code": proc.returncode,
        "stderr": proc.stderr,
    }
    if parse_errors:
        payload["parse_errors"] = parse_errors
    return make_tool_result(payload, is_error=is_error)


TOOL_HANDLERS = {
    "ratshade_render": handle_render,
    "ratshade_inspect": handle_inspect,
    "ratshade_diff": handle_diff,
    "ratshade_batch": handle_batch,
    "ratshade_list_params": handle_list_params,
}


def jsonrpc_result(req_id: Any, result: Any) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def jsonrpc_error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_request(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    # Notifications omit "id" and must not receive a response.
    if "id" not in msg:
        return None

    req_id = msg["id"]
    if msg.get("jsonrpc") != "2.0":
        return jsonrpc_error(req_id, -32600, "Invalid Request: expected jsonrpc '2.0'")

    method = msg.get("method")
    if not isinstance(method, str):
        return jsonrpc_error(req_id, -32600, "Invalid Request: missing string 'method'")

    params = msg.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        return jsonrpc_error(req_id, -32602, "Invalid params: expected an object")

    if method == "initialize":
        client_version = params.get("protocolVersion")
        if isinstance(client_version, str) and client_version.strip() != "":
            protocol_version = client_version
        else:
            protocol_version = DEFAULT_PROTOCOL_VERSION
        return jsonrpc_result(
            req_id,
            {
                "protocolVersion": protocol_version,
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": SERVER_NAME,
                    "version": SERVER_VERSION,
                },
            },
        )

    if method == "ping":
        return jsonrpc_result(req_id, {})

    if method == "tools/list":
        return jsonrpc_result(req_id, {"tools": TOOLS})

    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name == "":
            return jsonrpc_error(req_id, -32602, "Invalid params: 'name' must be a string")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        elif not isinstance(arguments, dict):
            return jsonrpc_error(
                req_id, -32602, "Invalid params: 'arguments' must be an object"
            )
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            return jsonrpc_error(req_id, -32602, f"Unknown tool: {name}")
        try:
            result = handler(arguments)
        except McpToolError as exc:
            result = make_error_result(str(exc))
        except Exception as exc:  # pragma: no cover - defensive guard
            log_stderr(f"unexpected error in tool '{name}': {exc}")
            result = make_error_result(f"internal server error: {exc}")
        return jsonrpc_result(req_id, result)

    return jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def write_response(resp: Dict[str, Any]) -> None:
    line = json.dumps(resp, ensure_ascii=False, separators=(",", ":"))
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def main() -> int:
    try:
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                write_response(jsonrpc_error(None, -32700, f"Parse error: {exc}"))
                continue
            if not isinstance(msg, dict):
                write_response(
                    jsonrpc_error(None, -32600, "Invalid Request: expected JSON object")
                )
                continue
            resp = handle_request(msg)
            if resp is not None:
                write_response(resp)
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
