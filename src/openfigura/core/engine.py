"""Engine facade: local asset operations shared by CLI and MCP frontends.

All domain implementations live under ``openfigura.core.ops.*`` so each verb
domain can evolve and version its stage cache independently without invalidating
unrelated long-running stages. This module remains the single public contract
for every frontend.
"""
from __future__ import annotations

import os

from openfigura.core.ops.avatar import avatar_audit
from openfigura.core.ops.fullbody import fullbody
from openfigura.core.ops.cloth import cloth_repair
from openfigura.core.ops.repair import skin_repair
from openfigura.core.ops.material import material_probe
from openfigura.core.material_intent import material_plan
from openfigura.core.ops.design import design_lock

from openfigura import __version__
from openfigura.core import registry
from openfigura.core.contracts import AssetRef
from openfigura.core.inspect import gltf_document, inspect_glb
from openfigura.core.ops.common import (
    SUPPORTED_FORMATS,
    _model,
    _quarantine_candidate,
    _quarantine_files,
)
from openfigura.core.ops.delivery import (
    _approval_state,
    _deliver,
    _resolve_export_options,
    compare,
    export,
    publish,
    review,
)
from openfigura.core.ops.execution import (
    _EXEC_STEPS,
    _backend_for,
    _backend_version,
    execute,
    workflow_cancel,
    workflow_resume,
    workflow_status,
    workflow_submit,
)
from openfigura.core.ops.face import (
    _first_input_image,
    expression_align,
    expressions,
    face_expression_report,
    face_landmarks,
    face_mask,
    head_roi,
)
from openfigura.core.ops.generate import (
    _plan_generate,
    generate,
    render,
)
from openfigura.core.ops.inspection import (
    evaluate,
    inspect,
    print_check,
    score,
    skin_check,
    skin_probe,
)
from openfigura.core.ops.mesh import (
    _resolve_use_case_defaults,
    bake,
    mesh,
    pack,
    pivot,
    presets,
    print_prep,
    refine_texture,
)
from openfigura.core.ops.rigging import (
    animate,
    autorig,
    retarget,
    rig,
    transfer_rig,
)
from openfigura.core.preflight import preflight
from openfigura.core.task import Task, new_task, sha256_file
from openfigura.core.workflow import Workflow

__all__ = [
    "SUPPORTED_FORMATS",
    "AssetRef",
    "Task",
    "Workflow",
    "__version__",
    "animate",
    "autorig",
    "bake",
    "compare",
    "evaluate",
    "execute",
    "export",
    "expression_align",
    "expressions",
    "face_expression_report",
    "face_landmarks",
    "face_mask",
    "generate",
    "gltf_document",
    "head_roi",
    "inspect",
    "inspect_glb",
    "mesh",
    "pack",
    "pivot",
    "preflight",
    "presets",
    "print_check",
    "print_prep",
    "publish",
    "refine_texture",
    "registry",
    "render",
    "retarget",
    "review",
    "rig",
    "score",
    "sha256_file",
    "skin_check",
    "skin_probe",
    "fullbody",
    "cloth_repair",
    "skin_repair",
    "avatar_audit",
    "material_probe",
    "material_plan",
    "new_task",
    "design_lock",
    "transfer_rig",
    "workflow_cancel",
    "workflow_resume",
    "workflow_status",
    "workflow_submit",
]
