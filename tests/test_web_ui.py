"""End-to-end tests for the local Web Studio server (stdlib-only, no network)."""
from __future__ import annotations

import base64
import json
import struct
import threading
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

import pytest

from openfigura.core import registry
from openfigura.core.registry import Capabilities
from openfigura.web.server import create_server
from test_engine import make_minimal_glb


def _make_png_bytes(width: int = 512, height: int = 512) -> bytes:
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    row = b"\x00" + b"\x80\x80\x80\xff" * width
    raw = row * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, level=1)) + chunk(b"IEND", b""))


class _FakeGenBackend:
    id = "fake-studio-gen"
    kind = "generate"

    def capabilities(self) -> Capabilities:
        return Capabilities(True, hardware="cpu", notes={"facing": "+Y"})

    def generate(self, input_png: Path, output_glb: Path, params: dict | None = None) -> dict:
        make_minimal_glb(output_glb)
        return {"backend": self.id, "command": "fake-gen", "exit_code": 0,
                "wall_seconds": 0.01, "stderr_tail": "", "artifact": str(output_glb), "produced": True}


def _http(url: str, payload: dict | None = None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read(), resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get("Content-Type", "")


@pytest.fixture
def studio(tmp_path):
    srv = create_server(tmp_path / "tasks", host="127.0.0.1", port=0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{srv.server_port}"
    try:
        yield base_url, tmp_path / "tasks"
    finally:
        srv.shutdown()
        srv.server_close()


def test_web_studio_full_non_agent_workflow(studio, monkeypatch):
    base_url, tasks_root = studio
    registry.register("fake-studio-gen", _FakeGenBackend, "fake generator for web studio test")

    # 1. Index HTML, logo static assets & health/system endpoints
    code, body, ctype = _http(base_url + "/")
    assert code == 200 and "text/html" in ctype and b"OpenFigura Local Studio" in body
    code, logo_bytes, ltype = _http(base_url + "/static/logo-wordmark.png")
    assert code == 200 and logo_bytes[:4] == b"\x89PNG" and "image/png" in ltype
    code, _, _ = _http(base_url + "/static/../server.py")
    assert code in {400, 404}
    code, body, _ = _http(base_url + "/api/health")
    assert code == 200 and json.loads(body)["ok"] is True
    code, body, _ = _http(base_url + "/api/system")
    assert code == 200 and "backends" in json.loads(body)

    # 2. Upload reference image -> creates task & returns preflight
    png_b64 = base64.b64encode(_make_png_bytes(512, 512)).decode("ascii")
    code, body, _ = _http(base_url + "/api/tasks", {
        "name": "studio-hero",
        "filename": "hero.png",
        "content_base64": "data:image/png;base64," + png_b64,
    })
    assert code == 201
    created = json.loads(body)
    assert created["task"]["task_id"] == "studio-hero"
    assert created["preflight"]["ok"] is True

    # 3. Dry-run generation preview
    code, body, _ = _http(base_url + "/api/tasks/studio-hero/generate", {
        "backend": "fake-studio-gen", "seed": 42, "res": 512, "dry_run": True,
    })
    assert code == 200
    plan = json.loads(body)
    assert plan["dry_run"] is True and plan["would_proceed"] is True

    # 4. Async generation job + poll to completion
    code, body, _ = _http(base_url + "/api/tasks/studio-hero/generate", {
        "backend": "fake-studio-gen", "seed": 42, "res": 512, "dry_run": False,
    })
    assert code == 202
    job_id = json.loads(body)["job_id"]
    deadline = time.time() + 10
    status = None
    while time.time() < deadline:
        code, body, _ = _http(f"{base_url}/api/jobs/{job_id}")
        status = json.loads(body)
        if status["status"] != "running":
            break
        time.sleep(0.05)
    assert status is not None and status["status"] == "done"

    # 5. Serve generated GLB and task thumbnail for offline WebGL2 viewport + filmstrip
    code, glb_bytes, ctype = _http(base_url + "/api/tasks/studio-hero/files/artifacts/model.glb")
    assert code == 200 and glb_bytes[:4] == b"glTF" and "gltf-binary" in ctype
    code, thumb_bytes, tctype = _http(base_url + "/api/tasks/studio-hero/thumb")
    assert code == 200 and thumb_bytes[:8] == b"\x89PNG\r\n\x1a\n" and "image/png" in tctype
    # Refine-head requires .svviews beside the GLB and reports 422 honestly when absent
    code, body, _ = _http(base_url + "/api/tasks/studio-hero/refine-head", {"artifact": "model.glb"})
    assert code == 422 and "svviews" in json.loads(body)["error"].lower()

    # 6. Inspect & Score & Print-check (minimal GLB may be missing BIN indices; inspect succeeds)
    code, body, _ = _http(base_url + "/api/tasks/studio-hero/inspect", {"artifact": "model.glb"})
    assert code == 200 and json.loads(body)["ok"] is True
    code, body, _ = _http(base_url + "/api/tasks/studio-hero/score", {"params": {"profile": "default"}})
    assert code == 200 and "overall" in json.loads(body)

    # 7. Publish before human review MUST fail; after review MUST succeed
    code, body, _ = _http(base_url + "/api/tasks/studio-hero/publish", {"dest": "published-1"})
    assert code == 422 and "review" in json.loads(body)["error"].lower()

    code, body, _ = _http(base_url + "/api/tasks/studio-hero/review", {
        "verdict": "approved", "reviewer": "Human Artist", "note": "Clean silhouette",
    })
    assert code == 200 and json.loads(body)["visual_approval"] == "approved"

    code, body, _ = _http(base_url + "/api/tasks/studio-hero/publish", {"dest": "published-1"})
    assert code == 200
    pub = json.loads(body)
    assert pub["published"]["state"] == "published"
    assert (tasks_root / "studio-hero" / "published-1" / "export-manifest.json").is_file()

    # 8. Security: path traversal must be rejected
    code, _, _ = _http(base_url + "/api/tasks/studio-hero/files/../../etc/passwd")
    assert code in {400, 404}
    code, _, _ = _http(base_url + "/api/tasks/studio-hero/publish", {"dest": "../../escape"})
    assert code == 400
