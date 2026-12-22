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
    "ratshade_diff",
    "ratshade_batch",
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


def make_tiny_png() -> bytes:
    """Return a valid 1x1 RGB PNG using Python stdlib only."""

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    raw = b"\x00\x80\xA0\xC0"
    idat = zlib.compress(raw)
    return PNG_SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def write_stub_ratshade(path: Path) -> None:
    """Create a local fake ratshade v0.5 executable for bazel-free tests."""
    png_b64 = base64.b64encode(make_tiny_png()).decode("ascii")
    script = f'''#!/usr/bin/env python3
import base64
import json
import os
import sys

TINY_PNG = base64.b64decode("{png_b64}")


def parse_flags(argv):
    opts = {{
        "out": "out.png",
        "stats_json": None,
        "stats_only": False,
        "diff_json": None,
        "fail_on": [],
        "fail_on_diff": None,
        "batch": None,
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
        elif k == "--stats-only":
            opts["stats_only"] = True
            i += 1
        elif k in ("--no-ssao", "--use-blend-camera"):
            i += 1
        elif k in ("-s", "--shader", "--size", "--views", "--up", "--ssaa", "--threads", "--yaw", "--pitch", "--fov", "--ssao"):
            i += 1 if v is not None else 2
        else:
            opts["pos"].append(a)
            i += 1
    return opts


def make_diag(path, fail_on):
    text = open(path, "r", encoding="utf-8").read()
    is_bad = "bad" in os.path.basename(path) or "Fin triangle" in text
    diag = {{
        "vertex_count": 28 if is_bad else 8,
        "triangle_count": 26 if is_bad else 12,
        "degenerate_triangles": 1 if is_bad else 0,
        "boundary_edges": 3 if is_bad else 0,
        "non_manifold_edges": 1 if is_bad else 0,
        "bbox_min": [0.0, -0.6, -0.6] if is_bad else [0.0, 0.0, 0.0],
        "bbox_max": [5.0, 1.0, 1.0] if is_bad else [1.0, 1.0, 1.0],
        "connected_components": 2 if is_bad else 1,
        "flipped_winding_edges": 1 if is_bad else 0,
        "inverted_normal_triangles": 0,
        "has_uvs": not is_bad,
        "missing_uv_triangles": 26 if is_bad else 0,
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
    return diag


def main():
    args = sys.argv[1:]
    if args and args[0] == "diff":
        opts = parse_flags(args[1:])
        if len(opts["pos"]) != 2:
            sys.stderr.write("stub: diff expects 2 meshes\\n")
            return 1
        a, b = opts["pos"]
        if not os.path.isfile(a) or not os.path.isfile(b):
            sys.stderr.write("stub: missing diff input\\n")
            return 1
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
        rc = 0
        if opts["fail_on_diff"] is not None:
            passed = ratio <= opts["fail_on_diff"]
            metrics["fail_on_diff"] = opts["fail_on_diff"]
            metrics["gate_passed"] = passed
            if not passed:
                rc = 2
        with open(opts["out"], "wb") as fh:
            fh.write(TINY_PNG)
        if opts["diff_json"]:
            with open(opts["diff_json"], "w", encoding="utf-8") as fh:
                json.dump(metrics, fh)
        return rc

    opts = parse_flags(args)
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
                diag = make_diag(inp, fo_list)
                if fo_list and not diag.get("gate_passed", True):
                    gate_failed += 1
                    status = "gate_failed"
                else:
                    ok += 1
                    status = "ok"
                png_bytes = 0
                if not job.get("stats_only"):
                    out_p = job.get("out", "out.png")
                    with open(out_p, "wb") as out_fh:
                        out_fh.write(TINY_PNG)
                    png_bytes = len(TINY_PNG)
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
    diag = make_diag(inp, opts["fail_on"])
    rc = 2 if opts["fail_on"] and not diag.get("gate_passed", True) else 0
    if not opts["stats_only"]:
        with open(opts["out"], "wb") as fh:
            fh.write(TINY_PNG)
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

    def __init__(self, ratshade_bin: str) -> None:
        env = dict(os.environ)
        env["RATSHADE_BIN"] = ratshade_bin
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
            write_stub_ratshade(stub_path)
            cls.ratshade_bin = str(stub_path)

        cls.clean_cube = cls.tmp_dir / "clean_cube.obj"
        cls.shifted_cube = cls.tmp_dir / "shifted_cube.obj"
        cls.bad_mesh = cls.tmp_dir / "bad_mesh.obj"
        cls.clean_cube.write_text(make_clean_cube_obj(), encoding="utf-8")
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

    def _assert_valid_png_block(self, block: Dict[str, Any]) -> None:
        self.assertEqual(block["type"], "image")
        self.assertEqual(block["mimeType"], "image/png")
        raw = base64.b64decode(block["data"])
        self.assertTrue(raw.startswith(PNG_SIGNATURE))

    def test_01_initialize_notification_ping_and_tools_list(self) -> None:
        init_resp = self.client.request(
            "initialize",
            {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test"}},
        )
        res = init_resp["result"]
        self.assertEqual(res["protocolVersion"], "2025-03-26")
        self.assertIn("tools", res["capabilities"])
        self.assertEqual(res["serverInfo"]["name"], "ratshade-mcp")
        self.assertEqual(res["serverInfo"]["version"], "0.5.0")

        # Notification must not emit any stdout response; ping reply must arrive next.
        self.client.notify("notifications/initialized")
        ping_resp = self.client.request("ping")
        self.assertEqual(ping_resp["result"], {})

        list_resp = self.client.request("tools/list")
        tools = list_resp["result"]["tools"]
        self.assertEqual(len(tools), 4)
        self.assertEqual({t["name"] for t in tools}, EXPECTED_TOOLS)
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertIn("properties", tool["inputSchema"])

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
        self.assertEqual(len(result["content"]), 2)
        self._assert_valid_png_block(result["content"][1])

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
