"""Emenda os capítulos prontos, na ordem dos nomes, num vídeo só.

Uso: python scripts/juntar.py PASTA SAIDA.mp4   (procura os .mp4 em todas as subpastas)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    pasta, saida = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    partes = sorted((a for a in pasta.rglob("*.mp4") if a.resolve() != saida), key=lambda a: a.name)
    if not partes:
        sys.exit(f"nenhum .mp4 em {pasta}")
    ffmpeg = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("ffmpeg não encontrado. No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")
    saida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        lista = Path(t) / "lista.txt"
        lista.write_text("".join("file '" + a.as_posix().replace("'", "'\\''") + "'\n" for a in partes), encoding="utf-8")
        # A imagem é só emendada, sem perder qualidade. O som é refeito para não estalar nas emendas.
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "warning", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-af", "aresample=async=1", "-movflags", "+faststart", str(saida)], check=True)
    print(f"{len(partes)} capítulos em {saida}")


if __name__ == "__main__":
    main()
