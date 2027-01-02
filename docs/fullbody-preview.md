# Full-body preview for standing Pixal characters

Install OpenFigura with the fullbody extra and place Blender on PATH.
For MCP install the mcp extra too. Use an existing task with the original
static textured GLB in artifacts. For the CLI run

    openfigura fullbody TASK --artifact model.glb

In an MCP client call figura_fullbody with task_root and artifact. Both
paths return a task-relative diagnostics directory. It holds motion.glb,
profile.json, audit.log and audit.json. The task ledger records source,
solver, output and audit hashes. A successful process can return rejected.
Keep the source. Never promote a diagnostic just because the GLB opens.

The supported input is a centered upright single-node Pixal export with
dense triangle indices, positions, normals and UVs. Expected stance is
arms down or slightly out, feet on the same level, glTF +Y up, facing
-Z. Joint positions are estimates from height, width and surface depth.
The generated skeleton has a pelvis, spine, chest, neck, head and bilateral
arm, forearm, hand, thigh, shin, foot and toe joints. Up to four influences
per vertex. The base rig has no finger or face controls. A 5-second 24 fps timeline contains
an in-place gait (0–47), squat (48–85) and arm raise (86–119). Frame 120
repeats the rest pose. This is a procedural diagnostic motion. It does not
provide planted locomotion, universal autorigging or cloth simulation.

The binding keeps original binary data and compares position, normal and
UV at each indexed triangle corner in the output. Narrow stances may
require a minimum cut in the face graph and duplicate seam vertices.
This operation changes adjacency and may expose gaps or hidden colours.
The operation never infers acceptance from the rest-pose comparison.

## Collision and deformation

Blender imports the new GLB. At each integer frame it evaluates the dense
mesh, assigns regions by dominant skin influence, and uses bounding-box
rejection followed by BVH triangle intersection on 11 non-adjacent pairs.
These are both distal arms vs each other, trunk, head and each leg, head
vs trunk and left vs right leg. Mixed-region triangles and upper arms
are outside this measurement. No subframe checks, penetration depth,
self-contact inside a region or physical clearance guarantee. Baseline
contacts at frame zero are counted. Reported pairs are not unique defects.
Stretch tests consider edges longer than 0.05% of height before motion.
Any frame with a tested intersection or an edge stretching beyond twice
its rest length rejects the candidate. All other results need review.

## Reproduce the two-character review

Use tools/body_first/fullbody_scene.py from Blender with -- INPUT_GLB OUTPUT_DIR
on both the static and animated GLB. Reopen motion.blend and run
fullbody_movie.py with -- FRAMES_DIR. fullbody_check.gd loads the GLB
in Godot headless and checks bone count and elbow motion. The contact
board and movie use fullbody_review.py and fullbody_video.py with D set
to the local batch. See .local/runs/fullbody-01 on the test machine.

## Forma study

Reviewed Zacklinkk/forma-head at 7da841b8813e06082d213ae7520047cfb543ee15.
The web snapshot path in src/export.js is separate from the Blender
creation workflow. src/lib/drape.js weights the shoulders and neck
differently. The useful pattern here is to keep a reusable calibration
profile and validate the exported motion independently. No upstream
code, head mesh, kit or licensed dataset was bundled. Its own source
has MIT terms and third-party assets have separate conditions.

## Two binding profiles

Use `openfigura fullbody TASK --profile armor` or pass `profile="armor"`
to `figura_fullbody` for an upright armored biped. The default is
`humanoid`. The solver uses the mesh alone. Case names and text prompts
are not inputs. The armor profile measures gaps between arm and torso
in horizontal cross sections. It looks for local minima around the
elbow and wrist and estimates knee and ankle pivot depth independently.
Ambiguous silhouettes can return a failure. Inspect profile.json before
relying on the landmarks.

The armor gait uses the same rotation schedule as an open stance.
Squat and lift control amplitudes use factors of 0.79 and 0.84 respectively.
A sole estimate based on the measured joint offsets compensates root
height. This does not constrain foot sliding. A fused shell still bends
under linear blend skinning. A rigid mechanical assembly needs separate
parts and independent joint constraints.

In a narrow humanoid stance the solver can cut the sleeve away from
the torso, pair boundary arcs on each side and add two recessed panels.
The hidden triangles use a single fabric sample from the existing atlas.
They may look flat. Inspect pocket seams, fingers, the armpit and the
inner coat as the arm moves away from the body.

