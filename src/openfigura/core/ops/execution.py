"""Durable stage workflow management, fine-grained execution identity, and sandboxed execute."""
from __future__ import annotations

import hashlib
import inspect as python_inspect
import json
import shutil
import time
from pathlib import Path

from openfigura.core import registry
from openfigura.core.contracts import AssetRef
from openfigura.core.task import Task
from openfigura.core.workflow import Workflow

_CORE_DIR = Path(__file__).resolve().parents[1]
_OPS_DIR = Path(__file__).resolve().parent

# Map each backend/stage identity to ONLY its own domain op module(s) instead of
# hashing a single monolithic engine.py. That way editing delivery/compare never
# invalidates cached 27-minute generation or animation stages.
_DOMAIN_MODULES_FOR_BACKEND: dict[str, list[str]] = {
    'pixal3d': ['generate.py', 'common.py'],
    'triposg': ['generate.py', 'common.py'],
    'hi3dgen': ['generate.py', 'common.py'],
    'hunyuan3d': ['generate.py', 'common.py'],
    'blender': ['generate.py', 'common.py'],
    'export-snapshot': ['delivery.py', 'common.py'],
    'blender-formats': ['delivery.py', 'common.py'],
    'stdlib-compare': ['delivery.py', 'common.py'],
    'stdlib-inspect': ['inspection.py', 'common.py'],
    'stdlib-print-check': ['inspection.py', 'common.py'],
    'stdlib-scorecard': ['inspection.py', 'common.py'],
    'stdlib-evaluate': ['inspection.py', 'common.py'],
    'stdlib-skin-check': ['inspection.py', 'common.py'],
    'blender-skin-probe': ['inspection.py', 'common.py'],
    'blender-mesh-tools': ['mesh.py', 'common.py'],
    'instant-meshes': ['mesh.py', 'common.py'],
    'gltfpack': ['mesh.py', 'common.py'],
    'manifold': ['mesh.py', 'common.py'],
    'blender-bake': ['mesh.py', 'common.py'],
    'gltf-pivot': ['mesh.py', 'common.py'],
    'photo-paint': ['mesh.py', 'face.py', 'common.py'],
    'rigify': ['rigging.py', 'common.py'],
    'mia': ['rigging.py', 'common.py'],
    'native-motion': ['rigging.py', 'common.py'],
    'unimate': ['rigging.py', 'common.py'],
    'blender-motion-gate': ['rigging.py', 'common.py'],
    'blender-rig-transfer': ['rigging.py', 'common.py'],
    'mediapipe-face': ['face.py', 'common.py'],
    'blender-expressions': ['face.py', 'common.py'],
}

_BUILTIN_SUPPORT_MODULES: dict[str, list[str]] = {
    'stdlib-inspect': ['inspect.py', 'glb_io.py'],
    'stdlib-print-check': ['printability.py', 'glb_io.py', 'wall_thickness.py'],
    'stdlib-scorecard': ['scorecard.py', 'printability.py', 'inspect.py'],
    'stdlib-evaluate': ['evaluation.py', 'scorecard.py', 'external_validation.py'],
    'stdlib-compare': ['texture_stats.py', 'inspect.py', 'glb_io.py'],
    'stdlib-skin-check': ['glb_faces.py', 'glb_skin.py', 'skin_quality.py'],
}


def _hash_file(path: Path) -> str:
    # Resolve through engine facade so tests monkeypatching engine.sha256_file keep working.
    from openfigura.core import engine as _engine
    return _engine.sha256_file(path)


def workflow_submit(task: Task, request: dict) -> dict:
    """Persist a request; an execution worker is a separate future component."""
    expected = {'step', 'inputs', 'params', 'backend', 'backend_version'}
    if not isinstance(request, dict) or set(request) != expected:
        raise ValueError('workflow request fields must match the schema exactly')
    if not isinstance(request['inputs'], list):
        raise ValueError('inputs must be a list of asset references')
    return Workflow(task.root).submit(
        request['step'], [AssetRef.from_dict(item) for item in request['inputs']],
        request['params'], request['backend'], request['backend_version'])


