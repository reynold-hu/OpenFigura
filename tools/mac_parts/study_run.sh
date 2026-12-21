set -eu
bash "$T/review_study.sh"
for case in xiaoman bunny scifi; do
 env -u PYTHONPATH blender -b --factory-startup --disable-autoexec "$D/dense/$case/parts.blend" -t 4 --python-exit-code 1 -P "$T/motion_study.py" -- "$R" "$case" >"$R/$case/motion.log" 2>&1
done
"$B/env/bin/python" "$T/study_movie.py"
bash "$T/../layer_study/movie.sh" "$R"
