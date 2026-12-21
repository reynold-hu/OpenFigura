set -eu
cd "$1"
for n in xiaoman scifi bunny;do
 ffmpeg -nostdin -loglevel error -framerate 9 -i "$n/guard-%02d.png" -filter_complex '[0:v]split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1:a=0[out]' -map '[out]' -pix_fmt yuv420p -crf 16 "$n-guard.mp4"
done
printf "file '%s-guard.mp4'\n" xiaoman scifi bunny >guardlist
ffmpeg -nostdin -loglevel error -f concat -i guardlist -c copy -movflags +faststart filtered.mp4
ffprobe -v error -show_entries stream=duration,nb_frames,width,height filtered.mp4
