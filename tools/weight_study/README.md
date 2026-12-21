# Low-to-high skin transfer experiment

Diagnostic only. Use a new output directory for every run. One armature-bound
mesh with Mixamo groups, Z up, identity transforms, no topology-changing
modifiers or shape keys. The worker clears pose animation and mutes bone
constraints in memory. Camera direction follows the shoulder axis.

From repository root set B to a fresh catalogued batch under .local/runs
with a Python 3.11 env there containing libigl==2.6.3, numpy, scipy, pillow.
Set INPUT to each original blend file and CASE to its identifier.

    blender -b --factory-startup --disable-autoexec "$INPUT" -t 4 --python-exit-code 1 -P tools/weight_study/extract.py -- "$B/$CASE"
    "$B/env/bin/python" tools/weight_study/solve.py "$B/$CASE"
    blender -b --factory-startup --disable-autoexec "$INPUT" -t 5 --python-exit-code 1 -P tools/weight_study/motion.py -- "$B/$CASE"

For Mac sheets with cases xiaoman, scifi and bunny run

    "$B/env/bin/python" tools/weight_study/compose.py "$B"
    "$B/env/bin/python" tools/weight_study/smoke.py "$S/RobustSkinWeightsTransferCode/meshes"

S points to the upstream checkout collection. The reference is an existing
imperfect rig. Blender decimates that rig to 10% of triangles for the donor.
Both variants weld exact coincident positions for solving, average split
weights and normalize four positive influences. Independent touching layers
may be conflated. A interpolates closest triangle weights. B uses the upstream
5% diagonal and 30 degree test plus quadratic inpainting. Components with zero
matches retain A. No optional smoothing. This round trip does not validate
body-to-garment transfer or predict a new rig from an image.

Count each triangle once if any edge more than doubles and grows by over
0.002 times standing height against the undeformed mesh. This does not
measure intersections or missing surfaces. Frame 17 is a 90 degree rotation
relative to the original arms. The inspection movie plays 17 evaluated
frames forward and backward at 9 fps.
