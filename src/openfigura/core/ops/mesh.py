"""Static mesh processing, baking, pivot rebasing, presets, and texture refinement."""
from __future__ import annotations

import json
import math
import shutil
import tempfile
from pathlib import Path

from openfigura.core import registry
from openfigura.core.inspect import inspect_glb
from openfigura.core.ops.common import _model, _quarantine_candidate, _quarantine_files
from openfigura.core.task import Task, sha256_file


def refine_texture(task: Task, views_dir: Path, roi_mask: Path | None = None,
                   strength: float = 1.0, tone: str = "raw",
                   portrait_source: Path | None = None) -> dict:
    """Preserve original; emit a source-projected, independently reviewable candidate."""
    if tone not in ("raw", "local", "portrait", "guarded"):
        raise ValueError("Expected raw, guarded, local or portrait tone")
    if (portrait_source is not None) != (tone == "portrait"):
        raise ValueError("portrait_source is required exclusively for portrait mode")
    if portrait_source is not None and not portrait_source.is_file():
        raise FileNotFoundError(portrait_source)
    if tone in ("local", "portrait"):
        if roi_mask is None:
            raise ValueError("Local tone requires an ROI mask")
        import importlib.util
        if importlib.util.find_spec("scipy") is None:
            raise RuntimeError("Local tone requires openfigura[detail]")
    if not isinstance(strength, (int, float)) or not math.isfinite(strength) or not 0 <= strength <= 1:
        raise ValueError('strength must be finite and between 0 and 1')
    model = task.artifact('model.glb')
    if not model.is_file():
        raise FileNotFoundError('run generate first')
    output = task.artifact('model-refined.glb')
    if output.exists():
        raise FileExistsError('candidate already exists; use a new task to preserve its evidence')
    source = Path(views_dir).resolve()
    metadata = source / 'transforms.json'
    meta = json.loads(metadata.read_text(encoding='utf-8'))
    if not meta.get('frames'):
        raise ValueError('reference camera set has no frames')
    if portrait_source is not None and len(meta["frames"]) != 1:
        raise ValueError("Portrait requires a single calibrated frame")
    files = {'transforms.json': metadata}
    for frame in meta['frames']:
        name = frame['file_path']
        path = (source / name).resolve()
        if Path(name).is_absolute() or not path.is_relative_to(source) or '..' in Path(name).parts:
            raise ValueError('reference image must stay inside its camera directory')
        if name == 'transforms.json' or not path.is_file():
            raise ValueError('reference image is missing or reserved')
        files[name] = path
    if roi_mask is not None and not Path(roi_mask).is_file():
        raise FileNotFoundError(roi_mask)
    backend = registry.get('photo-paint')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('texture refinement unavailable: ' + caps.reason)
    staged = task.root / 'input' / 'texture-reference'
    portrait_dir = task.root / "input" / "texture-portrait"
    if staged.exists() or (portrait_source is not None and portrait_dir.exists()):
        raise FileExistsError('reference evidence already exists; use a new task')
    staged.mkdir()
    hashes = {}
    for name, path in files.items():
        dest = staged / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        hashes[name] = sha256_file(dest)
    mask = None
    if roi_mask is not None:
        mask = task.root / 'input' / 'texture-roi-mask.png'
        shutil.copy2(roi_mask, mask)
        hashes['roi_mask'] = sha256_file(mask)
    evidence = {'backend': 'photo-paint', 'input_sha256': sha256_file(model),
                'views_dir': staged.relative_to(task.root).as_posix(),
                'reference_hashes': hashes, 'strength': strength, 'tone': tone,
                'artifact': output.relative_to(task.root).as_posix()}
    try:
        options = {"tone": tone} if tone != "raw" else {}
        if portrait_source is not None:
            portrait_dir.mkdir()
            source_copy = portrait_dir / portrait_source.name
            shutil.copy2(portrait_source, source_copy)
            evidence.update(portrait_source=source_copy.relative_to(task.root).as_posix(),
                            portrait_sha256=sha256_file(source_copy), visual_approval="pending")
            options["portrait_source"] = source_copy
        result = backend.refine(model, staged, output, mask=mask, strength=strength, **options)
        evidence.update(result)
        if not result.get('produced') or not output.is_file():
            raise RuntimeError(f'texture refinement exited {result.get("exit_code")}: {result.get("stderr_tail", "")}')
        evidence.update(result, output_sha256=sha256_file(output), status='pass')
    except Exception as exc:
        evidence.update(status='fail', error=str(exc))
        task.record('refine_texture', evidence)
        raise
    task.record('refine_texture', evidence)
    return evidence


