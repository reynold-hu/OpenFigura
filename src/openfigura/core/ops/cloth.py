"""Non-destructive, task-local cloth correction."""
import json
from pathlib import Path
import shutil
import subprocess
import time
import uuid

from openfigura.core.task import Task, sha256_file


def cloth_repair(task: Task, body: str, garments: list[str], artifact: str = "model.blend") -> dict:
    if (not isinstance(garments, list) or not garments or
            not all(isinstance(n, str) and n.strip() for n in [body, *garments]) or
            len(set([body, *garments])) != 1 + len(garments)):
        raise ValueError("Provide distinct body and clothing mesh object names")
    if Path(artifact).name != artifact or "\\" in artifact or not artifact.endswith(".blend"):
        raise ValueError("Expected a .blend filename")
    src = task.artifact(artifact)
    parent = task.root / "diagnostics"
    if src.is_symlink() or src.parent.is_symlink() or not src.is_file() or parent.is_symlink():
        raise ValueError("Expected task-local input and output")
    worker = Path(__file__).resolve().parents[2] / "backends" / "cloth_worker.py"
    started = time.monotonic()
    out = parent / ("cloth-" + uuid.uuid4().hex)
    out.mkdir(parents=True)
    request = dict(body=body, garments=garments)
    (out / "request.json").write_text(json.dumps(request), encoding="utf-8")
    entry = dict(**request, status="fail", visual_approval="pending",
                 directory=str(out.relative_to(task.root)), source_sha256=sha256_file(src),
                 worker_sha256=sha256_file(worker))
    binary = shutil.which("blender")
    try:
        if not binary:
            raise FileNotFoundError("Blender not on PATH")
        cmd = [binary, "-b", "--factory-startup", "--disable-autoexec", str(src.resolve()),
               "-t", "4", "--python-exit-code", "1", "-P", str(worker), "--", str(out.resolve())]
        with (out / "worker.log").open("wb") as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=900, check=True)
        report = json.loads((out / "audit.json").read_text())
        for stage in ("before", "after"):
            rows = report[stage]
            if not rows or any(set(row) != set(garments) for row in rows.values()):
                raise ValueError("Incomplete cloth audit")
            entry[stage] = sum(sum(row.values()) for row in rows.values())
        if report["before"].keys() != report["after"].keys():
            raise ValueError("Mismatched timelines")
        entry["intersection_frames"] = sum(any(row.values()) for row in report["after"].values())
        entry["frames"] = len(report["after"])
        entry["candidate_sha256"] = sha256_file(out / "candidate.blend")
        entry["audit_sha256"] = sha256_file(out / "audit.json")
        entry["status"] = "rejected" if entry["intersection_frames"] else "needs_review"
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        entry["error"] = str(exc)
    entry["seconds"] = time.monotonic() - started
    task.record("cloth_repair", entry)
    return entry