Topology counts weld positions rounded to five decimal places in source
units and joint influence vectors rounded to four. A single-use edge
rejects the preview. Reported overused and collapsed edges remain
diagnostics. A zero boundary count alone says nothing about overlaps
or manifoldness. The collision labels depend on skinning, so compare
both the sampled frames and actual renders across solver changes.

If the gap between arm and body ends above the wrist, the armor profile
uses the component containing the elbow after removing the upper shoulder
from a temporary graph. This avoids assigning a hip plate to an overlapping
hand. It rejects components that extend across the midline or down to the
lower leg. The overlap between inner hand and outer pelvis at wrist height
provides a clearance angle for the swing. This is a motion adjustment.
The original mesh, intersection checks and stretch threshold are unchanged.

On recessed helmets the ratio of top width to collar width controls
the neck and head rotations, clamped to 20–100% of the clip. The body
retains the armor movement profile. Check neck_travel in profile.json.
Heavy hip plates still deform during deep bends. These motions are
diagnostic previews, not production constraints or an IK solver.

## Render a single candidate from a checkout

Use the absolute path to the diagnostic directory returned by the tool.
Pick a fresh output folder. This example requires Blender and FFmpeg on
PATH and uses the Blender scene saved by the first command.

```sh
CANDIDATE="/absolute/path/to/task/diagnostics/fullbody-REPLACE"
OUT="$CANDIDATE/review"
mkdir "$OUT" && mkdir "$OUT/frames"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P tools/body_first/fullbody_scene.py -- "$CANDIDATE/motion.glb" "$OUT"
blender -b --factory-startup --disable-autoexec "$OUT/motion.blend" \
  --python-exit-code 1 -P tools/body_first/fullbody_movie.py -- "$OUT/frames"
ffmpeg -framerate 24 -i "$OUT/frames/frame-%03d.png" \
  -c:v libx264 -pix_fmt yuv420p "$OUT/preview.mp4"
```

Open motion.blend to inspect the rig and play the timeline. Diagnostic
exports stay separate from the original model. Earlier comparison scripts
expect the original study layout and are optional.

## Lower face support

On centered humanoids a width minimum can run across the face when
long hair hides the neck. The binder now checks for a sustained forward
step in the central depth profile above the throat. If present it extends
head support over the projecting jaw and fades the influence at the sides
and behind the chin. The rest mesh, animation curves and pivot positions
are unchanged. Without this evidence the old weights are retained.
The rule is a geometric heuristic for neutral upright bodies. Inspect
beards, high collars, masks and unusual proportions independently.
No expression rig or skin appearance is inferred. Changing dominant bone
weights can change audit regions. Compare fixed original regions when
assessing collision improvements.

## Optional character finishing

For a dense, textured, upright human with two dark visible iris regions use
the character extra and Blender. The original humanoid path stays available.

```sh
python -m pip install -e ".[character,mcp]"
openfigura fullbody TASK --profile humanoid --artifact model.glb --finish
```

For MCP pass `finish=true` to `figura_fullbody`. The tool stores a newly
bound `base.glb` next to `motion.glb`. Keep both files. The existing
`binding` fields describe the base, `finish` describes the candidate and
`audit` describes the latter after importing it into Blender.

- Manifold resolves shared edge fans while carrying UV, normal and weight
  properties. It can excise a thin sole bridge. A capped sleeve in a narrow
  stance gets a lateral rest offset of up to 2.3% of height. Check the hands,
  armpit, elbows and coat from the side. This changes rest geometry.
- Connected shoe components guide left and right leg influences. A bounded
  solver adjusts the four largest joint influences against the supplied
  motion. The original body keyframes remain intact. Re-audit other clips.
- The task ledger must link the selected GLB to its original input or
  verified portrait refinement. The tool checks both file hashes. Keep the
  original task folder when moving between machines. An isolated GLB takes
  the body-only path. Check `finish.eye_mode` before requesting an eye review.
- In `source` mode the UV rasterizer finds the socket location on the mesh.
  OpenCV measures the two dark contours independently in the full-length
  source image. The visible globe uses the original iris samples and glints.
  Each upper lid follows the measured stroke across 97 columns, including
  its asymmetric tips. The stroke narrows during the blink. The lower lid
  and closing curve are estimated. The globe material uses the optional
  KHR_materials_specular extension to suppress a second reflection over
  the sampled glint. Check the target renderer with the intended lighting.
  When a stylized eye has a broad dark extension near the iris depth and
  the cheek recedes behind it, the socket pass also recesses that region.
  Inspect `finish.eyes[].raised_lash` for each side. This local heuristic
  can affect nearby hair or leave fragments of the original lash visible.
  Occluded sclera is estimated from lateral samples. The eye socket depth,
  closure and gaze animation remain approximations. Narrow profiles, coloured
  backgrounds, occlusion or weak contrast can cause rejection. Review the
  original beside the rendered frontal and oblique views. See
  `eye_reference_sha256` and `finish.eyes[].source_box` (x, y, width, height).
