import pytest
from openfigura.core import engine
from openfigura.core.task import Task


@pytest.mark.parametrize("roots", [[], ["Arm", "Arm"], ["--"], [None]])
def test_reject_invalid_roots(tmp_path, roots):
    with pytest.raises(ValueError):
        engine.skin_repair(Task.create(tmp_path), roots)


def test_local_inputs_only(tmp_path, monkeypatch):
    t = Task.create(tmp_path)
    with pytest.raises(ValueError):
        engine.skin_repair(t, ["Arm"], "../outside.blend")
    t.artifact("model.blend").write_bytes(b"fixture")
    monkeypatch.setattr("shutil.which", lambda _: None)
    assert engine.skin_repair(t, ["Arm"])["status"] == "unavailable"
    assert t.artifact("model.blend").read_bytes() == b"fixture"