def bake(task: Task, source: str, artifact: str, params: dict | None = None) -> dict:
    """High-to-low normal/AO bake; preserve both input assets."""
    high, low = _model(task, source), _model(task, artifact)
    if high == low:
        raise ValueError('bake requires distinct high and low assets')
    for path in (high, low):
        report = inspect_glb(path)
        allowed = {'primitives present but no PBR material', 'missing NORMAL attribute'}
        if path == high:
            allowed.add('missing TEXCOORD attribute')
        problems = [p for p in report['problems'] if p not in allowed]
        if problems or report['has_skinning'] or report['animation_clips']:
            raise ValueError('bake requires structurally valid static GLBs before rigging')
    backend = registry.get('blender-bake')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('bake unavailable: ' + caps.reason)
    output = task.artifact('model-baked.glb')
    if output.exists() or output.with_suffix('.blend').exists():
        raise FileExistsError('bake candidate exists; use a new task')
    evidence = {'backend': backend.id, 'source_artifact': source, 'target_artifact': artifact,
                'high_sha256': sha256_file(high), 'low_sha256': sha256_file(low),
                'params': dict(params or {}), 'artifact': 'artifacts/model-baked.glb',
                'visual_approval': 'pending'}
    try:
        result = backend.bake(high, low, output, params or {})
        evidence.update(result)
        if result['exit_code'] != 0 or not result.get('produced'):
            raise RuntimeError('bake failed: ' + result.get('stderr_tail', 'see report'))
        report = result.get('report') or {}
        if report.get('uv_preserved') is not True or report.get('target_triangles') != report.get('result_triangles'):
            raise RuntimeError('bake changed target topology or UVs')
        if not inspect_glb(output)['ok']:
            raise RuntimeError('baked GLB failed structural inspection')
        for path in (Path(result['blend']), Path(result['report_path']),
                     *[Path(p) for p in result['textures'].values()]):
            path.resolve().relative_to(output.parent.resolve())
            if not path.is_file():
                raise RuntimeError('bake artifact missing: ' + path.name)
        if sha256_file(high) != evidence['high_sha256'] or sha256_file(low) != evidence['low_sha256']:
            raise RuntimeError('bake modified source assets')
        evidence.update(status='pass', output_sha256=sha256_file(output))
    except Exception as exc:
        evidence.update(status='fail', error=str(exc), rejected_artifacts=_quarantine_candidate(task, output))
        task.record('bake', evidence)
        raise
    task.record('bake', evidence)
    return evidence


