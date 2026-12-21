set -eu
PY="$B/env/bin/python"
"$PY" "$T/compare_parts.py" xiaoman:6 xiaoman:0 bunny:11 scifi:1
for part in xiaoman-6 xiaoman-0 bunny-11 scifi-1; do
 env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "$D/dense/${part%-*}/parts.blend" -t 4 --python-exit-code 1 -P "$T/render_study.py" -- "$R/$part" >"$R/$part/render.log" 2>&1
done
"$PY" "$T/study_sheet.py"
