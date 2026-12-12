"""Local Web Studio HTTP server (stdlib-only, localhost-first, zero cloud).

This is the third thin frontend over ``openfigura.core.engine`` alongside the
CLI and MCP server. It never duplicates geometry, validation, or approval rules;
every action calls the exact same engine verbs and records to the same ledger.
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import threading
import time
import urllib.parse
import uuid
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from openfigura import __version__
from openfigura.core import catalog, engine, registry
from openfigura.core import syscheck as _syscheck
from openfigura.core.export_presets import FBX_PRESETS
from openfigura.core.preflight import preflight
from openfigura.core.task import Task

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB reference image limit
ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


class JobManager:
    """In-process background job tracker for long-running local engine calls."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}

    def submit(self, task_id: str, op: str, fn: Callable[[], Any]) -> dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        record: dict[str, Any] = {
            "job_id": job_id,
            "task_id": task_id,
            "operation": op,
            "status": "running",
            "started_utc": time.time(),
            "finished_utc": None,
            "wall_seconds": 0.0,
            "result": None,
            "error": None,
        }
        with self._lock:
            self._jobs[job_id] = record

        def _runner() -> None:
            t0 = time.monotonic()
            try:
                res = fn()
                with self._lock:
                    record["status"] = "done"
                    record["result"] = res
                    record["finished_utc"] = time.time()
                    record["wall_seconds"] = round(time.monotonic() - t0, 2)
            except Exception as exc:
                with self._lock:
                    record["status"] = "error"
                    record["error"] = f"{type(exc).__name__}: {exc}"
                    record["finished_utc"] = time.time()
                    record["wall_seconds"] = round(time.monotonic() - t0, 2)

        threading.Thread(target=_runner, daemon=True).start()
        return self.get(job_id)  # type: ignore[return-value]

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            item = self._jobs.get(job_id)
            if item is None:
                return None
            out = dict(item)
            if out["status"] == "running":
                out["wall_seconds"] = round(time.time() - out["started_utc"], 1)
            return out

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            items = [dict(v) for v in self._jobs.values()]
        now = time.time()
        for item in items:
            if item["status"] == "running":
                item["wall_seconds"] = round(now - item["started_utc"], 1)
        items.sort(key=lambda x: x["started_utc"], reverse=True)
        return items


class StudioState:
    def __init__(self, tasks_root: Path) -> None:
        self.tasks_root = Path(tasks_root).resolve()
        self.tasks_root.mkdir(parents=True, exist_ok=True)
        self.jobs = JobManager()

    def task_dir(self, task_id: str) -> Path:
        if not task_id or Path(task_id).name != task_id or task_id in {".", ".."} or "\\" in task_id or "/" in task_id:
            raise ValueError("invalid task_id")
        candidate = (self.tasks_root / task_id).resolve()
        if not candidate.is_relative_to(self.tasks_root):
            raise ValueError("task path escapes tasks_root")
        if not (candidate / "provenance.json").is_file():
            raise FileNotFoundError(f"task not found: {task_id}")
        return candidate

    def task_file(self, task_id: str, relpath: str) -> Path:
        root = self.task_dir(task_id)
        cleaned = urllib.parse.unquote(relpath).lstrip("/")
        if not cleaned or "\\" in cleaned or ".." in Path(cleaned).parts:
            raise ValueError("invalid file path")
        target = (root / cleaned).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise FileNotFoundError(f"file not found: {cleaned}")
        return target

    def export_dest(self, task_id: str, raw_dest: str | None) -> Path:
        root = self.task_dir(task_id)
        if not raw_dest or not str(raw_dest).strip():
            return root / "deliveries" / time.strftime("%Y%m%d-%H%M%S")
        candidate = Path(str(raw_dest).strip())
        if candidate.is_absolute():
            resolved = candidate.resolve()
            if not resolved.is_relative_to(self.tasks_root):
                raise ValueError("destination path must stay inside tasks_root")
            return resolved
        if ".." in candidate.parts:
            raise ValueError("destination path must not contain '..'")
        resolved = (root / candidate).resolve()
        if not resolved.is_relative_to(self.tasks_root):
            raise ValueError("destination path must stay inside tasks_root")
        return resolved


