"""Versão longa do "Você é o bit": um capítulo por vez, cada um com a sua spec em specs/longo/.

Uso:
  blender --background --python-exit-code 1 --python cenas/longo.py -- --spec specs/longo/01-celular.json --out-blend saida/c.blend

A spec traz o nome do capítulo e os quadros em que cada frase começa. Assim, cada capítulo renderiza sozinho, em qualquer
computador, e no fim é só emendar os vídeos na ordem. scripts/capitulos.py escreve as specs a partir da narração.
"""
import argparse
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fibra as F  # noqa: E402
import filme as V  # noqa: E402
import longo_cenas as N  # noqa: E402


def montar(spec):
    F.preparar(spec["resolucao"], spec["amostras"], "Você é o bit")
    cena = bpy.context.scene
    cam, m = cena.camera, V.materiais()
    c = spec["capitulo"]
    q, fala, fim = (1, spec["frames"]["fim"]), c["frases"], c["fala_ate"]
    cena.frame_end = q[1]
    antigas = {"celular": lambda: V.cena_celular(m, cam, q, fala), "fibra": lambda: V.cena_fibra(m, cam, q, fala, F.faixa_de_bits()),
               "no": lambda: V.cena_no(m, cam, q, fala, fim), "rede": lambda: V.cena_rede(m, cam, q), "minerador": lambda: V.cena_minerador(m, cam, q, fala, fim),
               "corrente": lambda: V.cena_corrente(m, cam, q, fala, fim), "final": lambda: V.cena_final(m, cam, q, fala, fim)}
    if c["id"] in antigas:
        antigas[c["id"]]()
    else:
        getattr(N, "cena_" + c["id"])(m, cam, q, fala, fim)
    V.CORTES.add(q[1])
    for bloco in (cam, cam.data):
        F.cortar(bloco, V.CORTES)
    cena.frame_set(1)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="longo.py")
    p.add_argument("--spec", required=True)
    p.add_argument("--out-blend", required=True)
    a = p.parse_args(argv)
    destino = Path(a.out_blend).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    montar(json.loads(Path(a.spec).read_text(encoding="utf-8")))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(destino))
    print(f"[estudio] cena salva em {destino}", flush=True)


if __name__ == "__main__":
    main()
