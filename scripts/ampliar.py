"""Amplia um vídeo para 1080p com o Real-ESRGAN (licença BSD de 3 cláusulas: pode usar e vender).

Uso: python scripts/ampliar.py ENTRADA.mp4 SAIDA.mp4 [--altura 1080]

É uma etapa separada do render: pode rodar em outro computador e repetir sozinha. Parou no meio? Rode de novo, que ele
continua de onde estava. No Windows, o programa de ampliar (45 MB) é baixado uma vez do GitHub oficial e conferido.
Precisa de placa de vídeo com Vulkan. Letra que já nasce borrada continua borrada: renderize pelo menos em 640x360.
"""
import argparse
import hashlib
import io
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

PACOTE = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip"
CONFERE = "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d"
MODELO = "realesr-animevideov3"  # feito para vídeo: é o menor, o mais rápido e o que menos treme


def achar_ampliador(casa):
    escolhido = os.environ.get("REALESRGAN") or shutil.which("realesrgan-ncnn-vulkan")
    if escolhido:
        return Path(escolhido)
    exe = casa / "realesrgan" / "realesrgan-ncnn-vulkan.exe"
    if exe.is_file():
        return exe
    if os.name != "nt":
        sys.exit("aponte o realesrgan-ncnn-vulkan na variável REALESRGAN")
    print("[ampliar] baixando o Real-ESRGAN, só desta vez", flush=True)
    dados = urllib.request.urlopen(PACOTE, timeout=300).read()
    if hashlib.sha256(dados).hexdigest() != CONFERE:
        sys.exit("o arquivo baixado não é o esperado; nada foi instalado")
    zipfile.ZipFile(io.BytesIO(dados)).extractall(exe.parent)
    return exe


def rodar(*comando):
    r = subprocess.run([str(c) for c in comando], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"falhou: {' '.join(map(str, comando))}\n{(r.stdout + r.stderr)[-3000:]}")
    return r.stdout


def main():
    p = argparse.ArgumentParser()
    p.add_argument("entrada", type=Path)
    p.add_argument("saida", type=Path)
    p.add_argument("--altura", type=int, default=1080)
    p.add_argument("--lote", type=int, default=48, help="quadros por vez")
    a = p.parse_args()
    casa = Path.home() / "estudio-video"
    ffmpeg, ffprobe = os.environ.get("FFMPEG") or shutil.which("ffmpeg"), os.environ.get("FFPROBE") or shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        sys.exit("ffmpeg não encontrado. No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")
    exe = achar_ampliador(casa)
    altura, fps = rodar(ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height,r_frame_rate", "-of", "csv=p=0", a.entrada).strip().split(",")
    vezes = min(4, max(2, -(-a.altura // int(altura))))
    pasta = casa / ("ampliar-" + hashlib.sha256(a.entrada.read_bytes()).hexdigest()[:10])
    antes, depois, lote = pasta / "antes", pasta / "depois", pasta / "lote"
    if not (pasta / "separado").exists():
        antes.mkdir(parents=True, exist_ok=True)
        rodar(ffmpeg, "-v", "error", "-y", "-i", a.entrada, antes / "%06d.png")
        (pasta / "separado").touch()
    depois.mkdir(exist_ok=True)
    quadros = sorted(antes.glob("*.png"))
    faltam = [q for q in quadros if not (depois / q.name).exists()]
    print(f"[ampliar] {len(quadros)} quadros de {altura} linhas, {vezes} vezes maiores; faltam {len(faltam)}", flush=True)
    inicio = time.time()
    for n in range(0, len(faltam), a.lote):
        shutil.rmtree(lote, ignore_errors=True)
        (lote / "a").mkdir(parents=True), (lote / "b").mkdir()
        for q in faltam[n:n + a.lote]:
            shutil.copyfile(q, lote / "a" / q.name)
        rodar(exe, "-i", lote / "a", "-o", lote / "b", "-n", MODELO, "-s", vezes, "-m", exe.parent / "models", "-f", "png")
        for q in faltam[n:n + a.lote]:
            os.replace(lote / "b" / q.name, depois / q.name)
        feitos = min(n + a.lote, len(faltam))
        por = (time.time() - inicio) / feitos
        print(f"[ampliar] {feitos} de {len(faltam)}, {por:.2f} s por quadro, faltam uns {por * (len(faltam) - feitos) / 60:.0f} min", flush=True)
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    rodar(ffmpeg, "-v", "error", "-y", "-framerate", fps, "-i", depois / "%06d.png", "-i", a.entrada, "-map", "0:v:0", "-map", "1:a:0?", "-vf", f"scale=-2:{a.altura}:flags=lanczos,crop='if(lt(abs(iw-ih*16/9),12),ih*16/9,iw)':ih",
          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", a.saida)
    shutil.rmtree(pasta)
    print(f"[ampliar] FIM: {a.saida}", flush=True)


if __name__ == "__main__":
    main()
