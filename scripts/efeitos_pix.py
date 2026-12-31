"""Efeitos da abertura "Siga o dinheiro" e entrada da música. Precisa de numpy.

Uso: python scripts/efeitos_pix.py specs/pix/01-abertura.json efeitos.wav [TRILHA.wav TRILHA-PRONTA.wav]
Com a trilha, ela toca abafada na cozinha, some quando a foto cai e volta inteira quando a parede sobe.
"""
import json
import sys
import wave

import numpy as np

from efeitos import T, baque, eixo, filtro, metal, vento

spec = json.load(open(sys.argv[1], encoding="utf-8"))
k, fps, fim = {n: v / spec["fps"] for n, v in spec["marcas"].items()}, spec["fps"], spec["frames"]["fim"] / spec["fps"]
som = np.zeros((int(fim * T) + 1, 2))


def gravar(nome, x):
    with wave.open(nome, "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(T)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def por(x, q, v, lado=0.0):
    i = int(q * T)
    x = x[:max(0, len(som) - i)]
    som[i:i + len(x), 0] += x * v * (1 - max(0, lado))
    som[i:i + len(x), 1] += x * v * (1 + min(0, lado))


sino = lambda u: np.sin(np.pi * u)
moeda = lambda s=0.9, t=1.0: metal(s, (2210 * t, 3380 * t, 5120 * t), 5)
# os mesmos momentos de fuga() e cozinha(), em cenas/pix.py
sai, chega, cai, sobe = k["saiu"] + 14 / fps, k["saiu"] + 56 / fps, k["nao"] + 0.75, k["nao"] + 1.35
parte, racha = cai + 0.95, fim - 3.1
por(metal(0.25, (1320, 1760), 9), sai - 0.35, 0.1, -0.4)  # toque no celular
por(moeda(1.2), sai, 0.13, -0.4)
por(vento(chega - sai, 600, 5000, sino), sai, 0.2)
por(moeda(0.8, 0.9), chega, 0.12, 0.3)
por(baque(1.6, 120, 34), k["nao"] + 0.05, 0.75)  # a foto cai
por(vento(0.45, 500, 6000, sino), k["nao"], 0.3, 0.3)
por(metal(1.6, (147, 155.6, 220), 2), k["nao"] + 0.1, 0.16)
for q, v in ((0.2, 0.2), (0.6, 0.14), (1.0, 0.09)):
    por(moeda(0.7, 1 + 0.06 * q), cai + 0.95 * q, v)
    por(baque(0.15, 260, 130), cai + 0.95 * q, v)
por(vento(1.1, 60, 900, lambda u: np.sin(np.pi * u) ** .5), sobe, 0.4)  # a parede sobe
por(baque(1.0, 80, 32), sobe + 20 / fps, 0.5)
por(vento(k["vem"] - k["foge"], 200, 3500, lambda u: u ** 2.5), k["foge"], 0.3)
# a moeda rolando: raspado que treme a cada volta
t = eixo(racha - parte)
rola = filtro(np.random.default_rng(8).normal(size=len(t)), 900, 5200) * (0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(np.minimum(6.4, 1.6 + 3.2 * t)) / T / 2.64)) * np.minimum(1, t / 0.4)
por(rola, parte, 0.09)
por(vento(0.5, 500, 6500, sino), k["vem"] + 0.7, 0.28)  # os cortes da corrida
por(vento(0.5, 500, 6500, sino), k["vem"] + 2.6, 0.22)
for n, lado in enumerate((-0.6, 0.6, 0)):
    por(moeda(1.3, 1.1 + 0.18 * n), racha + 0.05 * n, 0.16, lado)
por(baque(0.8, 170, 45), racha, 0.6)
for n, lado in enumerate((-0.6, 0.6)):  # as portas batem
    por(baque(0.35, 150, 60), racha + 1.35 + (5 * n + 6) / fps, 0.5, lado)
titulo = racha + 1.45
por(vento(0.6, 300, 4000, lambda u: u ** 2), titulo - 0.55, 0.22)
por(baque(1.5, 95, 33), titulo + 0.05, 0.8)
por(metal(1.6, (294, 440, 587), 2), titulo + 0.05, 0.16)
gravar(sys.argv[2], som * 0.8)

if len(sys.argv) > 4:
    with wave.open(sys.argv[3]) as w:
        taxa, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32768
    q = np.arange(int(fim * taxa)) / taxa
    x = np.vstack([x, np.zeros((max(0, len(q) - len(x)), 2))])[:len(q)]
    f = np.fft.rfftfreq(len(x), 1 / taxa)[:, None]
    abafada = np.fft.irfft(np.fft.rfft(x, axis=0) / (1 + (f / 420) ** 4), len(x), axis=0)
    cozinha = np.interp(q, [0, 0.8, k["nao"] - 0.05, k["nao"] + 0.05], [0, 0.55, 0.55, 0])[:, None]
    corrida = np.interp(q, [sobe, sobe + 0.25, fim - 0.9, fim], [0, 1, 1, 0])[:, None]
    com = wave.open(sys.argv[4], "wb")
    com.setnchannels(2), com.setsampwidth(2), com.setframerate(taxa)
    com.writeframes((np.clip(abafada * cozinha + x * corrida, -1, 1) * 32767).astype("<i2").tobytes())
    com.close()
