"""Face landmark detection, ROI masks, expression alignment, and morph targets."""
from __future__ import annotations

import json
import math
from pathlib import Path

from openfigura.core import registry
from openfigura.core.inspect import gltf_document
from openfigura.core.ops.common import _model
from openfigura.core.task import Task, sha256_file


def _first_input_image(task: Task, image: str | None) -> Path:
    if image is not None:
        candidate = Path(image)
        if candidate.is_absolute() or '\\' in image or '..' in candidate.parts:
            raise ValueError('image must be a task-relative path without ..')
        if candidate.name != image:
            folder = candidate.parts[0]
            if folder not in {'input', 'render'}:
                raise ValueError('image must live inside input/ or render/')
        return task.root / candidate
    candidates = [p for p in sorted((task.root / 'input').glob('*'))
                  if p.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}
                  and not p.name.startswith('face-roi')]
    if not candidates:
        raise FileNotFoundError('no staged input image; stage a reference first')
    return candidates[0]


def face_landmarks(task: Task, image: str | None = None) -> dict:
    """478-point MediaPipe facial landmarks on a staged input; writes face-landmarks.json."""
    backend = registry.get('mediapipe-face')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('face detection unavailable: ' + caps.reason)
    path = _first_input_image(task, image)
    if not path.is_file():
        raise FileNotFoundError(f'input image {path.name} missing')
    evidence = {'backend': backend.id, 'image': path.relative_to(task.root).as_posix(),
                'image_sha256': sha256_file(path),
                'model_sha256': caps.notes.get('model_sha256'), 'visual_approval': 'pending'}
    try:
        detection = backend.detect(path)
        evidence['faces'] = detection['faces']
        if 'window' in detection:
            evidence['window'] = detection['window']
        if detection['faces'] == 0:
            evidence.update(status='no-face',
                            note='no face detected; stylized or profile input; not retried silently')
            task.record('face_landmarks', evidence)
            raise RuntimeError('no face detected; choose a clear frontal reference image')
        payload = {**evidence, 'points': detection['points'],
                   'landmarks': [[round(x, 6), round(y, 6), round(z, 6)]
                                 for x, y, z in detection['landmarks']],
                   'blendshapes': detection['blendshapes'], 'image_size': detection['image_size']}
        (task.root / 'face-landmarks.json').write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        evidence.update(status='pass', points=detection['points'],
                        artifact='face-landmarks.json')
    except Exception as exc:
        if evidence.get('status') is None:
            evidence.update(status='fail', error=str(exc))
            task.record('face_landmarks', evidence)
        raise
    task.record('face_landmarks', evidence)
    return evidence


def face_mask(task: Task, image: str | None = None, output: str = 'face-roi.png',
              expand: float = 0.06) -> dict:
    """Rasterise the facial oval from face-landmarks.json into an ROI mask PNG."""
    from openfigura.backends.face_align import polygon_from_landmarks, FACE_OVAL
    if isinstance(expand, bool) or not isinstance(expand, (int, float)) \
            or not math.isfinite(expand) or not 0 <= expand <= 1:
        raise ValueError('expand must be finite and in 0..1')
    if Path(output).name != output or '\\' in output or not output.endswith('.png'):
        raise ValueError('output must be a PNG filename inside input')
    record = task.root / 'face-landmarks.json'
    if not record.is_file():
        staged = task.root / 'input' / 'face-landmarks.json'
        if staged.is_file():
            record = staged
    if not record.is_file():
        raise FileNotFoundError('run face-landmarks first')
    data = json.loads(record.read_text(encoding='utf-8'))
    if image is not None and data.get('image') != str(Path(image)):
        raise ValueError('face-landmarks.json is for a different image')
    backend = registry.get('mediapipe-face')
    width, height = data['image_size']
    polygon = polygon_from_landmarks(data['landmarks'], width, height, FACE_OVAL, expand)
    out = task.root / 'input' / output
    if out.exists():
        raise FileExistsError('ROI mask exists; use a new output name')
    evidence = {'backend': backend.id, 'image': data['image'],
                'landmarks_sha256': sha256_file(record), 'expand': expand,
                'output': f'input/{output}', 'visual_approval': 'pending'}
    coverage = backend.draw_mask(polygon, width, height, out)
    evidence['coverage'] = round(coverage, 4)
    evidence['status'] = 'pass'
    task.record('face_mask', evidence)
    return evidence


