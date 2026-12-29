"""Delivery, human review, publishing, and candidate comparison operations."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from openfigura import __version__
from openfigura.core import registry
from openfigura.core.contracts import AssetRef
from openfigura.core.inspect import inspect_glb
from openfigura.core.ops.common import SUPPORTED_FORMATS, _model
from openfigura.core.task import Task, sha256_file


def _deliver(dest: Path, name: str, source: Path, expect_sha: str | None = None) -> None:
    """Atomically place one file in dest via a same-directory temp, re-hashing bytes."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest, suffix='.export-tmp', delete=False) as handle:
            temporary = Path(handle.name)
        shutil.copy2(source, temporary)
        if expect_sha is not None and sha256_file(temporary) != expect_sha:
            raise RuntimeError(f'refusing to export: copied bytes failed hash verification ({name})')
        os.replace(temporary, dest / name)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def _resolve_export_options(fmt: str, options: dict | None) -> dict | None:
    """Validate caller options and resolve an fbx preset to explicit exporter arguments."""
    if options is None:
        return None
    if not isinstance(options, dict):
        raise ValueError('export options must be a JSON object')
    unknown = set(options) - {'fbx_preset'}
    if unknown:
        raise ValueError(f'unknown export option(s): {sorted(unknown)}')
    preset_name = options.get('fbx_preset')
    if preset_name is None:
        return None
    if fmt != 'fbx':
        raise ValueError('fbx_preset requires --format fbx')
    from openfigura.core.export_presets import FBX_PRESETS
    preset = FBX_PRESETS.get(preset_name)
    if preset is None:
        raise ValueError(f"unknown fbx preset {preset_name!r}; known: {sorted(FBX_PRESETS)}")
    return {'preset': preset_name,
            'fbx': {k: preset[k] for k in
                    ('axis_forward', 'axis_up', 'bake_space_transform')},
            'preset_target': preset['target'], 'preset_verified': preset['verified'],
            'preset_note': preset['note']}


def _approval_state(task: Task) -> dict:
    """Read the human review state from the ledger; the runner never infers it."""
    reviews = [entry for entry in task.entries if entry.get('step') == 'review']
    if not reviews:
        return {'status': 'pending', 'reviewer': None, 'utc': None,
                'artifact_sha256': None}
    last = reviews[-1]
    return {'status': last.get('verdict', 'pending'),
            'reviewer': last.get('reviewer'), 'utc': last.get('utc'),
            'artifact_sha256': last.get('artifact_sha256')}