def workflow_status(task: Task, stage_id: str | None = None) -> dict:
    return Workflow(task.root).status(stage_id)


def workflow_cancel(task: Task, stage_id: str) -> dict:
    return Workflow(task.root).cancel(stage_id)


def workflow_resume(task: Task, stage_id: str) -> dict:
    return Workflow(task.root).resume(stage_id)


def _backend_version(backend_id: str) -> str:
    import openfigura
    fallback = 'openfigura-' + openfigura.__version__
    op_files = _DOMAIN_MODULES_FOR_BACKEND.get(backend_id, ['common.py'])
    identity: dict = {
        'package': fallback,
        'backend': backend_id,
        'ops_sha256': {name: _hash_file(_OPS_DIR / name)
                       for name in op_files if (_OPS_DIR / name).is_file()},
    }
    # Composite verbs also depend on downstream validators/converters. A
    # generation adapter's unchanged code must not preserve an obsolete gate.
    composite = {'unimate': ['blender-motion-gate'],
                 'export-snapshot': ['blender-formats']}.get(backend_id, [])
    identity['downstream'] = {name: _backend_version(name) for name in composite}
    if backend_id in {'gltf-pivot', 'blender-skin-probe'}:
        identity['container_reader_sha256'] = _hash_file(_CORE_DIR / 'glb_faces.py')
    support = _BUILTIN_SUPPORT_MODULES.get(backend_id)
    if support:
        identity['diagnostic_modules'] = {
            name: _hash_file(_CORE_DIR / name)
            for name in support if (_CORE_DIR / name).is_file()
        }
    try:
        backend = registry.get(backend_id)
        notes = backend.capabilities().notes or {}
        module = Path(python_inspect.getfile(type(backend)))
        identity['adapter_sha256'] = _hash_file(module)
        identity['class'] = type(backend).__qualname__
        dependencies = {'native-motion': ['motion_worker.py', 'retarget_worker.gd', 'contact.py'],
                        'mia': ['mia_worker.py', 'neural_bind_worker.py', 'neural_fit.py', 'mesh_sampling.py'],
                        'blender-motion-gate': ['motion_gate_worker.py', 'contact.py'],
                        'blender-rig-transfer': ['rig_transfer_worker.py'],
                        'blender-formats': ['format_export_worker.py'],
                        'blender-bake': ['bake_worker.py'],
                        'blender-mesh-tools': ['mesh_tools_worker.py'],
                        'blender-skin-probe': ['skin_probe_worker.py'],
                        'manifold': ['manifold_worker.py'],
                        'hi3dgen': ['hi3dgen_worker.py'],
                        'hunyuan3d': ['hunyuan3d_worker.py']}.get(backend_id, [])
        identity['workers'] = {name: _hash_file(module.with_name(name))
                               for name in dependencies if module.with_name(name).is_file()}
        identity['declared_versions'] = {k: notes[k] for k in ('version', 'binary_version') if k in notes}
        binaries = {}
        for key in ('runtime', 'binary'):
            value = notes.get(key)
            if isinstance(value, str) and Path(value).is_file():
                binaries[key] = _hash_file(Path(value))
        identity['binaries'] = binaries
        models = notes.get('models')
        if isinstance(models, str) and Path(models).is_dir():
            identity['model_files'] = {p.name: [p.stat().st_size, p.stat().st_mtime_ns]
                                       for p in sorted(Path(models).glob('*.gguf'))}
    except Exception:
        pass
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, default=str).encode()).hexdigest()
    return fallback + '+' + digest


def _dict_param(params: dict, key: str) -> dict:
    value = params.get(key) or {}
    if not isinstance(value, dict):
        raise ValueError(f"params[{key!r}] must be an object")
    return dict(value)


def _stage_inputs(task: Task, refs: list[AssetRef], sandbox: Task) -> dict[str, Path]:
    staged: dict[str, Path] = {}
    for ref in refs:
        source = ref.verify(task.root)
        name = Path(ref.task_relative_path).name
        if name in staged:
            raise ValueError(f'input basenames must be unique; collision on {name!r}')
        dest = sandbox.artifact(name) if ref.kind == 'model' else sandbox.root / 'input' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
        staged[name] = dest
    return staged