def head_roi(task: Task, artifact: str = 'model.glb', views: str | None = None,
             output: str = 'head-roi.png', head_fraction: float = 0.18,
             expand: float = 0.08) -> dict:
    """Project the model's head band into its calibrated generation view and
    write the silhouette as an ROI mask for refine-texture."""
    backend = registry.get('photo-paint')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('head ROI unavailable: ' + caps.reason)
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError(model)
    views_dir = model.with_suffix('.svviews') if views is None else Path(views)
    if not (views_dir / 'transforms.json').is_file():
        raise FileNotFoundError(f'no calibrated views beside {artifact}; run generate first')
    if Path(output).name != output or '\\' in output or not output.endswith('.png'):
        raise ValueError('output must be a PNG filename inside input')
    out = task.root / 'input' / output
    if out.exists():
        raise FileExistsError('head ROI mask exists; use a new output name')
    evidence = {'backend': backend.id, 'source_artifact': artifact, 'operation': 'head-roi-projection',
                'model_sha256': sha256_file(model),
                'views_dir': str(views_dir), 'head_fraction': head_fraction, 'expand': expand,
                'output': f'input/{output}', 'visual_approval': 'pending'}
    try:
        result = backend.head_roi(model, views_dir, out, head_fraction, expand)
        if not result.get('produced') or not out.is_file():
            raise RuntimeError('head ROI projection produced no mask')
        evidence.update(result, status='pass')
    except Exception as exc:
        evidence.update(status='fail', error=str(exc))
        task.record('head_roi', evidence)
        raise
    task.record('head_roi', evidence)
    return evidence


def face_expression_report(task: Task, image: str | None = None,
                           min_score: float = 0.3) -> dict:
    """Turn MediaPipe's 52 ARKit blendshape scores into a durable, readable report."""
    if isinstance(min_score, bool) or not isinstance(min_score, (int, float)) \
            or not math.isfinite(min_score) or not 0 <= min_score <= 1:
        raise ValueError('min_score must be finite and in 0..1')
    record = task.root / 'face-landmarks.json'
    if not record.is_file():
        face_landmarks(task, image=image)
    data = json.loads(record.read_text(encoding='utf-8'))
    blendshapes = data.get('blendshapes') or {}
    if not blendshapes:
        raise RuntimeError('landmark record carries no blendshapes; nothing to report')
    ranked = sorted(blendshapes.items(), key=lambda kv: -kv[1])
    active = [(name, score) for name, score in ranked if score >= min_score]
    report = {'schema_version': 1, 'image': data.get('image'),
              'image_sha256': data.get('image_sha256'),
              'model_sha256': data.get('model_sha256'), 'threshold': min_score,
              'channels_total': len(ranked), 'channels_active': len(active),
              'active': [{'name': n, 'score': s} for n, s in active],
              'top5': [{'name': n, 'score': s} for n, s in ranked[:5]],
              'interpretation': 'ARKit-style expression weights from the reference photo; '
                                'not yet wired to any mesh morph target',
              'visual_approval': 'pending'}
    (task.root / 'face-expression-report.json').write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    evidence = {'backend': 'mediapipe-face', 'status': 'pass',
                'artifact': 'face-expression-report.json',
                'landmarks_sha256': sha256_file(record),
                'channels_active': len(active), 'top5': report['top5']}
    task.record('face_expression_report', evidence)
    return evidence