def pivot(task: Task, mode: str = 'ground', artifact: str = 'model.glb') -> dict:
    """Rebase a static glTF asset to its ground or centre using root translation."""
    if mode not in ('ground', 'center'):
        raise ValueError('pivot mode must be ground or center')
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError(model)
    backend = registry.get('gltf-pivot')
    caps = backend.capabilities()
    if not caps.available:
        raise RuntimeError('pivot unavailable: ' + caps.reason)
    out = task.artifact('model-pivot.glb')
    if out.exists() or out.with_suffix('.pivot-report.json').exists():
        raise FileExistsError('pivot candidate exists; use a fresh task')
    evidence = {'backend': 'gltf-pivot', 'method': 'static glTF root translation',
                'source_artifact': artifact, 'input_sha256': sha256_file(model),
                'mode': mode, 'artifact': 'artifacts/model-pivot.glb', 'visual_approval': 'pending'}
    owned = {}
    try:
        with tempfile.TemporaryDirectory(prefix='openfigura-pivot-input-') as folder:
            snapshot = Path(folder) / model.name
            shutil.copy2(model, snapshot)
            result = backend.pivot(snapshot, out, mode)
            evidence.update(result)
            owned = result.get('owned_artifacts') or {}
            if sha256_file(snapshot) != evidence['input_sha256']:
                raise RuntimeError('pivot backend modified input snapshot')
        if result.get('exit_code') != 0 or not result.get('produced') or not out.is_file():
            raise RuntimeError('pivot produced no valid candidate')
        report = result.get('report') or {}
        if report.get('attribute_bytes_preserved') is not True or report.get('mode') != mode:
            raise RuntimeError('pivot lacks attribute-preservation evidence')
        report_path = Path(result['report_path'])
        report_path.resolve().relative_to(out.parent.resolve())
        if not report_path.is_file():
            raise RuntimeError('pivot report missing')
        expected_hashes = {out: result.get('output_sha256'), report_path: result.get('report_sha256')}
        for path, digest in expected_hashes.items():
            info = path.lstat()
            if (path.is_symlink() or owned.get(str(path.absolute())) != [info.st_dev, info.st_ino]
                    or not isinstance(digest, str) or sha256_file(path) != digest):
                raise RuntimeError('pivot publication identity or hash changed')
        if report.get('output_sha256') != result.get('output_sha256') or json.loads(report_path.read_text()) != report:
            raise RuntimeError('pivot publication report mismatch')
        inspected = inspect_glb(out)
        allowed = {'missing NORMAL attribute', 'missing TEXCOORD attribute', 'primitives present but no PBR material'}
        if any(p not in allowed for p in inspected['problems']):
            raise RuntimeError('pivot candidate failed inspection')
        if sha256_file(model) != evidence['input_sha256']:
            raise RuntimeError('pivot source changed during processing')
        if sha256_file(out) != result['output_sha256'] or sha256_file(report_path) != result['report_sha256']:
            raise RuntimeError('pivot publication changed during validation')
        evidence.update(status='pass', output_sha256=result['output_sha256'])
    except Exception as exc:
        candidates = []
        for path in (out, out.with_suffix('.pivot-report.json')):
            identity = owned.get(str(path.absolute()))
            try:
                info = path.lstat()
                if not path.is_symlink() and identity == [info.st_dev, info.st_ino]:
                    candidates.append(path)
            except FileNotFoundError:
                pass
        rejected = _quarantine_files(task, candidates) if candidates else []
        evidence.update(status='fail', error=str(exc), rejected_artifacts=rejected)
        task.record('pivot', evidence)
        raise
    task.record('pivot', evidence)
    return evidence


def presets() -> dict:
    """Read the use-case default table with each value's stated basis."""
    from openfigura.core.presets import PRESET_OPERATIONS, USE_CASES
    return {'schema_version': 1, 'operations': list(PRESET_OPERATIONS),
            'use_cases': USE_CASES,
            'application': 'mesh retopo/optimize fill these budgets only when the '
                           'caller left target_faces/ratio unset; resolved values are ledgered'}


