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
per vertex. No finger or face controls. A 5-second 24 fps timeline contains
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
