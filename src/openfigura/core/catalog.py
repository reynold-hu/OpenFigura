"""Local task catalog and verified cross-task cache lookup (stdlib-only).

Scans a tasks root directory to summarize task workspaces for CLI scripts,
CI checks, and the local Web Studio frontend without ever modifying task state.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from openfigura.core.ops.delivery import _approval_state
from openfigura.core.task import Task, sha256_file

CATALOG_SCHEMA_VERSION = 1


def summarize_task(task_root: Path) -> dict[str, Any]:
    """Return a read-only summary of one task workspace."""
    root = Path(task_root)
    task = Task.open(root)
    input_dir = root / "input"
    artifacts_dir = root / "artifacts"
    render_dir = root / "render"

    inputs = []
    if input_dir.is_dir():
        for item in sorted(input_dir.iterdir()):
            if item.is_file() and item.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                inputs.append({
                    "name": item.name,
                    "relpath": f"input/{item.name}",
                    "bytes": item.stat().st_size,
                })

    artifacts = []
    if artifacts_dir.is_dir():
        for item in sorted(artifacts_dir.glob("*.glb")):
            if item.is_file():
                artifacts.append({
                    "name": item.name,
                    "relpath": f"artifacts/{item.name}",
                    "bytes": item.stat().st_size,
                    "mtime": item.stat().st_mtime,
                })

    renders = []
    if render_dir.is_dir():
        for item in sorted(render_dir.rglob("*.png")):
            if item.is_file():
                renders.append(item.relative_to(root).as_posix())

    input_sha = None
    for entry in task.entries:
        if entry.get("step") == "input" and entry.get("sha256"):
            input_sha = entry["sha256"]
            break

    inspect_ok = None
    triangles = None
    inspect_path = root / "inspect.json"
    if inspect_path.is_file():
        try:
            rep = json.loads(inspect_path.read_text(encoding="utf-8"))
            inspect_ok = rep.get("ok")
            triangles = rep.get("triangles")
        except (OSError, ValueError):
            pass

    score_overall = None
    score_verdict = None
    score_path = root / "scorecard.json"
    if score_path.is_file():
        try:
            sc = json.loads(score_path.read_text(encoding="utf-8"))
            score_overall = sc.get("overall")
            score_verdict = sc.get("verdict")
        except (OSError, ValueError):
            pass

    return {
        "task_id": task.id,
        "root": str(root),
        "created_utc": task.created_utc,
        "input_sha256": input_sha,
        "inputs": inputs,
        "artifacts": artifacts,
        "renders": renders,
        "approval": _approval_state(task),
        "inspect_ok": inspect_ok,
        "triangles": triangles,
        "score_overall": score_overall,
        "score_verdict": score_verdict,
        "entries_count": len(task.entries),
        "last_step": task.entries[-1].get("step") if task.entries else None,
    }


def list_tasks(tasks_root: Path) -> list[dict[str, Any]]:
    """List valid OpenFigura task workspaces under ``tasks_root`` (newest first)."""
    base = Path(tasks_root)
    if not base.is_dir():
        return []
    found: list[dict[str, Any]] = []
    for child in sorted(base.iterdir()):
        if not child.is_dir() or not (child / "provenance.json").is_file():
            continue
        # Export/publish delivery folders carry a copied provenance.json plus
        # export-manifest.json, not a live task workspace.
        if (child / "export-manifest.json").is_file() and not (child / "artifacts").is_dir():
            continue
        try:
            found.append(summarize_task(child))
        except (OSError, ValueError, KeyError):
            continue
    found.sort(key=lambda item: item.get("created_utc") or 0, reverse=True)
    return found


def find_cached_generation(
    tasks_root: Path,
    input_sha256: str,
    backend: str,
    seed: int | None = None,
    res: int | None = None,
) -> dict[str, Any] | None:
    """Find a verified passing generation matching input hash + backend (+ optional seed/res)."""
    base = Path(tasks_root)
    if not base.is_dir():
        return None
    candidates = list_tasks(base)
    for summary in candidates:
        if summary.get("input_sha256") != input_sha256:
            continue
        root = Path(summary["root"])
        task = Task.open(root)
        for entry in reversed(task.entries):
            if entry.get("step") != "generate" or entry.get("status") != "pass":
                continue
            if entry.get("backend") != backend:
                continue
            cmd = str(entry.get("command") or "")
            if seed is not None and f"--seed {seed}" not in cmd:
                continue
            if res is not None and f"--res {res}" not in cmd:
                continue
            out = root / "artifacts" / "model.glb"
            recorded = entry.get("output_sha256")
            if not out.is_file() or not recorded or sha256_file(out) != recorded:
                continue
            return {
                "task_id": task.id,
                "task_root": str(root),
                "artifact": "model.glb",
                "output_sha256": recorded,
                "backend": backend,
                "wall_seconds": entry.get("wall_seconds"),
            }
    return None


def build_catalog(tasks_root: Path) -> dict[str, Any]:
    """Build a versioned catalog payload over all tasks in ``tasks_root``."""
    base = Path(tasks_root)
    tasks = list_tasks(base)
    return {
        "schema_version": CATALOG_SCHEMA_VERSION,
        "generated_utc": time.time(),
        "tasks_root": str(base),
        "count": len(tasks),
        "tasks": tasks,
    }


def write_catalog(tasks_root: Path, dest: Path | None = None) -> Path:
    """Write ``catalog.json`` for ``tasks_root`` and return its path."""
    base = Path(tasks_root)
    target = Path(dest) if dest is not None else base / "catalog.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = build_catalog(base)
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target
