"""Shared helpers used across engine operation modules."""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from openfigura.core.task import Task

SUPPORTED_FORMATS = ('glb', 'fbx', 'obj', 'stl', 'usd')


def _model(task: Task, artifact: str) -> Path:
    if Path(artifact).name != artifact or "\\" in artifact or not artifact.endswith(".glb"):
        raise ValueError("artifact must be a GLB filename inside artifacts")
    return task.artifact(artifact)


def _quarantine_candidate(task: Task, output: Path) -> list[str]:
    """Preserve rejected tool-owned files outside normal deliverable paths."""
    files = [p for p in (output, output.with_suffix('.blend')) if p.is_file()]
    if not files:
        return []
    folder = task.root / 'artifacts' / 'rejected' / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    rejected = []
    for path in files:
        dest = folder / path.name
        shutil.move(str(path), str(dest))
        rejected.append(dest.relative_to(task.root).as_posix())
    return rejected


def _quarantine_files(task: Task, files: list[Path]) -> list[str]:
    """Move rejected tool-owned candidates out of deliverable paths, preserving them."""
    present = [p for p in files if p.is_file()]
    if not present:
        return []
    folder = task.root / 'artifacts' / 'rejected' / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    moved = []
    for path in present:
        dest = folder / path.name
        shutil.move(str(path), str(dest))
        moved.append(dest.relative_to(task.root).as_posix())
    return moved
