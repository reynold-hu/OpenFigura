"""Automated contract tests: CLI/MCP parity, cache isolation, schema v1/v2."""
from __future__ import annotations

import importlib.util
import json
import re
import sqlite3
from pathlib import Path

import pytest

from openfigura.backends.pixal3d import Pixal3DBackend
from openfigura.core import engine, registry
from openfigura.core.contracts import AssetRef
from openfigura.core.task import PROVENANCE_SCHEMA_VERSION, Task, sha256_file
from openfigura.core.workflow import Workflow
from test_engine import make_minimal_glb

ROOT = Path(__file__).resolve().parents[1]


def test_cli_and_mcp_verbs_are_exact_mirrors():
    cli_text = (ROOT / "src/openfigura/cli.py").read_text(encoding="utf-8")
    mcp_text = (ROOT / "src/openfigura/mcp_server.py").read_text(encoding="utf-8")
    cli_cmds = sorted(re.findall(r"""add_parser\(['"]([^'"]+)['"]""", cli_text))
    mcp_tools = sorted(re.findall(r"def (figura_[a-z0-9_]+)\(", mcp_text))
    assert len(cli_cmds) == len(mcp_tools) == 39
    cli_norm = {("new_task" if c == "new" else c.replace("-", "_")) for c in cli_cmds}
    mcp_norm = {t[len("figura_"):] for t in mcp_tools}
    assert cli_norm == mcp_norm


def test_mcp_backends_exposes_notes_like_cli():
    if importlib.util.find_spec("mcp") is None:
        pytest.skip("mcp extra not installed")
    from openfigura.mcp_server import build
    app = build()
    tools = getattr(app, "_tool_manager", None)
    if tools is not None and hasattr(tools, "_tools"):
        fn = tools._tools["figura_backends"].fn
        report = fn()
        assert "pixal3d" in report
        assert "notes" in report["pixal3d"]
    else:
        src = (ROOT / "src/openfigura/mcp_server.py").read_text(encoding="utf-8")
        assert '"notes": caps.notes or None' in src


def test_pixal3d_capabilities_declares_facing_convention(tmp_path, monkeypatch):
    rt = tmp_path / "trellis-cli"
    rt.write_text("fake", encoding="utf-8")
    md = tmp_path / "models"
    md.mkdir()
    monkeypatch.setenv("OPENFIGURA_PIXAL_RUNTIME", str(rt))
    monkeypatch.setenv("OPENFIGURA_PIXAL_MODELS", str(md))
    caps = Pixal3DBackend().capabilities()
    assert caps.available
    assert caps.notes["facing"] == "+Y"
    assert caps.notes["render_facing_deg"] == "180"


def test_unimate_does_not_leak_personal_desktop_path_when_env_unset(monkeypatch):
    monkeypatch.delenv("OPENFIGURA_UNIMATE_HOME", raising=False)
    monkeypatch.delenv("OPENFIGURA_UNIMATE_PYTHON", raising=False)
    monkeypatch.delenv("OPENFIGURA_UNIMATE_CKPT", raising=False)
    caps = registry.probe("unimate")
    assert not caps.available
    assert "Desktop" not in json.dumps(caps.notes or {})


def test_execute_allows_fbx_preset_use_case_regions_and_new_verbs():
    steps = engine._EXEC_STEPS
    assert "fbx_preset" in steps["export"]["allowed"]
    assert "use_case" in steps["mesh"]["allowed"]
    assert "backend" in steps["mesh"]["allowed"]
    assert "regions" in steps["animate"]["allowed"]
    for verb in ("print_check", "score", "evaluate", "compare", "pack", "print_prep"):
        assert verb in steps


def test_execute_runs_print_check_and_score_with_caching(tmp_path):
    task = Task.create(tmp_path, name="exec-qa")
    glb = task.artifact("model.glb")
    make_minimal_glb(glb)
    ref = AssetRef("artifacts/model.glb", sha256_file(glb), "model", "generate").to_dict()
    first = engine.execute(task, "score", [ref], {"artifact": "model.glb", "params": {"profile": "default"}})
    assert first["status"] == "pass" and first["cached_from"] is None
    second = engine.execute(task, "score", [ref], {"artifact": "model.glb", "params": {"profile": "default"}})
    assert second["status"] == "pass" and second["cached_from"] == first["stage_id"]


def test_domain_cache_isolation_unrelated_module_edit_keeps_generation_cache(monkeypatch):
    changed = set()
    monkeypatch.setattr(engine, "sha256_file", lambda p: "b" * 64 if p.name in changed else "a" * 64)
    gen_v1 = engine._backend_version("pixal3d")
    exp_v1 = engine._backend_version("export-snapshot")
    # Modifying delivery.py invalidates export-snapshot, NOT pixal3d!
    changed.add("delivery.py")
    assert engine._backend_version("export-snapshot") != exp_v1
    assert engine._backend_version("pixal3d") == gen_v1


def test_provenance_writes_schema_version_1(tmp_path):
    task = Task.create(tmp_path, name="schema-check")
    raw = json.loads((task.root / "provenance.json").read_text(encoding="utf-8"))
    assert raw["schema_version"] == PROVENANCE_SCHEMA_VERSION == 1


def test_workflow_auto_migrates_v1_database_to_v2_indexed_cache(tmp_path):
    task = Task.create(tmp_path, name="migrate-v1")
    db = task.root / "workflow.sqlite3"
    # Build a legacy v1 SQLite database manually.
    sample = {
        "schema_version": 1, "stage_id": "legacy1", "task_id": task.id,
        "step": "inspect", "inputs": [], "params": {}, "backend": "stdlib-inspect",
        "backend_version": "v1", "cache_key": "k" * 64, "status": "pass",
        "attempt": 1, "outputs": [], "cached_from": None, "resumed_from": None,
        "reason": None, "updated_utc": 1.0,
    }
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE stages (stage_id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        conn.execute("CREATE TABLE events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, stage_id TEXT NOT NULL, payload TEXT NOT NULL)")
        conn.execute("CREATE TABLE metadata (task_id TEXT NOT NULL)")
        conn.execute("INSERT INTO metadata VALUES (?)", (task.id,))
        conn.execute("INSERT INTO stages VALUES (?, ?)", ("legacy1", json.dumps(sample)))
        conn.execute("PRAGMA user_version = 1")
    wf = Workflow(task.root)
    assert wf.status("legacy1")["stage_id"] == "legacy1"
    with sqlite3.connect(db) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
        row = conn.execute("SELECT cache_key, status FROM stages WHERE stage_id = 'legacy1'").fetchone()
        assert row == ("k" * 64, "pass")
        indexes = [r[1] for r in conn.execute("PRAGMA index_list(stages)").fetchall()]
        assert "idx_stages_cache_key" in indexes
