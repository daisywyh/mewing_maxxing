#!/usr/bin/env bash
# Encode the film master to the Jumping Frames screening spec:
# MP4, H.264, 1920x1080, 25 fps progressive, 25 Mbps, AAC 48 kHz.
#
#   tools/film_export.sh [master.mov] [out.mp4] [soundtrack.wav]
#
# Without a soundtrack the file gets a silent stereo AAC track, so it still
# meets the audio spec. The upscale is nearest neighbour to keep PS1 pixels.
set -euo pipefail
cd "$(dirname "$0")/.."
in="${1:-renders/mogoff_film.mov}"
out="${2:-renders/mogoff_film_1080p25.mp4}"
audio="${3:-}"
if [ -n "$audio" ]; then
	a=(-i "$audio")
else
	a=(-f lavfi -i anullsrc=channel_layout=stereo:sample_rate=48000)
fi
ffmpeg -y -i "$in" "${a[@]}" -map 0:v:0 -map 1:a:0 \
	-vf "scale=1920:1080:flags=neighbor,fps=25,format=yuv420p" \
	-c:v libx264 -profile:v high -preset slow -b:v 25M -minrate 25M -maxrate 25M -bufsize 50M \
	-x264-params "nal-hrd=cbr" -field_order progressive \
	-c:a aac -ar 48000 -b:a 320k -shortest -movflags +faststart "$out"
echo "wrote $out"
