"""Agent task creation must be safe to retry from another client."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import pytest

from openfigura import cli
from openfigura.core import engine
from openfigura.core.task import Task


@pytest.mark.parametrize("name", ["", ".", "..", "../escape", "a/b", r"..\escape", "C:task", "  "])
def test_task_name_is_one_component(tmp_path, name):
    with pytest.raises(ValueError):
        Task.create(tmp_path / "tasks", name)


def test_atomic_task_claim(tmp_path):
    def claim(_):
        try:
            return Task.create(tmp_path, "same").created_utc
        except ValueError:
            return None
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(claim, range(8)))
    assert [v for v in results if v is not None] == [Task.open(tmp_path / "same").created_utc]


def test_new_never_resets_another_agent_ledger(tmp_path, capsys):
    ref = tmp_path / "ref.png"
    args = ["new", str(ref), "--name", "demo", "-o", str(tmp_path)]
    assert cli.main(args) == 1
    assert not (tmp_path / "demo").exists()
    ref.write_bytes(b"reference")
    assert cli.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    task = Task.open(Path(result["root"]))
    before = (task.root / "provenance.json").read_bytes()
    assert cli.main(args) == 1
    assert (task.root / "provenance.json").read_bytes() == before
    assert task.id == result["task_id"]


def test_material_plan_cli_uses_engine(capsys):
    assert cli.main(["material-plan", "--style", "jelly", "--clear"]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan == engine.material_plan(dict(scope="all", style="jelly", clear=True, bounce=False))
    assert cli.main(["material-plan", "--style", "clay", "--clear"]) == 1
