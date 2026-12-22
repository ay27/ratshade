#!/usr/bin/env python3
"""Run ratshade mesh QA gates and optional base-vs-head diff triptychs for CI/GitHub Actions.

Zero external dependencies (Python 3 stdlib only).
Exit codes:
  0  All checked meshes passed QA gates and diff thresholds.
  1  Runtime, usage, or execution error on one or more meshes.
  2  One or more mesh QA gates or diff thresholds failed.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SUPPORTED_EXTS = (".obj", ".ply", ".stl", ".glb", ".gltf", ".blend", ".fbx")
GLOB_META_RE = re.compile(r"[*?\[\]]")
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def is_supported_mesh(path_str: str) -> bool:
    return Path(path_str).suffix.lower() in SUPPORTED_EXTS


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check 3D meshes with ratshade stats/QA gates and optional visual diffs."
    )
    parser.add_argument(
        "--ratshade-bin",
        default=shutil.which("ratshade") or "ratshade",
        help="Path to ratshade executable.",
    )
    parser.add_argument(
        "--files",
        default="",
        help="Optional glob, newline-, or space-separated list of 3D mesh files.",
    )
    parser.add_argument(
        "--base-ref",
        default="",
        help="Optional git ref for auto-detection and base-vs-head diff triptychs.",
    )
    parser.add_argument(
        "--shader",
        default="clay",
        help="Shader preset or .rsl file for diff triptychs (default: clay).",
    )
    parser.add_argument(
        "--size",
        default="800x600",
        help="Output image dimensions WxH for diff triptychs (default: 800x600).",
    )
    parser.add_argument(
        "--fail-on",
        default="",
        help="Optional comma-separated mesh QA gate rules passed to ratshade --fail-on.",
    )
    parser.add_argument(
        "--fail-on-diff",
        default="",
        help="Optional diff threshold in [0.0, 1.0] passed to ratshade diff --fail-on-diff.",
    )
    parser.add_argument(
        "--artifact-dir",
        default="ratshade-report",
        help="Directory for summary.json, summary.md, stats JSON, and diff PNGs.",
    )
    return parser.parse_args(argv)


def sanitize_slug(path_str: str, index: int) -> str:
    base = path_str.replace("\\", "/").lstrip("./").replace("/", "__")
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._-") or "mesh"
    if len(cleaned) > 80:
        cleaned = cleaned[-80:]
    return f"{index:03d}_{cleaned}"


def md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def run_cmd(cmd: List[str], cwd: Optional[Path] = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        check=False,
    )


def git_repo_root() -> Optional[Path]:
    res = run_cmd(["git", "rev-parse", "--show-toplevel"])
    if res.returncode != 0:
        return None
    root = res.stdout.strip()
    return Path(root) if root else None


def detect_changed_meshes(base_ref: str, repo_root: Optional[Path]) -> Tuple[List[str], Optional[str]]:
    if repo_root is None:
        return [], "Not inside a git repository; no changed 3D files auto-detected."

    if base_ref:
        candidates = [
            ["git", "diff", "--name-only", "--diff-filter=ACMR", f"{base_ref}...HEAD", "--"],
            ["git", "diff", "--name-only", "--diff-filter=ACMR", base_ref, "HEAD", "--"],
        ]
    else:
        candidates = [
            ["git", "diff", "--name-only", "--diff-filter=ACMR", "HEAD", "--"],
        ]

    res: Optional[subprocess.CompletedProcess[str]] = None
    for cmd in candidates:
        attempt = run_cmd(cmd, cwd=repo_root)
        if attempt.returncode == 0:
            res = attempt
            break
        res = attempt

    if res is None or res.returncode != 0:
        detail = (res.stderr or res.stdout).strip() if res is not None else "git diff failed"
        return [], f"git diff failed: {detail}"

    seen = set()
    found: List[str] = []
    for line in res.stdout.splitlines():
        rel = line.strip()
        if not rel or not is_supported_mesh(rel):
            continue
        full = repo_root / rel
        if not full.is_file():
            continue
        try:
            display = str(full.relative_to(Path.cwd()))
        except ValueError:
            display = str(full)
        if display not in seen:
            seen.add(display)
            found.append(display)
    found.sort()
    return found, None


def expand_file_input(raw_files: str) -> List[str]:
    tokens: List[str] = []
    for line in raw_files.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if Path(stripped).exists() and not GLOB_META_RE.search(stripped):
            tokens.append(stripped)
        else:
            tokens.extend(tok for tok in stripped.split() if tok)

    seen = set()
    resolved: List[str] = []
    for tok in tokens:
        if GLOB_META_RE.search(tok):
            matches = sorted(m for m in glob.glob(tok, recursive=True) if os.path.isfile(m))
            for match in matches:
                norm = os.path.normpath(match)
                if norm not in seen:
                    seen.add(norm)
                    resolved.append(norm)
        else:
            norm = os.path.normpath(tok)
            if norm not in seen:
                seen.add(norm)
                resolved.append(norm)
    return resolved


def validate_fail_on_diff(raw: str) -> Tuple[Optional[str], Optional[str]]:
    val = raw.strip()
    if not val:
        return None, None
    try:
        parsed = float(val)
    except ValueError:
        return None, f"Invalid fail-on-diff value '{raw}': expected a finite number in [0.0, 1.0]."
    if not math.isfinite(parsed) or parsed < 0.0 or parsed > 1.0:
        return None, f"Invalid fail-on-diff value '{raw}': expected a finite number in [0.0, 1.0]."
    return val, None


def load_json_if_exists(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def extract_base_file(base_ref: str, repo_root: Path, mesh_path: Path, dest_dir: Path) -> Tuple[Optional[Path], str]:
    try:
        rel_posix = mesh_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return None, "outside_repo"

    spec = f"{base_ref}:{rel_posix}"
    exists_res = run_cmd(["git", "cat-file", "-e", spec], cwd=repo_root)
    if exists_res.returncode != 0:
        return None, "new_file"

    show_res = subprocess.run(
        ["git", "show", spec],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )
    if show_res.returncode != 0:
        return None, "base_read_error"

    out_path = dest_dir / mesh_path.name
    out_path.write_bytes(show_res.stdout)
    return out_path, "ok"


def stderr_summary(proc: subprocess.CompletedProcess[str]) -> str:
    lines = [ln.strip() for ln in (proc.stderr or "").splitlines() if ln.strip()]
    if not lines:
        lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if not lines:
        return f"exit code {proc.returncode}"
    return "; ".join(lines[:3])


def format_ratio(val: Any) -> str:
    if isinstance(val, (int, float)) and math.isfinite(val):
        return f"{val:.4f}"
    return "-"


def build_markdown_summary(summary: Dict[str, Any]) -> str:
    overall = "PASS" if summary["passed"] else "FAIL"
    lines: List[str] = [
        f"## ratshade Mesh Check: {overall}",
        "",
        (
            f"- Checked: `{summary['checked_count']}` | "
            f"Failed: `{summary['failed_count']}` | "
            f"Shader: `{summary['shader']}` | "
            f"Size: `{summary['size']}`"
        ),
    ]
    if summary.get("base_ref"):
        lines.append(f"- Base ref: `{summary['base_ref']}`")
    if summary.get("fail_on"):
        lines.append(f"- QA gate (`--fail-on`): `{summary['fail_on']}`")
    if summary.get("fail_on_diff") is not None:
        lines.append(f"- Diff gate (`--fail-on-diff`): `{summary['fail_on_diff']}`")
    if summary.get("note"):
        lines.append(f"- Note: {md_escape(str(summary['note']))}")
    lines.append("")

    results: List[Dict[str, Any]] = summary["results"]
    if not results:
        lines.append("No 3D mesh files to check.")
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            "| File | Status | Verts | Tris | Degen | Non-Manifold | Islands | Diff Ratio | Diff PNG | Notes |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
        ]
    )
    for item in results:
        stats = item.get("stats") or {}
        diff = item.get("diff") or {}
        verts = str(stats.get("vertex_count", "-"))
        tris = str(stats.get("triangle_count", "-"))
        degen = str(stats.get("degenerate_triangles", "-"))
        non_manifold = str(stats.get("non_manifold_edges", "-"))
        islands = str(stats.get("connected_components", "-"))
        diff_ratio = format_ratio(diff.get("changed_ratio"))
        diff_png = item.get("diff_png") or "-"
        if diff_png != "-":
            diff_png = f"`{md_escape(diff_png)}`"
        notes_parts: List[str] = []
        if item.get("diff_status") == "new_file":
            notes_parts.append("new file (no base diff)")
        elif item.get("diff_status") == "outside_repo":
            notes_parts.append("outside git repo (no base diff)")
        for v in item.get("violations") or []:
            notes_parts.append(str(v))
        for e in item.get("errors") or []:
            notes_parts.append(str(e))
        notes = md_escape("; ".join(notes_parts)) if notes_parts else "ok"
        status_label = "PASS" if item["passed"] else "FAIL"
        lines.append(
            f"| `{md_escape(item['file'])}` | {status_label} | {verts} | {tris} | "
            f"{degen} | {non_manifold} | {islands} | {diff_ratio} | {diff_png} | {notes} |"
        )
    return "\n".join(lines) + "\n"


def write_gh_outputs(outputs: Dict[str, str]) -> None:
    gh_out = os.environ.get("GITHUB_OUTPUT", "").strip()
    if not gh_out:
        return
    with open(gh_out, "a", encoding="utf-8") as fh:
        for key, value in outputs.items():
            clean = str(value).replace("\r", " ").replace("\n", " ")
            fh.write(f"{key}={clean}\n")


def write_gh_summary(markdown: str) -> None:
    gh_sum = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not gh_sum:
        return
    with open(gh_sum, "a", encoding="utf-8") as fh:
        fh.write(markdown)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    base_ref = args.base_ref.strip()
    fail_on = args.fail_on.strip()
    shader = args.shader.strip() or "clay"
    size = args.size.strip() or "800x600"
    artifact_dir = Path(args.artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    stats_dir = artifact_dir / "stats"
    diff_dir = artifact_dir / "diffs"

    fail_on_diff, diff_thresh_err = validate_fail_on_diff(args.fail_on_diff)
    if diff_thresh_err is not None:
        print(f"error: {diff_thresh_err}", file=sys.stderr)
        return 1
    if base_ref.startswith("-"):
        print(f"error: invalid base-ref '{base_ref}': must not start with '-'", file=sys.stderr)
        return 1

    bin_path = args.ratshade_bin
    if not (os.path.isfile(bin_path) and os.access(bin_path, os.X_OK)):
        resolved_bin = shutil.which(bin_path)
        if resolved_bin is None:
            print(f"error: ratshade binary not found or not executable: {bin_path}", file=sys.stderr)
            return 1
        bin_path = resolved_bin

    repo_root = git_repo_root()
    note: Optional[str] = None
    if args.files.strip():
        target_files = expand_file_input(args.files)
    else:
        target_files, note = detect_changed_meshes(base_ref, repo_root)

    results: List[Dict[str, Any]] = []
    has_runtime_error = False
    has_gate_failure = False

    if target_files:
        stats_dir.mkdir(parents=True, exist_ok=True)
        if base_ref:
            diff_dir.mkdir(parents=True, exist_ok=True)

    for idx, file_str in enumerate(target_files, start=1):
        slug = sanitize_slug(file_str, idx)
        mesh_path = Path(file_str)
        entry: Dict[str, Any] = {
            "file": file_str,
            "passed": True,
            "stats_json": None,
            "stats": None,
            "diff_status": "skipped",
            "diff_json": None,
            "diff_png": None,
            "diff": None,
            "violations": [],
            "errors": [],
        }

        if not mesh_path.is_file():
            entry["passed"] = False
            entry["errors"].append(f"file not found: {file_str}")
            has_runtime_error = True
            results.append(entry)
            continue

        # 1. Mesh stats & QA gate check
        stats_json_path = stats_dir / f"{slug}.stats.json"
        stats_cmd = [
            bin_path,
            file_str,
            "--stats-only",
            "--stats-json",
            str(stats_json_path),
        ]
        if fail_on:
            stats_cmd.extend(["--fail-on", fail_on])
        stats_res = run_cmd(stats_cmd)
        stats_data = load_json_if_exists(stats_json_path)
        if stats_data is not None:
            entry["stats_json"] = f"stats/{stats_json_path.name}"
            entry["stats"] = stats_data
            if isinstance(stats_data.get("violations"), list):
                entry["violations"].extend(str(v) for v in stats_data["violations"])

        if stats_res.returncode == 0:
            pass
        elif stats_res.returncode == 2:
            entry["passed"] = False
            has_gate_failure = True
            if not entry["violations"]:
                entry["violations"].append(stderr_summary(stats_res))
        else:
            entry["passed"] = False
            has_runtime_error = True
            entry["errors"].append(f"stats failed: {stderr_summary(stats_res)}")

        # 2. Optional base-vs-head visual diff triptych
        if base_ref:
            if repo_root is None:
                entry["diff_status"] = "outside_repo"
            else:
                with tempfile.TemporaryDirectory(prefix="ratshade_base_") as td:
                    base_file, status = extract_base_file(base_ref, repo_root, mesh_path, Path(td))
                    entry["diff_status"] = status
                    if status == "base_read_error":
                        entry["passed"] = False
                        has_runtime_error = True
                        entry["errors"].append(f"failed to extract {base_ref}:{file_str}")
                    elif base_file is not None:
                        diff_png_path = diff_dir / f"{slug}.diff.png"
                        diff_json_path = diff_dir / f"{slug}.diff.json"
                        diff_cmd = [
                            bin_path,
                            "diff",
                            str(base_file),
                            file_str,
                            "--shader",
                            shader,
                            "--size",
                            size,
                            "--out",
                            str(diff_png_path),
                            "--diff-json",
                            str(diff_json_path),
                        ]
                        if fail_on_diff is not None:
                            diff_cmd.extend(["--fail-on-diff", fail_on_diff])
                        diff_res = run_cmd(diff_cmd)
                        diff_data = load_json_if_exists(diff_json_path)
                        if diff_png_path.is_file():
                            entry["diff_png"] = f"diffs/{diff_png_path.name}"
                        if diff_data is not None:
                            entry["diff_json"] = f"diffs/{diff_json_path.name}"
                            entry["diff"] = diff_data

                        if diff_res.returncode == 0:
                            entry["diff_status"] = "ok"
                        elif diff_res.returncode == 2:
                            entry["diff_status"] = "gate_failed"
                            entry["passed"] = False
                            has_gate_failure = True
                            ratio = diff_data.get("changed_ratio") if diff_data else None
                            if isinstance(ratio, (int, float)) and fail_on_diff is not None:
                                entry["violations"].append(
                                    f"diff changed_ratio {ratio:.4f} exceeds fail-on-diff {fail_on_diff}"
                                )
                            else:
                                entry["violations"].append(stderr_summary(diff_res))
                        else:
                            entry["diff_status"] = "error"
                            entry["passed"] = False
                            has_runtime_error = True
                            entry["errors"].append(f"diff failed: {stderr_summary(diff_res)}")

        results.append(entry)

    checked_count = len(results)
    failed_count = sum(1 for item in results if not item["passed"])
    passed = failed_count == 0

    summary: Dict[str, Any] = {
        "passed": passed,
        "checked_count": checked_count,
        "failed_count": failed_count,
        "base_ref": base_ref or None,
        "shader": shader,
        "size": size,
        "fail_on": fail_on or None,
        "fail_on_diff": float(fail_on_diff) if fail_on_diff is not None else None,
        "report_dir": str(artifact_dir),
        "note": note,
        "results": results,
    }

    summary_json_path = artifact_dir / "summary.json"
    summary_md_path = artifact_dir / "summary.md"
    markdown = build_markdown_summary(summary)
    summary_json_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    summary_md_path.write_text(markdown, encoding="utf-8")

    write_gh_summary(markdown)
    write_gh_outputs(
        {
            "passed": "true" if passed else "false",
            "checked-count": str(checked_count),
            "failed-count": str(failed_count),
            "report-dir": str(artifact_dir),
        }
    )

    print(markdown, end="")
    if has_runtime_error:
        return 1
    if has_gate_failure:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