def expression_align(task: Task, artifact: str = 'model.glb', view: str = 'front') -> dict:
    """Register the CC0 hm08 face units onto a character via render landmarks."""
    import numpy as np
    from openfigura._vendor import photo_paint as pp
    from openfigura.backends.makehuman_targets import (
        load_pack, PACK_SHA256, pack_path, base_mesh_path)
    from openfigura.backends.expression_field import (
        load_obj_positions, dense_deltas, nearest_map, sample_field)
    from openfigura.backends.expression_register import (
        BASE_ANCHOR_CHANNELS, anchor_from_target, landmarks_to_pixel, project_pixel,
        character_anchor, umeyama, gltf_to_blender_world)
    record_path = next((c for c in (task.root / 'face-landmarks.json',
                                    task.root / 'input' / 'face-landmarks.json') if c.is_file()), None)
    if record_path is None:
        raise FileNotFoundError('run face-landmarks on the rendered view first')
    record = json.loads(record_path.read_text(encoding='utf-8'))
    if not str(record.get('image', '')).endswith(f'/{view}.png') and record.get('image') != f'render/{view}.png':
        raise ValueError(f'face-landmarks.json was computed on {record.get("image")!r}, not the {view} render')
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError(model)
    render_dir = task.root / 'render' if artifact == 'model.glb' else task.root / 'render' / model.stem
    camera_file = next((c for c in [*(sorted(render_dir.rglob('camera.json')) if render_dir.is_dir() else []),
                                    task.root / 'input' / 'camera.json',
                                    task.root / 'camera.json'] if c.is_file()), None)
    if camera_file is None:
        raise FileNotFoundError('render carries no camera.json; re-render with the current build')
    camera = json.loads(camera_file.read_text(encoding='utf-8')).get(view)
    if not camera:
        raise ValueError(f'camera.json has no {view} entry')
    zip_path = pack_path('faceunits01')
    base_mesh = base_mesh_path()
    if not zip_path.is_file() or not base_mesh.is_file():
        raise FileNotFoundError('CC0 faceunits pack or hm08 base mesh missing; see third_party/makehuman-faceunits')
    targets = load_pack(zip_path, PACK_SHA256['faceunits01'])
    base_positions = load_obj_positions(base_mesh)
    positions, _, _, _ = pp.read_glb(model)
    world = gltf_to_blender_world(positions)
    pixels = landmarks_to_pixel([tuple(p) for p in record['landmarks']], record['image_size'])
    source, destination, names = [], [], []
    for name, channel in BASE_ANCHOR_CHANNELS.items():
        source.append(anchor_from_target(base_positions, targets[channel].indices))
        destination.append(character_anchor(project_pixel(*pixels[name], camera), world, camera))
        names.append(name)
    fit = umeyama(np.array(source).T, np.array(destination).T)
    aligned = fit['scale'] * (base_positions @ np.array(fit['rotation']).T) + np.array(fit['translation'])
    jaw = sample_field(dense_deltas(targets['jawOpen'], len(base_positions)),
                       nearest_map(aligned, world))
    magnitudes = np.linalg.norm(jaw, axis=1)
    moved = np.where(magnitudes > 1e-4)[0]
    up = int(np.argmax(world.max(axis=0) - world.min(axis=0)))
    span = float(np.ptp(world[:, up])) or 1.0
    height_fraction = float(((world[moved, up] - world[:, up].min()) / span).mean()) if len(moved) else 0.0
    acceptance = {'moved_vertices': int(len(moved)), 'mean_height_fraction': round(height_fraction, 3),
                  'threshold': 0.75}
    evidence = {'backend': 'blender-expressions', 'artifact': artifact, 'view': view,
                'model_sha256': sha256_file(model), 'landmarks_sha256': sha256_file(record_path),
                'camera_sha256': sha256_file(camera_file), 'pack_sha256': PACK_SHA256['faceunits01'],
                'anchors': names, 'fit': fit, 'acceptance': acceptance,
                'artifact_out': 'expression-alignment.json'}
    if not len(moved) or height_fraction < acceptance['threshold']:
        evidence.update(status='fail',
                        error=f'jawOpen field did not concentrate on the head band (mean height fraction {height_fraction:.2f})')
        task.record('expression_align', evidence)
        raise RuntimeError('expression alignment rejected by acceptance gate: '
                           + evidence['error'])
    (task.root / 'expression-alignment.json').write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    evidence.update(status='pass')
    task.record('expression_align', evidence)
    return evidence


