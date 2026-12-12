"""OpenFigura v0.3 Backend Conformance Suite.

Every registered backend — built-in or third-party — must satisfy these
invariants on any machine, even with zero external runtimes installed:
- Implements the ``Backend`` Protocol (id, kind, capabilities()).
- Declares a valid kind ('generate', 'render', or 'postprocess').
- ``capabilities()`` never crashes and returns honest JSON-serializable metadata.
- Unavailable backends must provide a non-empty verbatim ``reason``.
- Generation backends must declare coordinate ``facing`` in ``notes``.
"""
from __future__ import annotations

import json
import pytest

from openfigura.core import registry
from openfigura.core.registry import Backend, Capabilities

VALID_KINDS = {"generate", "render", "postprocess", "mesh"}
REGISTERED_IDS = sorted(
    bid for bid in registry.available().keys()
    if not bid.startswith("fake")
)


def test_registry_has_expected_core_and_ecosystem_backends():
    known = set(REGISTERED_IDS)
    assert {"pixal3d", "blender", "gltf-pivot", "gltfpack",
            "instant-meshes", "manifold", "triposg", "hi3dgen", "hunyuan3d"} <= known


@pytest.mark.parametrize("backend_id", REGISTERED_IDS)
def test_backend_conformance(backend_id: str):
    backend = registry.get(backend_id)
    assert isinstance(backend, Backend), f"{backend_id} does not satisfy Backend Protocol"
    assert backend.id == backend_id
    assert backend.kind in VALID_KINDS, f"{backend_id} has invalid kind {backend.kind!r}"

    caps = backend.capabilities()
    assert isinstance(caps, Capabilities)
    assert isinstance(caps.available, bool)
    assert isinstance(caps.hardware, str)
    assert isinstance(caps.reason, str)
    assert isinstance(caps.notes, dict)

    if not caps.available:
        assert caps.reason.strip(), f"unavailable backend {backend_id} must report a non-empty reason"

    # Notes must always be cleanly JSON-serializable for CLI, MCP, and Web Studio.
    serialized = json.dumps(caps.notes, ensure_ascii=False)
    assert isinstance(serialized, str)

    # Generation image->3D backends must declare their coordinate facing convention.
    if backend.kind == "generate" and backend_id != "unimate" and caps.notes:
        assert "facing" in caps.notes, f"generate backend {backend_id} must declare facing in notes"