def export(task: Task, dest: Path, fmt: str = "glb", artifact: str = "model.glb",
           options: dict | None = None) -> dict:
    if fmt not in SUPPORTED_FORMATS:
        raise ValueError(f"format {fmt!r} unsupported; supported: {list(SUPPORTED_FORMATS)}")
    resolved_options = _resolve_export_options(fmt, options)
    from .design import require_design
    require_design(task,artifact)
    glb = _model(task, artifact)
    report_path = task.root / ("inspect.json" if artifact == "model.glb" else glb.stem + "-inspect.json")
    if not glb.is_file():
        raise FileNotFoundError("nothing to export; run generate first")
    dest = Path(dest)
    output_name = f"{task.id}.glb" if artifact == "model.glb" else f"{task.id}-{glb.stem}.glb"
    conversion = None
    with tempfile.TemporaryDirectory(prefix='openfigura-export-') as staging:
        snapshot = Path(staging) / 'model.glb'
        shutil.copy2(glb, snapshot)
        current_hash = sha256_file(snapshot)
        try:
            current_report = inspect_glb(snapshot)
        except (ValueError, KeyError, IndexError) as exc:
            raise RuntimeError('refusing to export: current GLB cannot be inspected') from exc
        if not current_report['ok']:
            raise RuntimeError('refusing to export: current asset failed inspection: '
                               + '; '.join(current_report['problems']))
        if sha256_file(snapshot) != current_hash or sha256_file(glb) != current_hash:
            raise RuntimeError('refusing to export: asset changed during inspection')
        saved_report = None
        if report_path.is_file():
            saved_report = report_path.read_text(encoding='utf-8')
            report = json.loads(saved_report)
            if report.get('sha256') and report['sha256'] != current_hash:
                raise RuntimeError('refusing to export: asset changed since inspection; inspect again')
            if not report.get('ok'):
                raise RuntimeError('refusing to export: inspection reported problems: '
                                   + '; '.join(report['problems']))
        if fmt != 'glb':
            backend = registry.get('blender-formats')
            caps = backend.capabilities()
            if not caps.available:
                raise RuntimeError('format export unavailable: ' + caps.reason)
            conversion_root = Path(staging)
            if fmt in {'obj', 'usd'}:
                conversion_root /= Path(output_name).stem + '-bundle'
                conversion_root.mkdir()
            converted = conversion_root / f'{Path(output_name).stem}.{backend.EXTENSIONS[fmt]}'
            conversion = backend.convert(snapshot, converted, fmt, resolved_options)
            if conversion['exit_code'] != 0 or not converted.is_file() or not conversion.get('report'):
                raise RuntimeError(f"format conversion {fmt} exited {conversion['exit_code']}: "
                                   + (conversion.get('stderr_tail') or '')[-400:])
        dest.mkdir(parents=True, exist_ok=True)
        _deliver(dest, output_name, snapshot, current_hash)
        if conversion is not None:
            ext = Path(conversion['output']).suffix.lstrip('.')
            primary = Path(conversion['output']).resolve().relative_to(Path(staging).resolve()).as_posix()
            target_primary = dest / primary
            target_primary.parent.mkdir(parents=True, exist_ok=True)
            _deliver(target_primary.parent, target_primary.name, Path(conversion['output']),
                     sha256_file(Path(conversion['output'])))
            _deliver(target_primary.parent, f'{Path(primary).stem}.{ext}-report.json', Path(conversion['report_path']))
            dependency_hashes = {}
            for item in conversion.get('sidecars', []):
                ref = AssetRef(item['relative_path'], item['sha256'], 'dependency', 'export')
                source = ref.verify(Path(conversion['output']).parent)
                relative = (Path(primary).parent / ref.task_relative_path).as_posix()
                target = (dest / relative).resolve()
                target.relative_to(dest.resolve())
                target.parent.mkdir(parents=True, exist_ok=True)
                _deliver(target.parent, target.name, source, ref.sha256)
                dependency_hashes[relative] = ref.sha256
            manifest_extra = {'primary': primary, 'converted_sha256': sha256_file(dest / primary),
                              'conversion_warnings': conversion['report'].get('warnings', []),
                              'dependency_sha256': dependency_hashes}
            if resolved_options:
                manifest_extra['export_options'] = resolved_options
        else:
            manifest_extra = None
    if saved_report is not None:
        (dest / 'inspect.json').write_text(saved_report, encoding='utf-8')
    shutil.copy2(task.root / "provenance.json", dest / "provenance.json")
    render_dir = task.root / "render" if artifact == "model.glb" else task.root / "render" / glb.stem
    for frame in sorted(render_dir.glob("*.png")):
        shutil.copy2(frame, dest / frame.name)
    manifest = {
        "schema_version": 1,
        "tool": {"name": "openfigura", "version": __version__},
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "task_id": task.id,
        "artifact": artifact,
        "format": fmt,
        "source_sha256": current_hash,
        "glb_sha256": sha256_file(dest / output_name),
        "files": sorted(p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()),
        "inspection": {key: current_report.get(key) for key in
                       ('ok', 'meshes', 'triangles', 'has_uv', 'has_skinning',
                        'joint_count', 'animation_clips')},
        "approval": _approval_state(task),
        "ledger": {"entries": len(task.entries),
                   "last_step": task.entries[-1].get('step') if task.entries else None},
    }
    if manifest_extra:
        manifest.update(manifest_extra)
    (dest / "export-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    entry = {"dest": str(dest), **manifest}
    if conversion is not None:
        entry['conversion'] = {'command': conversion['command'], 'exit_code': conversion['exit_code'],
                               'wall_seconds': conversion['wall_seconds']}
    task.record("export", entry)
    return manifest


def review(task: Task, verdict: str, reviewer: str, note: str = '',
           artifact: str = 'model.glb') -> dict:
    """Record a human visual verdict pinned to the artifact bytes."""
    if verdict not in {'approved', 'rejected'}:
        raise ValueError("verdict must be 'approved' or 'rejected'")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError('reviewer must be a non-empty human name or handle')
    if not isinstance(note, str) or len(note) > 2000:
        raise ValueError('note must be a string up to 2000 characters')
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError('nothing to review; run generate first')
    if verdict == "approved":
        from .design import require_design
        require_design(task,artifact)
    review_path = task.root / ('review.json' if artifact == 'model.glb'
                               else model.stem + '-review.json')
    if review_path.exists():
        raise FileExistsError('review already recorded; use a fresh task to preserve evidence')
    record = {'schema_version': 1, 'artifact': artifact,
              'artifact_sha256': sha256_file(model), 'verdict': verdict,
              'reviewer': reviewer.strip(), 'note': note,
              'utc': time.time(), 'visual_approval': verdict}
    review_path.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    task.record('review', record)
    return record


def publish(task: Task, dest: Path, artifact: str = 'model.glb') -> dict:
    """Deliver an approved artifact; a published manifest is never overwritten."""
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError('nothing to publish; run generate first')
    review_path = task.root / ('review.json' if artifact == 'model.glb'
                               else model.stem + '-review.json')
    if not review_path.is_file():
        raise RuntimeError('publish requires a recorded human review; run review first')
    record = json.loads(review_path.read_text(encoding='utf-8'))
    if record.get('verdict') != 'approved':
        raise RuntimeError('publish refused: the recorded review is not approved')
    if record.get('artifact_sha256') != sha256_file(model):
        raise RuntimeError('publish refused: artifact changed since review; review again')
    dest = Path(dest)
    if (dest / 'export-manifest.json').exists():
        raise FileExistsError('refusing to overwrite a published delivery')
    manifest = export(task, dest, fmt='glb', artifact=artifact)
    shutil.copy2(review_path, dest / review_path.name)
    manifest['published'] = {'state': 'published', 'utc': time.time(),
                             'reviewer': record['reviewer'],
                             'review_sha256': sha256_file(review_path)}
    manifest['files'] = sorted(p.relative_to(dest).as_posix()
                               for p in dest.rglob('*') if p.is_file())
    (dest / 'export-manifest.json').write_text(
        json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    task.record('publish', {'dest': str(dest), 'artifact': artifact,
                            'reviewer': record['reviewer'],
                            'review_sha256': sha256_file(review_path)})
    return manifest


def compare(task: Task, artifacts: list[str], views: list[str] | None = None) -> dict:
    """Compare candidate GLBs structurally; compose side-by-side renders if possible."""
    if not isinstance(artifacts, list) or len(artifacts) < 2:
        raise ValueError('compare needs at least two artifact names')
    if not all(isinstance(name, str) and name for name in artifacts):
        raise ValueError('artifact names must be non-empty strings')
    views = list(views or ['front', 'side', 'three-quarter', 'back'])
    if not all(isinstance(view, str) and view for view in views):
        raise ValueError('views must be non-empty strings')
    candidates = []
    from openfigura.core.texture_stats import base_color_stats
    for name in artifacts:
        model = _model(task, name)
        if not model.is_file():
            raise FileNotFoundError(model)
        report = inspect_glb(model)
        candidates.append({
            'artifact': name, 'sha256': sha256_file(model),
            'bytes': model.stat().st_size,
            'inspection': {key: report.get(key) for key in
                           ('ok', 'meshes', 'triangles', 'has_uv', 'has_skinning',
                            'joint_count', 'animation_clips')},
            'texture': base_color_stats(model)})
    images = {'status': 'unavailable', 'reason': 'Pillow is not installed', 'files': []}
    try:
        from PIL import Image
    except ImportError:
        pass
    else:
        made = []
        out_dir = task.root / 'compare'
        for view in views:
            files = []
            for name in artifacts:
                stem = Path(name).stem
                render_dir = task.root / 'render' if name == 'model.glb' \
                    else task.root / 'render' / stem
                frame = render_dir / f'{view}.png'
                if not frame.is_file():
                    files = []
                    break
                files.append(frame)
            if not files:
                continue
            out_dir.mkdir(exist_ok=True)
            loaded = [Image.open(frame).convert('RGB') for frame in files]
            width = sum(image.width for image in loaded)
            height = max(image.height for image in loaded)
            canvas = Image.new('RGB', (width, height), (255, 255, 255))
            x = 0
            for image in loaded:
                canvas.paste(image, (x, 0))
                x += image.width
            target = out_dir / f'{view}.png'
            canvas.save(target)
            made.append(target.relative_to(task.root).as_posix())
        images = ({'status': 'composed', 'reason': None, 'files': made}
                  if made else {'status': 'unavailable',
                                'reason': 'renders are missing for one or more candidates',
                                'files': []})
    result = {'schema_version': 1, 'task_id': task.id,
              'candidates': candidates, 'views': views, 'images': images}
    (task.root / 'compare.json').write_text(
        json.dumps(result, indent=2) + '\n', encoding='utf-8')
    task.record('compare', {'artifacts': artifacts, 'report': 'compare.json',
                            'images': images['status']})
    return result