- In `preserve` mode no socket edits, new eyes or gaze tracks are added.
  `eye_collision_frames` is null. Run the ordinary fullbody preview scripts
  for this mode. A missing or altered file in a linked task fails the run.
- Check `finish.topology` on the skinned body. The lids intentionally have
  free margins. This pass preserves a dense triangle surface. It supplies
  neither production quad loops nor an independent cloth or oral rig.
- The Blender audit tests the original 11 region pairs with both current
  weights and frozen pre-conditioning labels on the repaired connectivity.
  The eye test adds four globe versus lid pairs including the closure pose.
  With generated eyes the worker also measures all 97 corresponding upper
  and lower margin points per eye in eye-local coordinates on frames 23–25,
  63–65 and 98–100. The denominator is the span between upper margin
  endpoints. Inspect each frame's `lid_gap_ratio` in audit.json and the
  summary fields `closure_samples` and `max_lid_gap_ratio`. A maximum
  above 0.00001 rejects the candidate with `incomplete_blink`. Missing
  measurements fail the audit. This check assumes the generated strip
  layout and diagnostic blink timing. It measures alignment of the moving
  edges only. A closed lid can still have a visible outline on the face.
  It does not cover adjacent body regions, eye versus socket, within-garment
  self-intersection or subframes. A clean result remains `needs_review`.

For `source` mode use a new review directory. The script saves the standalone candidate,
then imports the baseline for paired render frames, baseline on the left.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P tools/body_first/character_review.py -- DIAGNOSTIC_DIR NEW_REVIEW_DIR
godot --headless --path EMPTY_GODOT_PROJECT \
  -s /absolute/path/to/tools/body_first/character_check.gd -- /absolute/path/to/motion.glb
```

The Godot check samples the elbow loop, gaze and lid morphs. Run structural
validation and inspect the actual art before distribution. Budget seven
draws for the current experimental export. Do not ship a packed version
without repeating the skin, morph, animation and material checks.

### Inspecting the lid and cheek transition

The character pass fits a smooth shading normal across the aperture from
nearby visible skin. It measures the lateral depth in eye half-widths
(`finish.eyes[].temple_depth`). The pair's `recess` value controls how far
the peripheral strip turns back into a receding temple. A tall opening
uses a flatter lid over the globe. Detection uses local luminance and can
retry a missing socket pair with a smaller morphology kernel. A narrow
pair also needs narrow contours in the verified original.

On both lids, the outer band stays fixed relative to the head while the
measured lash edge can move through the entire blink, even on an elongated
corner. For deep stylized sockets, check `finish.eyes[].fitted_skin`.
A local fit estimates shading normals and colour from the skin surrounding
the eye. Sparse or one-sided samples disable that fit. Independent eyelids
can still show a boundary, especially under side lighting. During optional
portrait projection a failed dark-eye measurement retries darker cutoffs.
A connected region touching the crop boundary cannot qualify.

For lower openings, the face pass estimates fine dark lines from the source
using the two eyes as registration anchors. It limits the transfer to
visible, front-facing areas near the lower lid, outer corner, smile fold and
forehead. The forehead filter favors warm, bright pixels and may miss
features in shadow or on darker skin. Fine source lines also transfer to
the outer lid where it covers the scan.
The GLB stores the multiplier in normalized RGBA vertex colours on the body
when any quantized values differ from white. The atlas is unchanged by
this step. Inspect `finish.cheek_detail_vertices` and check that your target
material reads COLOR_0. These are static appearance details. The tool has
no muscle-driven cheek displacement or mouth animation.

A full-length reference may miss face detection at native scale. When
MediaPipe finds no face in a square or portrait image, it also checks the
top-centre window at 40% of image height, capped at the image width. A
successful face-landmarks record includes the detection window in pixels.
Landmarks remain normalized to the original full image. Multiple faces
still fail. For a calibrated portrait refinement, use the same generation
task and its own single-view camera input. Verify the result of each
command before continuing.

```sh
cp -n "$TASK/artifacts/model.svviews/input.png" "$TASK/input/calibrated.png"
openfigura face-landmarks "$TASK" --image input/calibrated.png
openfigura face-mask "$TASK" --image input/calibrated.png
openfigura refine-texture "$TASK" --views-dir "$TASK/artifacts/model.svviews" \
  --roi-mask "$TASK/input/face-roi.png" --tone portrait --portrait-source "$ORIGINAL"
