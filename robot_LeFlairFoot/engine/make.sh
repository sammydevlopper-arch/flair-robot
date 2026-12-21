#!/bin/bash
# usage: ./make.sh props/xxx.json Nom_Sortie   -> out/Nom_Sortie.mp4
set -e
cd "$(dirname "$0")"
npx remotion render Match out/_tmp.mp4 --props="$1" --concurrency=2 --log=error
ffmpeg -y -loglevel error -i out/_tmp.mp4 -c:v copy -af loudnorm=I=-14:TP=-1.5 -c:a aac -b:a 192k -ar 44100 "out/$2.mp4"
echo "out/$2.mp4"
