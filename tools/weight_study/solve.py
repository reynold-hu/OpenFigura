"""CPU A/B transfer on Blender mesh exports. Never replace the source rig."""
from pathlib import Path
import sys
import json
import igl
import numpy as np
from scipy.sparse import csgraph
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'third_party/robust-skin-weights/src'))
from utils import find_matches_closest_surface, inpaint


def load(path):
    with np.load(path) as z:
        v, ids, inv = np.unique(z['v'].astype(float), axis=0, return_index=True, return_inverse=True)
        inv = inv.ravel()
        f = inv[z['f']]
        f = f[igl.doublearea(v, f) > 1e-14]
        w = z['w'].astype(float)
        avg = np.zeros((len(v), w.shape[1]))
        np.add.at(avg, inv, w)
        avg /= np.bincount(inv)[:, None]
        return v, f, igl.per_vertex_normals(v, f), avg, inv, w


def normalize(w):
    if not np.isfinite(w).all():
        raise ValueError('invalid solve')
    w = np.maximum(w, 0)
    keep = np.argpartition(w, -4, axis=1)[:, -4:]
    result = np.zeros_like(w)
    np.put_along_axis(result, keep, np.take_along_axis(w, keep, 1), 1)
    totals = result.sum(1, keepdims=True)
    if np.any(totals < 1e-8):
        raise ValueError('unweighted vertices')
    return (result / totals).astype('f')


def solve(root):
    x, t, m, weights, _, _ = load(root / 'source.npz')
    v, f, n, _, inv, ref = load(root / 'target.npz')
    match, base = find_matches_closest_surface(x, t, m, v, f, n, weights,
                                               (.05 * igl.bounding_box_diagonal(v))**2, 30)
    if not match.any():
        raise ValueError('no reliable matches')
    # Never solve unconstrained components or isolated points.
    graph = igl.adjacency_matrix(f)
    graph.resize((len(v), len(v)))
    _, labels = csgraph.connected_components(graph, directed=False)
    fallback = ~np.isin(labels, labels[match])
    fixed = match | fallback
    active = np.unique(f)
    remap = np.full(len(v), -1)
    remap[active] = np.arange(len(active))
    result = base.copy()
    if not fixed[active].all():
        pred, ok = inpaint(v[active], remap[f], base[active], fixed[active])
        if not ok:
            raise ValueError('inpaint failed')
        result[active] = pred
    a, b = normalize(base)[inv], normalize(result)[inv]
    unknown = ~fixed[inv]
    report = dict(vertices=len(inv), welded=len(v), fallback=int(fallback[inv].sum()),
                  inpainted=int(unknown.sum()), changed=int((abs(a-b).sum(1)>.01).sum()))
    for name, w in [('nearest', a), ('inpaint', b)]:
        err = abs(w-ref).sum(1)
        report[name] = dict(l1=float(err.mean()), unknown_l1=float(err[unknown].mean()) if unknown.any() else None)
        np.save(root / name, w)
    print(report)
    (root/'weights.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    solve(Path(sys.argv[1]))
