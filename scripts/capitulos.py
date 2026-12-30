"""Escreve uma spec por capítulo, a partir dos tempos da narração, e corta o áudio pronto no mesmo ponto.

Uso: python scripts/capitulos.py cenas/longo-tempos.json specs/longo [AUDIO_INTEIRO.m4a]
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

FPS = 24
RAIZ = Path(__file__).resolve().parent.parent


def main():
    tempos, pasta = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2])
    audio = sys.argv[3] if len(sys.argv) > 3 else None
    # O estúdio só olha a spec para saber se algo mudou; a impressão dos scripts obriga a refazer quando a cena muda.
    versao = hashlib.sha256(b"".join((RAIZ / "cenas" / f"{n}.py").read_bytes() for n in ("fibra", "filme", "longo_cenas"))).hexdigest()[:8]
    pasta.mkdir(parents=True, exist_ok=True)
    quadro = lambda s: round(s * FPS)
    for n, c in enumerate(tempos["cenas"], 1):
        ini, fim = quadro(c["inicio"]), quadro(c["fim"])
        nome = f"{n:02d}-{c['id']}"
        spec = {"nome": nome, "cena": "cenas/longo.py", "versao": versao, "fps": FPS, "resolucao": [854, 480], "amostras": 32, "frames": {"inicio": 1, "fim": fim - ini},
                "capitulo": {"id": c["id"], "frases": [1 + quadro(f["inicio"]) - ini for f in tempos["frases"] if f["cena"] == c["id"]], "fala_ate": 1 + quadro(c["fala_ate"]) - ini}}
        if audio:
            corte = RAIZ / "cenas" / "audio" / "longo" / f"{nome}.m4a"
            corte.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", audio, "-ss", str(ini / FPS), "-t", str((fim - ini) / FPS), "-c:a", "aac", "-b:a", "192k", corte], check=True)
            spec["audio"] = corte.relative_to(RAIZ).as_posix()
        (pasta / f"{nome}.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{nome}: {fim - ini} quadros, {(fim - ini) / FPS:.1f} s")


if __name__ == "__main__":
    main()
