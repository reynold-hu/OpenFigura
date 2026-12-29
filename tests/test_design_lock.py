import json
from types import SimpleNamespace
from pathlib import Path
import shutil

import pytest

from openfigura.core import engine
from openfigura.core.task import Task, sha256_file
from openfigura.core.ops.design import require_design
from openfigura.core.design_lock import measure, violations


@pytest.fixture
def character(tmp_path, monkeypatch):
    Image = pytest.importorskip("PIL.Image")
    pytest.importorskip("numpy")
    task=Task.create(tmp_path)
    view=task.artifact("model.svviews")
    view.mkdir()
    image=Image.new("RGBA",(200,200))
    image.paste("white",(60,10,140,190))
    image.paste("red",(95,12,105,20))
    image.save(view/"input.png")
    (view/"transforms.json").write_text(json.dumps({"frames":[{"file_path":"input.png"}]}))
    inp=task.stage_input(view/"input.png")
    refs={p.name:sha256_file(p) for p in view.iterdir()}
    static=task.artifact("model.glb")
    static.write_bytes(b"fixture")
    digest=sha256_file(static)
    projected=task.artifact("model-refined.glb")
    projected.write_bytes(b"projected")
    task.record("generate",dict(input_sha256=inp,output_sha256=digest,backend="pixal3d",
        status="pass",intermediate_hashes={"model.svviews/"+k:v for k,v in refs.items()}))
    task.record("refine_texture",dict(input_sha256=digest,output_sha256=sha256_file(projected),
        geometry_unchanged=True,non_basecolor_buffers_identical=True,status="pass",reference_hashes=refs))

    def fake(cmd,**kwargs):
        shutil.copyfile(view/"input.png",cmd[-1])
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr("subprocess.run",fake)
    assert engine.design_lock(task,freeze=True)["status"]=="review"
    return task


def test_design_drift(character):
    from PIL import Image
    source=character.artifact("model.svviews/input.png")
    img=Image.open(source)
    img.paste("white",(95,12,105,20))
    img.paste("blue",(60,51,140,95))
    result=character.root/"changed.png"
    img.save(result)
    failures=violations(measure(source,result),frozen=True)
    assert "red_accent" in failures
    assert "upper.color" in failures


def test_lookalike_without_lineage_cannot_ship(character,tmp_path):
    model=character.artifact("other.glb")
    model.write_bytes(b"different")
    engine.design_lock(character,model.name)
    with pytest.raises(ValueError,match="verified transfer"):
        engine.export(character,tmp_path/"delivery",artifact=model.name)
    with pytest.raises(ValueError,match="verified transfer"):
        engine.review(character,"approved","artist",artifact=model.name)
    character.record("transfer_rig",dict(status="pass",
        target_sha256=sha256_file(character.artifact("model-refined.glb")),
        output_sha256=sha256_file(model)))
    require_design(character,model.name)
    model.write_bytes(b"changed")
    with pytest.raises(ValueError):
        require_design(character,model.name)


@pytest.mark.parametrize("file",["input/input.png","artifacts/model.svviews/input.png",
    "artifacts/model-refined.glb","design-lock.json"])
def test_changed_baseline_is_blocked(character,file):
    (character.root/file).write_bytes(b"changed")
    with pytest.raises(ValueError):
        require_design(character,"model-refined.glb")


def test_lock_does_not_allow_overwrite(character):
    with pytest.raises(FileExistsError):
        engine.design_lock(character,freeze=True)
    plan = engine.generate(character, "pixal3d", force=True, dry_run=True)
    assert plan["would_refuse"] and not plan["would_proceed"]
    assert any("locked character" in b for b in plan["blockers"])
    with pytest.raises(ValueError,match="locked character"):
        engine.generate(character,"pixal3d",force=True)
    with pytest.raises(ValueError):
        engine.design_lock(character,"../wrong.blend")


def test_portrait_lineage_rejects_alternate_source_and_changed_copy(tmp_path):
    from openfigura.core.ops.design import _portrait_matches
    task = Task.create(tmp_path)
    source = task.root / 'input' / 'portrait.png'
    source.write_bytes(b'original')
    digest = sha256_file(source)
    entry = dict(tone='portrait', portrait_source='input/portrait.png', portrait_sha256=digest)
    assert _portrait_matches(task, {}, digest)
    assert _portrait_matches(task, entry, digest)
    assert not _portrait_matches(task, entry, 'different')
    source.write_bytes(b'changed')
    assert not _portrait_matches(task, entry, digest)
