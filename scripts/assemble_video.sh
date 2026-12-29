#!/usr/bin/env bash
# Junta a sequência de PNG num MP4 H.264, com áudio opcional.
# Uso: scripts/assemble_video.sh PASTA_DOS_FRAMES FPS QUADRO_INICIAL SAIDA.mp4 [AUDIO]
set -euo pipefail

if [ "$#" -lt 4 ] || [ "$#" -gt 5 ]; then
  echo "Uso: $0 PASTA_DOS_FRAMES FPS QUADRO_INICIAL SAIDA.mp4 [AUDIO]" >&2
  exit 2
fi
frames=$1 fps=$2 inicio=$3 saida=$4 audio=${5:-}
ffmpeg=${FFMPEG:-ffmpeg}

entrada=(-framerate "$fps" -start_number "$inicio" -i "$frames/%05d.png")
video=(-c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -movflags +faststart)
if [ -n "$audio" ]; then
  [ -f "$audio" ] || { echo "Áudio não encontrado: $audio" >&2; exit 1; }
  # apad completa com silêncio e -shortest corta no fim da imagem: o vídeo fica sempre com a duração da cena.
  "$ffmpeg" -hide_banner -loglevel warning -y "${entrada[@]}" -i "$audio" \
    -map 0:v:0 -map 1:a:0 -af apad -c:a aac -b:a 192k -shortest "${video[@]}" "$saida"
else
  "$ffmpeg" -hide_banner -loglevel warning -y "${entrada[@]}" "${video[@]}" "$saida"
fi
echo "[estudio] vídeo pronto: $saida"
