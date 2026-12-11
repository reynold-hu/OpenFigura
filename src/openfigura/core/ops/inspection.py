"""Inspection, scorecard, evaluation, printability, and skin diagnostics."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import shutil
import tempfile
import time
import uuid
from pathlib import Path

from openfigura.core import registry
from openfigura.core.inspect import inspect_glb
from openfigura.core.ops.common import _model
from openfigura.core.task import Task, sha256_file


def inspect(task: Task, artifact: str = "model.glb") -> dict:
    glb = _model(task, artifact)
    if not glb.is_file():
        raise FileNotFoundError("nothing to inspect; run generate first")
    report = inspect_glb(glb)
    report["sha256"] = sha256_file(glb)
    (task.root / ("inspect.json" if artifact == "model.glb" else glb.stem + "-inspect.json")).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    task.record("inspect", {"ok": report["ok"], "meshes": report["meshes"],
                            "triangles": report["triangles"], "problems": report["problems"]})
    return report


def score(task: Task, params: dict | None = None, artifact: str = 'model.glb') -> dict:
    """Preliminary readiness scorecard; never a visual quality verdict.

    Aggregates recorded evidence, structural checks, input preflight, topology
    and delivery state into 0-100 sub-scores. Report path: scorecard.json (or
    <stem>-scorecard.json). Aesthetics stay with the human rubric.
    """
    from openfigura.core.scorecard import scorecard as _scorecard
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError('nothing to score; run generate first')
    result = _scorecard(task, params, artifact)
    name = 'scorecard.json' if artifact == 'model.glb' else model.stem + '-scorecard.json'
    report_path = task.root / name
    report_path.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n',
                           encoding='utf-8')
    task.record('score', {'overall': result['overall'], 'verdict': result['verdict'],
                          'profile': result['profile'], 'subscores': result['subscores'],
                          'report_path': report_path.relative_to(task.root).as_posix()})
    return result


def evaluate(task: Task, params: dict | None = None, artifact: str = 'model.glb') -> dict:
    """Final evaluation report: readiness scorecard + optional external validators.

    Writes evaluation.json and evaluation-report.md; the markdown is the human
    handoff artifact. Aesthetics stay with the human rubric.
    """
    from openfigura.core.evaluation import build as _build
    model = _model(task, artifact)
    if not model.is_file():
        raise FileNotFoundError('nothing to evaluate; run generate first')
    result, markdown = _build(task, params, artifact)
    stem = 'evaluation' if artifact == 'model.glb' else model.stem + '-evaluation'
    json_path = task.root / (stem + '.json')
    md_path = task.root / (stem + '-report.md')
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n',
                         encoding='utf-8')
    md_path.write_text(markdown, encoding='utf-8')
    external = {name: value.get('status') for name, value in result['external'].items()}
    task.record('evaluate', {'overall': result['scorecard']['overall'],
                             'verdict': result['scorecard']['verdict'],
                             'external': external,
                             'report': md_path.relative_to(task.root).as_posix(),
                             'json': json_path.relative_to(task.root).as_posix()})
    result['reports'] = {'markdown': md_path.relative_to(task.root).as_posix(),
                         'json': json_path.relative_to(task.root).as_posix()}
    return result


def print_check(task: Task, params: dict | None = None, artifact: str = 'model.glb') -> dict:
    """Local printability report: topology, shells, orientation and build fit.

    Read-only; does not repair anything. Wall thickness is an optional CPU
    proxy via an external pymeshlab runtime; without it the section reports
    ``unavailable`` with the reason. Report path: print-check.json (or
    <stem>-print-check.json).
    """
    from openfigura.core import wall_thickness as _wall
    from openfigura.core.printability import check_printability
    params = dict(params or {})
    unknown = set(params) - {'build_volume_mm', 'build_direction', 'overhang_angle_deg',
                             'bed_tolerance_mm', 'wall_thickness', 'min_wall_mm',
                             'unit_scale_mm'}
    if unknown:
        raise ValueError(f'unknown print-check parameter(s): {sorted(unknown)}')
    wall_requested = params.get('wall_thickness', False)
    if type(wall_requested) is not bool:
        raise ValueError('wall_thickness must be a boolean')
    min_wall_mm = params.get('min_wall_mm', 0.8)
    if (type(min_wall_mm) not in (int, float) or not math.isfinite(min_wall_mm)
            or not 0 < min_wall_mm <= 10):
        raise ValueError('min_wall_mm must be a finite number in (0, 10]')
    glb = _model(task, artifact)
    if not glb.is_file():
        raise FileNotFoundError('nothing to check; run generate first')
    result = check_printability(glb, params.get('build_volume_mm'),
                                params.get('build_direction'),
                                params.get('overhang_angle_deg', 45),
                                params.get('bed_tolerance_mm', 0.2),
                                params.get('unit_scale_mm', 1000.0))
    wall = {'status': 'not_requested'}
    if wall_requested:
        expected = sha256_file(glb)
        with tempfile.TemporaryDirectory(prefix='openfigura-print-input-') as folder:
            snapshot = Path(folder) / glb.name
            shutil.copy2(glb, snapshot)
            wall = _wall.measure(snapshot)
            if sha256_file(snapshot) != expected or sha256_file(glb) != expected:
                raise RuntimeError('print-check input changed during wall-thickness measurement')
        if wall['status'] == 'measured':
            wall['min_wall_mm'] = float(min_wall_mm)
            wall['below_min'] = wall['p5_mm'] < min_wall_mm
            if wall['below_min']:
                result['warnings'].append(
                    f"5th-percentile thickness proxy {wall['p5_mm']:.2f}mm is below "
                    f"{min_wall_mm:g}mm; thin walls may not print")
            if wall.get('nonfinite_samples'):
                result['warnings'].append(
                    f"{wall['nonfinite_samples']} of {wall['vertices']} shape-diameter samples "
                    "were non-finite and excluded from the proxy statistics")
    result['wall_thickness'] = wall
    result['artifact'] = artifact
    result['input_sha256'] = sha256_file(glb)
    name = 'print-check.json' if artifact == 'model.glb' else glb.stem + '-print-check.json'
    report_path = task.root / name
    report_path.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    task.record('print-check', {'ok': result['ok'],
                                'errors': result['errors'],
                                'warnings': result['warnings'],
                                'stats': result['stats'],
                                'wall_thickness': {'status': wall.get('status'),
                                                   'p5_mm': wall.get('p5_mm'),
                                                   'below_min': wall.get('below_min')},
                                'report_path': report_path.relative_to(task.root).as_posix()})
    return result


def skin_check(task: Task, config: dict, artifact: str = 'model.glb') -> dict:
    """Read-only weight diagnostics; completion is not skin-quality acceptance."""
    from openfigura.core.skin_quality import analyze_weights
    from openfigura.core.glb_skin import analyze_glb_weights
    if not isinstance(config, dict) or set(config)-{'families','pairs','mass_threshold','sum_tolerance','sample_limit'}:
        raise ValueError('unsupported skin-check configuration')
    config = copy.deepcopy(config)
    if 'families' not in config or 'pairs' not in config:
        raise ValueError('skin-check requires explicit families and pairs')
    options = {k:v for k,v in config.items() if k not in ('families','pairs')}
    analyze_weights([], config['families'], config['pairs'], **options)
    model = _model(task, artifact)
    output = task.artifact(model.stem+'-skin-check.json')
    if output.exists() or output.is_symlink():
        raise FileExistsError('skin-check report already exists; use a new task')
    expected = sha256_file(model); started = time.monotonic(); temporary = None; owned = None
    evidence = {'backend':'stdlib-skin-check','source_artifact':artifact,'input_sha256':expected,
                'config':config,'visual_approval':'pending'}
    try:
        with tempfile.TemporaryDirectory(prefix='openfigura-skin-input-') as folder:
            snapshot = Path(folder)/model.name
            shutil.copy2(model, snapshot)
            report = analyze_glb_weights(snapshot, config['families'], config['pairs'], **options)
            if sha256_file(snapshot) != expected or report.get('source_sha256') != expected:
                raise RuntimeError('skin-check input snapshot hash mismatch')
        if sha256_file(model) != expected:
            raise RuntimeError('skin-check source changed')
        if report.get('assessment') not in {'unavailable','invalid_weights','suspicious','no_flagged_conflicts'}:
            raise RuntimeError('skin-check report has invalid assessment')
        if report.get('skin_quality_accepted') is not False or report.get('collision_checked') is not False:
            raise RuntimeError('weight diagnostics cannot accept skin or collisions')
        report.update(status='pass', config=config, report_path=output.relative_to(task.root).as_posix(),
                      backend='stdlib-skin-check', visual_approval='pending',
                      wall_seconds=time.monotonic()-started)
        payload=(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
        with tempfile.NamedTemporaryFile(dir=output.parent,suffix='.skin-tmp',delete=False) as handle:
            temporary=Path(handle.name);handle.write(payload);handle.flush()
            identity=os.fstat(handle.fileno());expected_owner=(identity.st_dev,identity.st_ino)
        os.link(temporary,output);owned=expected_owner
        actual=output.lstat()
        if (actual.st_dev,actual.st_ino)!=owned or sha256_file(output)!=hashlib.sha256(payload).hexdigest() or sha256_file(model)!=expected:
            raise RuntimeError('skin-check publication or source changed')
        evidence.update(status='pass',assessment=report['assessment'],report_path=report['report_path'],
                        output_sha256=hashlib.sha256(payload).hexdigest(),wall_seconds=time.monotonic()-started)
    except Exception as exc:
        if owned is not None and output.exists() and (output.lstat().st_dev,output.lstat().st_ino)==owned:
            output.unlink()
        evidence.update(status='fail',error=str(exc),wall_seconds=time.monotonic()-started)
        task.record('skin-check',evidence)
        raise
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)
    task.record('skin-check',evidence)
    return report


def skin_probe(task: Task, config: dict, artifact: str = 'model.glb') -> dict:
    """Produce isolated deformation diagnostics, never an accepted motion asset."""
    from openfigura.backends.skin_probe import validate_config
    config=validate_config(config)
    backend=registry.get('blender-skin-probe');caps=backend.capabilities()
    if not caps.available:raise RuntimeError('skin probe unavailable: '+caps.reason)
    model=_model(task,artifact);expected=sha256_file(model);started=time.monotonic()
    output=task.root/'diagnostics'/('skin-probe-'+uuid.uuid4().hex)
    evidence={'backend':backend.id,'input_sha256':expected,'source_artifact':artifact,
              'config':config,'diagnostic_dir':output.relative_to(task.root).as_posix(),
              'accepted_for_delivery':False,'visual_approval':'pending'}
    try:
        if output.parent.is_symlink() or not output.parent.resolve().is_relative_to(task.root.resolve()):
            raise ValueError('diagnostic parent must remain inside task without symlink')
        output.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='openfigura-probe-input-') as folder:
            snapshot=Path(folder)/model.name;shutil.copy2(model,snapshot)
            result=backend.probe(snapshot,output,config);evidence.update(result)
            if sha256_file(snapshot)!=expected:raise RuntimeError('probe input snapshot modified')
        if sha256_file(model)!=expected:raise RuntimeError('probe source changed')
        report=result.get('report') or {}
        if result.get('exit_code')!=0 or not result.get('produced') or report.get('status')!='complete':
            raise RuntimeError('skin probe did not complete diagnostics')
        if any(report.get(k) is not False for k in ['skin_quality_accepted','collision_checked','collision_accepted']):
            raise RuntimeError('skin probe cannot accept skin or collisions')
        if len(report.get('probes',[]))!=len(config['probes']):raise RuntimeError('missing probe results')
        wanted={'skin-probe-report.json','skin-probe.blend','rest-full.png'}
        for i in range(1,len(config['probes'])+1):wanted.update({f'probe-{i:03d}-full.png',f'probe-{i:03d}-closeup.png'})
        files=result.get('files')
        if not isinstance(files,list) or len(files)!=len(wanted) or set(files)!=wanted:
            raise RuntimeError('missing or unexpected diagnostic outputs')
        if output.is_symlink() or output.parent.is_symlink() or not output.resolve().is_relative_to(task.root.resolve()):
            raise RuntimeError('diagnostic directory replaced or escaped task')
        hashes={}
        for name in sorted(wanted):
            path=output/name
            if path.is_symlink() or not path.is_file():raise RuntimeError('invalid diagnostic output')
            hashes[path.relative_to(task.root).as_posix()]=sha256_file(path)
        if json.loads((output/'skin-probe-report.json').read_text())!=report:
            raise RuntimeError('diagnostic report differs from worker result')
        json.dumps(report,allow_nan=False)
        evidence.update(status='pass',report=report,accepted_for_delivery=False,
                        input_sha256=expected,config=config,visual_approval='pending',
                        output_hashes=hashes,wall_seconds=time.monotonic()-started)
    except Exception as exc:
        # Retain partial diagnostics in their unique directory, never deliver them.
        evidence.update(status='fail',error=str(exc),accepted_for_delivery=False,
                        input_sha256=expected,config=config,visual_approval='pending',
                        wall_seconds=time.monotonic()-started)
        task.record('skin-probe',evidence);raise
    task.record('skin-probe',evidence)
    return evidence