def _resolve_use_case_defaults(operation: str, use_case: str | None,
                               params: dict, model: Path) -> tuple[dict, dict, dict]:
    """Fill preset budgets for retopo/optimize; returns (params, defaults, meta)."""
    from openfigura.core.presets import PRESET_OPERATIONS, USE_CASES
    if use_case is None:
        return params, {}, {}
    if use_case not in USE_CASES:
        raise ValueError(f"unknown use case {use_case!r}; known: {sorted(USE_CASES)}")
    if operation not in PRESET_OPERATIONS:
        raise ValueError(f'use_case defaults apply to {list(PRESET_OPERATIONS)}, not {operation!r}')
    preset = USE_CASES[use_case]
    target = preset['retopo_target_faces']
    resolved: dict = {}
    params = dict(params)
    if target is not None and operation == 'retopo' and params.get('target_faces') is None:
        params['target_faces'] = target
        resolved['target_faces'] = {'value': target, 'basis': preset['basis'],
                                    'use_case': use_case}
    if target is not None and operation == 'optimize' and params.get('ratio') is None:
        try:
            current = inspect_glb(model)['triangles']
        except (ValueError, KeyError, IndexError) as exc:
            raise RuntimeError('cannot derive an optimize ratio: source GLB cannot be inspected') from exc
        if not isinstance(current, int) or current <= 0:
            raise RuntimeError('cannot derive an optimize ratio: source has zero triangles')
        ratio = min(1.0, target / current)
        if ratio >= 1.0:
            resolved['ratio'] = {'value': 1.0, 'basis': 'source already within the use-case budget',
                                 'use_case': use_case, 'source_triangles': current}
        else:
            resolved['ratio'] = {'value': round(ratio, 6), 'basis': 'computed target/source from the GLB',
                                 'use_case': use_case, 'source_triangles': current,
                                 'target_faces': target}
        params['ratio'] = resolved['ratio']['value']
    return params, resolved, {'use_case': use_case, 'basis': preset['basis'],
                              'note': preset['note']}


def mesh(task: Task, operation: str, params: dict | None = None,
         artifact: str = 'model.glb', use_case: str | None = None,
         backend: str = 'blender-mesh-tools') -> dict:
    """Static-mesh processing in an isolated external process (Blender or Instant Meshes)."""
    if backend not in {'blender-mesh-tools', 'instant-meshes'}:
        raise ValueError(f"unsupported mesh backend {backend!r}; expected 'blender-mesh-tools' or 'instant-meshes'")
    if backend == 'instant-meshes' and operation != 'retopo':
        raise ValueError("backend 'instant-meshes' only supports operation 'retopo'")
    solver = registry.get(backend)
    caps = solver.capabilities()
    if not caps.available:
        raise RuntimeError('mesh tools unavailable: ' + caps.reason)
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError('nothing to process; run generate first')
    params, resolved_defaults, use_case_meta = _resolve_use_case_defaults(
        operation, use_case, dict(params or {}), model)
    out = task.artifact(f'{model.stem}-{operation}.glb')
    if out.exists() or out.with_suffix('.mesh-report.json').exists():
        raise FileExistsError('mesh candidate already exists; use a new task')
    evidence = {'backend': solver.id, 'source_artifact': artifact, 'operation': operation,
                'input_sha256': sha256_file(model), 'params': params,
                'artifact': out.relative_to(task.root).as_posix(), 'visual_approval': 'pending'}
    if use_case is not None:
        evidence['use_case'] = use_case_meta
        evidence['resolved_defaults'] = resolved_defaults
    try:
        with tempfile.TemporaryDirectory(prefix='openfigura-mesh-input-') as folder:
            snapshot = Path(folder) / model.name
            shutil.copy2(model, snapshot)
            result = solver.process(snapshot, out, operation, params)
            evidence.update(result)
            if sha256_file(snapshot) != evidence['input_sha256']:
                raise RuntimeError('mesh backend modified input snapshot')
        if result['exit_code'] != 0 or not out.is_file():
            raise RuntimeError(f"mesh {operation} exited {result['exit_code']}: "
                               + (result.get('stderr_tail') or '')[-500:])
        if not result.get('report'):
            raise RuntimeError(f'mesh {operation} produced no machine-readable report')
        if sha256_file(model) != evidence['input_sha256']:
            raise RuntimeError('mesh source changed during processing')
        evidence.update(status='pass', output_sha256=sha256_file(out))
    except Exception as exc:
        evidence.update(status='fail', error=str(exc),
                        rejected_artifacts=_quarantine_candidate(task, out))
        task.record('mesh', evidence)
        raise
    task.record('mesh', evidence)
    return evidence


