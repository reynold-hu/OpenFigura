set -eu
PY="$B/env/bin/python"
"$PY" "$T/screen.py"
for n in xiaoman scifi bunny; do
 dir="$D/dense/$n"
 env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "$dir/complete.blend" -t 5 --python-exit-code 1 -P "$T/hybrid.py" -- "$dir" >"$D/$n.screen.log" 2>&1
done
"$PY" "$T/sheet.py" "$D/dense" screened