def _read_optional_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _task_detail(state: StudioState, task_id: str) -> dict[str, Any]:
    root = state.task_dir(task_id)
    summary = catalog.summarize_task(root)
    task = Task.open(root)
    return {
        **summary,
        "entries": task.entries,
        "inspect": _read_optional_json(root / "inspect.json"),
        "print_check": _read_optional_json(root / "print-check.json"),
        "scorecard": _read_optional_json(root / "scorecard.json"),
        "evaluation": _read_optional_json(root / "evaluation.json"),
        "compare": _read_optional_json(root / "compare.json"),
        "review": _read_optional_json(root / "review.json"),
    }


def _system_info(state: StudioState) -> dict[str, Any]:
    backends = {}
    for bid, desc in registry.available().items():
        b_obj = registry.get(bid)
        caps = b_obj.capabilities()
        backends[bid] = {
            "kind": getattr(b_obj, "kind", "postprocess"),
            "description": desc,
            "available": caps.available,
            "hardware": caps.hardware,
            "reason": caps.reason or None,
            "notes": caps.notes or None,
        }
    syscheck_info = {
        "os": f"{__import__('platform').system()} {__import__('platform').release()}",
        "arch": __import__("platform").machine(),
        "python": __import__("platform").python_version(),
        "generate_ready": any(v["kind"] == "generate" and v["available"] for v in backends.values()),
        "render_ready": bool((backends.get("blender") or {}).get("available")),
    }
    return {
        "version": __version__,
        "tasks_root": str(state.tasks_root),
        "syscheck": syscheck_info,
        "backends": backends,
        "presets": engine.presets(),
        "fbx_presets": FBX_PRESETS,
        "formats": list(engine.SUPPORTED_FORMATS),
    }


