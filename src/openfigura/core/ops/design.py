"""Opt-in character design baseline and post-stage rejection for Pixal3D tasks."""
import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from openfigura.core.design_lock import measure, violations
from openfigura.core.task import Task, sha256_file
from openfigura.core.ops.common import _model


def _local(task, name):
    path = task.root / name
    if not path.resolve().is_relative_to(task.root.resolve()) or path.is_symlink():
        raise ValueError("Expected task-owned file")
    return path


def _reference(task):
    entry, = [e for e in task.entries if e["step"] == "input"]
    original = _local(task, entry["file"])
    digest = sha256_file(original)
    if entry["sha256"] != digest:
        raise ValueError("Original changed")
    lineage = {digest}
    model = sha256_file(_local(task,"artifacts/model.glb"))
    for e in task.entries:
        if e.get("status") != "pass" or e.get("input_sha256") not in lineage:
            continue
        if e["step"] == "preprocess":
            lineage.add(e["output_sha256"])
        if (e["step"] in ("generate","verified_generation_cache") and
                e.get("backend")=="pixal3d" and e["output_sha256"] == model):
            hashes = e["intermediate_hashes"]
            break
    else:
        raise ValueError("No verified generation for the staged reference")
    files = {}
    for key in ("input.png","transforms.json"):
        name = "model.svviews/"+key
        path = _local(task,"artifacts/"+name)
        if sha256_file(path) != hashes[name]:
            raise ValueError("Reference camera or image changed")
        files[key] = path
    view, = json.loads(files["transforms.json"].read_text())["frames"]
    if view["file_path"] != "input.png":
        raise ValueError("Expected one calibrated input.png")
    return digest, files


def _portrait_matches(task, entry, reference):
    """A second exposure may be previewed but cannot define the frozen design."""
    if entry.get("tone") != "portrait":
        return True
    if entry.get("portrait_sha256") != reference or not entry.get("portrait_source"):
        return False
    source = _local(task, entry["portrait_source"])
    return source.is_file() and sha256_file(source) == reference


def design_lock(task: Task, artifact="model-refined.glb", freeze=False, *, _diagnostic=False):
    """Freeze a reference-projected rest asset or check a derived rest candidate."""
    lock = task.root/"design-lock.json"
    if freeze and (lock.exists() or lock.is_symlink()):
        raise FileExistsError("Design already locked. Start a new task for a new design.")
    if type(freeze) is not bool:
        raise ValueError("freeze must be boolean")
    if freeze and any(e["step"]=="design_lock" and e.get("freeze") and
                      e.get("status")=="review" for e in Task.open(task.root).entries):
        raise ValueError("Cannot replace an existing design baseline")
    reference, files = _reference(task)
    if not isinstance(artifact,str) or "\\" in artifact or ".." in Path(artifact).parts:
        raise ValueError("Expected task-owned artifact")
    if _diagnostic:
        if freeze or not artifact.startswith("diagnostics/repair-") or not artifact.endswith("/candidate.blend"):
            raise ValueError("Expected repair diagnostic")
        model = _local(task,artifact)
    else:
        model = _local(task,"artifacts/"+artifact)
    if (not _diagnostic and model.parent != task.root/"artifacts") or model.suffix not in (".blend",".glb"):
        raise ValueError("Expected a local model filename")
    digest = sha256_file(model)
    if freeze:
        _model(task,artifact)
        if not any(e["step"]=="refine_texture" and e.get("status")=="pass" and
                   e.get("input_sha256")==sha256_file(task.artifact("model.glb")) and
                   e.get("output_sha256")==digest and e.get("geometry_unchanged") and
                   e.get("non_basecolor_buffers_identical") and
                   _portrait_matches(task, e, reference) and
                   all(e["reference_hashes"].get(k)==sha256_file(p) for k,p in files.items())
                   for e in task.entries):
            raise ValueError("Only verified same-geometry reference projection can become a baseline")
    else:
        baseline = read_lock(task)
    folder = task.root/"design-checks"/uuid.uuid4().hex
    if folder.parent.is_symlink():
        raise ValueError("Unsafe diagnostics directory")
    folder.mkdir(parents=True)
    output = folder/"front.png"
    worker = Path(__file__).resolve().parents[2]/"backends"/"design_render.py"
    record = dict(artifact=artifact, artifact_sha256=digest, reference_sha256=reference,
                  freeze=freeze, worker_sha256=sha256_file(worker), visual_approval="pending",
                  scope="calibrated front base color and silhouette only",status="fail")
    started = time.monotonic()
    try:
        cmd = [shutil.which("blender") or "blender","-b","--factory-startup","--disable-autoexec",
               "--python-exit-code","1","-P",str(worker),"--",str(model),str(files["transforms.json"]),str(output)]
        run = subprocess.run(cmd,capture_output=True,timeout=300)
        record["exit_code"] = run.returncode
        if run.returncode or not output.is_file():
            raise RuntimeError((run.stdout+run.stderr).decode(errors="replace")[-600:])
        if sha256_file(model)!=digest or _reference(task)[0]!=reference:
            raise ValueError("Inputs changed during rendering")
        scores = measure(files["input.png"],output)
        failures = violations(scores)
        record.update(scores=scores,front=output.relative_to(task.root).as_posix(),
                      front_sha256=sha256_file(output))
        if not freeze:
            delta = measure(_local(task,baseline["front"]),output)
            failures.extend("locked."+k for k in violations(delta,frozen=True))
            record.update(drift=delta,baseline_sha256=baseline["artifact_sha256"])
        record.update(status="rejected" if failures else "review",failures=failures)
        if freeze and not failures:
            with lock.open("x") as fp:
                json.dump(record,fp,indent=2)
            record["lock_sha256"] = sha256_file(lock)
    except Exception as exc:
        record.update(status="fail",error=str(exc))
        raise
    finally:
        record["seconds"]=time.monotonic()-started
        task.record("design_lock",record)
    return record


def read_lock(task):
    lock = _local(task,"design-lock.json")
    if not lock.is_file():
        raise ValueError("Design lock missing")
    if not any(e["step"]=="design_lock" and e.get("lock_sha256")==sha256_file(lock)
               and e.get("status")=="review" and e.get("freeze") for e in task.entries):
        raise ValueError("Design lock missing or altered")
    record=json.loads(lock.read_text())
    if (_reference(task)[0]!=record["reference_sha256"] or
        sha256_file(_local(task,record["front"]))!=record["front_sha256"] or
        sha256_file(_model(task,record["artifact"]))!=record["artifact_sha256"]):
        raise ValueError("Design baseline changed")
    return record


def require_design(task,artifact, *, staged_digest=None):
    current=Task.open(task.root)
    if not any(e["step"]=="design_lock" and e.get("freeze") and e.get("status")=="review"
               for e in current.entries) and not (task.root/"design-lock.json").exists():
        return
    baseline=read_lock(current)
    digest=staged_digest or sha256_file(_model(current,artifact))
    checks=[e for e in current.entries if e["step"]=="design_lock" and e["artifact_sha256"]==digest]
    if not checks or checks[-1]["status"]!="review":
        raise ValueError("Design check missing or rejected")
    if digest!=baseline["artifact_sha256"] and not any(
        e["step"]=="transfer_rig" and e.get("target_sha256")==baseline["artifact_sha256"]
        and e.get("output_sha256")==digest and e.get("status")=="pass" for e in current.entries
    ):
        raise ValueError("No verified transfer from the frozen design")