def expressions(task: Task, artifact: str = 'model.glb', output: str = 'model-expressive.glb',
                min_score: float = 0.1, intensity: float = 1.0) -> dict:
    """Write ARKit-named morph targets onto the character from registered CC0 face units."""
    import numpy as np
    from openfigura.backends.makehuman_targets import (
        load_pack, PACK_SHA256, pack_path, base_mesh_path)
    from openfigura.backends.expression_field import load_obj_positions
    from openfigura.backends.expression_register import build_payload
    if isinstance(min_score, bool) or not isinstance(min_score, (int, float)) \
            or not math.isfinite(min_score) or not 0 <= min_score <= 1:
        raise ValueError('min_score must be finite and in 0..1')
    if isinstance(intensity, bool) or not isinstance(intensity, (int, float)) \
            or not math.isfinite(intensity) or not 0 < intensity <= 2:
        raise ValueError('intensity must be finite and in (0, 2]')
    if Path(output).name != output or '\\' in output or not output.endswith('.glb'):
        raise ValueError('output must be a GLB filename inside artifacts')
    alignment_path = next((c for c in (task.root / 'expression-alignment.json',
                                       task.root / 'input' / 'expression-alignment.json') if c.is_file()), None)
    record_path = next((c for c in (task.root / 'face-landmarks.json',
                                    task.root / 'input' / 'face-landmarks.json') if c.is_file()), None)
    if alignment_path is None:
        raise FileNotFoundError('run expression_align first')
    if record_path is None:
        raise FileNotFoundError('run face-landmarks first')
    alignment = json.loads(alignment_path.read_text(encoding='utf-8'))
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError(model)
    if sha256_file(model) != alignment.get('model_sha256'):
        raise ValueError('alignment was computed for different model bytes; re-run expression_align')
    scores = {name: value for name, value in
              json.loads(record_path.read_text(encoding='utf-8')).get('blendshapes', {}).items()
              if name != '_neutral' and value >= min_score}
    if not scores:
        raise RuntimeError('no blendshape channel reaches min_score; nothing to transfer')
    if len(scores) > 12:
        scores = dict(sorted(scores.items(), key=lambda kv: -kv[1])[:12])
    targets = load_pack(pack_path('faceunits01'), PACK_SHA256['faceunits01'])
    missing = sorted(channel for channel in scores if channel not in targets)
    if missing:
        raise RuntimeError('channels without CC0 face units: ' + ', '.join(missing))
    channels = sorted(scores)
    base_positions = load_obj_positions(base_mesh_path())
    deltas = {channel: (targets[channel].indices, targets[channel].deltas) for channel in channels}
    payload = build_payload(base_positions, alignment['fit'], channels, deltas)
    payload['scores'] = np.array([round(float(scores[c]) * intensity, 4) for c in channels], dtype=np.float32)
    payload_path = task.root / 'expression-payload.npz'
    np.savez_compressed(payload_path, **payload)
    out = task.artifact(output)
    if out.exists() or out.with_suffix('.expressions-report.json').exists():
        raise FileExistsError('expressions candidate exists; use a new output name')
    backend = registry.get('blender-expressions')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('expressions backend unavailable: ' + caps.reason)
    before = (sha256_file(model), sha256_file(alignment_path))
    evidence = {'backend': backend.id, 'source_artifact': artifact,
                'input_sha256': before[0], 'alignment_sha256': before[1],
                'channels': channels, 'weights': {c: round(float(scores[c]) * intensity, 4) for c in channels},
                'min_score': min_score, 'intensity': intensity,
                'artifact': out.relative_to(task.root).as_posix(), 'visual_approval': 'pending'}
    try:
        result = backend.run(model, payload_path, out)
        evidence.update(result)
        if result['exit_code'] != 0 or not out.is_file():
            raise RuntimeError(f"expressions exited {result['exit_code']}: "
                               + (result.get('stderr_tail') or '')[-500:])
        document = gltf_document(out)
        primitives = document['meshes'][0]['primitives']
        morph_count = len(primitives[0].get('targets', []))
        names = (primitives[0].get('extras') or {}).get('targetNames') or \
            (document['meshes'][0].get('extras') or {}).get('targetNames') or []
        if morph_count != len(channels) or sorted(names) != channels:
            raise RuntimeError(f'morph verification failed: {morph_count} targets '
                               f'{names[:3]}… for {len(channels)} channels')
        if sha256_file(model) != before[0] or sha256_file(alignment_path) != before[1]:
            raise RuntimeError('expressions backend modified an input')
        evidence.update(status='pass', output_sha256=sha256_file(out),
                        morph_targets=morph_count, max_displacement=(result['report'] or {}).get(
                            'morph_targets', [{}])[0].get('max_displacement'))
    except Exception as exc:
        evidence.update(status='fail', error=str(exc))
        task.record('expressions', evidence)
        raise
    task.record('expressions', evidence)
    return evidence