def pack(task: Task, params: dict | None = None, artifact: str = 'model.glb') -> dict:
    """Optimize/compress a GLB for game or WebGL runtime via gltfpack (MIT)."""
    from openfigura.backends.gltfpack import validate_pack_params
    from openfigura.core.printability import check_printability
    cfg = validate_pack_params(params)
    solver = registry.get('gltfpack')
    caps = solver.capabilities()
    if not caps.available:
        raise RuntimeError('gltfpack unavailable: ' + caps.reason)
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError('nothing to pack; run generate first')
    out = task.artifact(f'{model.stem}-packed.glb')
    report_path = out.with_suffix('.pack-report.json')
    if out.exists() or report_path.exists():
        raise FileExistsError('packed candidate already exists; use a new task')
    before_inspect = inspect_glb(model)
    before_topo = None
    try:
        before_topo = check_printability(model)['stats']
    except ValueError:
        before_topo = None
    evidence = {
        'backend': solver.id,
        'source_artifact': artifact,
        'input_sha256': sha256_file(model),
        'input_bytes': model.stat().st_size,
        'params': cfg,
        'artifact': out.relative_to(task.root).as_posix(),
        'visual_approval': 'pending',
    }
    try:
        with tempfile.TemporaryDirectory(prefix='openfigura-pack-input-') as folder:
            snapshot = Path(folder) / model.name
            shutil.copy2(model, snapshot)
            result = solver.pack(snapshot, out, cfg)
            evidence.update(result)
            if sha256_file(snapshot) != evidence['input_sha256']:
                raise RuntimeError('gltfpack modified input snapshot')
        if result['exit_code'] != 0 or not result.get('produced') or not out.is_file():
            raise RuntimeError(f"gltfpack exited {result['exit_code']}: "
                               + (result.get('stderr_tail') or '')[-500:])
        after_inspect = inspect_glb(out)
        if not after_inspect['ok']:
            raise RuntimeError('packed GLB failed structural inspection: ' + '; '.join(after_inspect['problems']))
        # A readable GLB can silently lose rig data during optimization.
        for key in ("has_skinning", "skins", "joint_count", "animation_clips"):
            if before_inspect[key] != after_inspect[key]:
                raise RuntimeError(f"gltfpack changed {key}, refusing animated delivery")
        after_topo = None
        topo_status = 'skipped_meshopt' if cfg['meshopt'] else 'unavailable'
        regressions = []
        if not cfg['meshopt']:
            try:
                after_topo = check_printability(out)['stats']
                topo_status = 'checked'
            except ValueError:
                after_topo = None
        if before_topo and after_topo:
            if after_topo['nonmanifold_edges'] > before_topo['nonmanifold_edges']:
                regressions.append(
                    f"nonmanifold_edges increased {before_topo['nonmanifold_edges']} -> {after_topo['nonmanifold_edges']}")
            if after_topo['duplicate_faces'] > before_topo['duplicate_faces']:
                regressions.append(
                    f"duplicate_faces increased {before_topo['duplicate_faces']} -> {after_topo['duplicate_faces']}")
        if regressions and not cfg['allow_topology_regression']:
            raise RuntimeError('gltfpack rejected by topology regression guard: ' + '; '.join(regressions))
        if sha256_file(model) != evidence['input_sha256']:
            raise RuntimeError('pack source changed during processing')
        out_bytes = out.stat().st_size
        report = {
            'schema_version': 1,
            'backend': solver.id,
            'source_artifact': artifact,
            'input_sha256': evidence['input_sha256'],
            'output_sha256': sha256_file(out),
            'input_bytes': evidence['input_bytes'],
            'output_bytes': out_bytes,
            'size_ratio': round(out_bytes / max(evidence['input_bytes'], 1), 4),
            'params': cfg,
            'before': {'triangles': before_inspect['triangles'], 'topology': before_topo},
            'after': {'triangles': after_inspect['triangles'], 'topology': after_topo},
            'topology_check': topo_status,
            'topology_regressions': regressions,
            'visual_approval': 'pending',
        }
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        evidence.update(
            status='pass',
            output_sha256=report['output_sha256'],
            output_bytes=out_bytes,
            size_ratio=report['size_ratio'],
            report=report,
            report_path=report_path.relative_to(task.root).as_posix(),
        )
    except Exception as exc:
        evidence.update(status='fail', error=str(exc),
                        rejected_artifacts=_quarantine_candidate(task, out))
        task.record('pack', evidence)
        raise
    task.record('pack', evidence)
    return evidence


