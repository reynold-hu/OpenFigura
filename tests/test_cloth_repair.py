import json
import subprocess
from pathlib import Path

import pytest

from openfigura.core import engine
from openfigura.core.task import Task
from openfigura.core.ops import cloth


def test_input_restrictions(tmp_path):
    task = Task.create(tmp_path)
    for names,src in [([], "model.blend"), (["Body"], "model.blend"),
                      (["A","A"], "model.blend"), (["A"], "../outside.blend")]:
        with pytest.raises(ValueError):
            engine.cloth_repair(task,"Body",names,src)


@pytest.mark.parametrize("count,status", [(1,"rejected"), (0,"needs_review")])
def test_cloth_audit(tmp_path, monkeypatch, count, status):
    task = Task.create(tmp_path)
    task.artifact("model.blend").write_bytes(b"fixture")
    monkeypatch.setattr(cloth.shutil,"which",lambda _: "blender")

    def run(cmd, **kwargs):
        assert "--disable-autoexec" in cmd
        out = Path(cmd[-1])
        (out/"candidate.blend").write_bytes(b"copy")
        report = {"before":{"1":{"Top":2}}, "after":{"1":{"Top":count}}}
        (out/"audit.json").write_text(json.dumps(report))
    monkeypatch.setattr(subprocess,"run",run)
    result = engine.cloth_repair(task,"Body",["Top"])
    assert result["status"] == status
    assert result["visual_approval"] == "pending"
    assert Task.open(task.root).entries[-1]["step"] == "cloth_repair"
    assert task.artifact("model.blend").read_bytes() == b"fixture"