def _require_input(staged: dict[str, Path], params: dict, key: str) -> Path:
    name = params.get(key)
    if not isinstance(name, str) or name not in staged:
        raise ValueError(f'params[{key!r}] must name a declared input basename')
    return staged[name]


def _pair(sandbox: Task, rel: str, kind: str) -> tuple[str, str]:
    if not (sandbox.root / rel).is_file():
        raise RuntimeError(f'verb reported pass but output is missing: {rel}')
    return (rel, kind)


def _blend_pair(sandbox: Task, stem: str) -> list[tuple[str, str]]:
    return [_pair(sandbox, f'artifacts/{stem}.blend', 'blend')] \
        if (sandbox.artifact(f'{stem}.blend')).is_file() else []


def _eng():
    from openfigura.core import engine
    return engine


def _run_inspect(sandbox, staged, params):
    return _eng().inspect(sandbox, artifact=params.get('artifact', 'model.glb'))


def _outputs_inspect(sandbox, params, result):
    artifact = params.get('artifact', 'model.glb')
    name = 'inspect.json' if artifact == 'model.glb' else f'{Path(artifact).stem}-inspect.json'
    return [_pair(sandbox, name, 'report')]


def _run_skin_check(sandbox, staged, params):
    artifact = params.get('artifact', 'model.glb')
    if artifact not in staged:
        raise ValueError('skin-check artifact must name a declared input basename')
    return _eng().skin_check(sandbox, params.get('config'), artifact)


