def skin_repair(task, roots, artifact="model.blend"):
    """Experimental Blender candidate. Never promote an unreviewed mesh."""
    import json
    import shutil
    import subprocess
    import time
    import uuid
    from pathlib import Path
    from openfigura.core.task import sha256_file

    if not isinstance(roots, list) or not roots or not all(
        isinstance(n, str) and n.strip() and not n.startswith("-") for n in roots
    ) or len(set(roots)) != len(roots):
        raise ValueError("Provide distinct arm bone names")
    if Path(artifact).name != artifact or "\\" in artifact or not artifact.endswith(".blend"):
        raise ValueError("Expected a .blend filename")
    src = task.artifact(artifact)
    if src.is_symlink() or src.parent.is_symlink() or not src.is_file():
        raise ValueError("Expected a local Blender artifact")
    parent = task.root / "diagnostics"
    if parent.is_symlink():
        raise ValueError("Unsafe diagnostics path")
    parent.mkdir(exist_ok=True)
    out = parent / ("repair-" + uuid.uuid4().hex)
    worker = Path(__file__).resolve().parents[2] / "backends" / "repair_worker.py"
    binary = shutil.which("blender")
    started = time.monotonic()
    entry = dict(status="unavailable", source_sha256=sha256_file(src), roots=roots,
                 worker_sha256=sha256_file(worker), visual_approval="pending")
    if binary:
        cmd = [binary, "-b", "--factory-startup", "--disable-autoexec", str(src.resolve()),
               "--python-exit-code", "1", "-P", str(worker), "--", str(out.resolve()), *roots]
        if (task.root/"design-lock.json").exists() or any(
                e["step"]=="design_lock" and e.get("freeze") and e.get("status")=="review"
                for e in task.entries):
            from .design import read_lock
            read_lock(task)
            cmd.append("--preserve-shape")
            entry["preserve_shape"] = True
        entry.update(status="fail", directory=str(out.relative_to(task.root)))
        try:
            run = subprocess.run(cmd, capture_output=True, timeout=600)
            entry["exit_code"] = run.returncode
            if run.returncode:
                entry["error"] = (run.stdout + run.stderr).decode(errors="replace")[-1200:]
            else:
                report = json.loads((out / "report.json").read_text())
                entry["candidate_sha256"] = sha256_file(out / "candidate.blend")
                if sha256_file(src) != entry["source_sha256"]:
                    raise ValueError("Input changed")
                if entry.get("preserve_shape"):
                    from .design import design_lock
                    result = design_lock(task, entry["directory"] + "/candidate.blend",
                                         _diagnostic=True)
                    entry["design_check"] = result["front"]
                    if result["status"] != "review":
                        entry.update(status="rejected", failures=result["failures"], report=report)
                    else:
                        entry.update(report=report, status=report["status"])
                else:
                    entry.update(report=report, status=report["status"])
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired, KeyError) as exc:
            entry["error"] = str(exc)
    else:
        entry["error"] = "Blender not on PATH"
    entry["seconds"] = time.monotonic() - started
    task.record("skin_repair", entry)
    return entry
