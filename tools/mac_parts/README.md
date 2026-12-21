# Mac P3-SAM and HoloPart study

Local experimental tools, not registered production backends. Inputs are existing
Mixamo rigs in bind coordinates from weight-study-01. No character-specific
labels, manual edits, proxy bodies, image generation or texture synthesis.

Use tools/weight_study/extract.py and groups.npy in the same vertex order.
Set B to that batch root, D to a new absolute local batch, T to this directory,
W to a separate weights directory. Keep paths in B/paths in the order Xiaoman,
scifi, bunny. Verify inputs.sha256 before running. Blender reads original files
in background with automatic scripts disabled. Use an isolated Python 3.11 env
at B/env, and matching versions from the experiment versions.txt.

Copy Hunyuan3D-Part e96be065375438962375b55326416291342958a7 and
HoloPart 48dd632c9a7412e6688573bb4f153e0ade7e7325 to D excluding .git.
Keep the complete sources, licenses and notices in those private copies.
Compare to upstream with diff -qr -x .git. Create a REPO.sha256 file in D for
each from the repo root with find . -type f -exec shasum -a 256 {} +.
prepare.py extracts only inference paths into D/src. Never package these private
copies or weights. Tencent community terms and third-party notices including
HunyuanDiT in HoloPart apply independently. Obtain official Hugging Face files
and verify the LFS hashes against the pinned metadata before use.

- tencent/Hunyuan3D-Part 677174466c53571e8bacd5050dff5948734a1a4d, p3sam/
- VAST-AI/HoloPart 29cdb1417121842c4c4d59b9d283cc734f8c3aec, all configs and safetensors

    export B D W T
    PY="$B/env/bin/python"
    export PYTHONPATH="$D/deps:$T:$D/src:$PWD/.local/runs/layers-01/deps"
    mkdir "$D/dense"
    "$PY" "$T/prepare.py" "$D"
    "$PY" "$T/test_cpu.py"
    D="$D/dense" "$PY" "$T/segment.py" xiaoman bunny scifi
    "$PY" "$T/condition.py" xiaoman bunny scifi
    "$PY" "$T/encode.py" xiaoman bunny scifi
    bash "$T/blender.sh" seg
    "$PY" "$T/complete.py" xiaoman bunny scifi
    "$PY" "$T/validate.py"
    bash "$T/finish.sh"
    "$PY" "$T/report.py"

Use fresh output directories when changing any inputs or parameters.
The CPU port replaces sparse convolutions and segment reductions with PyTorch,
uses upstream non-flash attention, and loads Sonata from the P3-SAM weights
with the facebook/sonata configuration. The adapter selects high-scoring masks,
rejects redundant masks and maps face centers to the nearest labeled sample.
This differs from the upstream 100k point, 400 prompt voting workflow.
Coverage measures assignment before nearest fill, not accuracy.
HoloPart keeps the trained encoder, transformer and decoder. CPU cKDTree and
fpsample replace torch_cluster. Latents use seed 42. The dense 64 cubed grid
uses scikit-image marching cubes instead of CUDA flash extraction. Corresponding
original part weights are interpolated onto the generated geometry. Colors
show part IDs, not recovered materials. The exploded view only offsets objects.
The movie reverses the 17 evaluated ascending frames for viewing. BVH contacts
include seam touches and cannot certify penetration depth or motion safety.

After completion run validate.py (before report), guard.sh and filtered.sh
with "$D/dense" as the movie directory. The last column keeps original parts
when a candidate has more than one component, open edges, area ratio outside
[0.7,1.5] or either 95th percentile nearest-sample distance above 1.2% of height.
These are diagnostic heuristics only. The raw and screened renders are separate.
Run Blender only on fresh output folders. Check contacts on raw complete.blend.

## Exterior and weight study

Use the verified mac-parts-01 as D and a new catalogued batch as R. Set B, T,
W, PYTHONPATH as above. Existing dense masks are frozen. Verify weight hashes
and inputs before running. On the 16GB machine run sequentially.

    export R
    PY="$B/env/bin/python"
    "$PY" "$T/ablate.py" xiaoman 6 raw-12-64 raw-12-128 raw-25-64 raw-50-64
    for n in xiaoman bunny scifi; do "$PY" "$T/exterior.py" prepare "$n"; done
    "$PY" "$T/exterior.py" encode xiaoman 6 0
    "$PY" "$T/exterior.py" encode bunny 11
    "$PY" "$T/exterior.py" encode scifi 1
    for p in xiaoman:6 xiaoman:0 bunny:11 scifi:1; do
        "$PY" "$T/ablate.py" "${p%:*}" "${p#*:}" visible-12-64 visible-12-128
    done
    bash "$T/study_run.sh"
    bash "$T/smooth.sh"
    for n in xiaoman bunny scifi; do
        for v in smooth diagnostic; do
            env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "$R/$n/$v.blend" --python-exit-code 1 -P "$T/strain.py" -- "$R/$n"
        done
    done
    "$PY" "$T/fixed_movie.py"
    bash "$T/fixed.sh" "$R"

Only the named parts change. Embree AO (24 rays) removes fully occluded
samples, preserving the original part frame. Reuse the same latent for both
decode resolutions. The second comparison uses identical geometry, expanding
L1 weight jumps over 0.55 by two graph rings for MIT weight inpainting.
Do not infer collision safety from reduced stretching. Contacts include seams.

## Local cut closure experiment

Use the original B and D above, T pointing at this directory and a new empty
A batch under .local/runs. Install mapbox-earcut 2.1.0 into A/deps, prepend
that directory to PYTHONPATH and export A. Run bash "$T/local_caps.sh".
Register the report.json with the local catalog. The Blender worker uses
the actual input rig, preserving its active UV coordinates and original weights.
Only vertices with identical positions and weights are joined. The partition
uses smoothed label scores from P3-SAM, not reconstructed HoloPart geometry.
Reject highly open source geometry, branches, nonplanar or high weight-spread
rings and disks crossing unrelated surfaces. Review the retained triangles in
guard/<case>/seams.blend. New lining faces are diagnostic orange. Inspect
guard/comparison.mp4. Each input has 17 poses, played forward then reversed.
The guard tests new cap contacts only, excluding shared vertices. It does
not test source self-intersections, cloth clearance or exposed holes after
removing a garment. Boundary edge counts include both sides of a cut.
