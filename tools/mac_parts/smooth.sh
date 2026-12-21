set -eu
"$B/env/bin/python" "$T/regularize.py"
for case in xiaoman bunny scifi;do
 env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "$D/dense/$case/parts.blend" -t 4 --python-exit-code 1 -P "$T/motion_study.py" -- smooth "$R" "$case" >"$R/$case/smooth.log" 2>&1
done
