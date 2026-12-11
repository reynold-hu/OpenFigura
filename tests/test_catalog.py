"""Tests for local task catalog and verified cross-task cache lookup."""
from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

from openfigura.core import catalog, engine
from openfigura.core.task import Task, sha256_file
from test_engine import make_minimal_glb


def _write_png(path: Path) -> None:
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))
    header = struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\xff\x00\x00\xff" * 64 for _ in range(64))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def test_catalog_lists_tasks_and_finds_verified_cached_generation(tmp_path):
    img = tmp_path / "ref.png"
    _write_png(img)
    tasks_root = tmp_path / "tasks"
    task = Task.create(tasks_root, name="hero-1")
    input_sha = task.stage_input(img)
    glb = task.artifact("model.glb")
    make_minimal_glb(glb)
    out_sha = sha256_file(glb)
    task.record("generate", {
        "backend": "pixal3d",
        "command": "trellis-cli --seed 42 --res 1024",
        "status": "pass",
        "input_sha256": input_sha,
        "output_sha256": out_sha,
        "wall_seconds": 12.3,
    })
    engine.inspect(task)

    items = catalog.list_tasks(tasks_root)
    assert len(items) == 1
    assert items[0]["task_id"] == "hero-1"
    assert items[0]["inspect_ok"] is True
    assert items[0]["approval"]["status"] == "pending"

    hit = catalog.find_cached_generation(tasks_root, input_sha, "pixal3d", seed=42, res=1024)
    assert hit is not None and hit["task_id"] == "hero-1" and hit["output_sha256"] == out_sha
    assert catalog.find_cached_generation(tasks_root, input_sha, "pixal3d", seed=99) is None

    # Tampered model must NOT return a stale cache hit.
    glb.write_bytes(b"corrupted")
    assert catalog.find_cached_generation(tasks_root, input_sha, "pixal3d", seed=42) is None

    out_file = catalog.write_catalog(tasks_root)
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["schema_version"] == 1 and data["count"] == 1
