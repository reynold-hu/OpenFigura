# Calibrated texture refinement

`refine-texture` / `figura_refine_texture` share `core.engine.refine_texture`.
This is source-image projection into an existing UV atlas, not neural geometry
refinement or physical albedo recovery. Raw and local modes require no GPU or neural weights. Portrait mode needs a local landmark bundle.

Install the optional image dependencies in your project environment:

```sh
pip install 'openfigura[detail]'
openfigura refine-texture TASK --views-dir CALIBRATED_VIEWS --roi-mask ROI.png --strength 1
openfigura inspect TASK --artifact model-refined.glb
openfigura render TASK --artifact model-refined.glb --facing 180
openfigura export TASK --artifact model-refined.glb --dest DELIVERY
```

References: `transforms.json` with `camera_angle_x`, positive `mesh_scale`,
`frames[].file_path`, and rigid right-handed 4x4 `transform_matrix`, plus
pre-matted RGBA images. Pixal's native `artifacts/model.svviews/` is a starting
point. Do not recrop a view without updating its calibration. A single optional
grayscale ROI mask must have the same dimensions as every frame. White permits
projection, black protects the existing texture. Multi-view input needs genuinely
consistent cameras and subject appearance; crop zooms are not automatically valid
views. `strength` is finite in [0,1].

The input GLB must have a single triangle primitive, one material with an embedded
BaseColor image, non-interleaved vertex buffers and no node transforms (the current
Pixal output meets this contract). General GLB scenes are intentionally refused.
This inherited limitation is part of the backend contract, not general glTF support.

Original `model.glb` is preserved. The candidate is `model-refined.glb`, with a
`.trust.png` map and ledger containing input/reference/mask/output hashes, strength,
wall time, upstream revision, geometry/material-buffer invariants and limitations.
Reference images/cameras are copied into the task for replay. Existing candidates
or staged reference directories are refused; use a fresh task to keep evidence.
Candidate renders live in `render/model-refined/`, separate from original frames.

Global colour matching is disabled: no reference view should recolour unseen
surfaces. Even trusted pixels may carry source lighting or align to the wrong
semantic part. Inspect edges, grazing angles, overlaps and all four views. Geometry,
hand/finger separation and physically correct roughness are not repaired.

Vendored projection code: image-to-3dlab, Apache-2.0, pinned commit in
`third_party/image-to-3dlab/SOURCE.md`; LICENSE/NOTICE also ship in the wheel.
The OpenFigura adapter remains AGPL-3.0-only. Five research checkouts and exact
revisions are recorded in `docs/upstream-source-manifest.json`.

## Masked local tone matching

For a calibrated face patch whose illumination differs from the existing
atlas, start with an unmodified static GLB in a fresh task. Keep the
originally calibrated image, mask dimensions and camera. Use the detail
extra and compare to a separate raw run.

    openfigura refine-texture TASK --views-dir VIEWS --roi-mask MASK.png --tone local
    openfigura fullbody TASK --artifact model-refined.glb --profile humanoid

The MCP equivalent is figura_refine_texture with tone="local" and roi_mask
set to the corresponding mask path. The default raw mode preserves the
previous projection. The local option uses the existing image-to-3dlab
rasterizer and depth visibility. Sampling the projected UVs in camera
space keeps adjacent atlas islands from contaminating the estimate.
A robust low-frequency RGB offset compensates for broad lighting differences.
Distance to the allowed edge determines the inward fade. Sharp highlights
and dark details have reduced correction. The ledger records tone_views
including sample count, feather width and median RGB difference. Small or
empty masks are refused. No changes are made to the camera or source files.

Use on a contiguous, well-aligned area. A face mask pasted onto a cheek,
bad eye coordinates, or lighting already baked into both inputs still
need separate investigation. The heuristic can shift complexion and
does not recover physical albedo. Inspect both base color only and lit
views, including the sides and jaw. Always re-import the generated GLB
so the image alpha handling matches the material.

## High-resolution portrait projection (experimental)

Use this only for a single frontal human face with a calibrated RGBA image,
a matching face mask and the higher-resolution original of that very image.
The original stays local. Use a fresh task per comparison.

```sh
pip install 'openfigura[portrait]'
export OPENFIGURA_MEDIAPIPE_MODEL=/path/to/face_landmarker.task
openfigura refine-texture TASK --views-dir TASK/artifacts/model.svviews \
  --roi-mask face.png --tone portrait --portrait-source original.png
```

The corresponding MCP arguments are `tone="portrait"`, `portrait_source`,
`views_dir` and `roi_mask` on `figura_refine_texture`. The optional
[landmarker bundle](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task)
must match the SHA-256 in `backends/face_align.py`. MediaPipe finds landmarks
on both inputs. OpenCV refines the camera mapping using masked ECC. We require
a correlation of at least 0.96 and a linear resolution gain of at least 1.1
on both axes. These are registration checks only. Design lock also checks
the staged portrait bytes against the original task input.

The adapter anchors the two dark eye outlines against a rendered BaseColor
view, samples the original via the existing UVs and depth test, and feathers
the result into the local correction. It retains the atlas dimensions and
alpha. Review both eyes, brows, skin and temple in lit and unlit oblique
views. Lighting can still be baked into RGB. A dark connected component
can be a shadow or glasses. Eyeballs, mobile eyelids and hidden surfaces
need independent geometry. Human approval is pending even on successful runs.
Multiple faces, insufficient resolution, low agreement or ambiguous eye
contours can stop the operation. Keep the failure record. Use local tone in a
separate task if appropriate. Chibi, profiles, eyewear, deep shadows, a wide
range of skin tones and facial expressions need held-out testing.
