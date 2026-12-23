#!/usr/bin/env python3
"""Unit and live end-to-end tests for integrations/mcp/ratshade_mcp.py.

Usage:
  python3 integrations/mcp/test_mcp.py
  python3 integrations/mcp/test_mcp.py --ratshade-bin /path/to/ratshade
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import stat
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional

SERVER_SCRIPT = Path(__file__).resolve().parent / "ratshade_mcp.py"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_TOOLS = {
    "ratshade_render",
    "ratshade_inspect",
    "ratshade_list_objects",
    "ratshade_diff",
    "ratshade_batch",
    "ratshade_list_params",
}

LIVE_RATSHADE_BIN: Optional[str] = None


def make_clean_cube_obj() -> str:
    """Watertight outward-CCW unit cube with outward normals and UVs in [0.1, 0.9]."""
    return textwrap.dedent(
        """\
        # Clean unit cube
        v 0.0 0.0 0.0
        v 1.0 0.0 0.0
        v 1.0 1.0 0.0
        v 0.0 1.0 0.0
        v 0.0 0.0 1.0
        v 1.0 0.0 1.0
        v 1.0 1.0 1.0
        v 0.0 1.0 1.0
        vt 0.1 0.1
        vt 0.9 0.1
        vt 0.9 0.9
        vt 0.1 0.9
        vn 0.0 0.0 -1.0
        vn 0.0 0.0 1.0
        vn 0.0 -1.0 0.0
        vn 0.0 1.0 0.0
        vn -1.0 0.0 0.0
        vn 1.0 0.0 0.0
        f 1/1/1 4/4/1 3/3/1
        f 1/1/1 3/3/1 2/2/1
        f 5/1/2 6/2/2 7/3/2
        f 5/1/2 7/3/2 8/4/2
        f 1/1/3 2/2/3 6/3/3
        f 1/1/3 6/3/3 5/4/3
        f 4/1/4 8/4/4 7/3/4
        f 4/1/4 7/3/4 3/2/4
        f 1/1/5 5/2/5 8/3/5
        f 1/1/5 8/3/5 4/4/5
        f 2/1/6 3/2/6 7/3/6
        f 2/1/6 7/3/6 6/4/6
        """
    )


def make_multi_object_obj() -> str:
    """Two named watertight cubes (cube_a, cube_b), 12 triangles each."""
    return textwrap.dedent(
        """\
        # Multi-object fixture
        vt 0.1 0.1
        vt 0.9 0.1
        vt 0.9 0.9
        vt 0.1 0.9
        vn 0.0 0.0 -1.0
        vn 0.0 0.0 1.0
        vn 0.0 -1.0 0.0
        vn 0.0 1.0 0.0
        vn -1.0 0.0 0.0
        vn 1.0 0.0 0.0
        o cube_a
        v 0.0 0.0 0.0
        v 1.0 0.0 0.0
        v 1.0 1.0 0.0
        v 0.0 1.0 0.0
        v 0.0 0.0 1.0
        v 1.0 0.0 1.0
        v 1.0 1.0 1.0
        v 0.0 1.0 1.0
        f 1/1/1 4/4/1 3/3/1
        f 1/1/1 3/3/1 2/2/1
        f 5/1/2 6/2/2 7/3/2
        f 5/1/2 7/3/2 8/4/2
        f 1/1/3 2/2/3 6/3/3
        f 1/1/3 6/3/3 5/4/3
        f 4/1/4 8/4/4 7/3/4
        f 4/1/4 7/3/4 3/2/4
        f 1/1/5 5/2/5 8/3/5
        f 1/1/5 8/3/5 4/4/5
        f 2/1/6 3/2/6 7/3/6
        f 2/1/6 7/3/6 6/4/6
        o cube_b
        v 3.0 0.0 0.0
        v 4.0 0.0 0.0
        v 4.0 1.0 0.0
        v 3.0 1.0 0.0
        v 3.0 0.0 1.0
        v 4.0 0.0 1.0
        v 4.0 1.0 1.0
        v 3.0 1.0 1.0
        f 9/1/1 12/4/1 11/3/1
        f 9/1/1 11/3/1 10/2/1
        f 13/1/2 14/2/2 15/3/2
        f 13/1/2 15/3/2 16/4/2
        f 9/1/3 10/2/3 14/3/3
        f 9/1/3 14/3/3 13/4/3
        f 12/1/4 16/4/4 15/3/4
        f 12/1/4 15/3/4 11/2/4
        f 9/1/5 13/2/5 16/3/5
        f 9/1/5 16/3/5 12/4/5
        f 10/1/6 11/2/6 15/3/6
        f 10/1/6 15/3/6 14/4/6
        """
    )


def make_shifted_cube_obj(dx: float = 0.6, dy: float = 0.3, dz: float = 0.0) -> str:
    """Clean unit cube translated by (dx, dy, dz) for non-zero diff testing."""
    lines: List[str] = []
    for line in make_clean_cube_obj().splitlines():
        if line.startswith("v "):
            _, sx, sy, sz = line.split()
            lines.append(
                f"v {float(sx) + dx:.3f} {float(sy) + dy:.3f} {float(sz) + dz:.3f}"
            )
        else:
            lines.append(line)
    return "\n".join(lines) + "\n"


def make_bad_mesh_obj() -> str:
    """Two disjoint cubes, non-manifold fin, degenerate triangle, flipped face, no UVs."""
    return textwrap.dedent(
        """\
        # Bad mesh fixture: 2 islands, non-manifold, degenerate, flipped winding, no UVs
        v 0.0 0.0 0.0
        v 1.0 0.0 0.0
        v 1.0 1.0 0.0
        v 0.0 1.0 0.0
        v 0.0 0.0 1.0
        v 1.0 0.0 1.0
        v 1.0 1.0 1.0
        v 0.0 1.0 1.0
        # Island 1
        f 1 4 3
        f 1 3 2
        f 5 6 7
        f 5 7 8
        f 1 2 6
        f 1 6 5
        f 4 8 7
        f 4 7 3
        f 1 5 8
        f 1 8 4
        f 2 3 7
        f 2 7 6
        # Fin triangle creating non-manifold edge (1, 2) with 3 incident faces
        v 0.5 -0.6 -0.6
        f 1 2 9
        # Collinear zero-area degenerate triangle
        v 2.0 0.0 0.0
        v 2.5 0.0 0.0
        v 3.0 0.0 0.0
        f 10 11 12
        # Island 2 (with one flipped-winding face on -Z)
        v 4.0 0.0 0.0
        v 5.0 0.0 0.0
        v 5.0 1.0 0.0
        v 4.0 1.0 0.0
        v 4.0 0.0 1.0
        v 5.0 0.0 1.0
        v 5.0 1.0 1.0
        v 4.0 1.0 1.0
        f 13 15 16
        f 13 14 15
        f 17 18 19
        f 17 19 20
        f 13 14 18
        f 13 18 17
        f 16 20 19
        f 16 19 15
        f 13 17 20
        f 13 20 16
        f 14 15 19
        f 14 19 18
        """
    )


def make_tiny_png(*, rgba: bool = False) -> bytes:
    """Return a valid 1x1 RGB (color_type=2) or RGBA (color_type=6) PNG."""

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    color_type = 6 if rgba else 2
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, color_type, 0, 0, 0)
    raw = b"\x00\x80\xA0\xC0\x00" if rgba else b"\x00\x80\xA0\xC0"
    idat = zlib.compress(raw)
    return PNG_SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def png_color_type(data: bytes) -> int:
    """Read PNG IHDR color_type byte (2=RGB8, 6=RGBA8)."""
    if len(data) < 26 or not data.startswith(PNG_SIGNATURE) or data[12:16] != b"IHDR":
        raise AssertionError("Not a valid PNG with IHDR header.")
    return data[25]


def write_stub_ratshade(path: Path, *, support_serve: bool = True) -> None:
    """Create a local fake ratshade v1.1 executable for bazel-free tests."""
    rgb_b64 = base64.b64encode(make_tiny_png(rgba=False)).decode("ascii")
    rgba_b64 = base64.b64encode(make_tiny_png(rgba=True)).decode("ascii")
    support_serve_lit = "True" if support_serve else "False"
    script = f'''#!/usr/bin/env python3
import base64
import json
import os
import sys

SUPPORT_SERVE = {support_serve_lit}
TINY_RGB_PNG = base64.b64decode("{rgb_b64}")
TINY_RGBA_PNG = base64.b64decode("{rgba_b64}")

STUB_SHADER_PARAMS = {{
    "clay": [("key_dir", "vec3"), ("fill_dir", "vec3"), ("rim_dir", "vec3"), ("base_color", "vec3"), ("ambient", "f32"), ("exposure", "f32")],
    "wireframe": [
        ("key_dir", "vec3"),
        ("wire_width", "f32"),
        ("wire_color", "vec3"),
        ("wire_opacity", "f32"),
        ("exposure", "f32"),
    ],
    "pbr": [("key_dir", "vec3"), ("ambient", "f32"), ("exposure", "f32")],
    "normal": [("view_space", "bool")],
    "backface": [],
    "uv_checker": [],
    "depth": [],
    "albedo": [],
    "material_id": [("light_dir", "vec3"), ("ambient", "f32"), ("exposure", "f32"), ("shading", "f32")],
    "island_id": [("light_dir", "vec3"), ("ambient", "f32"), ("exposure", "f32"), ("shading", "f32")],
    "uv_layout": [("wire_color", "vec3"), ("wire_width", "f32"), ("fill_color", "vec3"), ("oob_color", "vec3")],
}}


def log_event(entry):
    log_path = os.environ.get("RATSHADE_STUB_LOG")
    if log_path:
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\\n")


def parse_obj_objects(path):
    counts = {{}}
    order = []
    cur = "default"
    with open(path, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if line.startswith("o ") or line.startswith("g "):
                name = line[2:].strip()
                if name:
                    cur = name
            elif line.startswith("f "):
                if cur not in counts:
                    counts[cur] = 0
                    order.append(cur)
                counts[cur] += 1
    return [{{"name": name, "triangles": counts[name]}} for name in order]


def parse_flags(argv):
    opts = {{
        "out": "out.png",
        "shader": None,
        "stats_json": None,
        "stats_only": False,
        "list_params": False,
        "list_objects": False,
        "only_object": None,
        "diff_json": None,
        "fail_on": [],
        "fail_on_diff": None,
        "batch": None,
        "jobs": 1,
        "serve_jsonl": False,
        "bg": None,
        "bg_gradient": None,
        "light_dir": None,
        "ambient": None,
        "exposure": None,
        "views": None,
        "turntable": None,
        "ortho": False,
        "camera": None,
        "params": [],
        "pos": [],
    }}
    i = 0
    while i < len(argv):
        a = argv[i]
        if "=" in a and a.startswith("--"):
            k, v = a.split("=", 1)
        else:
            k, v = a, None
        if k in ("-o", "--out"):
            opts["out"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k in ("-s", "--shader"):
            opts["shader"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--stats-json":
            opts["stats_json"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--diff-json":
            opts["diff_json"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--fail-on":
            opts["fail_on"].append(v if v is not None else argv[i + 1])
            i += 1 if v is not None else 2
        elif k == "--fail-on-diff":
            opts["fail_on_diff"] = float(v if v is not None else argv[i + 1])
            i += 1 if v is not None else 2
        elif k == "--batch":
            opts["batch"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--jobs":
            opts["jobs"] = int(v if v is not None else argv[i + 1])
            i += 1 if v is not None else 2
        elif k == "--only-object":
            opts["only_object"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--bg":
            opts["bg"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--bg-gradient":
            opts["bg_gradient"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--light-dir":
            opts["light_dir"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--ambient":
            opts["ambient"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--exposure":
            opts["exposure"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--views":
            opts["views"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--turntable":
            opts["turntable"] = int(v if v is not None else argv[i + 1])
            i += 1 if v is not None else 2
        elif k == "--camera":
            opts["camera"] = v if v is not None else argv[i + 1]
            i += 1 if v is not None else 2
        elif k == "--param":
            opts["params"].append(v if v is not None else argv[i + 1])
            i += 1 if v is not None else 2
        elif k == "--stats-only":
            opts["stats_only"] = True
            i += 1
        elif k == "--list-params":
            opts["list_params"] = True
            i += 1
        elif k == "--list-objects":
            opts["list_objects"] = True
            i += 1
        elif k == "--serve-jsonl":
            opts["serve_jsonl"] = True
            i += 1
        elif k == "--ortho":
            opts["ortho"] = True
            i += 1
        elif k in ("--no-ssao", "--use-blend-camera"):
            i += 1
        elif k in ("--size", "--up", "--ssaa", "--threads", "--yaw", "--pitch", "--fov", "--ssao"):
            i += 1 if v is not None else 2
        else:
            opts["pos"].append(a)
            i += 1
    return opts


def validate_style(shader, params, light_dir, ambient, exposure):
    eff = shader or "clay"
    if eff not in STUB_SHADER_PARAMS:
        return f"stub: unknown shader '{{eff}}'"
    allowed = {{name for name, _ in STUB_SHADER_PARAMS[eff]}}
    explicit = set()
    for k in params:
        if k not in allowed:
            avail = ", ".join(sorted(allowed))
            return f"stub: unknown param '{{k}}' for shader '{{eff}}' (available: {{avail}})"
        explicit.add(k)
    for opt_val, param_name in ((light_dir, "key_dir"), (ambient, "ambient"), (exposure, "exposure")):
        if opt_val is not None and param_name not in explicit and param_name not in allowed:
            avail = ", ".join(sorted(allowed))
            return f"stub: shader '{{eff}}' does not declare param '{{param_name}}' (available: {{avail}})"
    return None


def make_diag(path, fail_on, only_object=None):
    text = open(path, "r", encoding="utf-8").read()
    objs = parse_obj_objects(path)
    is_bad = "bad" in os.path.basename(path) or "Fin triangle" in text
    if only_object is not None:
        matched = [o for o in objs if o["name"] == only_object]
        if not matched:
            return None, f"object '{{only_object}}' not found"
        tris = matched[0]["triangles"]
        verts = 8
        comps = 1
    else:
        tris = 26 if is_bad else sum(o["triangles"] for o in objs)
        verts = 28 if is_bad else (8 * max(1, len(objs)))
        comps = 2 if is_bad else max(1, len(objs))
    diag = {{
        "vertex_count": verts,
        "triangle_count": tris,
        "degenerate_triangles": 1 if is_bad else 0,
        "boundary_edges": 3 if is_bad else 0,
        "non_manifold_edges": 1 if is_bad else 0,
        "bbox_min": [0.0, -0.6, -0.6] if is_bad else [0.0, 0.0, 0.0],
        "bbox_max": [5.0, 1.0, 1.0] if is_bad else [1.0, 1.0, 1.0],
        "connected_components": comps,
        "flipped_winding_edges": 1 if is_bad else 0,
        "inverted_normal_triangles": 0,
        "has_uvs": not is_bad,
        "missing_uv_triangles": tris if is_bad else 0,
        "missing_uv_ratio": 1.0 if is_bad else 0.0,
        "uv_min": [0.0, 0.0] if is_bad else [0.1, 0.1],
        "uv_max": [0.0, 0.0] if is_bad else [0.9, 0.9],
        "uv_out_of_unit_box": 0,
        "material_count": 0,
        "texture_count": 0,
        "valid_texture_count": 0,
        "missing_texture_refs": 0,
        "texture_bytes": 0,
    }}
    if fail_on:
        violations = []
        rules = []
        for entry in fail_on:
            rules.extend(p.strip() for p in entry.split(",") if p.strip())
        if is_bad:
            for r in rules:
                if r.startswith("non-manifold") or r.startswith("degenerate") or r.startswith("missing-uvs") or r.startswith("max-islands"):
                    violations.append(f"failed rule: {{r}}")
        diag["gate_passed"] = len(violations) == 0
        diag["violations"] = violations
    return diag, None


def diff_metrics(a, b, fail_on_diff):
    same = open(a, "rb").read() == open(b, "rb").read()
    ratio = 0.0 if same else 0.25
    metrics = {{
        "total_pixels": 480000,
        "changed_pixels": 0 if same else 120000,
        "silhouette_diff_pixels": 0 if same else 45000,
        "mean_rgb_delta": 0.0 if same else 0.12,
        "max_rgb_delta": 0.0 if same else 1.0,
        "mean_depth_delta": 0.0 if same else 0.05,
        "max_depth_delta": 0.0 if same else 0.4,
        "changed_ratio": ratio,
        "mesh_a": {{"vertex_count": 8, "triangle_count": 12}},
        "mesh_b": {{"vertex_count": 8, "triangle_count": 12}},
    }}
    passed = True
    if fail_on_diff is not None:
        passed = ratio <= fail_on_diff
        metrics["fail_on_diff"] = fail_on_diff
        metrics["gate_passed"] = passed
    return metrics, passed


def serve_loop():
    crash_file = os.environ.get("RATSHADE_STUB_CRASH_ONCE_FILE")
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps({{"ok": False, "error": str(exc)}}) + "\\n")
            sys.stdout.flush()
            continue
        if not isinstance(req, dict):
            sys.stdout.write(json.dumps({{"ok": False, "error": "expected object"}}) + "\\n")
            sys.stdout.flush()
            continue
        req_id = req.get("id")
        action = req.get("action", "render")
        log_event({{"pid": os.getpid(), "req": req}})

        def reply(obj):
            if req_id is not None:
                obj = {{"id": req_id, **obj}}
            sys.stdout.write(json.dumps(obj) + "\\n")
            sys.stdout.flush()

        if action == "ping":
            reply({{"ok": True, "action": "ping", "version": "1.1.0"}})
            continue
        if action == "quit":
            reply({{"ok": True, "action": "quit", "quit": True}})
            return 0
        if action == "list_params":
            shader = req.get("shader") or "clay"
            if shader not in STUB_SHADER_PARAMS:
                reply({{"ok": False, "error": f"stub: unknown shader '{{shader}}'"}})
            else:
                reply({{
                    "ok": True,
                    "action": "list_params",
                    "shader": shader,
                    "params": [{{"name": n, "type": t}} for n, t in STUB_SHADER_PARAMS[shader]],
                }})
            continue
        if action == "list_objects":
            inp = req.get("input", "")
            if not inp or not os.path.isfile(inp):
                reply({{"ok": False, "error": f"stub: failed to read mesh '{{inp}}'"}})
            else:
                reply({{"ok": True, "action": "list_objects", "input": inp, "objects": parse_obj_objects(inp)}})
            continue
        if action in ("stats", "inspect"):
            inp = req.get("input", "")
            if not inp or not os.path.isfile(inp):
                reply({{"ok": False, "error": f"stub: failed to read mesh '{{inp}}'"}})
                continue
            fo = req.get("fail_on")
            fo_list = [fo] if isinstance(fo, str) else (fo or [])
            diag, err = make_diag(inp, fo_list, req.get("only_object"))
            if err:
                reply({{"ok": False, "error": err}})
                continue
            passed = diag.get("gate_passed", True)
            reply({{
                "ok": True,
                "action": "stats",
                "input": inp,
                "stats": diag,
                "passed": passed,
                "gate": {{"passed": passed, "violations": diag.get("violations", [])}},
            }})
            continue
        if action == "diff":
            a = req.get("input_a") or req.get("a") or ""
            b = req.get("input_b") or req.get("b") or ""
            if req.get("bg") == "transparent":
                reply({{"ok": False, "error": "bg 'transparent' is not supported for 'diff'"}})
                continue
            if req.get("camera") is not None:
                reply({{"ok": False, "error": "field 'camera' is not supported for 'diff' action"}})
                continue
            if req.get("views") not in (None, 1, "1"):
                reply({{"ok": False, "error": "multi-view layouts are not supported for 'diff' action"}})
                continue
            err = validate_style(
                req.get("shader"),
                list((req.get("params") or {{}}).keys()),
                req.get("light_dir"),
                req.get("ambient"),
                req.get("exposure"),
            )
            if err:
                reply({{"ok": False, "error": err}})
                continue
            if not os.path.isfile(a) or not os.path.isfile(b):
                reply({{"ok": False, "error": "stub: missing diff input"}})
                continue
            metrics, passed = diff_metrics(a, b, req.get("fail_on_diff"))
            out_p = req.get("out") or "diff.png"
            with open(out_p, "wb") as fh:
                fh.write(TINY_RGB_PNG)
            if req.get("diff_json"):
                with open(req["diff_json"], "w", encoding="utf-8") as fh:
                    json.dump(metrics, fh)
            reply({{
                "ok": True,
                "action": "diff",
                "input_a": a,
                "input_b": b,
                "out": out_p,
                "png_bytes": len(TINY_RGB_PNG),
                "passed": passed,
                "gate_passed": passed,
                "metrics": metrics,
            }})
            continue
        if action == "render":
            if crash_file and os.path.exists(crash_file):
                os.unlink(crash_file)
                return 137
            inp = req.get("input", "")
            if not inp or not os.path.isfile(inp):
                reply({{"ok": False, "error": f"stub: failed to read mesh '{{inp}}'"}})
                continue
            if req.get("views") is not None and req.get("turntable") is not None:
                reply({{"ok": False, "error": "fields 'views' and 'turntable' cannot both be set"}})
                continue
            if req.get("bg") == "transparent" and req.get("bg_gradient") is not None:
                reply({{"ok": False, "error": "fields 'bg' and 'bg_gradient' cannot both be set"}})
                continue
            if req.get("camera") is not None and req.get("views") not in (None, 1, "1"):
                reply({{"ok": False, "error": "field 'camera' can only be used with single view (views=1)"}})
                continue
            err = validate_style(
                req.get("shader"),
                list((req.get("params") or {{}}).keys()),
                req.get("light_dir"),
                req.get("ambient"),
                req.get("exposure"),
            )
            if err:
                reply({{"ok": False, "error": err}})
                continue
            fo = req.get("fail_on")
            fo_list = [fo] if isinstance(fo, str) else (fo or [])
            diag, d_err = make_diag(inp, fo_list, req.get("only_object"))
            if d_err:
                reply({{"ok": False, "error": d_err}})
                continue
            is_rgba = req.get("bg") == "transparent"
            png_data = TINY_RGBA_PNG if is_rgba else TINY_RGB_PNG
            out_p = req.get("out") or "out.png"
            with open(out_p, "wb") as fh:
                fh.write(png_data)
            if req.get("stats_json"):
                with open(req["stats_json"], "w", encoding="utf-8") as fh:
                    json.dump(diag, fh)
            passed = diag.get("gate_passed", True)
            reply({{
                "ok": True,
                "action": "render",
                "input": inp,
                "out": out_p,
                "vertices": diag["vertex_count"],
                "triangles": diag["triangle_count"],
                "png_bytes": len(png_data),
                "passed": passed,
                "gate_passed": passed,
                "violations": diag.get("violations", []),
            }})
            continue
        reply({{"ok": False, "error": f"unknown action: '{{action}}'"}})
    return 0


def main():
    args = sys.argv[1:]
    if "--serve-jsonl" in args:
        if not SUPPORT_SERVE:
            sys.stderr.write("stub: unknown option '--serve-jsonl'\\n")
            return 1
        return serve_loop()

    log_event(args)

    if args and args[0] == "diff":
        opts = parse_flags(args[1:])
        if len(opts["pos"]) != 2:
            sys.stderr.write("stub: diff expects 2 meshes\\n")
            return 1
        if opts["bg"] == "transparent":
            sys.stderr.write("stub: --bg transparent is not supported for 'diff'\\n")
            return 1
        param_keys = [e.split("=", 1)[0] for e in opts["params"] if "=" in e]
        err = validate_style(opts["shader"], param_keys, opts["light_dir"], opts["ambient"], opts["exposure"])
        if err:
            sys.stderr.write(err + "\\n")
            return 1
        a, b = opts["pos"]
        if not os.path.isfile(a) or not os.path.isfile(b):
            sys.stderr.write("stub: missing diff input\\n")
            return 1
        metrics, passed = diff_metrics(a, b, opts["fail_on_diff"])
        with open(opts["out"], "wb") as fh:
            fh.write(TINY_RGB_PNG)
        if opts["diff_json"]:
            with open(opts["diff_json"], "w", encoding="utf-8") as fh:
                json.dump(metrics, fh)
        return 0 if passed else 2

    opts = parse_flags(args)
    if opts["list_params"]:
        shader = opts["shader"] or "clay"
        if shader not in STUB_SHADER_PARAMS:
            sys.stderr.write(f"stub: unknown shader '{{shader}}'\\n")
            return 1
        for name, ptype in STUB_SHADER_PARAMS[shader]:
            sys.stdout.write(f"{{name}}\\t{{ptype}}\\n")
        return 0
    if opts["list_objects"]:
        if not opts["pos"] or not os.path.isfile(opts["pos"][0]):
            sys.stderr.write("stub: missing input\\n")
            return 1
        objs = parse_obj_objects(opts["pos"][0])
        if opts["stats_json"] == "-":
            sys.stdout.write(json.dumps({{"objects": objs}}) + "\\n")
        else:
            for obj in objs:
                sys.stdout.write(f"{{obj['name']}}\\t{{obj['triangles']}}\\n")
        return 0
    if opts["batch"]:
        with open(opts["batch"], "r", encoding="utf-8") as fh:
            manifest = json.load(fh)
        defaults = manifest.get("defaults", {{}}) if isinstance(manifest, dict) else {{}}
        jobs = manifest.get("jobs", manifest) if isinstance(manifest, dict) else manifest
        ok = gate_failed = errors = 0
        for idx, raw_job in enumerate(jobs):
            job = dict(defaults)
            job.update(raw_job)
            inp = job.get("input", "")
            jid = job.get("id", f"job_{{idx}}")
            if not inp or not os.path.isfile(inp):
                errors += 1
                rec = {{"id": jid, "index": idx, "status": "error", "input": inp, "error": "missing file"}}
            else:
                fo = job.get("fail_on")
                fo_list = [fo] if isinstance(fo, str) else (fo or [])
                diag, d_err = make_diag(inp, fo_list, job.get("only_object"))
                if d_err:
                    errors += 1
                    rec = {{"id": jid, "index": idx, "status": "error", "input": inp, "error": d_err}}
                else:
                    if fo_list and not diag.get("gate_passed", True):
                        gate_failed += 1
                        status = "gate_failed"
                    else:
                        ok += 1
                        status = "ok"
                    png_bytes = 0
                    if not job.get("stats_only"):
                        out_p = job.get("out", "out.png")
                        png_data = TINY_RGBA_PNG if job.get("bg") == "transparent" else TINY_RGB_PNG
                        with open(out_p, "wb") as out_fh:
                            out_fh.write(png_data)
                        png_bytes = len(png_data)
                    rec = {{
                        "id": jid,
                        "index": idx,
                        "status": status,
                        "input": inp,
                        "out": None if job.get("stats_only") else job.get("out", "out.png"),
                        "vertices": diag["vertex_count"],
                        "triangles": diag["triangle_count"],
                        "png_bytes": png_bytes,
                        "violations": diag.get("violations", []),
                    }}
            sys.stdout.write(json.dumps(rec) + "\\n")
        sys.stdout.write(json.dumps({{
            "summary": True,
            "total": len(jobs),
            "ok": ok,
            "gate_failed": gate_failed,
            "error": errors,
        }}) + "\\n")
        sys.stdout.flush()
        if errors > 0:
            return 1
        if gate_failed > 0:
            return 2
        return 0

    if not opts["pos"]:
        sys.stderr.write("stub: missing input\\n")
        return 1
    inp = opts["pos"][0]
    if not os.path.isfile(inp):
        sys.stderr.write(f"stub: failed to read mesh '{{inp}}'\\n")
        return 1
    param_keys = [e.split("=", 1)[0] for e in opts["params"] if "=" in e]
    err = validate_style(opts["shader"], param_keys, opts["light_dir"], opts["ambient"], opts["exposure"])
    if err:
        sys.stderr.write(err + "\\n")
        return 1
    diag, d_err = make_diag(inp, opts["fail_on"], opts["only_object"])
    if d_err:
        sys.stderr.write(d_err + "\\n")
        return 1
    rc = 2 if opts["fail_on"] and not diag.get("gate_passed", True) else 0
    if not opts["stats_only"]:
        png_data = TINY_RGBA_PNG if opts["bg"] == "transparent" else TINY_RGB_PNG
        with open(opts["out"], "wb") as fh:
            fh.write(png_data)
    if opts["stats_json"] == "-":
        sys.stdout.write(json.dumps(diag) + "\\n")
    elif opts["stats_json"]:
        with open(opts["stats_json"], "w", encoding="utf-8") as fh:
            json.dump(diag, fh)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
'''
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class McpClient:
    """Line-delimited JSON-RPC 2.0 helper driving ratshade_mcp.py over stdio."""

    def __init__(self, ratshade_bin: str, extra_env: Optional[Dict[str, str]] = None) -> None:
        env = dict(os.environ)
        env["RATSHADE_BIN"] = ratshade_bin
        if extra_env:
            env.update(extra_env)
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER_SCRIPT)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self._next_id = 1

    def send(self, payload: Dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def send_raw(self, raw_line: str) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(raw_line + "\n")
        self.proc.stdin.flush()

    def recv(self) -> Dict[str, Any]:
        assert self.proc.stdout is not None
        line = self.proc.stdout.readline()
        if not line:
            stderr = self.proc.stderr.read() if self.proc.stderr else ""
            raise AssertionError(f"MCP server closed stdout unexpectedly; stderr={stderr!r}")
        return json.loads(line)

    def request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.send(msg)
        resp = self.recv()
        if resp.get("id") != req_id:
            raise AssertionError(f"Mismatched response id: expected {req_id}, got {resp}")
        return resp

    def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self.send(msg)

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        resp = self.request("tools/call", {"name": name, "arguments": arguments})
        if "error" in resp:
            raise AssertionError(f"Unexpected JSON-RPC error for {name}: {resp['error']}")
        return resp["result"]

    def close(self) -> None:
        if self.proc.poll() is None:
            if self.proc.stdin:
                self.proc.stdin.close()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        for stream in (self.proc.stdout, self.proc.stderr):
            if stream:
                stream.close()


class RatshadeMcpTests(unittest.TestCase):
    tmp_dir_obj: tempfile.TemporaryDirectory[str]
    tmp_dir: Path
    ratshade_bin: str
    clean_cube: Path
    multi_obj: Path
    shifted_cube: Path
    bad_mesh: Path
    client: McpClient

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp_dir_obj = tempfile.TemporaryDirectory(prefix="ratshade_mcp_test_")
        cls.tmp_dir = Path(cls.tmp_dir_obj.name)

        if LIVE_RATSHADE_BIN is not None:
            cls.ratshade_bin = str(Path(LIVE_RATSHADE_BIN).resolve())
        else:
            stub_path = cls.tmp_dir / "fake_ratshade.py"
            write_stub_ratshade(stub_path, support_serve=True)
            cls.ratshade_bin = str(stub_path)

        cls.clean_cube = cls.tmp_dir / "clean_cube.obj"
        cls.multi_obj = cls.tmp_dir / "multi_object.obj"
        cls.shifted_cube = cls.tmp_dir / "shifted_cube.obj"
        cls.bad_mesh = cls.tmp_dir / "bad_mesh.obj"
        cls.clean_cube.write_text(make_clean_cube_obj(), encoding="utf-8")
        cls.multi_obj.write_text(make_multi_object_obj(), encoding="utf-8")
        cls.shifted_cube.write_text(make_shifted_cube_obj(), encoding="utf-8")
        cls.bad_mesh.write_text(make_bad_mesh_obj(), encoding="utf-8")

        cls.client = McpClient(cls.ratshade_bin)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()
        cls.tmp_dir_obj.cleanup()

    def _parse_text_json(self, result: Dict[str, Any]) -> Dict[str, Any]:
        content = result["content"]
        self.assertGreaterEqual(len(content), 1)
        self.assertEqual(content[0]["type"], "text")
        return json.loads(content[0]["text"])

    def _assert_valid_png_block(
        self, block: Dict[str, Any], *, expected_color_type: Optional[int] = None
    ) -> bytes:
        self.assertEqual(block["type"], "image")
        self.assertEqual(block["mimeType"], "image/png")
        raw = base64.b64decode(block["data"])
        self.assertTrue(raw.startswith(PNG_SIGNATURE))
        if expected_color_type is not None:
            self.assertEqual(png_color_type(raw), expected_color_type)
        return raw

    def test_01_initialize_notification_ping_and_tools_list(self) -> None:
        init_resp = self.client.request(
            "initialize",
            {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test"}},
        )
        res = init_resp["result"]
        self.assertEqual(res["protocolVersion"], "2025-03-26")
        self.assertIn("tools", res["capabilities"])
        self.assertEqual(res["serverInfo"]["name"], "ratshade-mcp")
        self.assertEqual(res["serverInfo"]["version"], "1.1.0")

        # Notification must not emit any stdout response; ping reply must arrive next.
        self.client.notify("notifications/initialized")
        ping_resp = self.client.request("ping")
        self.assertEqual(ping_resp["result"], {})

        list_resp = self.client.request("tools/list")
        tools = list_resp["result"]["tools"]
        self.assertEqual(len(tools), 6)
        self.assertEqual({t["name"] for t in tools}, EXPECTED_TOOLS)
        tools_by_name = {t["name"]: t for t in tools}
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertIn("properties", tool["inputSchema"])
        for render_tool in ("ratshade_render", "ratshade_diff"):
            props = tools_by_name[render_tool]["inputSchema"]["properties"]
            for key in ("bg", "bg_gradient", "light_dir", "ambient", "exposure", "params", "ortho"):
                self.assertIn(key, props)
        render_props = tools_by_name["ratshade_render"]["inputSchema"]["properties"]
        for key in ("views", "turntable", "camera", "only_object"):
            self.assertIn(key, render_props)
        inspect_props = tools_by_name["ratshade_inspect"]["inputSchema"]["properties"]
        for key in ("only_object", "up"):
            self.assertIn(key, inspect_props)
        batch_props = tools_by_name["ratshade_batch"]["inputSchema"]["properties"]
        self.assertIn("jobs", batch_props)
        self.assertIn("parallel_jobs", batch_props)
        self.assertIn("input", tools_by_name["ratshade_list_objects"]["inputSchema"]["properties"])
        self.assertIn("shader", tools_by_name["ratshade_list_params"]["inputSchema"]["properties"])

    def test_02_initialize_default_protocol_version(self) -> None:
        other = McpClient(self.ratshade_bin)
        try:
            init_resp = other.request("initialize", {})
            self.assertEqual(init_resp["result"]["protocolVersion"], "2024-11-05")
        finally:
            other.close()

    def test_03_render_inline_image_and_explicit_out(self) -> None:
        result = self.client.call_tool(
            "ratshade_render",
            {
                "input": str(self.clean_cube),
                "shader": "clay",
                "size": "320x240",
                "ssaa": 1,
                "return_image": True,
            },
        )
        self.assertFalse(result["isError"])
        payload = self._parse_text_json(result)
        self.assertEqual(payload["exit_code"], 0)
        self.assertTrue(payload["gate_passed"])
        self.assertIsNone(payload["out_path"])
        self.assertGreater(payload["png_bytes"], 0)
        self.assertIsInstance(payload["diagnostics"], dict)
        self.assertEqual(payload["diagnostics"]["triangle_count"], 12)
        self.assertIsInstance(payload["worker_pid"], int)
        self.assertEqual(len(result["content"]), 2)
        self._assert_valid_png_block(result["content"][1], expected_color_type=2)

        out_file = self.tmp_dir / "explicit_render.png"
        result2 = self.client.call_tool(
            "ratshade_render",
            {
                "input": str(self.clean_cube),
                "out": str(out_file),
                "size": "160x120",
                "return_image": False,
            },
        )
        self.assertFalse(result2["isError"])
        payload2 = self._parse_text_json(result2)
        self.assertEqual(payload2["out_path"], str(out_file))
        self.assertEqual(payload2["worker_pid"], payload["worker_pid"])
        self.assertTrue(out_file.is_file())
        self.assertEqual(len(result2["content"]), 1)

    def test_04_render_gate_failure_returns_non_error(self) -> None:
        result = self.client.call_tool(
            "ratshade_render",
            {
                "input": str(self.bad_mesh),
                "size": "320x240",
                "fail_on": ["non-manifold", "degenerate", "missing-uvs", "max-islands=1"],
                "return_image": True,
            },
        )
        self.assertFalse(result["isError"])
        payload = self._parse_text_json(result)
        self.assertEqual(payload["exit_code"], 2)
        self.assertFalse(payload["gate_passed"])
        diag = payload["diagnostics"]
        self.assertIsInstance(diag, dict)
        self.assertFalse(diag["gate_passed"])
        self.assertGreaterEqual(len(diag["violations"]), 1)
        self.assertEqual(len(result["content"]), 2)
        self._assert_valid_png_block(result["content"][1])

    def test_05_inspect_pass_and_gate_fail(self) -> None:
        pass_res = self.client.call_tool(
            "ratshade_inspect",
            {
                "input": str(self.clean_cube),
                "fail_on": "non-manifold,boundary,degenerate,flipped-normals,missing-uvs,max-islands=1",
            },
        )
        self.assertFalse(pass_res["isError"])
        pass_payload = self._parse_text_json(pass_res)
        self.assertEqual(pass_payload["exit_code"], 0)
        self.assertTrue(pass_payload["gate_passed"])
        self.assertEqual(pass_payload["diagnostics"]["connected_components"], 1)

        fail_res = self.client.call_tool(
            "ratshade_inspect",
            {
                "input": str(self.bad_mesh),
                "fail_on": ["non-manifold", "degenerate", "missing-uvs", "max-islands=1"],
            },
        )
        self.assertFalse(fail_res["isError"])
        fail_payload = self._parse_text_json(fail_res)
        self.assertEqual(fail_payload["exit_code"], 2)
        self.assertFalse(fail_payload["gate_passed"])
        diag = fail_payload["diagnostics"]
        self.assertGreaterEqual(diag["connected_components"], 2)
        self.assertGreaterEqual(diag["non_manifold_edges"], 1)
        self.assertGreaterEqual(diag["degenerate_triangles"], 1)
        self.assertFalse(diag["has_uvs"])

    def test_06_diff_identical_and_changed(self) -> None:
        same_res = self.client.call_tool(
            "ratshade_diff",
            {
                "mesh_a": str(self.clean_cube),
                "mesh_b": str(self.clean_cube),
                "size": "360x120",
                "fail_on_diff": 0.0,
                "return_image": True,
            },
        )
        self.assertFalse(same_res["isError"])
        same_payload = self._parse_text_json(same_res)
        self.assertEqual(same_payload["exit_code"], 0)
        self.assertTrue(same_payload["gate_passed"])
        self.assertEqual(same_payload["metrics"]["changed_pixels"], 0)
        self._assert_valid_png_block(same_res["content"][1])

        diff_res = self.client.call_tool(
            "ratshade_diff",
            {
                "mesh_a": str(self.clean_cube),
                "mesh_b": str(self.shifted_cube),
                "size": "360x120",
                "fail_on_diff": 0.01,
                "return_image": True,
            },
        )
        self.assertFalse(diff_res["isError"])
        diff_payload = self._parse_text_json(diff_res)
        self.assertEqual(diff_payload["exit_code"], 2)
        self.assertFalse(diff_payload["gate_passed"])
        self.assertGreater(diff_payload["metrics"]["changed_pixels"], 0)
        self._assert_valid_png_block(diff_res["content"][1])

    def test_07_batch_mixed_gate_fail_and_error(self) -> None:
        out_clean = self.tmp_dir / "batch_clean.png"
        batch_res = self.client.call_tool(
            "ratshade_batch",
            {
                "defaults": {"size": "160x120"},
                "parallel_jobs": 2,
                "jobs": [
                    {
                        "id": "clean_render",
                        "input": str(self.clean_cube),
                        "out": str(out_clean),
                        "shader": "clay",
                        "fail_on": "non-manifold,boundary,degenerate,missing-uvs",
                    },
                    {
                        "id": "clean_stats",
                        "input": str(self.clean_cube),
                        "stats_only": True,
                        "fail_on": "max-islands=1",
                    },
                    {
                        "id": "bad_gate",
                        "input": str(self.bad_mesh),
                        "stats_only": True,
                        "fail_on": "non-manifold,degenerate,missing-uvs,max-islands=1",
                    },
                ],
            },
        )
        self.assertFalse(batch_res["isError"])
        payload = self._parse_text_json(batch_res)
        self.assertEqual(payload["exit_code"], 2)
        self.assertEqual(len(payload["records"]), 3)
        self.assertEqual([r["id"] for r in payload["records"]], ["clean_render", "clean_stats", "bad_gate"])
        self.assertEqual(payload["summary"]["total"], 3)
        self.assertEqual(payload["summary"]["ok"], 2)
        self.assertEqual(payload["summary"]["gate_failed"], 1)
        self.assertEqual(payload["summary"]["error"], 0)
        self.assertTrue(out_clean.is_file())

        err_res = self.client.call_tool(
            "ratshade_batch",
            {
                "jobs": [
                    {
                        "id": "missing",
                        "input": str(self.tmp_dir / "does_not_exist.obj"),
                        "stats_only": True,
                    }
                ]
            },
        )
        self.assertTrue(err_res["isError"])
        err_payload = self._parse_text_json(err_res)
        self.assertEqual(err_payload["exit_code"], 1)
        self.assertEqual(err_payload["summary"]["error"], 1)

        bad_jobs_res = self.client.call_tool(
            "ratshade_batch",
            {"jobs": [], "parallel_jobs": 65},
        )
        self.assertTrue(bad_jobs_res["isError"])

    def test_08_unknown_tool_bad_binary_and_errors(self) -> None:
        unknown_resp = self.client.request(
            "tools/call", {"name": "no_such_tool", "arguments": {}}
        )
        self.assertIn("error", unknown_resp)
        self.assertEqual(unknown_resp["error"]["code"], -32602)

        missing_input_res = self.client.call_tool(
            "ratshade_inspect", {"input": str(self.tmp_dir / "missing.obj")}
        )
        self.assertTrue(missing_input_res["isError"])
        missing_payload = self._parse_text_json(missing_input_res)
        self.assertEqual(missing_payload["exit_code"], 1)

        bad_args_res = self.client.call_tool("ratshade_render", {})
        self.assertTrue(bad_args_res["isError"])

        self.client.send_raw("{not valid json")
        parse_err = self.client.recv()
        self.assertEqual(parse_err["error"]["code"], -32700)
        self.assertEqual(self.client.request("ping")["result"], {})

        bad_client = McpClient(str(self.tmp_dir / "nonexistent_ratshade_bin"))
        try:
            res = bad_client.call_tool("ratshade_inspect", {"input": str(self.clean_cube)})
            self.assertTrue(res["isError"])
            payload = self._parse_text_json(res)
            self.assertIn("RATSHADE_BIN", payload["error"])
        finally:
            bad_client.close()

    def test_09_list_params_parameterized_render_and_unknown_param(self) -> None:
        default_res = self.client.call_tool("ratshade_list_params", {})
        self.assertFalse(default_res["isError"])
        default_payload = self._parse_text_json(default_res)
        self.assertEqual(default_payload["exit_code"], 0)
        self.assertEqual(default_payload["shader"], "clay")
        self.assertIsInstance(default_payload["params"], list)
        self.assertGreater(len(default_payload["params"]), 0)
        for entry in default_payload["params"]:
            self.assertIsInstance(entry["name"], str)
            self.assertTrue(entry["name"])
            self.assertIn(entry["type"], {"f32", "vec2", "vec3", "vec4", "bool"})

        wire_res = self.client.call_tool("ratshade_list_params", {"shader": "wireframe"})
        self.assertFalse(wire_res["isError"])
        wire_payload = self._parse_text_json(wire_res)
        self.assertEqual(wire_payload["shader"], "wireframe")
        wire_types = {p["name"]: p["type"] for p in wire_payload["params"]}
        self.assertEqual(wire_types.get("wire_color"), "vec3")
        self.assertEqual(wire_types.get("wire_width"), "f32")

        bad_shader_res = self.client.call_tool(
            "ratshade_list_params", {"shader": "no_such_shader_v11"}
        )
        self.assertTrue(bad_shader_res["isError"])
        bad_shader_payload = self._parse_text_json(bad_shader_res)
        self.assertNotEqual(bad_shader_payload["exit_code"], 0)

        pbr_res = self.client.call_tool("ratshade_list_params", {"shader": "pbr"})
        self.assertFalse(pbr_res["isError"])
        pbr_types = {p["name"]: p["type"] for p in self._parse_text_json(pbr_res)["params"]}

        log_path = self.tmp_dir / "stub_serve.jsonl"
        style_client = self.client
        if LIVE_RATSHADE_BIN is None:
            style_client = McpClient(
                self.ratshade_bin, extra_env={"RATSHADE_STUB_LOG": str(log_path)}
            )
        try:
            wire_render_args: Dict[str, Any] = {
                "input": str(self.clean_cube),
                "shader": "wireframe",
                "size": "320x240",
                "bg": "studio",
                "params": {"wire_color": "#c82828", "wire_width": 1.8},
                "return_image": True,
            }
            if "exposure" in wire_types:
                wire_render_args["exposure"] = 1.25
            render_res = style_client.call_tool("ratshade_render", wire_render_args)
            self.assertFalse(render_res["isError"])
            render_payload = self._parse_text_json(render_res)
            self.assertEqual(render_payload["exit_code"], 0)
            self.assertGreater(render_payload["png_bytes"], 0)
            self._assert_valid_png_block(render_res["content"][1])

            pbr_render_args: Dict[str, Any] = {
                "input": str(self.clean_cube),
                "shader": "pbr",
                "size": "240x180",
                "bg": "studio",
                "return_image": True,
            }
            if "key_dir" in pbr_types:
                pbr_render_args["light_dir"] = "-0.65,0.75,0.55"
            if "ambient" in pbr_types:
                pbr_render_args["ambient"] = 0.25
            if "exposure" in pbr_types:
                pbr_render_args["exposure"] = 1.25
            pbr_render_res = style_client.call_tool("ratshade_render", pbr_render_args)
            self.assertFalse(pbr_render_res["isError"])
            self._assert_valid_png_block(pbr_render_res["content"][1])

            normal_res = self.client.call_tool("ratshade_list_params", {"shader": "normal"})
            self.assertFalse(normal_res["isError"])
            normal_types = {p["name"]: p["type"] for p in self._parse_text_json(normal_res)["params"]}
            if normal_types.get("view_space") == "bool":
                normal_render_res = style_client.call_tool(
                    "ratshade_render",
                    {
                        "input": str(self.clean_cube),
                        "shader": "normal",
                        "size": "160x120",
                        "bg": "#10141c",
                        "params": {"view_space": True},
                        "return_image": True,
                    },
                )
                self.assertFalse(normal_render_res["isError"])
                self._assert_valid_png_block(normal_render_res["content"][1])

            diff_res = style_client.call_tool(
                "ratshade_diff",
                {
                    "mesh_a": str(self.clean_cube),
                    "mesh_b": str(self.clean_cube),
                    "shader": "wireframe",
                    "size": "360x120",
                    "bg_gradient": "#2b313d:#12151b",
                    "params": {"wire_color": "#c82828", "wire_width": 1.8},
                    "return_image": True,
                },
            )
            self.assertFalse(diff_res["isError"])
            self._assert_valid_png_block(diff_res["content"][1])

            if LIVE_RATSHADE_BIN is None:
                events = [
                    json.loads(line)
                    for line in log_path.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
                reqs = [e["req"] for e in events if e["req"].get("action") != "ping"]
                pids = {e["pid"] for e in events}
                self.assertEqual(len(pids), 1)
                self.assertEqual(reqs[0]["bg"], "studio")
                self.assertEqual(reqs[0]["exposure"], 1.25)
                self.assertEqual(reqs[0]["params"], {"wire_color": "#c82828", "wire_width": 1.8})
                self.assertEqual(reqs[1]["light_dir"], "-0.65,0.75,0.55")
                self.assertEqual(reqs[1]["ambient"], 0.25)
                self.assertEqual(reqs[1]["exposure"], 1.25)
                self.assertEqual(reqs[2]["params"], {"view_space": True})
                self.assertEqual(reqs[3]["bg_gradient"], "#2b313d:#12151b")
                self.assertEqual(reqs[3]["params"], {"wire_color": "#c82828", "wire_width": 1.8})

            unknown_param_res = style_client.call_tool(
                "ratshade_render",
                {
                    "input": str(self.clean_cube),
                    "shader": "wireframe",
                    "size": "160x120",
                    "params": {"nonexistent_param": 1.0},
                },
            )
            self.assertTrue(unknown_param_res["isError"])
            unknown_payload = self._parse_text_json(unknown_param_res)
            self.assertEqual(unknown_payload["exit_code"], 1)
            self.assertIn("nonexistent_param", unknown_payload["stderr"])

            bad_params_res = style_client.call_tool(
                "ratshade_render",
                {
                    "input": str(self.clean_cube),
                    "params": ["not_an_object"],
                },
            )
            self.assertTrue(bad_params_res["isError"])

            bad_val_res = style_client.call_tool(
                "ratshade_render",
                {
                    "input": str(self.clean_cube),
                    "params": {"wire_width": {"nested": True}},
                },
            )
            self.assertTrue(bad_val_res["isError"])

            bad_bool_res = style_client.call_tool(
                "ratshade_render",
                {
                    "input": str(self.clean_cube),
                    "exposure": True,
                },
            )
            self.assertTrue(bad_bool_res["isError"])
        finally:
            if style_client is not self.client:
                style_client.close()

    def test_10_persistent_worker_reuse_and_list_objects(self) -> None:
        p1_res = self.client.call_tool("ratshade_list_params", {"shader": "clay"})
        self.assertFalse(p1_res["isError"])
        p1 = self._parse_text_json(p1_res)
        worker_pid = p1["worker_pid"]
        self.assertIsInstance(worker_pid, int)
        self.assertGreater(worker_pid, 0)

        objs_res = self.client.call_tool(
            "ratshade_list_objects", {"input": str(self.multi_obj)}
        )
        self.assertFalse(objs_res["isError"])
        objs_payload = self._parse_text_json(objs_res)
        self.assertEqual(objs_payload["exit_code"], 0)
        self.assertEqual(objs_payload["worker_pid"], worker_pid)
        self.assertEqual(
            objs_payload["objects"],
            [
                {"name": "cube_a", "triangles": 12},
                {"name": "cube_b", "triangles": 12},
            ],
        )

        inspect_res = self.client.call_tool(
            "ratshade_inspect",
            {"input": str(self.multi_obj), "only_object": "cube_a"},
        )
        self.assertFalse(inspect_res["isError"])
        inspect_payload = self._parse_text_json(inspect_res)
        self.assertEqual(inspect_payload["worker_pid"], worker_pid)
        self.assertEqual(inspect_payload["diagnostics"]["triangle_count"], 12)
        self.assertEqual(inspect_payload["diagnostics"]["connected_components"], 1)

        render_res = self.client.call_tool(
            "ratshade_render",
            {
                "input": str(self.multi_obj),
                "only_object": "cube_b",
                "size": "160x120",
                "return_image": True,
            },
        )
        self.assertFalse(render_res["isError"])
        render_payload = self._parse_text_json(render_res)
        self.assertEqual(render_payload["worker_pid"], worker_pid)
        self.assertEqual(render_payload["diagnostics"]["triangle_count"], 12)
        self._assert_valid_png_block(render_res["content"][1], expected_color_type=2)

        diff_res = self.client.call_tool(
            "ratshade_diff",
            {
                "mesh_a": str(self.clean_cube),
                "mesh_b": str(self.clean_cube),
                "size": "240x80",
                "return_image": False,
            },
        )
        self.assertFalse(diff_res["isError"])
        diff_payload = self._parse_text_json(diff_res)
        self.assertEqual(diff_payload["worker_pid"], worker_pid)

        missing_obj_res = self.client.call_tool(
            "ratshade_render",
            {"input": str(self.multi_obj), "only_object": "no_such_object"},
        )
        self.assertTrue(missing_obj_res["isError"])

    def test_11_v11_transparent_ortho_views_camera_and_presets(self) -> None:
        trans_res = self.client.call_tool(
            "ratshade_render",
            {
                "input": str(self.clean_cube),
                "shader": "clay",
                "size": "160x120",
                "bg": "transparent",
                "return_image": True,
            },
        )
        self.assertFalse(trans_res["isError"])
        trans_payload = self._parse_text_json(trans_res)
        self.assertEqual(trans_payload["exit_code"], 0)
        self.assertIsInstance(trans_payload["worker_pid"], int)
        self._assert_valid_png_block(trans_res["content"][1], expected_color_type=6)

        ortho_res = self.client.call_tool(
            "ratshade_render",
            {
                "input": str(self.clean_cube),
                "shader": "clay",
                "size": "160x120",
                "ortho": True,
                "return_image": True,
            },
        )
        self.assertFalse(ortho_res["isError"])
        self._assert_valid_png_block(ortho_res["content"][1], expected_color_type=2)

        ortho_diff_res = self.client.call_tool(
            "ratshade_diff",
            {
                "mesh_a": str(self.clean_cube),
                "mesh_b": str(self.shifted_cube),
                "size": "360x120",
                "ortho": True,
                "return_image": True,
            },
        )
        self.assertFalse(ortho_diff_res["isError"])
        self.assertGreater(self._parse_text_json(ortho_diff_res)["metrics"]["changed_pixels"], 0)
        self._assert_valid_png_block(ortho_diff_res["content"][1], expected_color_type=2)

        for label, extra in (
            ("views_6", {"views": 6, "size": "360x240"}),
            ("turntable_4", {"turntable": 4, "size": "320x320"}),
            ("views_uv", {"views": "uv", "shader": "uv_layout", "size": "256x256"}),
            (
                "camera",
                {
                    "camera": "2.5,2.0,2.5:0.5,0.5,0.5:0,1,0",
                    "size": "240x180",
                },
            ),
            ("material_id", {"shader": "material_id", "size": "160x120"}),
            ("island_id", {"shader": "island_id", "size": "160x120"}),
            ("uv_layout", {"shader": "uv_layout", "size": "200x200"}),
        ):
            with self.subTest(mode=label):
                r = self.client.call_tool(
                    "ratshade_render",
                    {"input": str(self.multi_obj), "return_image": True, **extra},
                )
                self.assertFalse(r["isError"], msg=f"{label}: {r['content'][0]['text']}")
                self._assert_valid_png_block(r["content"][1], expected_color_type=2)

        for preset, expected_param in (
            ("material_id", "shading"),
            ("island_id", "shading"),
            ("uv_layout", "oob_color"),
        ):
            lp = self.client.call_tool("ratshade_list_params", {"shader": preset})
            self.assertFalse(lp["isError"])
            names = {p["name"] for p in self._parse_text_json(lp)["params"]}
            self.assertIn(expected_param, names)

        # Validation rejections
        for bad_tool, bad_args in (
            (
                "ratshade_render",
                {"input": str(self.clean_cube), "bg": "transparent", "bg_gradient": "#000:#fff"},
            ),
            (
                "ratshade_render",
                {"input": str(self.clean_cube), "views": 4, "turntable": 4},
            ),
            (
                "ratshade_render",
                {"input": str(self.clean_cube), "camera": "2,2,2:0,0,0", "views": 4},
            ),
            (
                "ratshade_diff",
                {"mesh_a": str(self.clean_cube), "mesh_b": str(self.clean_cube), "bg": "transparent"},
            ),
            (
                "ratshade_diff",
                {"mesh_a": str(self.clean_cube), "mesh_b": str(self.clean_cube), "camera": "2,2,2:0,0,0"},
            ),
            (
                "ratshade_diff",
                {"mesh_a": str(self.clean_cube), "mesh_b": str(self.clean_cube), "views": 4},
            ),
        ):
            bad_res = self.client.call_tool(bad_tool, bad_args)
            self.assertTrue(bad_res["isError"], msg=f"expected error for {bad_tool} {bad_args}")

    def test_12_worker_auto_restart_and_cli_fallback(self) -> None:
        if LIVE_RATSHADE_BIN is not None:
            self.skipTest("crash-injection and legacy-binary fallback tests use stub binaries")

        # 1) Auto-restart once on worker crash mid-session
        crash_sentinel = self.tmp_dir / "crash_once"
        crash_sentinel.write_text("1", encoding="utf-8")
        restart_client = McpClient(
            self.ratshade_bin,
            extra_env={"RATSHADE_STUB_CRASH_ONCE_FILE": str(crash_sentinel)},
        )
        try:
            r1 = restart_client.call_tool("ratshade_list_params", {"shader": "clay"})
            self.assertFalse(r1["isError"])
            pid1 = self._parse_text_json(r1)["worker_pid"]
            self.assertIsInstance(pid1, int)

            # First render triggers exit 137; MCP server restarts once and succeeds.
            r2 = restart_client.call_tool(
                "ratshade_render", {"input": str(self.clean_cube), "return_image": True}
            )
            self.assertFalse(r2["isError"])
            pid2 = self._parse_text_json(r2)["worker_pid"]
            self.assertIsInstance(pid2, int)
            self.assertNotEqual(pid1, pid2)
            self._assert_valid_png_block(r2["content"][1], expected_color_type=2)

            r3 = restart_client.call_tool(
                "ratshade_list_objects", {"input": str(self.multi_obj)}
            )
            self.assertFalse(r3["isError"])
            self.assertEqual(self._parse_text_json(r3)["worker_pid"], pid2)
        finally:
            restart_client.close()

        # 2) Clean fallback to subprocess CLI when binary rejects --serve-jsonl
        cli_only_stub = self.tmp_dir / "legacy_cli_stub.py"
        cli_log = self.tmp_dir / "cli_fallback_argv.jsonl"
        write_stub_ratshade(cli_only_stub, support_serve=False)
        fallback_client = McpClient(
            str(cli_only_stub),
            extra_env={"RATSHADE_STUB_LOG": str(cli_log)},
        )
        try:
            r_obj = fallback_client.call_tool(
                "ratshade_list_objects", {"input": str(self.multi_obj)}
            )
            self.assertFalse(r_obj["isError"])
            p_obj = self._parse_text_json(r_obj)
            self.assertIsNone(p_obj["worker_pid"])
            self.assertEqual(len(p_obj["objects"]), 2)

            r_ren = fallback_client.call_tool(
                "ratshade_render",
                {
                    "input": str(self.multi_obj),
                    "only_object": "cube_a",
                    "bg": "transparent",
                    "ortho": True,
                    "views": 6,
                    "return_image": True,
                },
            )
            self.assertFalse(r_ren["isError"])
            self.assertIsNone(self._parse_text_json(r_ren)["worker_pid"])
            self._assert_valid_png_block(r_ren["content"][1], expected_color_type=6)

            r_bat = fallback_client.call_tool(
                "ratshade_batch",
                {
                    "parallel_jobs": 2,
                    "jobs": [{"id": "j1", "input": str(self.clean_cube), "stats_only": True}],
                },
            )
            self.assertFalse(r_bat["isError"])

            calls = [
                json.loads(line)
                for line in cli_log.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertIn("--list-objects", calls[0])
            self.assertIn("--bg=transparent", calls[1])
            self.assertIn("--ortho", calls[1])
            self.assertIn("--views", calls[1])
            self.assertIn("6", calls[1])
            self.assertIn("--only-object", calls[1])
            self.assertIn("cube_a", calls[1])
            self.assertIn("--jobs", calls[2])
            self.assertIn("2", calls[2])
        finally:
            fallback_client.close()


class ResolveBinaryAutoDownloadTests(unittest.TestCase):
    """Tests for XDG cache reuse and SHA-256-verified auto-download."""

    def _load_module(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("ratshade_mcp_under_test", str(SERVER_SCRIPT))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_cache_hit_and_auto_download_verification(self) -> None:
        import hashlib
        from unittest import mock

        mod = self._load_module()
        with tempfile.TemporaryDirectory(prefix="ratshade_dl_test_") as td:
            root = Path(td)
            cache_home = root / "cache"
            mirror = root / "mirror"
            mirror.mkdir()
            payload = b"#!/bin/sh\necho mock-ratshade\n"
            good_sha = hashlib.sha256(payload).hexdigest()
            (mirror / "ratshade-linux-x86_64").write_bytes(payload)
            (mirror / "SHA256SUMS.txt").write_text(
                f"{good_sha}  ratshade-linux-x86_64\n", encoding="utf-8"
            )

            # 1) Disabled auto-download raises McpToolError cleanly.
            with mock.patch.dict(
                os.environ,
                {
                    "XDG_CACHE_HOME": str(cache_home),
                    "RATSHADE_AUTO_DOWNLOAD": "0",
                    "RATSHADE_BIN": "",
                },
                clear=False,
            ), mock.patch.object(mod.shutil, "which", return_value=None), mock.patch.object(
                mod, "is_executable_file", return_value=False
            ):
                with self.assertRaises(mod.McpToolError):
                    mod.resolve_ratshade_bin()

            # 2) Good SHA-256 downloads, verifies, marks executable, and caches.
            orig_is_exec = mod.is_executable_file
            with mock.patch.dict(
                os.environ,
                {
                    "XDG_CACHE_HOME": str(cache_home),
                    "RATSHADE_AUTO_DOWNLOAD": "1",
                    "RATSHADE_RELEASE_BASE_URL": mirror.as_uri(),
                },
                clear=False,
            ), mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(
                mod.platform, "machine", return_value="x86_64"
            ):
                os.environ.pop("RATSHADE_BIN", None)
                got = mod._auto_download_ratshade_bin()
                self.assertIsNotNone(got)
                assert got is not None
                self.assertTrue(orig_is_exec(got))
                self.assertEqual(Path(got).read_bytes(), payload)

                # Subsequent lookup hits cache without touching network/mirror.
                with mock.patch.object(mod.urllib.request, "urlopen", side_effect=AssertionError("should not download")):
                    self.assertEqual(mod._auto_download_ratshade_bin(), got)

            # 3) Bad SHA-256 fails and leaves no corrupt cached binary.
            bad_cache = root / "bad_cache"
            (mirror / "SHA256SUMS.txt").write_text(
                f"{'0' * 64}  ratshade-linux-x86_64\n", encoding="utf-8"
            )
            with mock.patch.dict(
                os.environ,
                {
                    "XDG_CACHE_HOME": str(bad_cache),
                    "RATSHADE_AUTO_DOWNLOAD": "1",
                    "RATSHADE_RELEASE_BASE_URL": mirror.as_uri(),
                },
                clear=False,
            ), mock.patch.object(mod.platform, "system", return_value="Linux"), mock.patch.object(
                mod.platform, "machine", return_value="x86_64"
            ):
                with self.assertRaises(mod.McpToolError) as ctx:
                    mod._auto_download_ratshade_bin()
                self.assertIn("SHA-256 mismatch", str(ctx.exception))
                expected_cached = bad_cache / "ratshade" / f"v{mod.SERVER_VERSION}" / "ratshade"
                self.assertFalse(expected_cached.exists())


def main() -> int:
    global LIVE_RATSHADE_BIN
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument(
        "--ratshade-bin",
        default=None,
        help="Path to a real ratshade binary for live end-to-end tests.",
    )
    args, remaining = parser.parse_known_args()
    LIVE_RATSHADE_BIN = args.ratshade_bin
    runner = unittest.main(argv=[sys.argv[0], *remaining], exit=False, verbosity=2)
    return 0 if runner.result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
