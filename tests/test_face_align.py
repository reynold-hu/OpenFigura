import json
from pathlib import Path

import pytest

from openfigura.core import engine, registry
from openfigura.core.task import Task, sha256_file
from openfigura.core.registry import Capabilities
from openfigura.backends.face_align import polygon_from_landmarks, FACE_OVAL
from test_engine import make_minimal_glb


def fake_landmarks():
    # A tiny 478-point ring so FACE_OVAL indices resolve.
    return [(0.3 + 0.1 * (i % 10) / 10, 0.3 + 0.1 * (i % 7) / 10, 0.0) for i in range(478)]


class FakeFace:
    id = 'mediapipe-face'
    def __init__(self, detection, available=True, reason=''):
        self.detection = detection
        self.available = available
        self.reason = reason
    def capabilities(self):
        return Capabilities(self.available, hardware='cpu', reason=self.reason,
                            notes={'model_sha256': 'a' * 64})
    def detect(self, image):
        return self.detection
    def draw_mask(self, polygon, width, height, output):
        Path(output).write_bytes(b'\x89PNG fake')
        return 0.123


def _task_with_image(tmp_path, name='input.png'):
    task = Task.create(tmp_path / 'tasks', name='face')
    img = task.root / 'input' / name
    from PIL import Image
    Image.new('RGB', (64, 80), (10, 20, 30)).save(img)
    return task


def test_polygon_from_landmarks_expands_and_clips():
    lm = fake_landmarks()
    poly = polygon_from_landmarks(lm, 100, 100, FACE_OVAL, 0.0)
    assert len(poly) == len(FACE_OVAL) and all(isinstance(p, tuple) and len(p) == 2 for p in poly)
    big = polygon_from_landmarks(lm, 100, 100, FACE_OVAL, 0.5)
    cx = sum(x for x, _ in poly) / len(poly)
    cbx = sum(x for x, _ in big) / len(big)
    ext0 = max(abs(x - cx) for x, _ in poly)
    ext1 = max(abs(x - cbx) for x, _ in big)
    assert ext1 >= ext0
    for x, y in polygon_from_landmarks(lm, 100, 100, FACE_OVAL, 0.9):
        assert 0 <= x <= 99 and 0 <= y <= 99


def test_polygon_rejects_bad_input():
    with pytest.raises(ValueError):
        polygon_from_landmarks([], 10, 10)
    with pytest.raises(ValueError):
        polygon_from_landmarks([(0.1, 0.1, 0.0)], 10, 10, FACE_OVAL)


def test_face_landmarks_records_model_hash_and_points(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(),
         'blendshapes': {'jawOpen': 0.2}, 'image_size': [64, 80]}))
    result = engine.face_landmarks(task)
    assert result['status'] == 'pass' and result['points'] == 478
    assert result['model_sha256'] == 'a' * 64 and result['visual_approval'] == 'pending'
    payload = json.loads((task.root / 'face-landmarks.json').read_text())
    assert payload['image_size'] == [64, 80] and len(payload['landmarks']) == 478
    assert Task.open(task.root).entries[-1]['step'] == 'face_landmarks'


def test_face_landmarks_no_face_is_honest_not_retried(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace({'faces': 0, 'landmarks': []}))
    with pytest.raises(RuntimeError, match='no face'):
        engine.face_landmarks(task)
    entry = Task.open(task.root).entries[-1]
    assert entry['status'] == 'no-face' and entry['faces'] == 0
    assert not (task.root / 'face-landmarks.json').exists()


def test_face_landmarks_unavailable_backend(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace({}, available=False, reason='install openfigura[face]'))
    with pytest.raises(RuntimeError, match='unavailable'):
        engine.face_landmarks(task)


def test_face_mask_needs_landmarks_first(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace({'faces': 1}))
    with pytest.raises(FileNotFoundError):
        engine.face_mask(task)


