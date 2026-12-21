# Layer study (diagnostic, not a release backend)

Run from the repo root. Reuse the three source Blend paths and corresponding
weight-study-01 target.npz and groups.npy. Inputs must share vertex/face
ordering and have a single Z-up Mixamo rigged mesh, identity transforms,
no shape keys. Do not run on a sheet or unbound asset. Use fresh catalogued D
under .local/runs, prepare D/v2, set PY to the weight study Python with
scikit-image 0.26 and lazy_loader available. Repeat per case n and input file.

    T=tools/layer_study
    "$PY" "$T/partition.py" "$B/$n" "$D/$n"
    blender -b --factory-startup --disable-autoexec "$input" --python-exit-code 1 -P "$T/joints.py" -- "$D/$n/joints.json"
    "$PY" "$T/proxy.py" "$D/$n" "$D/v2/$n"
    blender -b --factory-startup --disable-autoexec "$input" --python-exit-code 1 -P "$T/blender_layers.py" -- "$D/v2/$n"
    blender -b --factory-startup --disable-autoexec "$D/v2/$n/layers.blend" --python-exit-code 1 -P "$T/verify.py" -- "$D/v2/$n/full.json"

For the three Mac cases xiaoman, scifi, bunny finish with

    "$PY" "$T/boards.py" "$D/v2"
    bash "$T/movie.sh" "$D/v2"

The long-outfit prior uses diffused skinning labels. The failed v1 normal inset
is retained as positions in partition.npz for research only. V2 uses a single
closed joint-based underlayer (no anatomical reconstruction), plus the original
exposed patches. These are not stitched. Solidify adds the lining and rims.
Shared rig, no cloth dynamics. Blender BVH counts all core vs outfit contacts,
including touching rims and lining. It measures neither depth nor other pairs.
Movie plays 17 ascending evaluated poses then reverses playback for inspection.
Do not release if any intersection, fragmented panels, cuffs or missing coverage.
