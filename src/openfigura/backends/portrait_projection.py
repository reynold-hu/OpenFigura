"""Experimental same-capture RGB detail pass for single frontal portraits."""
import numpy as np
from PIL import Image
from openfigura._vendor import photo_paint as pp
from openfigura.backends.face_align import FaceAlignBackend, MODEL_SHA256

try:
    import cv2 as cv
except ImportError as exc:
    raise RuntimeError("Portrait tone requires openfigura[portrait]") from exc


def register(original, view, mask, src, dst):
    """Fit original -> camera with landmarks, then refine the inverse in the ROI."""
    rows, cols = np.nonzero(mask)
    if len(rows) < 100:
        raise ValueError("Portrait ROI too small")
    x, y = max(0, cols.min()-10), max(0, rows.min()-10)
    crop = np.s_[y:rows.max()+11, x:cols.max()+11]
    initial, inliers = cv.estimateAffinePartial2D(src, dst, method=cv.LMEDS)
    if initial is None or inliers.mean() < .8 or not np.isfinite(initial).all():
        raise ValueError("Insufficient matching landmarks")
    aligned = cv.warpAffine(original, initial, view.shape[1::-1], flags=cv.INTER_CUBIC)
    try:
        score, fit = cv.findTransformECC(
            cv.cvtColor(view[crop], cv.COLOR_RGB2GRAY),
            cv.cvtColor(aligned[crop], cv.COLOR_RGB2GRAY),
            np.eye(2, 3, dtype=np.float32), cv.MOTION_AFFINE,
            (cv.TERM_CRITERIA_COUNT | cv.TERM_CRITERIA_EPS, 80, 1e-6), mask[crop], 3)
    except cv.error as exc:
        raise ValueError("Cannot align portrait to the calibrated frame") from exc
    if not .96 <= score <= 1.001 or not np.isfinite(fit).all() or np.linalg.norm(fit[:, :2]-np.eye(2)) > .16:
        raise ValueError("Expected the same portrait exposure and pose")
    fit[:, 2] += (np.eye(2) - fit[:, :2]) @ [x, y]
    warp = cv.invertAffineTransform(initial) @ np.vstack((fit, [0, 0, 1]))
    if np.linalg.svd(warp[:, :2], compute_uv=False).min() < 1.1:
        raise ValueError("Portrait needs a higher-resolution source")
    return warp, score


def eye_contour(image, center, span):
    """Conservative dark contour anchor. Reject glasses, weak and clipped features."""
    s = int(span*.67)
    x, y = np.rint(center).astype(int)
    if s < 5 or x < 2*s or y < s or x+2*s > image.shape[1] or y+s > image.shape[0]:
        raise ValueError("Insufficient visible eye pixels")
    patch = image[y-s:y+s, x-2*s:x+2*s]
    light = patch.mean(axis=-1)
    # Dark complexion or baked lighting can connect the entire patch to
    # the lash at a fixed cutoff. Search darker levels only on a miss.
    for cutoff in (80, 50, 32, 18, 12):
        count, _, stats, centers = cv.connectedComponentsWithStats(
            (light < cutoff).astype(np.uint8))
        if count < 2:
            break
        k = 1 + stats[1:, -1].argmax()
        pos = centers[k] + [x-2*s, y-s]
        u, v, w, h, area = stats[k]
        if (.43*span <= w <= 1.65*span and 2 <= h <= span*.85
                and area >= 8 and np.linalg.norm(pos-center) <= .5*w
                and 0 < u < u+w < 4*s and 0 < v < v+h < 2*s):
            return pos, np.array([w, h])
    raise ValueError("Ambiguous eye contour")