def print_prep(task: Task, operation: str, params: dict | None = None,
               artifact: str = 'model.glb') -> dict:
    """3D-printing watertight manifold cleanup or planar split-to-print via Manifold (Apache-2.0)."""
    from openfigura.backends.manifold_ops import validate_print_prep_params
    from openfigura.core.printability import check_printability
    cfg = validate_print_prep_params(operation, params)
    solver = registry.get('manifold')
    caps = solver.capabilities()
    if not caps.available:
        raise RuntimeError('manifold print-prep unavailable: ' + caps.reason)
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError('nothing to prepare for print; run generate first')
    stem = model.stem
    report_path = task.artifact(f'{stem}-{operation}.print-prep-report.json')
    watertight_out = task.artifact(f'{stem}-watertight.glb')
    if report_path.exists() or (operation == 'watertight' and watertight_out.exists()):
        raise FileExistsError(f'print-prep {operation} candidate already exists; use a new task')
    evidence = {
        'backend': solver.id,
        'operation': operation,
        'source_artifact': artifact,
        'input_sha256': sha256_file(model),
        'params': cfg,
        'visual_approval': 'pending',
    }
    produced_files: list[Path] = []
    try:
        with tempfile.TemporaryDirectory(prefix='openfigura-manifold-input-') as folder:
            snapshot = Path(folder) / model.name
            shutil.copy2(model, snapshot)
            result = solver.run_op(snapshot, operation, task.root / 'artifacts', stem, report_path, cfg)
            evidence.update(result)
            if sha256_file(snapshot) != evidence['input_sha256']:
                raise RuntimeError('manifold backend modified input snapshot')
        if result['exit_code'] != 0 or not result.get('report'):
            err = (result.get('report') or {}).get('error') or (result.get('stderr_tail') or '')[-500:]
            raise RuntimeError(f"print-prep {operation} exited {result['exit_code']}: {err}")
        report = result['report']
        if operation == 'watertight':
            if not watertight_out.is_file():
                raise RuntimeError('manifold watertight did not emit output GLB')
            produced_files.append(watertight_out)
            after_pc = check_printability(watertight_out, unit_scale_mm=cfg['unit_scale_mm'])
            report['after_printability'] = {
                'ok': after_pc['ok'],
                'stats': after_pc['stats'],
                'errors': after_pc['errors'],
            }
            report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
            evidence.update(
                artifact=watertight_out.relative_to(task.root).as_posix(),
                output_sha256=sha256_file(watertight_out),
                after_printability=report['after_printability'],
            )
        else:
            parts = report.get('parts') or []
            if not parts:
                raise RuntimeError('manifold split produced no printable parts')
            part_hashes = {}
            for item in parts:
                pfile = task.artifact(item['file'])
                if not pfile.is_file():
                    raise RuntimeError(f"split part missing: {item['file']}")
                produced_files.append(pfile)
                digest = sha256_file(pfile)
                item['sha256'] = digest
                part_hashes[pfile.relative_to(task.root).as_posix()] = digest
            report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
            evidence.update(
                part_count=len(parts),
                part_hashes=part_hashes,
                parts=[p.relative_to(task.root).as_posix() for p in produced_files],
            )
        if sha256_file(model) != evidence['input_sha256']:
            raise RuntimeError('print-prep source changed during processing')
        evidence.update(
            status='pass',
            report=report,
            report_path=report_path.relative_to(task.root).as_posix(),
        )
    except Exception as exc:
        evidence.update(
            status='fail',
            error=str(exc),
            rejected_artifacts=_quarantine_files(task, produced_files),
        )
        task.record('print_prep', evidence)
        raise
    task.record('print_prep', evidence)
    return evidence
