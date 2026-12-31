"""Efeitos e música de uma animação, a partir de uma lista de momentos. Precisa de numpy. Nenhum som é baixado.

Uso: python scripts/sons.py mapa/pix-60-sons.json SEGUNDOS efeitos.wav [TRILHA.wav TRILHA-PRONTA.wav]
"sons": [[segundo, nome, volume, lado]], com lado de -1 (esquerda) a 1. "musica": [[segundo, volume, corte em Hz]].
"""
import json
import sys
import wave

import numpy as np

from efeitos import T, baque, metal, vento

lista, fim = json.load(open(sys.argv[1], encoding="utf-8")), float(sys.argv[2])
sino = lambda u: np.sin(np.pi * u)


def bolha(f=520):
    t = np.arange(int(0.13 * T)) / T
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 1.3 * t / 0.13)) / T) * np.exp(-t * 26)


def vidro():
    """Um estalo e uma chuva de cacos."""
    r, x = np.random.default_rng(3), np.zeros(int(1.6 * T))
    x[:int(0.35 * T)] += np.diff(r.normal(size=int(0.35 * T) + 1)) * np.exp(-np.arange(int(0.35 * T)) / T * 16) * 0.5
    for q in r.random(46) ** 2 * 1.1:
        c = metal(0.3, tuple(r.uniform(2600, 9000, 3)), 18) * r.uniform(0.05, 0.2)
        i = int(q * T)
        x[i:i + len(c)] += c[:len(x) - i]
    return x


SONS = {
    "pop": lambda: bolha(), "pop2": lambda: bolha(660), "pop3": lambda: bolha(840), "clique": lambda: baque(0.09, 900, 300),
    "vai": lambda: vento(0.55, 400, 5500, sino), "voa": lambda: vento(1.1, 250, 4200, lambda u: np.sin(np.pi * u ** 1.6)),
    "moeda": lambda: metal(0.9, (2210, 3380, 5120), 5), "caixa": lambda: metal(0.8, (1318, 1760, 2637), 5),
    "vibra": lambda: np.concatenate([np.sin(2 * np.pi * 155 * np.arange(int(0.38 * T)) / T) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 26 * np.arange(int(0.38 * T)) / T))), np.zeros(int(0.17 * T))] * 3),
    "porta": lambda: vento(0.6, 180, 1100, lambda u: np.sin(np.pi * u) * (0.6 + 0.4 * np.sin(u * 70))), "passo": lambda: baque(0.14, 210, 90),
    "baque": lambda: baque(1.5, 125, 34), "susto": lambda: metal(1.7, (147, 155.6, 220, 233), 2), "tique": lambda: baque(0.05, 2400, 1500),
    "vidro": vidro, "final": lambda: metal(1.8, (294, 440, 587, 880), 2),
}


def gravar(nome, x, taxa=T):
    with wave.open(nome, "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(taxa)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


som = np.zeros((int(fim * T), 2))
for q, nome, v, *lado in lista["sons"]:
    i, x, l = int(q * T), SONS[nome](), (lado or [0])[0]
    x = x[:max(0, len(som) - i)]
    som[i:i + len(x)] += np.stack([x * v * (1 - max(0, l)), x * v * (1 + min(0, l))], 1)
gravar(sys.argv[3], som * 0.8)

if len(sys.argv) > 5:
    with wave.open(sys.argv[4]) as w:
        taxa, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32768
    q = np.arange(int(fim * taxa)) / taxa
    x = np.vstack([x, np.zeros((max(0, len(q) - len(x)), 2))])[:len(q)]
    f, X = np.fft.rfftfreq(len(x), 1 / taxa)[:, None], np.fft.rfft(x, axis=0)
    ponto = [p[0] for p in lista["musica"]]
    saida = np.zeros_like(x)
    for corte in sorted({p[2] for p in lista["musica"]}):  # cada corte entra só onde a lista manda
        peso = np.interp(q, ponto, [p[1] if p[2] == corte else 0 for p in lista["musica"]])[:, None]
        saida += np.fft.irfft(X / (1 + (f / corte) ** 4), len(x), axis=0) * peso
    gravar(sys.argv[5], saida, taxa)