openfigura fullbody "$TASK" --artifact model-refined.glb --finish
```

Use a fresh task copy. If portrait alignment fails, keep that failure and
review a separate candidate from the original generated GLB. Inspect the
closed lids, lash remnants, cheek colour and oblique temple. A clean
globe-versus-lid audit cannot certify those transitions.


### Replay a blink close-up

For a source-mode scene saved by the review tool, render all 42 frames
of the first blink window, plus an oblique pose at frame 72 and the last
closure at 98. Use a new folder per candidate. The close-up camera tracks
the eye centres and the script leaves the saved Blender file intact.

```sh
blender -b --factory-startup --disable-autoexec "$OUT/motion.blend" \
  --python-exit-code 1 -P tools/body_first/blink_review.py -- "$OUT/blink"
ffmpeg -n -framerate 24 -i "$OUT/blink/eye-%d.png" -frames:v 42 \
  -c:v libx264 -pix_fmt yuv420p -crf 14 "$OUT/blink.mp4"
```

### Check the upper socket under a second light

On tall stylized eyes, `fullbody --finish` and `figura_fullbody(finish=true)`
sample the visible skin around each eye after shaping the socket.
`finish.eyes[].socket_samples` gives the number of accepted samples.
Zero means the fit was skipped for lack of support. An absent key means
the eye did not enter this path. The source-mode and portrait projection
requirements above still apply.

A shared thin-plate spline estimates colour and normals. The solver
limits normal changes on shallow sockets, preserves the central lash
and recomputes shading for the blink targets. This leaves the eyelids
as independent surfaces. It cannot remove geometric shadows at a seam.
Examine frame 23 under a strong side light and the temple at 72 before
accepting any reduction in the outline under soft light.

```sh
blender -b --factory-startup --disable-autoexec "$OUT/motion.blend" \
  --python-exit-code 1 -P tools/body_first/blink_review.py -- "$OUT/key" --side-light
```

This writes `light-23.png` and `light-72.png` in a fresh directory.
Keep the lighting, pose and camera matched between candidates. The light
moves between the two test poses. The saved Blender file stays unchanged.

### Review depth and eye exposure

When a stylized eye has support for the shared skin fit, the finishing
pass also samples the frontmost scan and closed lid surfaces. It reduces
the depth step near their intersection. The opening is protected using
the measured upper and lower margins. Displacements are restricted to the
depth axis. The first lid row and the outer anchored rows stay fixed.
Triangle projection limits apply to the scan and to the three lid states.

Inspect `finish.eyes[].depth_eased`. True means the matched adjustment was
applied. False indicates no usable displacement or an unsafe candidate.
An absent field means this path was skipped. These surfaces remain
separate, and hard shadows can still reveal the join. Check the saved
model under soft light and a grazing key.

To check aperture loss, compare two source-mode motion exports from the
same character in a checkout with the character extra installed.

```sh
python tools/body_first/eye_visibility.py "$OLD/motion.glb" "$NEW/motion.glb"
```

This read-only diagnostic uses the existing rasterizer. For both eyes it
counts exposed globe pixels with the open, half-blink and closed lid
targets at three view angles and four gaze angles. A low open ratio can
reveal a socket that hides the iris. Check the per-view counts as well.
Identical counts do not guarantee identical appearance. The check assumes
the OpenFigura translation-only bind hierarchy and separate lid meshes.
It does not evaluate animation between targets, body morphs or materials.

For opposite key directions at the same pose, add `--both-sides` to the
`--side-light` invocation. The extra files are `reverse-23.png` and
`reverse-72.png`. Each pair keeps the camera, pose, light power, height
and distance constant and changes the sign of the key's X offset.
Compare the closed upper arc, inner corners and lower lid under both
directions. Frame 72 gives a separate oblique check.

### Diagnose a seam during a blink

In source mode, check `finish.eyes[].inner_corner_eased` separately from
`depth_eased`. Both narrow and tall eyes can use the inner corner pass.
It measures the front surface again after the first pass, fits the scan
and independent eyelids toward the same depth near the nose, and guards
the measured opening from the front and at ±32°. The lash margin and
pinned outer rows stay fixed. False means the proposed change had no
support or failed geometry checks. A true result still needs a render.

When thick outlines obscure the iris, two larger morphological openings
must agree on a unique pair before the source check proceeds. For an
oversized source contour the tool measures its width without thin tips,
retains the stroke for the lid and still checks the original proportion
limits. Inspect long lashes in profile. If the alternate detection
(`joined_lash`) coincides with a raised wing (`raised_lash`), atlases up
to 4096 pixels on either axis are eligible for local colour repair.
`static_lash_texels` counts dark source texels before the filter gutter.
The motion copy can have different base colour pixels. The original
artifact and `base.glb` keep their textures. `wing_eased` records the
separate, bounded depth adjustment. A raised lash fused into the face
can still leave a bump, and local pigment or makeup can be lost.

In the upper lid, the tool checks for abnormally dark, low-chroma
samples relative to cheek skin. `lid_tone_corrected` records whether it
changed the moving skin colours. The first three rows carry the source
lash and stay untouched. Check actual makeup against the reference.

Use two matching review scenes and fresh output paths to compare the
same blink under lights from opposite sides.

```sh
blender -b --disable-autoexec "$OUT/motion.blend" --python-exit-code 1 \
  -P tools/body_first/blink_review.py -- "$OUT/window" \
  --side-light --both-sides --blink-window
