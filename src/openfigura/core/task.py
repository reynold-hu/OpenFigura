"""Task workspace: one directory per asset production run.

Layout (everything relative, so a task folder can be moved or zipped):

    <task-id>/
        input/            reference image copy + sha256
        artifacts/        generated assets, including model.glb
        render/           neutral multi-view frames
        inspect.json      structural report
        provenance.json   the ledger: commands, hashes, timings
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .contracts import AssetRef

PROVENANCE_SCHEMA_VERSION = 1


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_THREAD_LOCKS: dict[str, threading.Lock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()


def _thread_lock_for(lock_file: Path) -> threading.Lock:
    """Process-local mutex keyed by the resolved lock-file path.

    msvcrt.locking byte-range locks are per-PROCESS: a second thread of the
    same process requesting the same range raises OSError EDEADLOCK (errno
    36) instead of queueing, so on Windows an in-process mutex must sit in
    front of the cross-process byte-range lock. POSIX flock already
    serializes open file descriptions, but taking the same mutex keeps the
    two platforms' semantics identical: threads queue, then the fd lock
    spans processes. Never nested (Task.record is the only caller).
    """
    key = os.path.normcase(str(lock_file.resolve()))
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_LOCKS.get(key)
        if lock is None:
            lock = _THREAD_LOCKS[key] = threading.Lock()
        return lock


@contextmanager
def _ledger_lock(root: Path):
    """Serialize local writers across independent processes and threads."""
    lock_file = root / '.provenance.lock'
    with _thread_lock_for(lock_file), lock_file.open('a+b') as handle:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b'0')
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)


@dataclass
class Task:
    root: Path
    id: str
    created_utc: float
    entries: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def create(cls, out_dir: Path, name: str | None = None) -> "Task":
        task_id = name if name is not None else time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8]
        if (not isinstance(task_id, str) or not task_id.strip() or task_id in {".", ".."}
                or any(c in task_id for c in "/\\:\0")):
            raise ValueError("Task name must be a single directory name")
        root = Path(out_dir) / task_id
        # Claim the directory atomically before writing the initial ledger.
        try:
            root.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise ValueError(f"Task path already exists: {root}. Open the existing task or choose a new name.") from exc
        for child in ("input", "render", "artifacts"):
            (root / child).mkdir()
        task = cls(root=root, id=task_id, created_utc=time.time())
        task._flush()
        return task

    @classmethod
    def open(cls, root: Path) -> "Task":
        root = Path(root)
        data = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
        task = cls(root=root, id=data["task_id"], created_utc=data["created_utc"],
                   entries=data["entries"])
        return task

    def stage_input(self, path: Path) -> str:
        """Copy the reference image into the task and hash it."""
        src = Path(path)
        if not src.is_file():
            raise FileNotFoundError(src)
        dest = self.root / "input" / src.name
        shutil.copy2(src, dest)
        digest = sha256_file(dest)
        self.record("input", {"file": f"input/{src.name}", "sha256": digest,
                              "source": str(src)})
        return digest

    def record(self, step: str, data: dict[str, Any]) -> None:
        with _ledger_lock(self.root):
            latest = Task.open(self.root)
            if latest.id != self.id or latest.created_utc != self.created_utc:
                raise ValueError('task identity changed while recording')
            self.entries = latest.entries + [{"step": step, "utc": time.time(), **data}]
            self._flush()

    def record_asset(self, ref: AssetRef) -> None:
        """Only append an asset whose task-local bytes match its reference."""
        if not isinstance(ref, AssetRef):
            raise TypeError('ref must be an AssetRef')
        ref.verify(self.root)
        self.record('asset', {'asset': ref.to_dict()})

    def artifact(self, name: str) -> Path:
        return self.root / "artifacts" / name

    def _flush(self) -> None:
        payload = {
            "schema_version": PROVENANCE_SCHEMA_VERSION,
            "task_id": self.id,
            "created_utc": self.created_utc,
            "openfigura_version": __import__("openfigura").__version__,
            "entries": self.entries,
        }
        # Prepare valid JSON before replacing the previous complete ledger.
        text = json.dumps(payload, indent=2, ensure_ascii=False) + '\n'
        path = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                             dir=self.root, suffix='.ledger-tmp',
                                             delete=False) as handle:
                path = Path(handle.name)
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(path, self.root / 'provenance.json')
        finally:
            if path is not None and path.exists():
                path.unlink()


def new_task(image: Path, out_dir: Path, name: str | None = None) -> tuple[Task, str]:
    if not image.is_file():
        raise FileNotFoundError(image)
    task = Task.create(out_dir, name=name)
    return task, task.stage_input(image)
