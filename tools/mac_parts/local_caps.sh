set -eu
PY="$B/env/bin/python"
"$PY" "$T/seams.py" xiaoman bunny scifi >"$A/seams.log"
"$PY" "$T/caps.py" xiaoman bunny >"$A/caps.log"
bash "$T/run_caps.sh"
for n in bunny xiaoman;do
    env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "$A/$n/seams.blend" -t 5 --python-exit-code 1 -P "$T/guard_caps.py" -- "$A/$n" >"$A/$n.guard.log" 2>&1
    cp "$A/$n/faces.npy" "$A/$n/labels.npy" "$A/$n/vertex_ids.npy" "$A/guard/$n/"
done
A="$A/guard" bash "$T/run_caps.sh"
"$PY" "$T/seam_movie.py"
bash "$T/seam_movie.sh" "$A/guard"