def make_handler(state: StudioState):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:  # quiet in tests & clean stdout
            pass

        def _send_json(self, status: int, payload: Any) -> None:
            body = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, status: int, data: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length > MAX_UPLOAD_BYTES * 2:
                raise ValueError("request body too large")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            if not raw.strip():
                return {}
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("JSON body must be an object")
            return parsed

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            try:
                if path in {"/", "/index.html"}:
                    html = (STATIC_DIR / "index.html").read_bytes()
                    self._send_bytes(HTTPStatus.OK, html, "text/html; charset=utf-8")
                    return
                if path.startswith("/static/"):
                    fname = path[len("/static/"):]
                    if not fname or Path(fname).name != fname or "/" in fname or "\\" in fname:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid static asset"})
                        return
                    asset = (STATIC_DIR / fname).resolve()
                    if not asset.is_relative_to(STATIC_DIR.resolve()) or not asset.is_file():
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"static asset not found: {fname}"})
                        return
                    ctype = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
                    self._send_bytes(HTTPStatus.OK, asset.read_bytes(), ctype)
                    return
                if path == "/api/health":
                    self._send_json(HTTPStatus.OK, {"ok": True, "version": __version__})
                    return
                if path == "/api/system":
                    self._send_json(HTTPStatus.OK, _system_info(state))
                    return
                if path == "/api/tasks":
                    self._send_json(HTTPStatus.OK, {
                        "tasks_root": str(state.tasks_root),
                        "tasks": catalog.list_tasks(state.tasks_root),
                    })
                    return
                if path == "/api/jobs":
                    self._send_json(HTTPStatus.OK, {"jobs": state.jobs.list_all()})
                    return
                if path.startswith("/api/jobs/"):
                    job_id = path[len("/api/jobs/"):]
                    job = state.jobs.get(job_id)
                    if job is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown job {job_id}"})
                        return
                    self._send_json(HTTPStatus.OK, job)
                    return
                if path.startswith("/api/tasks/"):
                    rest = path[len("/api/tasks/"):]
                    parts = rest.split("/", 2)
                    task_id = urllib.parse.unquote(parts[0])
                    if len(parts) == 1:
                        self._send_json(HTTPStatus.OK, _task_detail(state, task_id))
                        return
                    if len(parts) == 2 and parts[1] == "thumb":
                        root = state.task_dir(task_id)
                        candidates = [
                            root / "render" / "front.png",
                            root / "render" / "three-quarter.png",
                            *(sorted((root / "render").rglob("front.png")) if (root / "render").is_dir() else []),
                            *(sorted(p for p in (root / "input").glob("*")
                                     if p.is_file() and p.suffix.lower() in ALLOWED_IMAGE_EXTS)
                              if (root / "input").is_dir() else []),
                        ]
                        thumb = next((p for p in candidates if p.is_file()), None)
                        if thumb is None:
                            self._send_json(HTTPStatus.NOT_FOUND, {"error": "no thumbnail available"})
                            return
                        ctype = mimetypes.guess_type(thumb.name)[0] or "image/png"
                        self._send_bytes(HTTPStatus.OK, thumb.read_bytes(), ctype)
                        return
                    if len(parts) == 3 and parts[1] == "files":
                        target = state.task_file(task_id, parts[2])
                        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                        if target.suffix.lower() == ".glb":
                            ctype = "model/gltf-binary"
                        elif target.suffix.lower() == ".md":
                            ctype = "text/markdown; charset=utf-8"
                        self._send_bytes(HTTPStatus.OK, target.read_bytes(), ctype)
                        return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"not found: {path}"})
            except FileNotFoundError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(exc).__name__}: {exc}"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            try:
                body = self._read_json()
                if path == "/api/tasks":
                    filename = Path(str(body.get("filename") or "reference.png")).name
                    ext = Path(filename).suffix.lower()
                    if ext not in ALLOWED_IMAGE_EXTS:
                        raise ValueError(f"unsupported image extension {ext!r}; allowed: {sorted(ALLOWED_IMAGE_EXTS)}")
                    raw_b64 = body.get("content_base64")
                    if not isinstance(raw_b64, str) or not raw_b64.strip():
                        raise ValueError("content_base64 is required")
                    if "," in raw_b64 and raw_b64.startswith("data:"):
                        raw_b64 = raw_b64.split(",", 1)[1]
                    blob = base64.b64decode(raw_b64, validate=True)
                    if not blob or len(blob) > MAX_UPLOAD_BYTES:
                        raise ValueError("image payload empty or exceeds 50 MB limit")
                    name = body.get("name")
                    if name is not None:
                        name = str(name).strip() or None
                        if name and (Path(name).name != name or "/" in name or "\\" in name or name in {".", ".."}):
                            raise ValueError("invalid task name")
                    task = Task.create(state.tasks_root, name=name)
                    staged_path = task.root / "input" / filename
                    staged_path.write_bytes(blob)
                    from openfigura.core.task import sha256_file
                    digest = sha256_file(staged_path)
                    task.record("input", {"file": f"input/{filename}", "sha256": digest,
                                          "source": f"web-upload:{filename}"})
                    pf = preflight(staged_path, face=bool(body.get("face", False)))
                    self._send_json(HTTPStatus.CREATED, {
                        "task": _task_detail(state, task.id),
                        "input_sha256": digest,
                        "preflight": pf,
                    })
                    return

                if not path.startswith("/api/tasks/"):
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"not found: {path}"})
                    return
                rest = path[len("/api/tasks/"):]
                parts = rest.split("/", 1)
                if len(parts) != 2:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"not found: {path}"})
                    return
                task_id = urllib.parse.unquote(parts[0])
                action = parts[1]
                tdir = state.task_dir(task_id)

                if action == "preflight":
                    task = Task.open(tdir)
                    img = engine._first_input_image(task, body.get("image"))
                    self._send_json(HTTPStatus.OK, preflight(img, face=bool(body.get("face", False))))
                    return

                if action == "generate":
                    backend = str(body.get("backend") or "pixal3d")
                    params = {k: v for k, v in {
                        "seed": body.get("seed"),
                        "res": body.get("res"),
                        "steps": body.get("steps"),
                        "guidance_scale": body.get("guidance_scale"),
                        "faces": body.get("faces"),
                        "matte": body.get("matte"),
                        "atlas": body.get("atlas"),
                        "max_tokens": body.get("max_tokens"),
                        "timeout_s": body.get("timeout_s"),
                    }.items() if v is not None}
                    force = bool(body.get("force", False))
                    dry_run = bool(body.get("dry_run", False))
                    if dry_run:
                        plan = engine.generate(Task.open(tdir), backend, params, force=force, dry_run=True)
                        self._send_json(HTTPStatus.OK, plan)
                        return
                    job = state.jobs.submit(
                        task_id, "generate",
                        lambda: engine.generate(Task.open(tdir), backend, params, force=force, dry_run=False),
                    )
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "render":
                    views = body.get("views")
                    samples = int(body.get("samples", 32))
                    facing = int(body.get("facing", 180))
                    artifact = str(body.get("artifact") or "model.glb")
                    frame = int(body.get("frame", 1))
                    job = state.jobs.submit(
                        task_id, "render",
                        lambda: engine.render(Task.open(tdir), views=views, samples=samples,
                                              facing_deg=facing, artifact=artifact, frame=frame),
                    )
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "inspect":
                    artifact = str(body.get("artifact") or "model.glb")
                    res = engine.inspect(Task.open(tdir), artifact=artifact)
                    self._send_json(HTTPStatus.OK, res)
                    return

                if action == "print-check":
                    artifact = str(body.get("artifact") or "model.glb")
                    params = body.get("params") or {}
                    res = engine.print_check(Task.open(tdir), params, artifact=artifact)
                    self._send_json(HTTPStatus.OK, res)
                    return

                if action == "score":
                    artifact = str(body.get("artifact") or "model.glb")
                    params = body.get("params") or {}
                    res = engine.score(Task.open(tdir), params, artifact=artifact)
                    self._send_json(HTTPStatus.OK, res)
                    return

                if action == "evaluate":
                    artifact = str(body.get("artifact") or "model.glb")
                    params = body.get("params") or {}
                    job = state.jobs.submit(
                        task_id, "evaluate",
                        lambda: engine.evaluate(Task.open(tdir), params, artifact=artifact),
                    )
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "mesh":
                    operation = str(body.get("operation") or "")
                    params = body.get("params") or {}
                    artifact = str(body.get("artifact") or "model.glb")
                    use_case = body.get("use_case") or None
                    backend = str(body.get("backend") or "blender-mesh-tools")
                    job = state.jobs.submit(
                        task_id, f"mesh:{operation}",
                        lambda: engine.mesh(Task.open(tdir), operation, params,
                                            artifact=artifact, use_case=use_case, backend=backend),
                    )
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "pack":
                    params = body.get("params") or {}
                    artifact = str(body.get("artifact") or "model.glb")
                    job = state.jobs.submit(
                        task_id, "pack",
                        lambda: engine.pack(Task.open(tdir), params, artifact=artifact),
                    )
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "print-prep":
                    operation = str(body.get("operation") or "")
                    params = body.get("params") or {}
                    artifact = str(body.get("artifact") or "model.glb")
                    job = state.jobs.submit(
                        task_id, f"print-prep:{operation}",
                        lambda: engine.print_prep(Task.open(tdir), operation, params, artifact=artifact),
                    )
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "pivot":
                    mode = str(body.get("mode") or "ground")
                    artifact = str(body.get("artifact") or "model.glb")
                    res = engine.pivot(Task.open(tdir), mode=mode, artifact=artifact)
                    self._send_json(HTTPStatus.OK, res)
                    return

                if action == "compare":
                    artifacts = body.get("artifacts")
                    views = body.get("views")
                    res = engine.compare(Task.open(tdir), artifacts, views=views)
                    self._send_json(HTTPStatus.OK, res)
                    return

                if action == "review":
                    verdict = str(body.get("verdict") or "")
                    reviewer = str(body.get("reviewer") or "")
                    note = str(body.get("note") or "")
                    artifact = str(body.get("artifact") or "model.glb")
                    res = engine.review(Task.open(tdir), verdict, reviewer, note=note, artifact=artifact)
                    self._send_json(HTTPStatus.OK, res)
                    return

                if action == "export":
                    fmt = str(body.get("format") or "glb")
                    artifact = str(body.get("artifact") or "model.glb")
                    fbx_preset = body.get("fbx_preset") or None
                    dest = state.export_dest(task_id, body.get("dest"))
                    options = {"fbx_preset": fbx_preset} if fbx_preset else None
                    job = state.jobs.submit(
                        task_id, f"export:{fmt}",
                        lambda: engine.export(Task.open(tdir), dest, fmt=fmt,
                                              artifact=artifact, options=options),
                    )
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "refine-head":
                    artifact = str(body.get("artifact") or "model.glb")
                    strength = float(body.get("strength", 1.0))
                    head_fraction = float(body.get("head_fraction", 0.18))
                    t_pre = Task.open(tdir)
                    model_path = t_pre.artifact(artifact)
                    views_dir = model_path.with_suffix(".svviews")
                    if not (views_dir / "transforms.json").is_file():
                        self._send_json(
                            HTTPStatus.UNPROCESSABLE_ENTITY,
                            {"error": f"calibrated views {views_dir.name} not found beside {artifact}; "
                                      "head refinement requires generation views (.svviews)"},
                        )
                        return
                    def _do_refine_head():
                        t = Task.open(tdir)
                        roi_name = f"head-roi-{uuid.uuid4().hex[:6]}.png"
                        roi_res = engine.head_roi(t, artifact=artifact, views=str(views_dir),
                                                  output=roi_name, head_fraction=head_fraction)
                        roi_path = t.root / roi_res["output"]
                        ref_res = engine.refine_texture(t, views_dir, roi_mask=roi_path, strength=strength)
                        return {"head_roi": roi_res, "refine_texture": ref_res}
                    job = state.jobs.submit(task_id, "refine-head", _do_refine_head)
                    self._send_json(HTTPStatus.ACCEPTED, job)
                    return

                if action == "publish":
                    artifact = str(body.get("artifact") or "model.glb")
                    dest = state.export_dest(task_id, body.get("dest") or f"published-{time.strftime('%Y%m%d-%H%M%S')}")
                    res = engine.publish(Task.open(tdir), dest, artifact=artifact)
                    self._send_json(HTTPStatus.OK, res)
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown action: {action}"})
            except FileNotFoundError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            except FileExistsError as exc:
                self._send_json(HTTPStatus.CONFLICT, {"error": str(exc)})
            except (ValueError, KeyError, json.JSONDecodeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except RuntimeError as exc:
                self._send_json(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": str(exc)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(exc).__name__}: {exc}"})

    return Handler


