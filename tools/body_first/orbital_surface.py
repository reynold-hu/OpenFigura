"""Experimental, offline refinement of an OpenFigura orbital preview."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from orbital_strain import relax
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve


def fair_depth(a):
    """Minimize depth bending energy with screen-space anchors and globe clearance."""
    import robust_laplacian as rl

    lam = 0.035
    p = a["points"].copy()
    m = int(a["m"])
    t = a["faces"]
    r = float(a["radius"])
    n = a["rings"][0]
    q = p.copy()
    for k, h in enumerate(p):
        chart = h.copy()
        chart[:, 1] *= 0.15
        L, M = rl.mesh_laplacian(chart, t)
        mass = M.diagonal().clip(1e-6)
        A = (L.T @ diags(1 / mass) @ L) * lam + diags(mass)
        free = np.arange(2 * m, n)
        z = h[:, 1].copy()
        rho = h[: 2 * m, 0] ** 2 + h[: 2 * m, 2] ** 2
        z[: 2 * m] += 0.18 * (
            np.sqrt(np.maximum((r + 0.10) ** 2 - rho, 0)) - z[: 2 * m]
        )
        y = z.copy()
        y[free] += spsolve(A.tocsr()[free, :][:, free], (mass * z - A @ z)[free])
        stop = np.sqrt(np.maximum((r + 0.066) ** 2 - h[:n, 0] ** 2 - h[:n, 2] ** 2, 0))
        delta = y[:n] - h[:n, 1]
        old = h[:n, 1].reshape(-1, 2 * m)
        d = delta.reshape(-1, 2 * m)
        smooth = gaussian_filter1d(old + d, 1.4, axis=1, mode="wrap")
        d[1:-1] = (smooth - old)[1:-1]
        q[k, :n, 1] = np.maximum(h[:n, 1] + delta, stop)
    return q


def refine(a):
    """Only modify moving lid rows. Retain the welded rim and original eye transforms."""
    p = a["points"].copy()
    n = a["rings"][0]
    m = int(a["m"])
    t = a["faces"]
    f = t[t.min(1) < n]
    tall = np.ptp(p[0, : 2 * m, 2]) > np.ptp(p[0, : 2 * m, 0])
    q = fair_depth(a)
    if tall:
        for i, scale in enumerate([1, 0.5]):
            ring = p[i, : 2 * m][:, [0, 2]]
            # Smooth by arclength along the original projected contour.
            lengths = np.linalg.norm(
                np.diff(np.vstack([ring, ring[0]]), axis=0), axis=1
            )
            arc = np.r_[0, np.cumsum(lengths[:-1])] / lengths.sum()
            param = np.arange(256) / 256.0
            curve = np.stack(
                [np.interp(param, arc, x, period=1) for x in ring.T], axis=1
            )
            smooth = gaussian_filter1d(curve, 9, axis=0, mode="wrap")
            target = np.stack(
                [np.interp(arc, param, x, period=1) for x in smooth.T], axis=1
            )
            target = (target - target.min(0)) / np.ptp(target, axis=0) * np.ptp(
                ring, axis=0
            ) + ring.min(0)
            shift = (target - ring) * scale * 0.64
            shift[[0, m]] = 0
            shift *= np.clip(np.abs(np.sin(np.arange(2 * m) * np.pi / m)) / 0.18, 0, 1)[
                :, None
            ]
            for row in range(n // (2 * m)):
                p[i, row * 2 * m : (row + 1) * 2 * m][:, [0, 2]] += (
                    shift * (1 - row / (n // (2 * m))) ** 2
                )
        for j in (1, 2):
            dy = 0.046 * j * np.sin(np.arange(2 * m) * np.pi / m) ** 2
            p[j, :n, 2] += np.tile(dy, n // (2 * m)) * np.repeat(
                np.linspace(1.0, 0.0, n // (2 * m)), 2 * m
            )
        q[:, :, [0, 2]] = p[:, :, [0, 2]]
    # Protect the interior wall near brow relief and diffuse along screen-space surface
    face = p[0, :n]
    cover = np.maximum(0.0, 1.0 - np.maximum(face[:, 2] - 0.52, 0) / 0.6)
    if not tall:
        q[:, :n, 1] = p[:, :n, 1] + (q[:, :n, 1] - p[:, :n, 1]) * cover
    else:
        for k0 in range(3):
            h = q[k0]
            xy = h[:, [0, 2]]
            take = np.r_[np.arange(0, n, 4), np.arange(n, a["rings"][2])]
            fun = RBFInterpolator(xy[take], h[take, 1], smoothing=0.5)
            target = fun(xy[:n])
            h[:n, 1] = np.maximum(
                target,
                np.sqrt(
                    np.maximum(
                        (float(a["radius"]) + 0.062) ** 2 - (xy[:n] ** 2).sum(1), 0
                    )
                ),
            )
            h[m + 1 : 2 * m, 1] = (
                h[m - 1 : 0 : -1, 1] if k0 == 2 else h[m + 1 : 2 * m, 1]
            )
    mix = np.array([0.02, 0.44, 0.86]) if tall else np.full(3, 0.36)
    cand = p + (q - p) * mix[:, None, None]
    relax(cand[:, :n], f, m, cand[0, n : a["rings"][1]], 1.65)
    if tall:
        for j in (1, 2):
            xy = cand[j, :n][:, [0, 2]]
            source = q[j, :n]
            take = np.arange(0, n, 3)
            smooth = RBFInterpolator(
                source[take][:, [0, 2]], source[take, 1], smoothing=0.2
            )
            z = smooth(xy)
            cells = np.repeat(np.linspace(1, 0, n // (2 * m)), 2 * m)
            falloff = np.clip(cells * 3, 0, 1)
            cand[j, :n, 1] += (z - cand[j, :n, 1]) * falloff * 0.86
            cand[j, m + 1 : 2 * m, 1] = (
                cand[j, m - 1 : 0 : -1, 1] if j == 2 else cand[j, m + 1 : 2 * m, 1]
            )
    cand[2, m + 1 : 2 * m] = cand[2, m - 1 : 0 : -1]

    return cand[:, :n], aperture_ratio(cand, a)


def aperture_ratio(cand, a):
    m = int(a["m"])
    aperture = cand[0, : 2 * m][:, [0, 2]]
    original = a["points"][0, : 2 * m][:, [0, 2]]
    ratio = np.ptp(aperture, axis=0) / np.ptp(original, axis=0)
    if (
        not np.isfinite(cand).all()
        or not np.isfinite(ratio).all()
        or np.max(abs(ratio - 1)) > 0.015
    ):
        raise ValueError("Open aperture drift")
    return ratio


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def accepted(report):
    for side in "LR":
        frames = report[side]["frames"]
        if [row["frame"] for row in frames] != list(range(121)):
            return False
        if sum(row["closed"] for row in frames) != 9:
            return False
        for row in frames:
            if not (0 < row["stretch"] <= 2) or (row["closed"] and row["gap"] != 0):
                return False
            if any(
                row[field]
                for field in (
                    "flips",
                    "lid_globe",
                    "lid_skin",
                    "lid_cap",
                    "lid_self",
                    "cap_skin",
                    "cap_self",
                    "cap_globe",
                    "skin_globe",
                    "scan_self",
                )
            ):
                return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--reference",
        type=Path,
        nargs=2,
        metavar=("FULLBODY_JSON", "IMAGE"),
        help="Include supporting face layers and source detail from the original fullbody run",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    src = args.source.resolve()
    out = args.output.resolve()
    files = ["motion.blend", "manifest.json", "L.npz", "R.npz", "L.json", "R.json"]
    if any((src / name).is_symlink() or not (src / name).is_file() for name in files):
        raise ValueError("Expected a complete local orbital preview")
    hashes = {name: sha(src / name) for name in files}
    if (
        hashes["motion.blend"]
        != json.loads((src / "manifest.json").read_text())["blend"]
    ):
        raise ValueError("Input scene has changed")
    if args.reference:
        from orbital_transition import blend, reference_layers
        from PIL import Image

        meta, photo = args.reference
        data = json.loads(meta.read_text())
        manifest = json.loads((src / "manifest.json").read_text())
        if (
            data["motion_sha256"] != manifest["source"]
            or data["eye_reference_sha256"] != manifest["eye_reference"]
            or sha(photo) != manifest["eye_reference"]
        ):
            raise ValueError("Source image or record does not match orbital preview")
        eyes = dict(zip("LR", data["finish"]["eyes"], strict=True))
        with Image.open(photo) as image:
            rgb = np.asarray(image.convert("RGB"))
    out.mkdir(parents=True, exist_ok=False)
    record = {
        "status": "failed",
        "visual_approval": "pending",
        "inputs": hashes,
        "span_ratios": {},
        "workers": {
            f: sha(root / f)
            for f in [
                "orbital_surface.py",
                "orbital_surface_blender.py",
                "orbital_audit.py",
                "orbital_strain.py",
            ]
        },
    }

    if args.reference:
        record["reference"] = {"image": sha(photo), "record": sha(meta)}
        record["workers"]["orbital_transition.py"] = sha(root / "orbital_transition.py")

    def run(stage, scene, script):
        with (out / (stage + ".log")).open("x") as log:
            subprocess.run(
                [
                    "blender",
                    "-b",
                    "--factory-startup",
                    "--disable-autoexec",
                    "-t",
                    "4",
                    str(scene),
                    "--python-exit-code",
                    "1",
                    "-P",
                    str(root / script),
                    "--",
                    stage + ("-face" if args.reference else ""),
                    str(out),
                ],
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

    try:
        run("extract", src / "motion.blend", "orbital_surface_blender.py")
        if args.reference:
            vertices = np.load(out / "basis.npy")
            protected = np.concatenate(
                [json.loads((src / (s + ".json")).read_text())["indices"] for s in "LR"]
            )
        for side in "LR":
            with np.load(out / (side + "-input.npz")) as inputs:
                a = dict(inputs)
            candidate, ratios = refine(a)
            record["span_ratios"][side] = ratios.tolist()
            ids = a["ids"][: candidate.shape[1]]
            if args.reference:
                ink, lash = reference_layers(rgb, eyes[side], a, candidate)
                np.savez(out / (side + "-detail.npz"), ink=ink, lash=lash)
                candidate, ids = blend(a, candidate, vertices, protected)
                record["span_ratios"][side] = aperture_ratio(candidate, a).tolist()
            np.savez(
                out / (side + "-candidate.npz"),
                points=candidate * a["width"] + a["center"],
                ids=ids,
            )
        if hashes != {name: sha(src / name) for name in files}:
            raise ValueError("Input changed during solve")
        run("apply", src / "motion.blend", "orbital_surface_blender.py")
        record["blend"] = sha(out / "motion.blend")
        run("audit", out / "motion.blend", "orbital_audit.py")
        audit = out / "orbital-audit.json"
        record["audit"] = sha(audit)
        record["status"] = (
            "needs_review" if accepted(json.loads(audit.read_text())) else "rejected"
        )
    finally:
        (out / "surface.json").write_text(json.dumps(record, indent=2, allow_nan=False))
    print(json.dumps(record))
    if record["status"] != "needs_review":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
