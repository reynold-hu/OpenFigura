# Character motion evidence

For a new asset use [the full-body preview](../../docs/fullbody-preview.md).
The supported workflow starts with a standing Pixal GLB. It needs no
study folders. Use fullbody_scene.py and fullbody_movie.py to inspect
the actual candidate. The Godot check is optional. The scripts named
fullbody_review, fullbody_video and fullbody_cases assemble historical
comparisons and require the matching batch layouts.

## Garment experiments

The following recipes are developer regression fixtures. They require
local MPFB source scenes, external assets and prior run directories.
Those assets are not bundled. Use a fresh output directory. The public
cloth-repair operation is independent of the fixtures.

Set T to the absolute path to this directory and PY to a Python with
NumPy, SciPy and Pillow. The two Blender scenes must use the original
fixture object names and ring layout. The rendering checks require
Godot, Blender, FFmpeg and a suitable CJK font.

## Body-first-09 · Blender Skills workflow adaptation
Based on arjun988/blender-skills 357fc8f, cloth-sim and qa-review.
See BLENDER_SKILLS_LICENSE. Solver coefficients are local and not Blender
Cloth modifier units. The solver uses a curvature smoothing approximation,
soft pin weights, 24 lead-in steps and actual trouser mesh proximity.
With T/PY exported as above, set Q to body-first-08 and D to a fresh batch.

    for n in young senior; do
      mkdir -p "$D/$n/raw"
      cp -n "$Q/$n/raw/candidate.blend" "$D/$n/raw/"
    done
    bash "$T/drape.sh" dynamic
    PREVIOUS_DRAPE="$Q" "$PY" "$T/drape_review.py"

Compare to the previous dynamic bake, not raw skinning. A peak displacement
over 1 mm in the last five stationary frames is flagged for investigation.
This diagnostic is independent of the unmodified mesh contact tests. The
review script is for the two known 96-frame fixtures at 24 fps only.

## Body-first-10 · holdout and cloth-repair

Use holdout.py on both unbaked 08 raw scenes, writing to new/<case>/raw.
The same clip for both variants contains side bend, reach and leg curl.
The previous drape.py is preserved in the local batch as prev.py. For
both base and new run drape.sh dynamic with the corresponding solver.
Use hold_audit.py for the first five stationary frames of each baseline.
Copy the new dynamic candidates to separate task artifacts/model.blend.

    openfigura cloth-repair TASK --body BaseBody --garment Shirt --garment Sleeve_l --garment Sleeve_r --garment Trouser_l --garment Trouser_r --garment Lapel --garment Lapel.001

The equivalent MCP tool is figura_cloth_repair(task_root, body, garments,
artifact). Use the actual mesh names from contacts.json for each scene.
verify_cloth.sh expects cli.json and mcp.json results in D, task folders
under tasks/{young,senior}, and base and new subfolders. It reopens saved
candidates, checks full body contacts plus selected pairs, measures a static
hold and renders the two clips in Godot. No automated visual approval.

The standalone repair works on already dressed meshes, independently of
the ring-based tailoring fixture. Use metre units, matching transforms,
single-user geometry and linear skinning. It bakes relative shape keys
for 1–240 frames to a new diagnostic copy, replacing existing garment
morphs there. It does not recut seams, check all clothing layers or
guarantee continuous contact safety. On an immobile body, changes below
2 mm relative to the last solved garment can be suppressed, including
intentional subtle cloth motion. Always review the exported animation.
