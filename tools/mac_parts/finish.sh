set -eu
PY="$B/env/bin/python"
"$PY" "$T/bind.py" xiaoman bunny scifi >"$D/transfer.log"
bash "$T/blender.sh" holo
for n in xiaoman scifi bunny; do
    dir="$D/dense/$n"
    env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "$dir/complete.blend" -t 5 --python-exit-code 1 --python "$T/qa.py" -- "$dir/contacts.json" >"$D/$n.qa.log" 2>&1
done
"$PY" "$T/sheet.py" "$D/dense"
bash "$T/../layer_study/movie.sh" "$D/dense"
