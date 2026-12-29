"""Generation and neutral multi-view rendering operations."""
from __future__ import annotations

from pathlib import Path

from openfigura.core import registry
from openfigura.core.ops.common import _model
from openfigura.core.preflight import preflight
from openfigura.core.task import Task, sha256_file


def _plan_generate(task: Task, backend_id: str, params: dict, force: bool,
                   image: Path) -> dict:
    """Read-only preview of the generation chain; never writes or runs a backend."""
    check = preflight(task.root / "input" / image.name)
    backend = registry.get(backend_id)
    caps = backend.capabilities()
    params = params or {}
    steps = [{"step": "preflight",
              "status": "pass" if check["ok"] else "error",
              "writes": [],
              "detail": {"errors": check["errors"], "warnings": check["warnings"],
                         "image": check["info"]}}]
    prepare = callable(getattr(backend, "prepare_input", None))
    info = check["info"] or {}
    preprocess_needed = prepare and not info.get("has_alpha") and params.get("matte", "auto") != "off"
    if prepare:
        steps.append({"step": "preprocess",
                      "status": "planned" if preprocess_needed else "skipped",
                      "writes": ["artifacts/matte_cutout.png"] if preprocess_needed else [],
                      "detail": {"reason": ("input lacks alpha; backend prepares a matte"
                                            if preprocess_needed else
                                            "input already has alpha or matte is off")}})
    steps.append({"step": "generate",
                  "status": "planned",
                  "writes": ["artifacts/model.glb"],
                  "detail": {"backend": backend_id,
                             "hardware": caps.hardware or None,
                             "params": params}})
    would_refuse = not check["ok"] and not force
    would_proceed = check["ok"] or force
    blockers = []
    if not caps.available:
        blockers.append(f"backend unavailable: {caps.reason}")
    if not check["ok"]:
        blockers.append("input preflight failed" + (" (force overrides)" if force else ""))
    return {
        "dry_run": True,
        "executed": False,
        "task": str(task.root),
        "backend": backend_id,
        "input": {"name": image.name, "sha256": sha256_file(image)},
        "available": caps.available,
        "hardware": caps.hardware or None,
        "reason": caps.reason or None,
        "notes": caps.notes or None,
        "force": force,
        "preflight": check,
        "would_refuse": would_refuse,
        "would_proceed": would_proceed and caps.available,
        "blockers": blockers,
        "steps": steps,
        "budget": {
            "credits": 0,
            "wall_time": "uncalibrated; backend-dependent (no local timing yet)",
            "disk": "artifacts/model.glb plus backend intermediates",
            "outputs": ["artifacts/model.glb"],
        },
        "next_steps": ["inspect", "render", "evaluate"],
        "writes": [],
    }


def generate(task: Task, backend_id: str, params: dict | None = None,
             force: bool = False, dry_run: bool = False) -> dict:
    inputs = list((task.root / "input").glob("*"))
    if not inputs:
        raise ValueError("no staged input; copy a reference image first")
    image = next((p for p in inputs if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}), None)
    if image is None:
        raise ValueError("input folder has no readable image")
    locked = (task.root / "design-lock.json").exists() or any(
        entry["step"] == "design_lock" and entry.get("freeze") and entry.get("status") == "review"
        for entry in Task.open(task.root).entries
    )
    if dry_run:
        plan = _plan_generate(task, backend_id, params or {}, force, image)
        if locked:
            plan["would_proceed"] = False
            plan["would_refuse"] = True
            plan["blockers"].append("Start a new task to regenerate a locked character")
        return plan
    if locked:
        raise ValueError("Start a new task to regenerate a locked character")
    check = preflight(task.root / "input" / image.name)
    task.record("preflight", check)
    if not check["ok"] and not force:
        raise RuntimeError("input preflight failed: " + "; ".join(check["errors"])
                           + " (fix the input; force only with good reason)")
    backend = registry.get(backend_id)
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError(f"backend {backend_id!r} unavailable: {caps.reason}")
    params = params or {}
    gen_input = task.root / "input" / image.name
    prepare = getattr(backend, "prepare_input", None)
    if callable(prepare):
        prep = prepare(gen_input, task.artifact("matte.glb"), params)
        if prep is not None:
            prep["input_sha256"] = sha256_file(gen_input)
            prep["status"] = "pass" if prep.get("produced") else "fail"
            if prep.get("produced"):
                prep["output_sha256"] = sha256_file(Path(prep["output"]))
            task.record("preprocess", prep)
            if not prep.get("produced"):
                raise RuntimeError(f"{backend_id} preprocessing exited "
                                   f"{prep.get('exit_code')}; see ledger")
            gen_input = Path(prep["output"])
    out = task.artifact("model.glb")
    ledger = backend.generate(gen_input, out, params)
    if not ledger.get("produced"):
        task.record("generate", {**ledger, "status": "fail"})
        raise RuntimeError(f"{backend_id} exited {ledger['exit_code']}; see ledger")
    ledger["input_sha256"] = sha256_file(gen_input)
    ledger["output_sha256"] = sha256_file(out)
    intermediate_files = [
        out.with_suffix(".ply"),
        out.with_name(out.stem + "_base.png"),
        out.with_name(out.stem + "_normal.png"),
    ]
    view_dir = out.with_suffix(".svviews")
    if view_dir.is_dir():
        intermediate_files.extend(p for p in view_dir.rglob("*") if p.is_file())
    ledger["intermediate_hashes"] = {
        p.relative_to(task.root / "artifacts").as_posix(): sha256_file(p)
        for p in intermediate_files if p.is_file()}
    ledger["status"] = "pass"
    task.record("generate", ledger)
    return ledger


def render(task: Task, views: list[str] | None = None, samples: int = 32,
           facing_deg: int = 0, artifact: str = "model.glb", frame: int = 1) -> dict:
    if not isinstance(frame, int) or frame < 1:
        raise ValueError('frame must be a positive integer')
    glb = _model(task, artifact)
    if not glb.is_file():
        raise FileNotFoundError("run generate first")
    backend = registry.get("blender")
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError(f"render backend unavailable: {caps.reason}")
    render_dir = task.root / "render" if artifact == "model.glb" else task.root / "render" / glb.stem
    if frame != 1:
        render_dir = render_dir / f"frame-{frame}"
    ledger = backend.render_views(glb, render_dir, views=views,
                                  samples=samples, facing_deg=facing_deg, frame=frame)
    ledger["status"] = "pass" if ledger["exit_code"] == 0 and ledger["frames"] else "fail"
    ledger["frame"] = frame
    task.record("render", ledger)
    return ledger
