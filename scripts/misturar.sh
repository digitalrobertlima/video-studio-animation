#!/usr/bin/env bash
# Junta voz, trilha e, se houver, efeitos: a música abaixa sozinha enquanto há fala. Receita trazida do reels-studio.
# Uso: scripts/misturar.sh VOZ.wav TRILHA.wav SAIDA.m4a [EFEITOS.wav]
set -euo pipefail
[ "$#" -ge 3 ] || { echo "Uso: $0 VOZ.wav TRILHA.wav SAIDA.m4a [EFEITOS.wav]" >&2; exit 2; }
estereo="aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
extra=() ; efeitos="" ; juntar="[voz][baixa]amix=inputs=2"
if [ "$#" -ge 4 ]; then
  extra=(-i "$4"); efeitos="[2:a]$estereo,volume=0.55[fx];"; juntar="[voz][baixa][fx]amix=inputs=3"
fi
"${FFMPEG:-ffmpeg}" -hide_banner -loglevel error -y -i "$1" -i "$2" ${extra[@]+"${extra[@]}"} -filter_complex "
[0:a]$estereo,highpass=f=80,equalizer=f=300:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1:g=2.5,acompressor=threshold=0.1:ratio=3:attack=6:release=140:makeup=1.4,loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000,asplit=2[voz][guia];
[1:a]$estereo,loudnorm=I=-22:TP=-3:LRA=11,aresample=48000[musica];
[musica][guia]sidechaincompress=threshold=0.03:ratio=5:attack=20:release=700[baixa];$efeitos
$juntar:duration=first:normalize=0,alimiter=limit=0.95[fim]" -map "[fim]" -c:a aac -b:a 192k "$3"