def test_face_mask_writes_png_and_coverage(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(), 'blendshapes': {},
         'image_size': [64, 80]}))
    engine.face_landmarks(task)
    result = engine.face_mask(task, expand=0.1)
    assert result['status'] == 'pass' and result['coverage'] == 0.123
    assert (task.root / 'input' / 'face-roi.png').is_file()
    with pytest.raises(FileExistsError):
        engine.face_mask(task)


@pytest.mark.parametrize('kwargs', [{'expand': -0.1}, {'expand': 1.5}, {'expand': float('nan')},
                                    {'expand': True}, {'output': 'x.jpg'}, {'output': '../x.png'}])
def test_face_mask_parameter_validation(tmp_path, monkeypatch, kwargs):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(), 'blendshapes': {},
         'image_size': [64, 80]}))
    engine.face_landmarks(task)
    args = {'output': 'face-roi.png', 'expand': 0.06}
    args.update(kwargs)
    with pytest.raises(ValueError):
        engine.face_mask(task, **args)


def test_cli_face_landmarks_and_mask_mirror(tmp_path, monkeypatch, capsys):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(), 'blendshapes': {},
         'image_size': [64, 80]}))
    from openfigura.cli import main
    assert main(['face-landmarks', str(task.root)]) == 0
    assert json.loads(capsys.readouterr().out)['status'] == 'pass'
    assert main(['face-mask', str(task.root), '--expand', '0.1']) == 0
    assert json.loads(capsys.readouterr().out)['coverage'] == 0.123


def test_executor_face_steps_chain(tmp_path, monkeypatch):
    from openfigura.core.contracts import AssetRef
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(), 'blendshapes': {},
         'image_size': [64, 80]}))
    img = task.root / 'input' / 'input.png'
    ref = AssetRef('input/input.png', sha256_file(img), 'image', 'import').to_dict()
    first = engine.execute(task, 'face_landmarks', [ref], {})
    assert first['status'] == 'pass' and first['backend'] == 'mediapipe-face'
    land = next(o for o in first['outputs'] if o['kind'] == 'report')
    second = engine.execute(task, 'face_mask', [ref, land], {'expand': 0.08})
    assert second['status'] == 'pass'
    assert any(o['kind'] == 'mask' for o in second['outputs'])


def test_convex_hull_square_and_collinear():
    from openfigura.backends.face_align import convex_hull
    hull = convex_hull([(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)])
    assert sorted(map(tuple, map((lambda p: (round(p[0]), round(p[1]))), hull))) == [(0, 0), (0, 1), (1, 0), (1, 1)]
    with pytest.raises(ValueError):
        convex_hull([(0, 0), (1, 1), (2, 2)])


class FakePhotoPaint:
    id = 'photo-paint'
    def __init__(self, fail=False):
        self.fail = fail
    def capabilities(self):
        return Capabilities(True, hardware='cpu')
    def head_roi(self, model, views, output, head_fraction, expand):
        if self.fail:
            raise ValueError('head band not visible')
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(b'\x89PNG mask')
        return {'produced': True, 'head_band_vertices': 120, 'hull_points': 9,
                'coverage': 0.16, 'image_size': [1010, 1010], 'geometry_unchanged': True,
                'view': 'input.png'}


def _svviews_task(tmp_path):
    from PIL import Image
    task = Task.create(tmp_path / 'tasks', name='hr')
    make_minimal_glb(task.artifact('model.glb'))
    views = task.artifact('model.svviews')
    views.mkdir()
    Image.new('RGBA', (64, 64), (9, 9, 9, 255)).save(views / 'input.png')
    (views / 'transforms.json').write_text(json.dumps(
        {'camera_angle_x': 0.6, 'mesh_scale': 1.0,
         'frames': [{'file_path': 'input.png', 'name': 'input',
                     'transform_matrix': [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 1], [0, 0, 0, 1]]}]}))
    return task


def test_head_roi_verb_writes_mask_and_ledger(tmp_path, monkeypatch):
    task = _svviews_task(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakePhotoPaint())
    result = engine.head_roi(task)
    assert result['status'] == 'pass' and result['coverage'] == 0.16
    assert (task.root / 'input' / 'head-roi.png').is_file()
    assert result['model_sha256'] == sha256_file(task.artifact('model.glb'))
    assert Task.open(task.root).entries[-1]['step'] == 'head_roi'
    with pytest.raises(FileExistsError):
        engine.head_roi(task)


