#!/usr/bin/env python3
"""Minimal stdio JSON-RPC 2.0 MCP server for ratshade (Python 3 stdlib only)."""

from __future__ import annotations

import atexit
import base64
import collections
import hashlib
import json
import math
import os
import platform
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple, Union

SERVER_NAME = "ratshade-mcp"
SERVER_VERSION = "1.1.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
DEFAULT_TIMEOUT_SEC = 300.0
SERVE_PROBE_TIMEOUT_SEC = 10.0
MAX_STDERR_LINES = 256

VALID_UP_AXES = ("y", "z", "x", "-y", "-z", "-x", "+y", "+z", "+x")
VALID_SHADERS_HINT = (
    "Built-in preset (clay, wireframe, backface, normal, uv_checker, depth, "
    "pbr, albedo, material_id, island_id, uv_layout) or path to a custom .rsl shader file."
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
            "(dark, light, white, black, gray, studio, transparent). "
            "'transparent' outputs RGBA8 PNG (color_type=6) and is incompatible "
            "with bg_gradient and ratshade_diff."
        ),
    },
    "bg_gradient": {
        "type": "string",
        "description": (
            "Vertical backdrop gradient as '<top>:<bottom>' using solid color syntax "
            "(do not use 'studio' or 'transparent' inside top or bottom)."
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
            "Render a 3D mesh or scene (.obj, .ply, .stl, .glb, .gltf, .blend, "
            "Binary FBX 7.1-7.7 .fbx; PNG/JPEG/BMP/TGA/Radiance .hdr textures) "
            "to RGB8 or transparent RGBA8 PNG and collect mesh topology diagnostics "
            "and optional CI gate results. Uses a persistent --serve-jsonl worker "
            "with automatic CLI fallback. Exit code 2 (gate failure) returns "
            "isError=false with diagnostic violations and the rendered image."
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
                    "oneOf": [
                        {"type": "integer", "enum": [1, 4, 6]},
                        {"type": "string", "enum": ["1", "4", "6", "uv"]},
                    ],
                    "description": (
                        "View layout: single (1), 2x2 four-view (4), 3x2 six-view (6), "
                        "or 2D UV atlas ('uv'). Exclusive with 'turntable'."
                    ),
                },
                "turntable": {
                    "type": "integer",
                    "minimum": 2,
                    "maximum": 16,
                    "description": (
                        "Turntable grid with N views around the up axis (2..=16). "
                        "Exclusive with 'views'."
                    ),
                },
                "ortho": {
                    "type": "boolean",
                    "description": "Use orthographic projection.",
                },
                "camera": {
                    "type": "string",
                    "description": (
                        "Explicit camera eye:target[:up] as 'ex,ey,ez:tx,ty,tz[:ux,uy,uz]' "
                        "(single view only)."
                    ),
                },
                "only_object": {
                    "type": "string",
                    "description": (
                        "Filter loaded mesh to a single named object before stats, "
                        "gates, and rendering."
                    ),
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
            "references without rendering pixels (via persistent --serve-jsonl "
            "'stats' or --stats-only --stats-json -). Exit code 2 (gate failure) "
            "returns isError=false with diagnostics."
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
                "only_object": {
                    "type": "string",
                    "description": "Filter loaded mesh to a single named object before diagnostics/gates.",
                },
                "up": {
                    "type": "string",
                    "enum": ["y", "z", "x", "-y", "-z", "-x"],
                    "description": "Optional model up axis override.",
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
        "name": "ratshade_list_objects",
        "description": (
            "List object/group names and triangle counts for a 3D mesh/scene "
            "(.obj, .glb, .gltf, .blend, .fbx; empty array for .ply/.stl) via "
            "persistent --serve-jsonl 'list_objects' (or --list-objects --stats-json -)."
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
            "two meshes and return RGB/depth/silhouette diff metrics. Uses "
            "persistent --serve-jsonl 'diff' with CLI fallback. Rejects "
            "bg='transparent', explicit camera, and multi-view layouts. Exit code 2 "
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
                "ortho": {
                    "type": "boolean",
                    "description": "Use orthographic projection for diff framing.",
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
                **{
                    k: (
                        {
                            "type": "string",
                            "description": (
                                "Backdrop color (#RRGGBB, #RGB, or R,G,B in 0..=255) or "
                                "named preset (dark, light, white, black, gray, studio). "
                                "'transparent' is not supported for ratshade_diff."
                            ),
                        }
                        if k == "bg"
                        else v
                    )
                    for k, v in COMMON_STYLE_PROPERTIES.items()
                },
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
            "(optionally with --jobs via 'parallel_jobs') and return parsed JSONL "
            "job records and summary counts. Jobs and defaults support v1.1 fields "
            "(bg including 'transparent', bg_gradient, light_dir, ambient, exposure, "
            "params merging over defaults.params, ortho, camera, views 1|4|6|'uv', "
            "turntable 2..=16, only_object). Exit code 2 (one or more gate failures, "
            "zero errors) returns isError=false."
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
                        "bg, bg_gradient, light_dir, ambient, exposure, params, "
                        "ortho, camera, views, turntable, only_object)."
                    ),
                },
                "defaults": {
                    "type": "object",
                    "description": (
                        "Optional default options inherited by every job (including "
                        "bg, bg_gradient, light_dir, ambient, exposure, params, "
                        "ortho, camera, views, turntable, only_object)."
                    ),
                },
                "threads": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Worker threads (0 for auto-detect).",
                },
                "parallel_jobs": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 64,
                    "description": (
                        "Concurrent batch jobs mapped to CLI --jobs (1..=64, default 1). "
                        "Preserves deterministic JSONL output order."
                    ),
                },
            },
        },
    },
    {
        "name": "ratshade_list_params",
        "description": (
            "List declared Shader DSL v0.2 parameters for a built-in shader "
            "preset or custom .rsl shader file via persistent --serve-jsonl "
            "'list_params' (or --list-params)."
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


class _ServeError(Exception):
    """Internal failure communicating with a --serve-jsonl worker."""


def log_stderr(message: str) -> None:
    sys.stderr.write(f"[ratshade-mcp] {message}\n")
    sys.stderr.flush()


class ServeWorker:
    """Thread-safe persistent `<ratshade> --serve-jsonl` worker with CLI fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._binary: Optional[str] = None
        self._serve_supported: Optional[bool] = None
        self._proc: Optional[subprocess.Popen[str]] = None
        self._stdout_queue: Optional[queue.Queue[Optional[str]]] = None
        self._stderr_lock = threading.Lock()
        self._stderr_buf: Deque[str] = collections.deque(maxlen=MAX_STDERR_LINES)
        self._next_id = 1

    def _stdout_reader(
        self, stream: Any, out_queue: queue.Queue[Optional[str]]
    ) -> None:
        try:
            while True:
                line = stream.readline()
                if line == "":
                    out_queue.put(None)
                    break
                out_queue.put(line)
        except (OSError, ValueError):
            out_queue.put(None)

    def _stderr_reader(self, stream: Any) -> None:
        try:
            while True:
                line = stream.readline()
                if line == "":
                    break
                with self._stderr_lock:
                    self._stderr_buf.append(line)
        except (OSError, ValueError):
            pass

    def _drain_stderr(self) -> str:
        with self._stderr_lock:
            if not self._stderr_buf:
                return ""
            text = "".join(self._stderr_buf)
            self._stderr_buf.clear()
            return text

    def _clear_stderr(self) -> None:
        with self._stderr_lock:
            self._stderr_buf.clear()

    def _close_locked(self, *, send_quit: bool = True) -> None:
        proc = self._proc
        self._proc = None
        self._stdout_queue = None
        if proc is None:
            return

        if proc.poll() is None:
            if send_quit and proc.stdin is not None:
                quit_id = self._next_id
                self._next_id += 1
                try:
                    proc.stdin.write(
                        json.dumps(
                            {"id": quit_id, "action": "quit"},
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                    proc.stdin.flush()
                except (OSError, BrokenPipeError, ValueError):
                    pass
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    pass
            if proc.poll() is None:
                try:
                    if proc.stdin is not None and not proc.stdin.closed:
                        proc.stdin.close()
                except OSError:
                    pass
                proc.terminate()
                try:
                    proc.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    try:
                        proc.wait(timeout=1.0)
                    except subprocess.TimeoutExpired:
                        pass

        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass

    def _spawn_locked(self, binary: str) -> None:
        self._clear_stderr()
        try:
            proc = subprocess.Popen(
                [binary, "--serve-jsonl"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except OSError as exc:
            raise McpToolError(f"failed to launch ratshade: {exc}") from exc

        assert proc.stdout is not None and proc.stderr is not None
        out_q: queue.Queue[Optional[str]] = queue.Queue()
        t_out = threading.Thread(
            target=self._stdout_reader,
            args=(proc.stdout, out_q),
            name="ratshade-serve-stdout",
            daemon=True,
        )
        t_err = threading.Thread(
            target=self._stderr_reader,
            args=(proc.stderr,),
            name="ratshade-serve-stderr",
            daemon=True,
        )
        t_out.start()
        t_err.start()
        self._proc = proc
        self._stdout_queue = out_q

    def _roundtrip_locked(
        self, payload: Dict[str, Any], timeout_sec: float
    ) -> Tuple[Dict[str, Any], int, str]:
        proc = self._proc
        out_q = self._stdout_queue
        if proc is None or proc.stdin is None or out_q is None:
            raise _ServeError("worker process is not running")
        if proc.poll() is not None:
            raise _ServeError(f"worker exited with status {proc.returncode}")

        req_id = self._next_id
        self._next_id += 1
        req = dict(payload)
        req["id"] = req_id
        line = json.dumps(req, ensure_ascii=False, separators=(",", ":")) + "\n"

        self._clear_stderr()
        try:
            proc.stdin.write(line)
            proc.stdin.flush()
        except (OSError, BrokenPipeError, ValueError) as exc:
            raise _ServeError(f"failed writing to --serve-jsonl worker: {exc}") from exc

        deadline = time.monotonic() + timeout_sec
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                raise TimeoutError(
                    f"ratshade --serve-jsonl timed out after {timeout_sec:.1f}s."
                )
            try:
                raw_line = out_q.get(timeout=remaining)
            except queue.Empty as exc:
                raise TimeoutError(
                    f"ratshade --serve-jsonl timed out after {timeout_sec:.1f}s."
                ) from exc
            if raw_line is None:
                raise _ServeError("worker closed stdout unexpectedly (EOF)")
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                resp = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise _ServeError(f"invalid JSONL response: {exc}") from exc
            if not isinstance(resp, dict):
                raise _ServeError("JSONL response was not a JSON object")
            if resp.get("id") != req_id:
                raise _ServeError(
                    f"mismatched JSONL response id: expected {req_id}, got {resp.get('id')!r}"
                )
            return resp, proc.pid, self._drain_stderr()

    def _start_and_probe_locked(self, binary: str, timeout_sec: float) -> bool:
        self._spawn_locked(binary)
        probe_timeout = min(timeout_sec, SERVE_PROBE_TIMEOUT_SEC)
        try:
            resp, _pid, _err = self._roundtrip_locked(
                {"action": "ping"}, probe_timeout
            )
        except (TimeoutError, _ServeError) as exc:
            if self._serve_supported is None:
                log_stderr(
                    f"--serve-jsonl unavailable ({exc}); falling back to subprocess CLI."
                )
                self._close_locked(send_quit=False)
                self._serve_supported = False
                return False
            self._close_locked(send_quit=False)
            raise McpToolError(f"failed to restart --serve-jsonl worker: {exc}") from exc

        if resp.get("ok") is not True or resp.get("action") != "ping":
            if self._serve_supported is None:
                log_stderr(
                    "--serve-jsonl ping returned unexpected payload; falling back to subprocess CLI."
                )
                self._close_locked(send_quit=False)
                self._serve_supported = False
                return False
            self._close_locked(send_quit=False)
            raise McpToolError(
                f"failed to restart --serve-jsonl worker: unexpected ping response {resp!r}"
            )
        self._serve_supported = True
        return True

    def request(
        self, binary: str, payload: Dict[str, Any]
    ) -> Optional[Tuple[Dict[str, Any], int, str]]:
        """Send one JSONL request; returns None only when binary lacks --serve-jsonl."""
        timeout_sec = get_timeout_sec()
        with self._lock:
            if self._binary != binary:
                self._close_locked(send_quit=True)
                self._binary = binary
                self._serve_supported = None

            if self._serve_supported is False:
                return None

            if self._proc is None or self._proc.poll() is not None:
                if self._serve_supported is True:
                    log_stderr("--serve-jsonl worker exited; restarting.")
                    self._close_locked(send_quit=False)
                ok = self._start_and_probe_locked(binary, timeout_sec)
                if not ok:
                    return None

            try:
                return self._roundtrip_locked(payload, timeout_sec)
            except TimeoutError as exc:
                self._close_locked(send_quit=False)
                raise McpToolError(str(exc)) from exc
            except _ServeError as exc:
                log_stderr(
                    f"--serve-jsonl worker error ({exc}); restarting once and retrying."
                )
                self._close_locked(send_quit=False)
                self._start_and_probe_locked(binary, timeout_sec)
                try:
                    return self._roundtrip_locked(payload, timeout_sec)
                except TimeoutError as t_exc:
                    self._close_locked(send_quit=False)
                    raise McpToolError(str(t_exc)) from t_exc
                except _ServeError as r_exc:
                    self._close_locked(send_quit=False)
                    raise McpToolError(
                        f"--serve-jsonl worker failed after restart: {r_exc}"
                    ) from r_exc

    def close(self) -> None:
        with self._lock:
            self._close_locked(send_quit=True)


_SERVE_WORKER = ServeWorker()
atexit.register(_SERVE_WORKER.close)


def is_executable_file(path: str) -> bool:
    return os.path.isfile(path) and os.access(path, os.X_OK)


def _parse_sha256sums(text: str, filename: str) -> Optional[str]:
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        digest, name = parts[0].lower(), parts[-1].lstrip("*")
        if name == filename and len(digest) == 64 and all(c in "0123456789abcdef" for c in digest):
            return digest
    return None


def _auto_download_ratshade_bin() -> Optional[str]:
    """Download & SHA-256-verify the prebuilt x86_64-linux release binary into XDG cache."""
    cache_root = Path(os.environ.get("XDG_CACHE_HOME", "") or (Path.home() / ".cache"))
    cache_dir = cache_root / "ratshade" / f"v{SERVER_VERSION}"
    cached_bin = cache_dir / "ratshade"
    if is_executable_file(str(cached_bin)):
        return str(cached_bin)

    flag = os.environ.get("RATSHADE_AUTO_DOWNLOAD", "1").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return None

    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        return None

    asset_name = "ratshade-linux-x86_64"
    base_url = os.environ.get(
        "RATSHADE_RELEASE_BASE_URL",
        f"https://github.com/ay27/ratshade/releases/download/v{SERVER_VERSION}",
    ).rstrip("/")
    sums_url = f"{base_url}/SHA256SUMS.txt"
    bin_url = f"{base_url}/{asset_name}"

    cache_dir.mkdir(parents=True, exist_ok=True)
    log_stderr(f"downloading {bin_url} into {cached_bin}")
    try:
        with urllib.request.urlopen(sums_url, timeout=30) as resp:
            sums_text = resp.read().decode("utf-8")
    except Exception as exc:
        raise McpToolError(
            f"failed to download checksums from {sums_url}: {exc}"
        ) from exc

    expected_sha = _parse_sha256sums(sums_text, asset_name)
    if expected_sha is None:
        raise McpToolError(
            f"SHA256SUMS.txt from {sums_url} is missing a valid digest for {asset_name}"
        )

    fd, tmp_name = tempfile.mkstemp(prefix=".ratshade_", dir=str(cache_dir))
    try:
        hasher = hashlib.sha256()
        with os.fdopen(fd, "wb") as fh:
            with urllib.request.urlopen(bin_url, timeout=120) as resp:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    hasher.update(chunk)
                    fh.write(chunk)
        actual_sha = hasher.hexdigest().lower()
        if actual_sha != expected_sha:
            raise McpToolError(
                f"SHA-256 mismatch for {asset_name}: expected {expected_sha}, got {actual_sha}"
            )
        os.chmod(tmp_name, 0o755)
        os.replace(tmp_name, cached_bin)
        return str(cached_bin)
    except McpToolError:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    except Exception as exc:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise McpToolError(
            f"failed to download {bin_url}: {exc}"
        ) from exc


def resolve_ratshade_bin() -> str:
    """Resolve binary: RATSHADE_BIN -> PATH 'ratshade' -> bazel-bin -> XDG cache/auto-download."""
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

    parents = Path(__file__).resolve().parents
    if len(parents) > 2:
        bazel_bin = parents[2] / "bazel-bin" / "crates" / "cli" / "ratshade_o3"
        if is_executable_file(str(bazel_bin)):
            return str(bazel_bin)

    cached_bin = _auto_download_ratshade_bin()
    if cached_bin is not None:
        return cached_bin

    raise McpToolError(
        "ratshade binary not found. Set RATSHADE_BIN, place 'ratshade' on PATH, "
        "build bazel-bin/crates/cli/ratshade_o3, or run via ghcr.io/ay27/ratshade "
        "(auto-download is available on x86_64 Linux unless RATSHADE_AUTO_DOWNLOAD=0)."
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
    maximum: Optional[int] = None,
    allowed: Optional[Tuple[int, ...]] = None,
) -> Optional[int]:
    val = args.get(key)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int):
        raise McpToolError(f"Argument '{key}' must be an integer.")
    if minimum is not None and val < minimum:
        raise McpToolError(f"Argument '{key}' must be >= {minimum}.")
    if maximum is not None and val > maximum:
        raise McpToolError(f"Argument '{key}' must be <= {maximum}.")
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


def optional_views(args: Dict[str, Any]) -> Optional[Union[int, str]]:
    val = args.get("views")
    if val is None:
        return None
    if isinstance(val, bool):
        raise McpToolError("Argument 'views' must be 1, 4, 6, or 'uv'.")
    if isinstance(val, int) and val in (1, 4, 6):
        return val
    if isinstance(val, str):
        norm = val.strip().lower()
        if norm in ("1", "4", "6"):
            return int(norm)
        if norm == "uv":
            return "uv"
    raise McpToolError("Argument 'views' must be 1, 4, 6, '1', '4', '6', or 'uv'.")


def validate_fail_on(fail_on: Any) -> Optional[List[str]]:
    if fail_on is None:
        return None
    if isinstance(fail_on, str):
        if fail_on.strip() == "":
            raise McpToolError("Argument 'fail_on' must not be empty.")
        return [fail_on]
    if isinstance(fail_on, list):
        if not fail_on:
            return []
        validated: List[str] = []
        for idx, item in enumerate(fail_on):
            if not isinstance(item, str) or item.strip() == "":
                raise McpToolError(
                    f"Argument 'fail_on[{idx}]' must be a non-empty string."
                )
            validated.append(item)
        return validated
    raise McpToolError("Argument 'fail_on' must be a string or array of strings.")


def append_fail_on_args(cmd: List[str], fail_on: Any) -> None:
    items = validate_fail_on(fail_on)
    if not items:
        return
    for item in items:
        cmd.extend(["--fail-on", item])


def validate_params(params: Any) -> Optional[Dict[str, Union[str, int, float, bool]]]:
    if params is None:
        return None
    if not isinstance(params, dict):
        raise McpToolError(
            "Argument 'params' must be an object mapping parameter names to scalar values."
        )
    out: Dict[str, Union[str, int, float, bool]] = {}
    for key, val in params.items():
        if not isinstance(key, str) or key == "" or "=" in key:
            raise McpToolError(
                f"Argument 'params' contains invalid parameter name: {key!r}."
            )
        if isinstance(val, bool):
            out[key] = val
        elif isinstance(val, (int, float)):
            if not math.isfinite(float(val)):
                raise McpToolError(f"Argument 'params.{key}' must be finite.")
            out[key] = val
        elif isinstance(val, str):
            out[key] = val
        else:
            raise McpToolError(
                f"Argument 'params.{key}' must be a string, number, or boolean."
            )
    return out


def append_params_args(cmd: List[str], params: Any) -> None:
    validated = validate_params(params)
    if not validated:
        return
    for key, val in validated.items():
        if isinstance(val, bool):
            formatted = "true" if val else "false"
        else:
            formatted = str(val)
        cmd.append(f"--param={key}={formatted}")


def parse_and_validate_render_options(
    args: Dict[str, Any],
    *,
    allow_views: bool,
    allow_blend_camera: bool,
    allow_transparent: bool,
    allow_camera: bool,
    allow_only_object: bool,
) -> Dict[str, Any]:
    opts: Dict[str, Any] = {}

    shader = optional_str(args, "shader")
    if shader is not None:
        opts["shader"] = shader

    size = optional_str(args, "size")
    if size is not None:
        opts["size"] = size

    views = optional_views(args)
    turntable = optional_int(args, "turntable", minimum=2, maximum=16)

    if not allow_views:
        if views is not None and views != 1:
            raise McpToolError(
                "Multi-view layouts are not supported for this tool (use single view)."
            )
        if turntable is not None:
            raise McpToolError("Argument 'turntable' is not supported for this tool.")
    else:
        if views is not None and turntable is not None:
            raise McpToolError(
                "Arguments 'views' and 'turntable' are mutually exclusive."
            )
        if views is not None:
            opts["views"] = views
        if turntable is not None:
            opts["turntable"] = turntable

    if optional_bool(args, "ortho", default=False):
        opts["ortho"] = True

    camera = optional_str(args, "camera")
    if camera is not None:
        if not allow_camera:
            raise McpToolError("Argument 'camera' is not supported for this tool.")
        if (views is not None and views != 1) or turntable is not None:
            raise McpToolError(
                "Argument 'camera' can only be used with single view (views=1)."
            )
        opts["camera"] = camera

    if allow_only_object:
        only_object = optional_str(args, "only_object")
        if only_object is not None:
            opts["only_object"] = only_object

    up = optional_str(args, "up")
    if up is not None:
        if up.lower() not in VALID_UP_AXES:
            raise McpToolError(
                f"Argument 'up' must be one of y, z, x, -y, -z, -x (got {up!r})."
            )
        opts["up"] = up

    ssaa = optional_int(args, "ssaa", allowed=(1, 2))
    if ssaa is not None:
        opts["ssaa"] = ssaa

    yaw = optional_float(args, "yaw")
    if yaw is not None:
        opts["yaw"] = yaw

    pitch = optional_float(args, "pitch")
    if pitch is not None:
        opts["pitch"] = pitch

    fov = optional_float(args, "fov", minimum=1.0, maximum=179.0, strict_bounds=True)
    if fov is not None:
        opts["fov"] = fov

    if allow_blend_camera and optional_bool(args, "use_blend_camera", default=False):
        opts["use_blend_camera"] = True

    ssao = optional_float(args, "ssao", minimum=0.0, maximum=1.0)
    if ssao is not None:
        opts["ssao"] = ssao

    if optional_bool(args, "no_ssao", default=False):
        opts["no_ssao"] = True

    bg = optional_str(args, "bg")
    bg_gradient = optional_str(args, "bg_gradient")
    if bg is not None and bg.strip().lower() == "transparent" and not allow_transparent:
        raise McpToolError("Argument 'bg' value 'transparent' is not supported for this tool.")
    if bg is not None and bg_gradient is not None:
        raise McpToolError("Arguments 'bg' and 'bg_gradient' cannot both be set.")
    if bg is not None:
        opts["bg"] = bg
    if bg_gradient is not None:
        opts["bg_gradient"] = bg_gradient

    light_dir = optional_str(args, "light_dir")
    if light_dir is not None:
        opts["light_dir"] = light_dir

    ambient = optional_float(args, "ambient")
    if ambient is not None:
        opts["ambient"] = ambient

    exposure = optional_float(args, "exposure")
    if exposure is not None:
        opts["exposure"] = exposure

    params = validate_params(args.get("params"))
    if params is not None:
        opts["params"] = params

    threads = optional_int(args, "threads", minimum=0)
    if threads is not None:
        opts["threads"] = threads

    return opts


def append_render_opts_cli(cmd: List[str], opts: Dict[str, Any]) -> None:
    if "shader" in opts:
        cmd.extend(["--shader", opts["shader"]])
    if "size" in opts:
        cmd.extend(["--size", opts["size"]])
    if "views" in opts:
        cmd.extend(["--views", str(opts["views"])])
    if "turntable" in opts:
        cmd.extend(["--turntable", str(opts["turntable"])])
    if opts.get("ortho"):
        cmd.append("--ortho")
    if "camera" in opts:
        cmd.append(f"--camera={opts['camera']}")
    if "only_object" in opts:
        cmd.extend(["--only-object", opts["only_object"]])
    if "up" in opts:
        cmd.append(f"--up={opts['up']}")
    if "ssaa" in opts:
        cmd.extend(["--ssaa", str(opts["ssaa"])])
    if "yaw" in opts:
        cmd.append(f"--yaw={opts['yaw']}")
    if "pitch" in opts:
        cmd.append(f"--pitch={opts['pitch']}")
    if "fov" in opts:
        cmd.append(f"--fov={opts['fov']}")
    if opts.get("use_blend_camera"):
        cmd.append("--use-blend-camera")
    if "ssao" in opts:
        cmd.append(f"--ssao={opts['ssao']}")
    if opts.get("no_ssao"):
        cmd.append("--no-ssao")
    if "bg" in opts:
        cmd.append(f"--bg={opts['bg']}")
    if "bg_gradient" in opts:
        cmd.append(f"--bg-gradient={opts['bg_gradient']}")
    if "light_dir" in opts:
        cmd.append(f"--light-dir={opts['light_dir']}")
    if "ambient" in opts:
        cmd.append(f"--ambient={opts['ambient']}")
    if "exposure" in opts:
        cmd.append(f"--exposure={opts['exposure']}")
    if "params" in opts:
        append_params_args(cmd, opts["params"])
    if "threads" in opts:
        cmd.extend(["--threads", str(opts["threads"])])


def combine_error_and_stderr(error_msg: str, captured_stderr: str) -> str:
    if not captured_stderr:
        return error_msg
    if not error_msg:
        return captured_stderr
    if error_msg in captured_stderr:
        return captured_stderr
    return f"{error_msg}\n{captured_stderr}"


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
    opts = parse_and_validate_render_options(
        args,
        allow_views=True,
        allow_blend_camera=True,
        allow_transparent=True,
        allow_camera=True,
        allow_only_object=True,
    )
    fail_on = validate_fail_on(args.get("fail_on"))

    with tempfile.TemporaryDirectory(prefix="ratshade_mcp_") as tmp_dir:
        stats_path = os.path.join(tmp_dir, "stats.json")
        if user_out is not None:
            out_path = user_out
            reported_out: Optional[str] = user_out
        else:
            out_path = os.path.join(tmp_dir, "render.png")
            reported_out = None

        req: Dict[str, Any] = {
            "action": "render",
            "input": input_path,
            "out": out_path,
            "stats_json": stats_path,
            **opts,
        }
        if fail_on:
            req["fail_on"] = fail_on

        serve_res = _SERVE_WORKER.request(binary, req)
        if serve_res is not None:
            resp, worker_pid, captured_stderr = serve_res
            if resp.get("ok") is True:
                diagnostics, json_err = read_json_file(stats_path)
                png_bytes, image_block = read_png_block(out_path, return_image)
                gate_passed = resp.get("gate_passed")
                if not isinstance(gate_passed, bool):
                    gate_passed = resp.get("passed")
                if not isinstance(gate_passed, bool):
                    gate_passed = infer_gate_passed(diagnostics, 0)
                exit_code = 2 if gate_passed is False else 0
                payload: Dict[str, Any] = {
                    "exit_code": exit_code,
                    "gate_passed": gate_passed,
                    "out_path": reported_out,
                    "png_bytes": png_bytes if png_bytes is not None else resp.get("png_bytes"),
                    "diagnostics": diagnostics,
                    "stderr": captured_stderr,
                    "worker_pid": worker_pid,
                }
                if json_err is not None:
                    payload["json_error"] = json_err
                return make_tool_result(payload, is_error=False, image_block=image_block)

            err_text = combine_error_and_stderr(
                str(resp.get("error", "render failed")), captured_stderr
            )
            return make_tool_result(
                {
                    "exit_code": 1,
                    "gate_passed": None,
                    "out_path": reported_out,
                    "png_bytes": None,
                    "diagnostics": None,
                    "stderr": err_text,
                    "worker_pid": worker_pid,
                },
                is_error=True,
            )

        cmd: List[str] = [binary, "--out", out_path, "--stats-json", stats_path]
        append_render_opts_cli(cmd, opts)
        append_fail_on_args(cmd, fail_on)
        cmd.append(input_path)

        proc = run_ratshade(cmd)
        diagnostics, json_err = read_json_file(stats_path)
        png_bytes, image_block = read_png_block(out_path, return_image)
        gate_passed = infer_gate_passed(diagnostics, proc.returncode)
        is_error = proc.returncode not in (0, 2)

        payload = {
            "exit_code": proc.returncode,
            "gate_passed": gate_passed,
            "out_path": reported_out,
            "png_bytes": png_bytes,
            "diagnostics": diagnostics,
            "stderr": proc.stderr,
            "worker_pid": None,
        }
        if json_err is not None:
            payload["json_error"] = json_err
        return make_tool_result(payload, is_error=is_error, image_block=image_block)


def handle_inspect(args: Dict[str, Any]) -> Dict[str, Any]:
    binary = resolve_ratshade_bin()
    input_path = require_str(args, "input")
    only_object = optional_str(args, "only_object")
    up = optional_str(args, "up")
    if up is not None and up.lower() not in VALID_UP_AXES:
        raise McpToolError(
            f"Argument 'up' must be one of y, z, x, -y, -z, -x (got {up!r})."
        )
    threads = optional_int(args, "threads", minimum=0)
    fail_on = validate_fail_on(args.get("fail_on"))

    req: Dict[str, Any] = {
        "action": "stats",
        "input": input_path,
        "diagnostics": True,
    }
    if only_object is not None:
        req["only_object"] = only_object
    if up is not None:
        req["up"] = up
    if threads is not None:
        req["threads"] = threads
    if fail_on:
        req["fail_on"] = fail_on

    serve_res = _SERVE_WORKER.request(binary, req)
    if serve_res is not None:
        resp, worker_pid, captured_stderr = serve_res
        if resp.get("ok") is True:
            diagnostics = resp.get("stats")
            gate_passed = resp.get("passed")
            if not isinstance(gate_passed, bool):
                gate_obj = resp.get("gate")
                if isinstance(gate_obj, dict) and isinstance(gate_obj.get("passed"), bool):
                    gate_passed = gate_obj["passed"]
            if not isinstance(gate_passed, bool):
                gate_passed = infer_gate_passed(diagnostics, 0)
            exit_code = 2 if gate_passed is False else 0
            return make_tool_result(
                {
                    "exit_code": exit_code,
                    "gate_passed": gate_passed,
                    "diagnostics": diagnostics,
                    "stderr": captured_stderr,
                    "worker_pid": worker_pid,
                },
                is_error=False,
            )

        err_text = combine_error_and_stderr(
            str(resp.get("error", "inspect failed")), captured_stderr
        )
        return make_tool_result(
            {
                "exit_code": 1,
                "gate_passed": None,
                "diagnostics": None,
                "stderr": err_text,
                "worker_pid": worker_pid,
            },
            is_error=True,
        )

    cmd: List[str] = [binary, "--stats-only", "--stats-json", "-"]
    if only_object is not None:
        cmd.extend(["--only-object", only_object])
    if up is not None:
        cmd.append(f"--up={up}")
    if threads is not None:
        cmd.extend(["--threads", str(threads)])
    append_fail_on_args(cmd, fail_on)
    cmd.append(input_path)

    proc = run_ratshade(cmd)
    diagnostics = None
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
        "worker_pid": None,
    }
    if json_err is not None:
        payload["json_error"] = json_err
    return make_tool_result(payload, is_error=is_error)


def handle_list_objects(args: Dict[str, Any]) -> Dict[str, Any]:
    binary = resolve_ratshade_bin()
    input_path = require_str(args, "input")
    threads = optional_int(args, "threads", minimum=0)

    req: Dict[str, Any] = {"action": "list_objects", "input": input_path}
    if threads is not None:
        req["threads"] = threads

    serve_res = _SERVE_WORKER.request(binary, req)
    if serve_res is not None:
        resp, worker_pid, captured_stderr = serve_res
        if resp.get("ok") is True:
            objects = resp.get("objects")
            if not isinstance(objects, list):
                return make_tool_result(
                    {
                        "input": input_path,
                        "objects": [],
                        "exit_code": 1,
                        "stderr": combine_error_and_stderr(
                            "invalid 'objects' array in --serve-jsonl response",
                            captured_stderr,
                        ),
                        "worker_pid": worker_pid,
                    },
                    is_error=True,
                )
            return make_tool_result(
                {
                    "input": resp.get("input", input_path),
                    "objects": objects,
                    "exit_code": 0,
                    "stderr": captured_stderr,
                    "worker_pid": worker_pid,
                },
                is_error=False,
            )

        err_text = combine_error_and_stderr(
            str(resp.get("error", "list_objects failed")), captured_stderr
        )
        return make_tool_result(
            {
                "input": input_path,
                "objects": [],
                "exit_code": 1,
                "stderr": err_text,
                "worker_pid": worker_pid,
            },
            is_error=True,
        )

    cmd: List[str] = [binary, "--list-objects", "--stats-json", "-"]
    if threads is not None:
        cmd.extend(["--threads", str(threads)])
    cmd.append(input_path)

    proc = run_ratshade(cmd)
    objects: List[Any] = []
    json_err: Optional[str] = None
    if proc.returncode == 0:
        if proc.stdout.strip() != "":
            try:
                parsed = json.loads(proc.stdout)
                if isinstance(parsed, dict) and isinstance(parsed.get("objects"), list):
                    objects = parsed["objects"]
                else:
                    json_err = "expected JSON object with 'objects' array on stdout."
            except json.JSONDecodeError as exc:
                json_err = f"invalid JSON output on stdout: {exc}"
        else:
            json_err = "no JSON output returned by --list-objects."

    is_error = proc.returncode != 0 or json_err is not None
    payload: Dict[str, Any] = {
        "input": input_path,
        "objects": objects,
        "exit_code": proc.returncode,
        "stderr": proc.stderr,
        "worker_pid": None,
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
    opts = parse_and_validate_render_options(
        args,
        allow_views=False,
        allow_blend_camera=False,
        allow_transparent=False,
        allow_camera=False,
        allow_only_object=False,
    )

    with tempfile.TemporaryDirectory(prefix="ratshade_mcp_") as tmp_dir:
        diff_json_path = os.path.join(tmp_dir, "diff.json")
        if user_out is not None:
            out_path = user_out
            reported_out: Optional[str] = user_out
        else:
            out_path = os.path.join(tmp_dir, "diff.png")
            reported_out = None

        req: Dict[str, Any] = {
            "action": "diff",
            "input_a": mesh_a,
            "input_b": mesh_b,
            "out": out_path,
            "diff_json": diff_json_path,
            **opts,
        }
        if fail_on_diff is not None:
            req["fail_on_diff"] = fail_on_diff

        serve_res = _SERVE_WORKER.request(binary, req)
        if serve_res is not None:
            resp, worker_pid, captured_stderr = serve_res
            if resp.get("ok") is True:
                metrics = resp.get("metrics")
                json_err: Optional[str] = None
                if not isinstance(metrics, dict):
                    metrics, json_err = read_json_file(diff_json_path)
                png_bytes, image_block = read_png_block(out_path, return_image)
                gate_passed = resp.get("gate_passed")
                if not isinstance(gate_passed, bool):
                    gate_passed = resp.get("passed")
                if not isinstance(gate_passed, bool):
                    gate_passed = infer_gate_passed(metrics, 0)
                exit_code = 2 if gate_passed is False else 0
                payload: Dict[str, Any] = {
                    "exit_code": exit_code,
                    "gate_passed": gate_passed,
                    "out_path": reported_out,
                    "png_bytes": png_bytes if png_bytes is not None else resp.get("png_bytes"),
                    "metrics": metrics,
                    "stderr": captured_stderr,
                    "worker_pid": worker_pid,
                }
                if json_err is not None:
                    payload["json_error"] = json_err
                return make_tool_result(payload, is_error=False, image_block=image_block)

            err_text = combine_error_and_stderr(
                str(resp.get("error", "diff failed")), captured_stderr
            )
            return make_tool_result(
                {
                    "exit_code": 1,
                    "gate_passed": None,
                    "out_path": reported_out,
                    "png_bytes": None,
                    "metrics": None,
                    "stderr": err_text,
                    "worker_pid": worker_pid,
                },
                is_error=True,
            )

        cmd: List[str] = [
            binary,
            "diff",
            "--out",
            out_path,
            "--diff-json",
            diff_json_path,
        ]
        append_render_opts_cli(cmd, opts)
        if fail_on_diff is not None:
            cmd.append(f"--fail-on-diff={fail_on_diff}")
        cmd.extend([mesh_a, mesh_b])

        proc = run_ratshade(cmd)
        metrics, json_err = read_json_file(diff_json_path)
        png_bytes, image_block = read_png_block(out_path, return_image)
        gate_passed = infer_gate_passed(metrics, proc.returncode)
        is_error = proc.returncode not in (0, 2)

        payload = {
            "exit_code": proc.returncode,
            "gate_passed": gate_passed,
            "out_path": reported_out,
            "png_bytes": png_bytes,
            "metrics": metrics,
            "stderr": proc.stderr,
            "worker_pid": None,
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
    parallel_jobs = optional_int(args, "parallel_jobs", minimum=1, maximum=64)

    with tempfile.TemporaryDirectory(prefix="ratshade_mcp_") as tmp_dir:
        manifest_path = os.path.join(tmp_dir, "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False)

        cmd: List[str] = [binary, "--batch", manifest_path]
        if threads is not None:
            cmd.extend(["--threads", str(threads)])
        if parallel_jobs is not None:
            cmd.extend(["--jobs", str(parallel_jobs)])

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
    eff_shader = shader if shader is not None else "clay"

    req: Dict[str, Any] = {"action": "list_params"}
    if shader is not None:
        req["shader"] = shader

    serve_res = _SERVE_WORKER.request(binary, req)
    if serve_res is not None:
        resp, worker_pid, captured_stderr = serve_res
        if resp.get("ok") is True:
            params_raw = resp.get("params")
            if not isinstance(params_raw, list):
                return make_tool_result(
                    {
                        "shader": eff_shader,
                        "params": [],
                        "exit_code": 1,
                        "stderr": combine_error_and_stderr(
                            "invalid 'params' array in --serve-jsonl response",
                            captured_stderr,
                        ),
                        "worker_pid": worker_pid,
                    },
                    is_error=True,
                )
            return make_tool_result(
                {
                    "shader": resp.get("shader", eff_shader),
                    "params": params_raw,
                    "exit_code": 0,
                    "stderr": captured_stderr,
                    "worker_pid": worker_pid,
                },
                is_error=False,
            )

        err_text = combine_error_and_stderr(
            str(resp.get("error", "list_params failed")), captured_stderr
        )
        return make_tool_result(
            {
                "shader": eff_shader,
                "params": [],
                "exit_code": 1,
                "stderr": err_text,
                "worker_pid": worker_pid,
            },
            is_error=True,
        )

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
        "shader": eff_shader,
        "params": params_list,
        "exit_code": proc.returncode,
        "stderr": proc.stderr,
        "worker_pid": None,
    }
    if parse_errors:
        payload["parse_errors"] = parse_errors
    return make_tool_result(payload, is_error=is_error)


TOOL_HANDLERS = {
    "ratshade_render": handle_render,
    "ratshade_inspect": handle_inspect,
    "ratshade_list_objects": handle_list_objects,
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
    finally:
        _SERVE_WORKER.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