def create_server(tasks_root: Path, host: str = "127.0.0.1", port: int = 7860) -> ThreadingHTTPServer:
    """Create a configured local Web Studio server without starting its loop."""
    state = StudioState(tasks_root)
    server = ThreadingHTTPServer((host, port), make_handler(state))
    server.studio_state = state  # type: ignore[attr-defined]
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="openfigura-ui",
        description="Launch the local OpenFigura Web Studio (100% offline, localhost-only).",
    )
    parser.add_argument("--tasks-dir", default="tasks",
                        help="Root directory holding OpenFigura task workspaces (default: tasks)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="Bind address (default: 127.0.0.1; keep local for privacy)")
    parser.add_argument("--port", type=int, default=7860,
                        help="TCP port (default: 7860)")
    parser.add_argument("--open", action="store_true", dest="open_browser",
                        help="Open the Studio UI in the default browser after startup")
    args = parser.parse_args(argv)
    server = create_server(Path(args.tasks_dir), host=args.host, port=args.port)
    url = f"http://{args.host}:{server.server_port}"
    print(f"OpenFigura Local Studio v{__version__} listening on {url}")
    print(f"Tasks workspace: {server.studio_state.tasks_root}")  # type: ignore[attr-defined]
    print("Privacy guarantee: 100% local execution, zero cloud uploads, zero telemetry.")
    if args.open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down OpenFigura Local Studio.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
