"""Lista os capítulos de uma pasta de specs para o workflow dividir entre os computadores.

Lê ESTUDIO_PASTA e ESTUDIO_SO (números separados por espaço; vazio = todos) e escreve em GITHUB_OUTPUT.
"""
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def main():
    pasta = (RAIZ / os.environ.get("ESTUDIO_PASTA", "specs/longo")).resolve()
    if not pasta.is_relative_to(RAIZ / "specs"):
        sys.exit("a pasta deve ficar dentro de specs/")
    so = os.environ.get("ESTUDIO_SO", "").split()
    specs = [a.relative_to(RAIZ).as_posix() for a in sorted(pasta.glob("*.json")) if not so or a.name.split("-")[0] in so]
    if not specs:
        sys.exit("nenhum capítulo encontrado")
    linha = "specs=" + json.dumps(specs)
    print(linha)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(linha + "\n")


if __name__ == "__main__":
    main()