```

This renders frames 16–31 with the camera following the eyes. Check
the upper arc, inner corner, under-eye crease and outer wing through
closure and reopening. Keep the separate frame 72 profile check.
No image gradient or collision count constitutes visual approval.

### Experimental connected-lid Blender review

Use the character environment and Blender 5.2. Save the JSON returned
by a successful source-mode `fullbody --finish` call. The task must still
contain both original exports. Use a fresh directory for each review.

```sh
python tools/body_first/orbital_retopology.py "$TASK" "$RECORD" "$OUT"
blender -b --factory-startup --disable-autoexec "$OUT/motion.blend" \
  --python-exit-code 1 -P tools/body_first/orbital_audit.py
blender -b --factory-startup --disable-autoexec "$OUT/motion.blend" \
  --python-exit-code 1 -P tools/body_first/blink_review.py -- "$OUT/studio"
```

Keep L/R JSON and NPZ files with the scene. Inspect orbital-audit.json
and the renders before using a result. A successful build only indicates
a preview was saved. New structures include a triangulated annulus with
a shared cut boundary, separate upper and lower free margins joined at
the corners, and an inner socket wall. The two blink keys live on the
skinned body. Use the Rim, Patch and Margin vertex groups in Edit Mode.
The worker leaves the source globes and gaze animation in place. It
checks unit scale and reports source and measured radii in L.json and
R.json. The preview requires the task's original, ledger-bound eye
reference. The scan must match the baseline UV and triangle streams.
The tool restores local scan depth, welds coincident UV copies with
matching weights, and moves the socket wall around the globes. Edge
relaxation keeps the open shape and the closing margins fixed. Source
skin microcontrast follows the open surface during the blink. Inspect
the original beside the renders. A matching globe radius does not
guarantee the apparent aperture, iris visibility, or wrinkles match.

The diagnostic assumes the original OpenFigura 19-bone clip and 97-column
lid layout. It checks shared edges by vertex index, then samples the
evaluated mesh at integer frames 0–120. Check every intersection field,
including scan_self, the peak edge ratio, flips and closed_gap. At full
closure, the two corresponding margins intentionally meet. Nearby
opposite-lid contacts of this type are recorded separately under
opposite_margin_contacts. Inspect both side lights and frame 72.
A local pass cannot certify the entire body, subframes or other clips.
The output is an experimental Blender scene. The source GLB stays intact.
The fullbody CLI/MCP does not automatically promote the scene to an export.

### Optional surface refinement for connected lids

Run on a trusted local output of orbital_retopology.py. Keep its original
manifest, motion.blend, L/R JSON and NPZ together. Use a new directory.
Blender must be on PATH. The solver can use a separate CPU environment.

```sh
uv venv --python 3.12 "$RUN/env"
uv pip install --python "$RUN/env/bin/python" numpy scipy robust-laplacian==1.1.0
"$RUN/env/bin/python" tools/body_first/orbital_surface.py "$OUT" "$RUN/refined"
```

The tool extracts three shape keys and five rings of neighboring scan
geometry. It fits local depth with a robust Laplace operator, limits
eyelid strain and pairs the margins at closure. For tall apertures it
also smooths the projected contour by arc length, with fixed corners.
Eye objects, the scan outside the patch and skin texture are not edited.
The body receives a local split normal correction. Inspect the gray mesh
as well as both lighting directions. A smoother lid can lose thickness.

The independent audit runs after saving and reopening the candidate.
Read surface.json, orbital-audit.json and the stage logs. Only needs_review
candidates have passed the sampled local checks. A failed or rejected
directory may contain a scene for diagnosis. Never auto-promote it.
Span ratios compare open lid width and height to the input scene, not
the original photograph. This preview does not install a Rigify rig or
replace the CLI, MCP, GLB or game export.

#### Reference-guided transition, optional

For an experimental second pass over the same connected input, supply
the original fullbody result and its exact ledger-bound reference image.
The source directory is the output of orbital_retopology.py, not a
previous surface output. The reference mode needs Pillow in the solver
environment.

```sh
uv pip install --python "$RUN/env/bin/python" Pillow
"$RUN/env/bin/python" tools/body_first/orbital_surface.py "$OUT" "$RUN/transition" \
  --reference "$RECORD" "$REFERENCE_IMAGE"