def _outputs_skin_check(sandbox, params, result):
    path = sandbox.root / result['report_path']
    expected = hashlib.sha256((json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()).hexdigest()
    if path.is_symlink() or _hash_file(path) != expected:
        raise RuntimeError('skin-check report changed before output declaration')
    return [_pair(sandbox, result['report_path'], 'report')]


def _run_skin_probe(sandbox, staged, params):
    artifact = params.get('artifact', 'model.glb')
    if artifact not in staged:
        raise ValueError('skin-probe artifact must name a declared input basename')
    return _eng().skin_probe(sandbox, params.get('config'), artifact)


def _outputs_skin_probe(sandbox, params, result):
    outputs = []
    for rel, expected in result['output_hashes'].items():
        path = sandbox.root / rel
        if path.is_symlink() or _hash_file(path) != expected:
            raise RuntimeError('diagnostic output changed')
        kind = 'frame' if path.suffix == '.png' else 'blend' if path.suffix == '.blend' else 'report'
        outputs.append(_pair(sandbox, rel, kind))
    return outputs


def _run_generate(sandbox, staged, params):
    backend = params.get('backend')
    if not isinstance(backend, str) or not backend.strip():
        raise ValueError("params['backend'] must be a backend id")
    return _eng().generate(sandbox, backend, _dict_param(params, 'params'),
                           force=bool(params.get('force', False)))


def _outputs_generate(sandbox, params, result):
    refs = [_pair(sandbox, 'artifacts/model.glb', 'model')]
    if (sandbox.root / 'artifacts/matte.glb').is_file():
        refs.append(_pair(sandbox, 'artifacts/matte.glb', 'model'))
    return refs


def _run_render(sandbox, staged, params):
    views = params.get('views')
    if views is not None and (not isinstance(views, list)
                              or any(not isinstance(v, str) for v in views)):
        raise ValueError('views must be a list of strings')
    return _eng().render(sandbox, views=views, samples=params.get('samples', 32),
                         facing_deg=params.get('facing_deg', 0),
                         artifact=params.get('artifact', 'model.glb'),
                         frame=params.get('frame', 1))


def _outputs_render(sandbox, params, result):
    frames = sorted(p for p in (sandbox.root / 'render').rglob('*.png') if p.is_file())
    if not frames:
        raise RuntimeError('render produced no frames')
    return [_pair(sandbox, p.relative_to(sandbox.root).as_posix(), 'frame') for p in frames]


def _run_rig(sandbox, staged, params):
    calibration = _require_input(staged, params, 'calibration')
    return _eng().rig(sandbox, calibration, skin_method=params.get('skin_method', 'automatic'),
                      artifact=params.get('artifact', 'model.glb'))


def _outputs_rig(sandbox, params, result):
    return [_pair(sandbox, 'artifacts/model-rigged.glb', 'model')] \
        + _blend_pair(sandbox, 'model-rigged')


def _run_autorig(sandbox, staged, params):
    return _eng().autorig(sandbox, backend=params.get('backend', 'mia'),
                          device=params.get('device', 'cpu'), seed=params.get('seed', 42),
                          query_chunk=params.get('query_chunk', 8192),
                          artifact=params.get('artifact', 'model.glb'))


def _outputs_autorig(sandbox, params, result):
    return [_pair(sandbox, 'artifacts/model-autorig.glb', 'model')] \
        + _blend_pair(sandbox, 'model-autorig')


def _run_retarget(sandbox, staged, params):
    animation = _require_input(staged, params, 'animation')
    return _eng().retarget(sandbox, animation, artifact=params.get('artifact', 'model-autorig.glb'),
                           frames=params.get('frames', 31), fps=params.get('fps', 24))


def _outputs_retarget(sandbox, params, result):
    return [_pair(sandbox, 'artifacts/model-animated.glb', 'model')] \
        + _blend_pair(sandbox, 'model-animated')


def _run_export(sandbox, staged, params):
    options = {'fbx_preset': params['fbx_preset']} if params.get('fbx_preset') else None
    return _eng().export(sandbox, sandbox.root / 'delivery', fmt=params.get('fmt', 'glb'),
                         artifact=params.get('artifact', 'model.glb'), options=options)


def _outputs_export(sandbox, params, result):
    files = sorted(p for p in (sandbox.root / 'delivery').rglob('*') if p.is_file())
    if not files:
        raise RuntimeError('export produced no files')
    kind = {'.glb': 'model', '.json': 'report', '.png': 'frame'}
    return [_pair(sandbox, p.relative_to(sandbox.root).as_posix(),
                  kind.get(p.suffix.lower(), 'file')) for p in files]


def _run_mesh(sandbox, staged, params):
    operation = params.get('operation')
    if not isinstance(operation, str) or not operation.strip():
        raise ValueError("params['operation'] is required")
    return _eng().mesh(sandbox, operation, _dict_param(params, 'params'),
                       artifact=params.get('artifact', 'model.glb'),
                       use_case=params.get('use_case'),
                       backend=params.get('backend', 'blender-mesh-tools'))


def _outputs_mesh(sandbox, params, result):
    stem = f'{Path(params.get("artifact", "model.glb")).stem}-{params["operation"]}'
    return [_pair(sandbox, f'artifacts/{stem}.glb', 'model'),
            _pair(sandbox, f'artifacts/{stem}.mesh-report.json', 'report')]


def _run_pack(sandbox, staged, params):
    return _eng().pack(sandbox, _dict_param(params, 'params'),
                       artifact=params.get('artifact', 'model.glb'))


def _outputs_pack(sandbox, params, result):
    stem = f'{Path(params.get("artifact", "model.glb")).stem}-packed'
    return [_pair(sandbox, f'artifacts/{stem}.glb', 'model'),
            _pair(sandbox, f'artifacts/{stem}.pack-report.json', 'report')]


def _run_print_prep(sandbox, staged, params):
    operation = params.get('operation')
    if not isinstance(operation, str) or not operation.strip():
        raise ValueError("params['operation'] is required")
    return _eng().print_prep(sandbox, operation, _dict_param(params, 'params'),
                             artifact=params.get('artifact', 'model.glb'))


def _outputs_print_prep(sandbox, params, result):
    operation = params['operation']
    stem = Path(params.get('artifact', 'model.glb')).stem
    refs = [_pair(sandbox, f'artifacts/{stem}-{operation}.print-prep-report.json', 'report')]
    if operation == 'watertight':
        refs.insert(0, _pair(sandbox, f'artifacts/{stem}-watertight.glb', 'model'))
    else:
        for rel in result.get('parts') or []:
            refs.append(_pair(sandbox, rel, 'model'))
    return refs


def _run_animate(sandbox, staged, params):
    prompt = params.get('prompt')
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("params['prompt'] is required")
    regions = params.get('regions')
    if regions is not None and not isinstance(regions, dict):
        raise ValueError("params['regions'] must be an object")
    return _eng().animate(sandbox, prompt, backend=params.get('backend', 'unimate'),
                          repetitions=params.get('repetitions', 3), cfg_scale=params.get('cfg_scale', 3.0),
                          seed=params.get('seed', 42), artifact=params.get('artifact', 'model-autorig.glb'),
                          annotation=str(_require_input(staged, params, 'annotation')) if params.get('annotation') else None,
                          accept_nc_license=params.get('accept_nc_license', False),
                          regions=regions)


def _outputs_animate(sandbox, params, result):
    refs = [_pair(sandbox, 'artifacts/model-motion.glb', 'model')]
    refs += [(p.relative_to(sandbox.root).as_posix(), 'report')
             for p in sorted((sandbox.root / 'motion').rglob('gate-*.json'))]
    return refs


def _run_transfer_rig(sandbox, staged, params):
    source = params.get('source')
    if not isinstance(source, str) or not source.strip():
        raise ValueError("params['source'] must name a rigged GLB artifact")
    return _eng().transfer_rig(sandbox, source, artifact=params.get('artifact', 'model.glb'),
                               params=dict(_dict_param(params, 'params')))


def _outputs_transfer_rig(sandbox, params, result):
    stem = f"{Path(params.get('artifact', 'model.glb')).stem}-transferred"
    return [_pair(sandbox, f'artifacts/{stem}.glb', 'model'),
            _pair(sandbox, f'artifacts/{stem}.rig-transfer-report.json', 'report')]


def _run_face_landmarks(sandbox, staged, params):
    return _eng().face_landmarks(sandbox, image=params.get('image'))


def _outputs_face_landmarks(sandbox, params, result):
    return [_pair(sandbox, 'face-landmarks.json', 'report')]


def _run_face_mask(sandbox, staged, params):
    return _eng().face_mask(sandbox, image=params.get('image'),
                            output=params.get('output', 'face-roi.png'),
                            expand=params.get('expand', 0.06))


def _outputs_face_mask(sandbox, params, result):
    return [_pair(sandbox, f"input/{params.get('output', 'face-roi.png')}", 'mask')]


def _run_head_roi(sandbox, staged, params):
    return _eng().head_roi(sandbox, artifact=params.get('artifact', 'model.glb'),
                           views=params.get('views'), output=params.get('output', 'head-roi.png'),
                           head_fraction=params.get('head_fraction', 0.18),
                           expand=params.get('expand', 0.08))


def _outputs_head_roi(sandbox, params, result):
    return [_pair(sandbox, f"input/{params.get('output', 'head-roi.png')}", 'mask')]


def _run_face_expression_report(sandbox, staged, params):
    return _eng().face_expression_report(sandbox, image=params.get('image'),
                                         min_score=params.get('min_score', 0.3))


def _outputs_face_expression_report(sandbox, params, result):
    return [_pair(sandbox, 'face-expression-report.json', 'report')]


def _run_expression_align(sandbox, staged, params):
    return _eng().expression_align(sandbox, artifact=params.get('artifact', 'model.glb'),
                                   view=params.get('view', 'front'))


def _outputs_expression_align(sandbox, params, result):
    return [_pair(sandbox, 'expression-alignment.json', 'report')]


def _run_expressions(sandbox, staged, params):
    return _eng().expressions(sandbox, artifact=params.get('artifact', 'model.glb'),
                              output=params.get('output', 'model-expressive.glb'),
                              min_score=params.get('min_score', 0.1),
                              intensity=params.get('intensity', 1.0))


def _outputs_expressions(sandbox, params, result):
    stem = Path(params.get('output', 'model-expressive.glb')).stem
    return [_pair(sandbox, f"artifacts/{stem}.glb", 'model'),
            _pair(sandbox, f'artifacts/{stem}.expressions-report.json', 'report')]


def _run_print_check(sandbox, staged, params):
    return _eng().print_check(sandbox, _dict_param(params, 'params'),
                              artifact=params.get('artifact', 'model.glb'))


def _outputs_print_check(sandbox, params, result):
    artifact = params.get('artifact', 'model.glb')
    name = 'print-check.json' if artifact == 'model.glb' else f'{Path(artifact).stem}-print-check.json'
    return [_pair(sandbox, name, 'report')]


def _run_score(sandbox, staged, params):
    return _eng().score(sandbox, _dict_param(params, 'params'),
                        artifact=params.get('artifact', 'model.glb'))


def _outputs_score(sandbox, params, result):
    artifact = params.get('artifact', 'model.glb')
    name = 'scorecard.json' if artifact == 'model.glb' else f'{Path(artifact).stem}-scorecard.json'
    return [_pair(sandbox, name, 'report')]


def _run_evaluate(sandbox, staged, params):
    return _eng().evaluate(sandbox, _dict_param(params, 'params'),
                           artifact=params.get('artifact', 'model.glb'))


def _outputs_evaluate(sandbox, params, result):
    artifact = params.get('artifact', 'model.glb')
    stem = Path(artifact).stem
    jname = 'evaluation.json' if artifact == 'model.glb' else f'{stem}-evaluation.json'
    mname = 'evaluation-report.md' if artifact == 'model.glb' else f'{stem}-evaluation-report.md'
    return [_pair(sandbox, jname, 'report'), _pair(sandbox, mname, 'report')]


def _run_compare(sandbox, staged, params):
    return _eng().compare(sandbox, params.get('artifacts'), views=params.get('views'))


def _outputs_compare(sandbox, params, result):
    refs = [_pair(sandbox, 'compare.json', 'report')]
    for rel in (result.get('images') or {}).get('files') or []:
        refs.append(_pair(sandbox, rel, 'frame'))
    return refs


def _run_pivot(sandbox, staged, params):
    return _eng().pivot(sandbox, params.get('mode', 'ground'), params.get('artifact', 'model.glb'))


def _outputs_pivot(sandbox, params, result):
    refs = [_pair(sandbox, 'artifacts/model-pivot.glb', 'model'),
            _pair(sandbox, 'artifacts/model-pivot.pivot-report.json', 'report')]
    for (relative, kind), key in zip(refs, ('output_sha256', 'report_sha256')):
        if _hash_file(sandbox.root / relative) != result[key]:
            raise RuntimeError('pivot publication changed before stage outputs')
    return refs


def _run_bake(sandbox, staged, params):
    return _eng().bake(sandbox, params['source'], params['artifact'], _dict_param(params, 'params'))


def _outputs_bake(sandbox, params, result):
    output = [_pair(sandbox, 'artifacts/model-baked.glb', 'model'),
              _pair(sandbox, 'artifacts/model-baked.blend', 'blend'),
              _pair(sandbox, 'artifacts/model-baked.bake-report.json', 'report')]
    output += [(Path(p).relative_to(sandbox.root).as_posix(), 'texture') for p in result['textures'].values()]
    return output


def _backend_for(step: str, params: dict) -> str:
    if step in {'generate', 'autorig', 'animate'}:
        value = params.get('backend') if step != 'animate' else params.get('backend', 'unimate')
        if not isinstance(value, str) or not value.strip():
            raise ValueError("params['backend'] must be a backend id")
        return value
    if step == 'mesh':
        return params.get('backend', 'blender-mesh-tools')
    return {'rig': 'rigify', 'retarget': 'native-motion',
            'render': 'blender', 'export': 'export-snapshot', 'transfer_rig': 'blender-rig-transfer',
            'pack': 'gltfpack', 'print_prep': 'manifold',
            'inspect': 'stdlib-inspect', 'print_check': 'stdlib-print-check',
            'score': 'stdlib-scorecard', 'evaluate': 'stdlib-evaluate',
            'compare': 'stdlib-compare',
            'skin-check': 'stdlib-skin-check', 'skin-probe': 'blender-skin-probe',
            'bake': 'blender-bake', 'pivot': 'gltf-pivot',
            'face_landmarks': 'mediapipe-face', 'face_mask': 'mediapipe-face',
            'face_expression_report': 'mediapipe-face', 'head_roi': 'photo-paint',
            'expression_align': 'blender-expressions', 'expressions': 'blender-expressions'}[step]


_EXEC_STEPS = {
    'skin-probe': {'allowed': {'artifact', 'config'}, 'run': _run_skin_probe, 'outputs': _outputs_skin_probe},
    'skin-check': {'allowed': {'artifact', 'config'}, 'run': _run_skin_check, 'outputs': _outputs_skin_check},
    'pivot': {'allowed': {'mode', 'artifact'}, 'run': _run_pivot, 'outputs': _outputs_pivot},
    'bake': {'allowed': {'source', 'artifact', 'params'}, 'run': _run_bake, 'outputs': _outputs_bake},
    'inspect': {'allowed': {'artifact'}, 'run': _run_inspect, 'outputs': _outputs_inspect},
    'generate': {'allowed': {'backend', 'params', 'force'}, 'run': _run_generate, 'outputs': _outputs_generate},
    'render': {'allowed': {'views', 'samples', 'facing_deg', 'artifact', 'frame'}, 'run': _run_render, 'outputs': _outputs_render},
    'rig': {'allowed': {'calibration', 'skin_method', 'artifact'}, 'run': _run_rig, 'outputs': _outputs_rig},
    'autorig': {'allowed': {'backend', 'device', 'seed', 'query_chunk', 'artifact'}, 'run': _run_autorig, 'outputs': _outputs_autorig},
    'retarget': {'allowed': {'animation', 'artifact', 'frames', 'fps'}, 'run': _run_retarget, 'outputs': _outputs_retarget},
    'export': {'allowed': {'fmt', 'artifact', 'fbx_preset'}, 'run': _run_export, 'outputs': _outputs_export},
    'mesh': {'allowed': {'operation', 'params', 'artifact', 'use_case', 'backend'}, 'run': _run_mesh, 'outputs': _outputs_mesh},
    'pack': {'allowed': {'params', 'artifact'}, 'run': _run_pack, 'outputs': _outputs_pack},
    'print_prep': {'allowed': {'operation', 'params', 'artifact'}, 'run': _run_print_prep, 'outputs': _outputs_print_prep},
    'animate': {'allowed': {'prompt', 'backend', 'repetitions', 'cfg_scale', 'seed', 'artifact',
                             'annotation', 'accept_nc_license', 'regions'},
                'run': _run_animate, 'outputs': _outputs_animate},
    'print_check': {'allowed': {'params', 'artifact'}, 'run': _run_print_check, 'outputs': _outputs_print_check},
    'score': {'allowed': {'params', 'artifact'}, 'run': _run_score, 'outputs': _outputs_score},
    'evaluate': {'allowed': {'params', 'artifact'}, 'run': _run_evaluate, 'outputs': _outputs_evaluate},
    'compare': {'allowed': {'artifacts', 'views'}, 'run': _run_compare, 'outputs': _outputs_compare},
    'transfer_rig': {'allowed': {'source', 'artifact', 'params'}, 'run': _run_transfer_rig,
                     'outputs': _outputs_transfer_rig},
    'face_landmarks': {'allowed': {'image'}, 'run': _run_face_landmarks, 'outputs': _outputs_face_landmarks},
    'face_mask': {'allowed': {'image', 'output', 'expand'}, 'run': _run_face_mask, 'outputs': _outputs_face_mask},
    'head_roi': {'allowed': {'artifact', 'views', 'output', 'head_fraction', 'expand'},
                 'run': _run_head_roi, 'outputs': _outputs_head_roi},
    'face_expression_report': {'allowed': {'image', 'min_score'},
                               'run': _run_face_expression_report,
                               'outputs': _outputs_face_expression_report},
    'expression_align': {'allowed': {'artifact', 'view'}, 'run': _run_expression_align,
                         'outputs': _outputs_expression_align},
    'expressions': {'allowed': {'artifact', 'output', 'min_score', 'intensity'},
                    'run': _run_expressions, 'outputs': _outputs_expressions},
}


def execute(task: Task, step: str, inputs: list[dict], params: dict | None = None) -> dict:
    """Run one engine verb under a durable stage record with verified outputs."""
    spec = _EXEC_STEPS.get(step)
    if spec is None:
        raise ValueError(f'step {step!r} is not executable; known: {sorted(_EXEC_STEPS)}')
    if not isinstance(inputs, list):
        raise ValueError('inputs must be a list of asset reference dicts')
    refs = [AssetRef.from_dict(item) for item in inputs]
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise ValueError('params must be an object')
    unknown = sorted(set(params) - spec['allowed'])
    if unknown:
        raise ValueError(f'unsupported parameters for {step}: {unknown}')
    if step == 'export':
        from .design import require_design
        name = params.get("artifact", "model.glb")
        for ref in refs:
            if ref.kind == "model" and Path(ref.task_relative_path).name == name:
                require_design(task, name, staged_digest=ref.sha256)
    if step == 'animate':
        if type(params.get('accept_nc_license', False)) is not bool:
            raise ValueError('accept_nc_license must be a boolean')
        if params.get('annotation') is not None and params['annotation'] not in {
                Path(ref.task_relative_path).name for ref in refs}:
            raise ValueError('annotation must name a declared hash-verified input basename')
    backend_id = _backend_for(step, params)
    workflow = Workflow(task.root)
    stage = workflow.submit(step, refs, params, backend_id, _backend_version(backend_id))
    identity = {'stage_id': stage['stage_id'], 'step': step, 'backend': stage['backend'],
                'backend_version': stage['backend_version'], 'cache_key': stage['cache_key']}
    if stage['status'] == 'pass':
        task.record('execute', {**identity, 'status': 'pass',
                                'cached_from': stage['cached_from'], 'outputs': stage['outputs']})
        return {'status': 'pass', **identity, 'cached_from': stage['cached_from'],
                'outputs': stage['outputs']}
    started = time.monotonic()
    workflow.claim(stage['stage_id'])
    sandbox = None
    try:
        sandbox = Task.create(task.root / 'stages', name=stage['stage_id'])
        sandbox.record('stage', {**identity, 'inputs': stage['inputs'], 'params': stage['params']})
        staged = _stage_inputs(task, refs, sandbox)
        result = spec['run'](sandbox, staged, params)
        pairs = spec['outputs'](sandbox, params, result)
        outputs = [AssetRef(f'stages/{sandbox.id}/{rel}', _hash_file(sandbox.root / rel),
                           kind, step) for rel, kind in pairs]
        workflow.complete(stage['stage_id'], outputs)
    except Exception as exc:
        reason = f'{type(exc).__name__}: {exc}'
        if sandbox is not None:
            sandbox.record('stage_result', {'stage_id': stage['stage_id'], 'status': 'fail',
                                            'error': reason})
        workflow.fail(stage['stage_id'], reason)
        task.record('execute', {**identity, 'status': 'fail', 'error': reason,
                                'wall_seconds': round(time.monotonic() - started, 2)})
        raise ValueError(f'stage {step} failed: {reason}') from exc
    summary = {'status': 'pass', **identity, 'cached_from': None,
               'outputs': [ref.to_dict() for ref in outputs],
               'wall_seconds': round(time.monotonic() - started, 2),
               'result': {key: value for key, value in result.items()
                          if key in {'ok', 'sha256', 'frames', 'exit_code', 'operation',
                                     'output', 'report_path', 'joint_count', 'glb_sha256',
                                     'produced', 'output_sha256'}}}
    sandbox.record('stage_result', {'stage_id': stage['stage_id'], 'status': 'pass',
                                    'outputs': summary['outputs'],
                                    'wall_seconds': summary['wall_seconds']})
    task.record('execute', {**identity, 'status': 'pass', 'cached_from': None,
                            'outputs': summary['outputs'],
                            'wall_seconds': summary['wall_seconds']})
    return summary
