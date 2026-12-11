"""Rigging, autorigging, rig transfer, retargeting, and motion generation."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

from openfigura.core import registry
from openfigura.core.inspect import inspect_glb
from openfigura.core.ops.common import _model, _quarantine_candidate, _quarantine_files
from openfigura.core.task import Task, sha256_file


def rig(task: Task, calibration: Path, skin_method: str = 'automatic',
        artifact: str = 'model.glb') -> dict:
    """Experimental calibrated Rigify binding. Never silently fall back in skinning."""
    if skin_method not in {'automatic', 'capsule'}:
        raise ValueError('skin_method must be automatic or capsule')
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError(model)
    if inspect_glb(model)['has_skinning']:
        raise ValueError('model already has skinning; rebinding is not supported')
    output = task.artifact('model-rigged.glb')
    if output.exists() or output.with_suffix('.blend').exists():
        raise FileExistsError('rig candidate already exists; use a new task')
    data = json.loads(Path(calibration).read_text(encoding='utf-8'))
    if data.get('model_sha256') and data['model_sha256'] != sha256_file(model):
        raise ValueError('calibration was fitted to a different model')
    bones = data.get('bones')
    if not isinstance(bones, dict) or not bones:
        raise ValueError('calibration needs explicit bone coordinates')
    for name, bone in bones.items():
        for end in ('head', 'tail'):
            point = bone.get(end)
            if not isinstance(point, list) or len(point) != 3 or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in point):
                raise ValueError(f'nonfinite or invalid bone {name}/{end}')
        if sum((a - b) ** 2 for a, b in zip(bone['head'], bone['tail'])) < 1e-12:
            raise ValueError(f'zero-length bone {name}')
    if 'head_rigid_min_z' in data and not (isinstance(data['head_rigid_min_z'], (int, float)) and math.isfinite(data['head_rigid_min_z'])):
        raise ValueError('head_rigid_min_z must be finite')
    clip = data.get('clip')
    if clip:
        if 'contact_checks' not in data:
            raise ValueError('animated rig requires explicit contact_checks regions')
        if not isinstance(clip.get('frames'), int) or not 1 <= clip['frames'] <= 10000:
            raise ValueError('clip frames must be an integer in 1..10000')
        if not isinstance(clip.get('fps', 24), int) or not 1 <= clip.get('fps', 24) <= 240:
            raise ValueError('clip fps must be in 1..240')
        for control, keys in clip.get('keyframes', {}).items():
            for frame, rotation in keys:
                if not isinstance(frame, int) or not 1 <= frame <= clip['frames'] or len(rotation) != 3 or not all(math.isfinite(x) for x in rotation):
                    raise ValueError(f'invalid keyframe for {control}')
    if 'contact_checks' in data:
        from openfigura.backends.contact import validate_config
        validate_config(data['contact_checks'])
    backend = registry.get('rigify')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('Rigify unavailable: ' + caps.reason)
    staged = task.root / 'input' / 'rig-calibration.json'
    if staged.exists():
        raise FileExistsError('calibration evidence already exists; use a new task')
    shutil.copy2(calibration, staged)
    evidence = {'backend': 'rigify', 'source_artifact': artifact, 'input_sha256': sha256_file(model),
                'calibration_sha256': sha256_file(staged), 'skin_method': skin_method,
                'artifact': output.relative_to(task.root).as_posix()}
    try:
        result = backend.rig(model, staged, output, skin_method)
        evidence.update(result)
        if not result.get('produced') or not output.is_file():
            raise RuntimeError('rigging failed; see ledger: ' + result.get('stderr_tail', ''))
        if 'contact_checks' in data and result.get('contact_validation', {}).get('status') != 'pass':
            raise RuntimeError('requested contact validation did not pass')
        report = inspect_glb(output)
        if not report['ok'] or not report['has_skinning']:
            raise RuntimeError('rigging output failed structural/skin inspection: ' + str(report['problems']))
        evidence.update(status='pass', output_sha256=sha256_file(output),
                        joint_count=report['joint_count'], animation_clips=report['animation_clips'])
    except Exception as exc:
        evidence.update(status='fail', error=str(exc))
        task.record('rig', evidence)
        raise
    task.record('rig', evidence)
    return evidence


def autorig(task: Task, backend: str = 'mia', device: str = 'cpu', seed: int = 42,
            query_chunk: int = 8192, artifact: str = 'model.glb') -> dict:
    """External neural joint/weight prediction, independent of manual calibration."""
    if device not in {'cpu', 'cuda'}:
        raise ValueError('device must be cpu or cuda; MPS is not verified')
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('seed must be an unsigned 32-bit integer')
    if type(query_chunk) is not int or not 1 <= query_chunk <= 65536:
        raise ValueError('query_chunk must be in 1..65536')
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError(model)
    if inspect_glb(model)['has_skinning']:
        raise ValueError('model already has skinning')
    output = task.artifact('model-autorig.glb')
    if output.exists() or output.with_suffix('.blend').exists():
        raise FileExistsError('autorig candidate already exists; use a fresh task')
    solver = registry.get(backend)
    caps = solver.capabilities()
    if not caps.available:
        raise RuntimeError('neural rig unavailable: ' + caps.reason)
    evidence = {'backend': backend, 'source_artifact': artifact, 'input_sha256': sha256_file(model),
                'device': device, 'seed': seed, 'query_chunk': query_chunk,
                'artifact': output.relative_to(task.root).as_posix(), 'visual_approval': 'pending'}
    try:
        result = solver.autorig(model, output, device=device, seed=seed, query_chunk=query_chunk)
        evidence.update(result)
        if not result.get('produced') or not output.is_file():
            raise RuntimeError('neural rig failed: ' + result.get('stderr_tail', 'see artifact logs'))
        if result.get('fit_validation', {}).get('status') != 'pass':
            raise RuntimeError('neural skeleton continuity validation did not pass')
        if result.get('manual_coordinates') is not False:
            raise RuntimeError('neural rig result did not confirm automatic coordinates')
        report = inspect_glb(output)
        if not report['ok'] or not report['has_skinning']:
            raise RuntimeError('neural rig output failed skin/structural inspection')
        if sha256_file(model) != evidence['input_sha256']:
            raise RuntimeError('neural backend modified original model')
        evidence.update(status='pass', output_sha256=sha256_file(output), joint_count=report['joint_count'])
    except Exception as exc:
        evidence.update(status='fail', error=str(exc), rejected_artifacts=_quarantine_candidate(task, output))
        task.record('autorig', evidence)
        raise
    task.record('autorig', evidence)
    return evidence


def retarget(task: Task, animation: Path, artifact: str = 'model-autorig.glb',
             frames: int = 31, fps: int = 24) -> dict:
    """Native same-name humanoid retargeting with compulsory regional contact gate."""
    if type(frames) is not int or not 1 <= frames <= 240:
        raise ValueError('frames must be in 1..240')
    if type(fps) is not int or not 1 <= fps <= 120:
        raise ValueError('fps must be in 1..120')
    model = _model(task, artifact)
    animation = Path(animation)
    if not model.is_file() or not animation.is_file():
        raise FileNotFoundError('target or animation missing')
    if not inspect_glb(model)['has_skinning']:
        raise ValueError('target must have a skin')
    source_report = inspect_glb(animation)
    clip_problems = [p for p in source_report['problems']
                     if p not in {'missing NORMAL attribute', 'missing TEXCOORD attribute', 'primitives present but no PBR material'}]
    if clip_problems or not source_report['has_skinning'] or not source_report['animation_clips']:
        raise ValueError('animation must be a valid skinned GLB with clips')
    output = task.artifact('model-animated.glb')
    if output.exists() or output.with_suffix('.blend').exists():
        raise FileExistsError('animated candidate exists; use fresh task')
    staged = task.root / 'input/animation-source.glb'
    if staged.exists():
        raise FileExistsError('animation evidence exists; use fresh task')
    solver = registry.get('native-motion')
    caps = solver.capabilities()
    if not caps.available:
        raise RuntimeError('native motion unavailable: ' + caps.reason)
    shutil.copy2(animation, staged)
    evidence = {'source_artifact': artifact, 'input_sha256': sha256_file(model),
                'animation_sha256': sha256_file(staged), 'frames': frames, 'fps': fps,
                'visual_approval': 'pending', 'artifact': output.relative_to(task.root).as_posix()}
    try:
        result = solver.retarget(model, staged, output, frames, fps)
        evidence.update(result)
        if not result.get('produced'):
            raise RuntimeError('retarget failed: ' + result.get('stderr_tail', 'see logs'))
        if result.get('contact_validation', {}).get('status') != 'pass':
            raise RuntimeError('contact validation failed')
        report = inspect_glb(output)
        if not report['ok'] or not report['has_skinning'] or not report['animation_clips']:
            raise RuntimeError('animated candidate failed inspection')
        if len(report['animation_clips']) != 1:
            raise RuntimeError('retarget must export only one checked clip')
        if sha256_file(model) != evidence['input_sha256']:
            raise RuntimeError('retarget changed original target')
        evidence.update(status='pass', output_sha256=sha256_file(output), animation_clips=report['animation_clips'])
    except Exception as exc:
        evidence.update(status='fail', error=str(exc), rejected_artifacts=_quarantine_candidate(task, output))
        task.record('retarget', evidence)
        raise
    task.record('retarget', evidence)
    return evidence


def animate(task: Task, prompt: str, backend: str = 'unimate', repetitions: int = 3,
            cfg_scale: float = 3.0, seed: int = 42, artifact: str = 'model-autorig.glb',
            annotation: str | None = None, accept_nc_license: bool = False,
            regions: dict | None = None) -> dict:
    """Text-to-motion via an external generator; the contact gate decides pass."""
    if regions is not None and (not isinstance(regions, dict) or set(regions) != {'a', 'b'}
            or not all(isinstance(v, list) and v
                       and all(isinstance(s, str) and s.strip() for s in v)
                       for v in regions.values())):
        raise ValueError("regions must be {'a': [deform group names], 'b': [deform group names]}, both non-empty")
    if type(accept_nc_license) is not bool:
        raise ValueError('accept_nc_license must be a boolean, explicitly true to accept')
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError('prompt must be a nonempty string')
    if type(repetitions) is not int or not 1 <= repetitions <= 8:
        raise ValueError('repetitions must be an integer in 1..8')
    if isinstance(cfg_scale, bool) or not isinstance(cfg_scale, (int, float)) \
            or not math.isfinite(cfg_scale) or not 0 <= cfg_scale <= 12:
        raise ValueError('cfg_scale must be finite in 0..12')
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('seed must be an unsigned 32-bit integer')
    if annotation is not None and not isinstance(annotation, str):
        raise ValueError('annotation must be a path string or null')
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError(model)
    report = inspect_glb(model)
    if not report['ok'] or not report['has_skinning']:
        raise ValueError('animate needs a valid skinned GLB; run autorig or rig first')
    solver = registry.get(backend)
    caps = solver.capabilities()
    if not caps.available:
        raise RuntimeError(f'backend {backend!r} unavailable: {caps.reason}')
    if backend == 'unimate' and not accept_nc_license:
        task.record('animate', {'status': 'blocked', 'backend': backend,
                                'reason': 'CC BY-NC 4.0 checkpoint licence not accepted'})
        raise RuntimeError('unimate released checkpoints are CC BY-NC 4.0 (non-commercial); '
                           'pass accept_nc_license=True explicitly to opt in — the acceptance '
                           'is recorded in the ledger')
    preflight = getattr(solver, 'preflight_rig', None)
    if callable(preflight):
        check = preflight(model)
        task.record('motion-preflight', check)
        if not check['ok']:
            raise RuntimeError('rig preflight failed: ' + '; '.join(check['problems']))
    out = task.artifact('model-motion.glb')
    if out.exists() or out.with_suffix('.blend').exists():
        raise FileExistsError('motion candidate exists; use a fresh task')
    workdir = task.root / 'motion' / f'{backend}-run'
    if workdir.exists():
        raise FileExistsError('motion work directory exists; use a fresh task')
    gate = registry.get('blender-motion-gate')
    evidence = {'backend': backend, 'source_artifact': artifact, 'input_sha256': sha256_file(model),
                'prompt': prompt, 'repetitions': repetitions, 'cfg_scale': cfg_scale, 'seed': seed,
                'weights_license_accepted': bool(accept_nc_license),
                'artifact': out.relative_to(task.root).as_posix(), 'visual_approval': 'pending'}
    if regions is not None:
        evidence['gate_regions'] = {'a': list(regions['a']), 'b': list(regions['b'])}
    snapshot = task.root / 'motion' / f'{backend}-input.glb'
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    if snapshot.exists():
        raise FileExistsError('motion input snapshot exists; use a fresh task')
    shutil.copy2(model, snapshot)
    annotation_path = Path(annotation).resolve() if annotation else None
    annotation_snapshot = None
    if annotation_path is not None:
        evidence['annotation_sha256'] = sha256_file(annotation_path)
        annotation_snapshot = snapshot.with_name(f'{backend}-annotation.json')
        if annotation_snapshot.exists():
            raise FileExistsError('motion annotation snapshot exists; use a fresh task')
        shutil.copy2(annotation_path, annotation_snapshot)
    try:
        motion = solver.generate_motion(snapshot, workdir, prompt, repetitions, cfg_scale, seed,
                                        str(annotation_snapshot) if annotation_snapshot else None)
        evidence['motion'] = {key: value for key, value in motion.items() if key != 'clips'}
        if motion.get('status') == 'awaiting_review':
            raise RuntimeError('backend stopped for joint-label/facing review ('
                               + str(motion.get('review', '')) + '); rerun with annotation=<file>')
        clips = [Path(p) for p in motion.get('clips') or []]
        if not motion.get('produced') or not clips:
            raise RuntimeError('motion backend produced no animated GLBs')
        if (sha256_file(model) != evidence['input_sha256']
                or sha256_file(snapshot) != evidence['input_sha256']):
            raise RuntimeError('motion backend modified its input model')
        if annotation_path and (sha256_file(annotation_path) != evidence['annotation_sha256']
                or sha256_file(annotation_snapshot) != evidence['annotation_sha256']):
            raise RuntimeError('motion backend modified annotation input')
        verdicts = []
        delivered = None
        for clip in clips:
            clip.resolve().relative_to(workdir.resolve())
            structural = inspect_glb(clip)
            if (not structural['ok'] or not structural['has_skinning']
                    or len(structural['animation_clips']) != 1
                    or structural['joint_count'] != report['joint_count']):
                raise RuntimeError('generated motion clip failed skin/animation inspection')
            gate_report = workdir / f'gate-{clip.stem}.json'
            result = gate.gate(clip, gate_report, regions=regions)
            status = (result.get('report') or {}).get('status', 'unavailable')
            verdicts.append({'clip': clip.relative_to(task.root).as_posix(), 'status': status,
                             'exit_code': result['exit_code'],
                             'report': gate_report.relative_to(task.root).as_posix()})
            if status == 'pass' and result['exit_code'] == 0 and delivered is None:
                delivered = clip
        evidence['gate'] = verdicts
        if delivered is None:
            rejected = _quarantine_files(task, clips)
            raise RuntimeError(f'no generated clip passed the contact gate; quarantined: {rejected}')
        if sha256_file(model) != evidence['input_sha256']:
            raise RuntimeError('motion source modified during contact checks')
        shutil.copy2(delivered, out)
        evidence.update(status='pass', output_sha256=sha256_file(out),
                        delivered_clip=delivered.relative_to(task.root).as_posix())
    except Exception as exc:
        evidence.update(status='fail', error=str(exc),
                        rejected_artifacts=_quarantine_candidate(task, out))
        task.record('animate', evidence)
        raise
    task.record('animate', evidence)
    return evidence


def transfer_rig(task: Task, source: str, artifact: str = 'model.glb',
                 params: dict | None = None) -> dict:
    """Copy skeleton and skin weights from a rigged GLB onto a matching static GLB."""
    backend = registry.get('blender-rig-transfer')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('rig transfer unavailable: ' + caps.reason)
    target = _model(task, artifact)
    src = _model(task, source)
    if target == src:
        raise ValueError('target and source artifacts must differ')
    if not target.is_file():
        raise FileNotFoundError(f'target artifact {artifact} missing')
    if not src.is_file():
        raise FileNotFoundError(f'source artifact {source} missing')
    target_report = inspect_glb(target)
    if not target_report['ok'] or target_report['has_skinning']:
        raise ValueError('target must be a clean static GLB without skinning')
    source_report = inspect_glb(src)
    if not source_report['has_skinning']:
        raise ValueError('source must carry a skeleton and skin weights')
    out = task.artifact(f'{target.stem}-transferred.glb')
    if out.exists() or out.with_suffix('.rig-transfer-report.json').exists():
        raise FileExistsError('transfer candidate exists; use a new task')
    evidence = {'backend': backend.id, 'target_artifact': artifact, 'source_artifact': source,
                'target_sha256': sha256_file(target), 'source_sha256': sha256_file(src),
                'params': dict(params or {}), 'artifact': out.relative_to(task.root).as_posix(),
                'visual_approval': 'pending'}
    try:
        result = backend.transfer(target, src, out, params or {})
        evidence.update(result)
        if result['exit_code'] != 0 or not out.is_file():
            raise RuntimeError(f"rig transfer exited {result['exit_code']}: "
                               + (result.get('stderr_tail') or '')[-500:])
        if not result.get('report'):
            raise RuntimeError('rig transfer produced no machine-readable report')
        if result['report'].get('vertices_without_weights') != 0:
            raise RuntimeError('rig transfer has unweighted vertices or missing weight evidence')
        report = inspect_glb(out)
        if not report['ok'] or not report['has_skinning']:
            raise RuntimeError('transferred GLB failed structural/skin inspection: '
                               + str(report['problems']))
        if report['joint_count'] != source_report['joint_count']:
            raise RuntimeError(f"transferred joint count {report['joint_count']} does not "
                               f"match source {source_report['joint_count']}")
        if report['animation_clips']:
            raise RuntimeError('transfer must not fabricate animation clips')
        if sha256_file(target) != evidence['target_sha256'] or sha256_file(src) != evidence['source_sha256']:
            raise RuntimeError('transfer backend modified an input artifact')
        evidence.update(status='pass', output_sha256=sha256_file(out),
                        joint_count=report['joint_count'],
                        vertices_without_weights=result['report'].get('vertices_without_weights'))
    except Exception as exc:
        evidence.update(status='fail', error=str(exc),
                        rejected_artifacts=_quarantine_candidate(task, out))
        task.record('transfer_rig', evidence)
        raise
    task.record('transfer_rig', evidence)
    return evidence