def test_head_roi_requires_calibrated_views(tmp_path, monkeypatch):
    task = Task.create(tmp_path / 'tasks', name='hr2')
    make_minimal_glb(task.artifact('model.glb'))
    monkeypatch.setattr(registry, 'get', lambda name: FakePhotoPaint())
    with pytest.raises(FileNotFoundError, match='calibrated views'):
        engine.head_roi(task)


def test_head_roi_failure_is_recorded(tmp_path, monkeypatch):
    task = _svviews_task(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakePhotoPaint(fail=True))
    with pytest.raises(ValueError, match='not visible'):
        engine.head_roi(task)
    assert Task.open(task.root).entries[-1]['status'] == 'fail'


def test_face_expression_report_ranks_and_persists(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(),
         'blendshapes': {'jawOpen': 0.91, 'eyeBlinkLeft': 0.55, 'mouthSmileLeft': 0.31,
                         'browDownLeft': 0.02}, 'image_size': [64, 80]}))
    result = engine.face_expression_report(task)
    assert result['status'] == 'pass' and result['channels_active'] == 3
    assert result['top5'][0] == {'name': 'jawOpen', 'score': 0.91}
    report = json.loads((task.root / 'face-expression-report.json').read_text())
    assert report['channels_total'] == 4 and report['threshold'] == 0.3
    assert report['visual_approval'] == 'pending'
    assert Task.open(task.root).entries[-1]['step'] == 'face_expression_report'


def test_face_expression_report_threshold_and_validation(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(),
         'blendshapes': {'jawOpen': 0.91, 'eyeBlinkLeft': 0.55}, 'image_size': [64, 80]}))
    engine.face_expression_report(task, min_score=0.8)
    assert json.loads((task.root / 'face-expression-report.json').read_text())['channels_active'] == 1
    for bad in (True, -0.1, 1.5, float('nan')):
        with pytest.raises(ValueError):
            engine.face_expression_report(task, min_score=bad)


def test_face_expression_report_without_landmarks_runs_detection(tmp_path, monkeypatch):
    task = _task_with_image(tmp_path)
    monkeypatch.setattr(registry, 'get', lambda name: FakeFace(
        {'faces': 1, 'points': 478, 'landmarks': fake_landmarks(),
         'blendshapes': {'jawOpen': 0.5}, 'image_size': [64, 80]}))
    result = engine.face_expression_report(task)
    assert (task.root / 'face-landmarks.json').is_file()
    assert result["channels_active"] == 1


HEAD = Path.home() / 'Desktop/OpenFigura/golden/cases/head-sculpt/input.png'


@pytest.mark.skipif(not HEAD.is_file(), reason='head-sculpt golden missing')
def test_real_mediapipe_detects_real_face(tmp_path):
    caps = registry.get('mediapipe-face').capabilities()
    if not caps.available:
        pytest.skip('mediapipe runtime or model not provisioned: ' + caps.reason)
    task = Task.create(tmp_path / 'tasks', name='realface')
    import shutil
    shutil.copy2(HEAD, task.root / 'input' / 'input.png')
    result = engine.face_landmarks(task)
    assert result['status'] == 'pass' and result['points'] == 478
    engine.face_mask(task, expand=0.05)
    mask = task.root / 'input' / 'face-roi.png'
    from PIL import Image
    arr = Image.open(mask)
    assert arr.size == (1344, 1792)
    assert result['model_sha256'] == caps.notes['model_sha256']


def test_face_window_maps_back_to_full_image_without_stretch():
    from openfigura.backends.face_align import _map_window

    assert _map_window((0.5, 0.25, -0.25), (300, 0, 400, 400), (1000, 1000)) == pytest.approx((.5, .1, -.1))
    assert _map_window((.2, .3, .1), (0, 0, 800, 900), (800, 900)) == pytest.approx((.2,.3,.1))