def _sample(photo, xy, warp):
    mapped = (xy-.5) @ warp[:, :2].T + warp[:, 2]
    if (not np.isfinite(mapped).all() or (mapped < 1).any()
            or (mapped >= np.array(photo.shape[1::-1])-2).any()):
        raise ValueError("Portrait does not cover the projected region")
    # OpenCV remap uses signed 16-bit output dimensions.
    return np.concatenate([
        cv.remap(photo, chunk.astype('f').reshape(-1, 1, 2), None, cv.INTER_CUBIC)[:, 0]
        for chunk in np.array_split(mapped, len(mapped)//20000+1)
    ]).astype(float)


def enhance(source, calibrated, view, balanced, positions, uv, faces, base, scale, painted, weight):
    detector = FaceAlignBackend()
    caps = detector.capabilities()
    if not caps.available:
        raise RuntimeError(caps.reason)

    def points(path):
        result = detector.detect(path, max_faces=2)
        if result["faces"] != 1 or result["points"] != 478:
            raise ValueError("Expected a single frontal portrait with eye landmarks")
        return np.asarray(result["landmarks"])[:, :2] * result["image_size"]

    src, dst = points(source), points(calibrated)
    photo = np.asarray(Image.open(source).convert("RGB"))
    rgb, mask = view.image[:, :, :3], balanced.image[:, :, 3]
    warp, score = register(photo, rgb, mask, src, dst)
    verts = pp.to_view_space(positions, mesh_scale=scale)
    x, y, z = pp.project(verts, view)
    hit, bary = pp.rasterize(np.column_stack((x, y))[faces], z[faces], mask.shape)
    valid = (hit >= 0) & (mask > 0)
    corners = faces[hit[valid]]
    depth = np.zeros(mask.shape)
    depth[valid] = (z[corners]*bary[valid]).sum(1)
    coords = (uv[corners]*bary[valid, :, None]).sum(1)*base.shape[1::-1]
    atlas_view = np.full_like(rgb, 255)
    atlas_view[valid] = pp.sample_rgb(base, *coords.T)
    eyes = []
    for iris, left, right in ((468, 33, 133), (473, 362, 263)):
        center = dst[iris]
        span = np.linalg.norm(dst[left] - dst[right])
        sc, ss = eye_contour(rgb, center, span)
        mc, ms = eye_contour(atlas_view, center, span)
        # The iris can be off-centre. Compare like-for-like lid contours.
        if np.linalg.norm(sc-mc) > .55*span or np.any(ms/ss > 1.8) or np.any(ms/ss < .55):
            raise ValueError("Eye alignment exceeds supported range")
        eyes.append((sc, ss, mc, ms))

    face_id, bary = pp.rasterize((uv*base.shape[1::-1])[faces],
                                 np.zeros_like(faces, float), base.shape[:2])
    covered = face_id >= 0
    texels = np.flatnonzero(covered)
    surface = (verts[faces[face_id[covered]]]*bary[covered, :, None]).sum(1)
    u, v, d = pp.project(surface, view)
    inside = (u >= 0) & (v >= 0) & (u < mask.shape[1]) & (v < mask.shape[0]) & (d > 0)
    idx = np.flatnonzero(inside)
    col, row = u[idx].astype(int), v[idx].astype(int)
    visible = valid[row, col] & (d[idx] <= depth[row, col]+pp.Settings().depth_tolerance*np.ptp(verts, axis=0).max())
    idx = idx[visible]
    if not len(idx):
        raise ValueError("No visible portrait surface")
    xy = np.column_stack((u[idx], v[idx]))
    alpha = mask[row[visible], col[visible]] / 255.
    pixels = painted.reshape(-1, 4)
    trust = weight.ravel()

    def blend(indices, patch, amount):
        slots = texels[idx[indices]]
        current = pixels[slots, :3].astype(float)
        pixels[slots, :3] = np.clip(np.rint(current+(patch-current)*amount[:, None]), 0, 255)
        trust[slots] = np.maximum(trust[slots], amount)

    blend(slice(None), _sample(photo, xy, warp), .54*alpha**.8)
    offset = np.median(rgb[valid].astype(float)-balanced.image[valid, :3], axis=0)
    stats = []
    for sc, ss, mc, ms in eyes:
        delta = xy - mc
        radius = np.linalg.norm(delta/(ms[0]*np.array([1.02, .74])), axis=1)
        keep = radius < 1
        if (radius < .5).sum() < 10:
            raise ValueError("Insufficient visible eye surface")
        # A bounded fit keeps the original contour on the existing eyelid.
        stretch = np.clip(ms/ss, .95, [1.12, 1.22])
        sample = delta[keep]/stretch + sc + [0, .05*ss[1]]
        patch = _sample(photo, sample, warp)
        # Match the local skin correction without darkening the iris.
        correction = np.clip((patch.min(1)-50)/100, 0, 1)
        patch -= correction[:, None]*np.clip(offset, -12, 12)
        blend(keep, patch, pp.smoothstep(1-radius[keep], 0, .46)*alpha[keep])
        stats.append(dict(offset_px=(mc-sc).tolist(), source_size_px=ss.tolist(),
                          atlas_size_px=ms.tolist(), texels=int(keep.sum())))
    pp._grow_into_gutter(painted, weight, covered, 3)
    painted[..., 3] = base[..., 3]
    return dict(ecc=score, camera_to_source=warp.tolist(), eyes=stats,
                visible_texels=len(idx), model_sha256=MODEL_SHA256, opencv=cv.__version__)
