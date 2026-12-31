"""Monta a narração a partir de uma gravação de verdade, no lugar da voz de teste.

Uso: python scripts/gravacao.py cortes.json gravacao.wav PASTA

cortes.json: {"ritmo": 1.08, "comeco": 0.4, "fim": 2.4, "frases": [
  {"cena": "mensagem", "fala": "A Dona Cida...", "de": 3.4, "ate": 7.4, "depois": 0.3,
   "palavras": [3.52, 3.6, ...], "tirar": [[5.1, 5.4]]}]}
`de`, `ate`, `palavras` e `tirar` são segundos da gravação; `palavras` tem o começo de cada palavra de `fala`.
Sai PASTA/voz.wav e PASTA/tempos.json, no formato do narrar.py. A gravação e os cortes não vão para repositório público.
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HZ = 48000


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    c, pasta = json.load(open(sys.argv[1], encoding="utf-8")), Path(sys.argv[3])
    pasta.mkdir(parents=True, exist_ok=True)
    ritmo, borda = c["ritmo"], int(HZ * 0.008)
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[2], "-ac", "1", "-ar", str(HZ), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    som, saida, frases, cenas, t = np.frombuffer(bruto, np.float32), [np.zeros(int(HZ * c["comeco"]), np.float32)], [], [], c["comeco"]
    for f in c["frases"]:
        tirar, pontos = f.get("tirar", []), [f["de"]]
        for a, b in tirar:
            pontos += [a, b]
        pontos.append(f["ate"])
        pedacos = []
        for a, b in zip(pontos[::2], pontos[1::2]):
            p = som[int(a * HZ):int(b * HZ)].copy()
            p[:borda] *= np.linspace(0, 1, borda)
            p[-borda:] *= np.linspace(1, 0, borda)
            pedacos.append(p)
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(HZ), "-ac", "1", "-i", "-", "-af", f"atempo={ritmo}", "-f", "f32le", "-"], input=np.concatenate(pedacos).tobytes(), capture_output=True, check=True).stdout
        fala = np.frombuffer(r, np.float32)
        onde = lambda s: round(t + (s - f["de"] - sum(min(b, s) - a for a, b in tirar if s > a)) / ritmo, 3)
        ditas = f["fala"].split()
        if len(ditas) != len(f["palavras"]):
            sys.exit(f"[gravacao] {len(ditas)} palavras e {len(f['palavras'])} tempos em: {f['fala']}")
        frases.append({"cena": f["cena"], "inicio": round(t, 3), "fala": f["fala"], "palavras": [onde(s) for s in f["palavras"]]})
        acaba = t + len(fala) / HZ
        if not cenas or cenas[-1]["id"] != f["cena"]:
            cenas.append({"id": f["cena"], "inicio": round(t, 3)})
        cenas[-1].update(fala_ate=round(acaba, 3), fim=round(acaba + f.get("depois", 0), 3))
        silencio = np.zeros(int(HZ * f.get("depois", 0)), np.float32)
        saida += [fala, silencio]
        t = acaba + len(silencio) / HZ
    saida.append(np.zeros(int(HZ * c["fim"]), np.float32))
    voz = np.concatenate(saida)
    with wave.open(str(pasta / "voz.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(HZ)
        w.writeframes((np.clip(voz, -1, 1) * 32767).astype("<i2").tobytes())
    cenas[-1]["fim"] = round(len(voz) / HZ, 3)
    json.dump({"cenas": cenas, "frases": frases}, open(pasta / "tempos.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[gravacao] {len(frases)} frases, {len(voz) / HZ:.2f} s")


if __name__ == "__main__":
    main()