```

This option also changes supporting skin, nearby internal layers and
local color attributes. A common depth field extends over the welded
rim to reduce crossing between thin layers. The canthi are anchored and
a small roll is added at the free lid. The motion and image digests must
match the input manifest. On tall eyes the tool samples outer lash ink
from the original eye component. Other shapes sample skin contrast below
and beside the eye. Color samples follow the open mesh. No new textures
or globe transforms are generated. Compare light from both sides and
watch the blink for changes to eye shape, brow relief or eye bags.
A passing collision audit cannot establish visual similarity.

## Compare body motion without replacing the eyes

Run these on a fresh task copy with the original Pixal model. Keep the first
result as a control. Optional support trimming is appropriate only after
checking the side view for an unwanted web under both feet.

    openfigura fullbody TASK --finish --preserve-face
    openfigura fullbody TASK --finish --preserve-face --trim-support

In MCP use figura_fullbody with finish=true, preserve_face=true and optionally
trim_support=true. The switches default to false. preserve_face bypasses the
linked source and skips sockets, lashes, eyeballs, lid motion and cheek
detailing. The character retains its painted expression, including existing
defects. General mesh repair still runs. Neither the vertex order nor every
point on the face is guaranteed to stay identical. A null eye collision
count indicates no independent eyes to test.

trim_support looks for a low central bridge with broad foot sections on both
sides and selects a plane between existing vertex heights. It can flatten
soles and discard intentional detail. Check finish.support_cut_height in
units of model height. A null value leaves the standard finishing path
in place, which can still cut a narrow gap between the feet.

For a separate colour trial use a calibrated reference from the same model.

    openfigura refine-texture TASK --views-dir MODEL.svviews --tone guarded
    openfigura fullbody TASK --artifact model-refined.glb --finish --preserve-face --trim-support

MCP figura_refine_texture accepts tone="guarded". This option attenuates
large colour changes on dark contours using the source and atlas RGB.
The trust map includes that attenuation. Highlights and shadows can still
be baked into colour. Inspect the profile, hair, lashes and trim against the
control. For existing refined tasks use a fresh copy of the original task.

## Add a reversible blink to a painted face

For an upright human with two visible dark eye contours and an original
image linked by the task ledger, try this separate preview.

    openfigura fullbody TASK --artifact model-refined.glb --finish --preserve-face --surface-blink

Use model.glb for the original Pixal output. For MCP use figura_fullbody
with finish, preserve_face and surface_blink all true. Keep trim_support
independent. The default remains off. The linked input is mandatory for
this mode. A guarded refinement must still have its verified parent GLB.

This mode leaves finish.eye_mode at preserve. It adds one Blink morph to
the finished mesh, using the original texture and its painted lashes.
The original surfaces compress around a curved line. This is useful at
game camera distances. There is no independent eyeball, gaze or anatomical
lid contact. A high morph weight can compress the iris into a dark line,
move the brow or pull a raised lash. Review the front and profile at
frames 21–29, 61–69 and 96–104. Weight zero restores the finished base.

Inspect finish.surface_blink and audit.blink_intersection_frames.
Blender checks nonadjacent triangles touching the moving patch against
nearby geometry on each of 121 integer frames. The separate precheck also
samples intermediate morph weights. Neither covers all subframes. The nine
closed samples count weight 1, without claiming visual closure. Any detected
intersection rejects the candidate. A successful command still needs review.
