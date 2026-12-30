"""Efeitos sonoros do filme do Bitcoin, sintetizados por conta: nenhum som baixado, nenhuma licença para conferir.

Uso: python scripts/efeitos.py cenas/bitcoin-tempos.json SAIDA.wav   (precisa de numpy)
Os momentos seguem as mesmas contas de cenas/filme.py: se mudar um gesto lá, mude aqui.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np

T = 48000
ruido = np.random.default_rng(21)


def eixo(s):
    return np.arange(int(s * T)) / T


def filtro(x, baixo, alto):
    f = np.fft.rfftfreq(len(x), 1 / T)
    X = np.fft.rfft(x)
    X *= 1 / (1 + (f / alto) ** 4) * (1 - 1 / (1 + (f / max(baixo, 1)) ** 4))
    y = np.fft.irfft(X, len(x))
    return y / (np.abs(y).max() + 1e-9)


def vento(s, baixo, alto, forma):
    t = np.linspace(0, 1, int(s * T))
    return filtro(ruido.normal(size=len(t)), baixo, alto) * forma(t)


def baque(s=0.7, f0=110, f1=38):
    t = eixo(s)
    fase = 2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 18)) / T
    return np.sin(fase) * np.exp(-t * 7) + 0.35 * vento(s, 200, 3000, lambda u: np.exp(-u * 50))


def metal(s, fs, cai):
    t = eixo(s)
    return sum(np.sin(2 * np.pi * f * t + i) * np.exp(-t * cai * (1 + i * 0.35)) / (1 + i * 0.4) for i, f in enumerate(fs)) / 2


def main():
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    cenas = {c["id"]: c for c in d["cenas"]}
    fala = {}
    for f in d["frases"]:
        fala.setdefault(f["cena"], []).append(f["inicio"])
    som = np.zeros((int(d["cenas"][-1]["fim"] * T) + 1, 2))

    def por(x, quando, volume, lado=0.0):
        i = int(quando * T)
        x = x[: max(0, len(som) - i)]
        som[i:i + len(x), 0] += x * volume * (1 - max(0, lado))
        som[i:i + len(x), 1] += x * volume * (1 + min(0, lado))
    toque = fala["celular"][0] + 0.75
    por(metal(0.5, (880, 1320, 1760), 9), toque, 0.22)
    por(baque(0.4, 160, 60), toque, 0.3)
    fim = cenas["celular"]["fim"]
    por(vento(1.6, 150, 2600, lambda u: u ** 3), fim - 1.6, 0.32)
    # mergulho no vidro e a viagem
    entra, chega = fala["fibra"][0] + 2.0, fala["fibra"][3] + 2.75
    por(vento(1.8, 120, 3500, lambda u: u ** 2.5), entra - 1.8, 0.34)
    por(baque(1.2, 90, 30), entra, 0.6)
    dur = chega - entra
    por(vento(dur, 60, 700, lambda u: 0.55 + 0.45 * np.sin(u * dur * 2.1) ** 2), entra, 0.13, -0.3)
    por(vento(dur, 500, 5000, lambda u: 0.35 + 0.65 * np.sin(u * dur * 1.3 + 1) ** 2), entra, 0.05, 0.4)
    por(vento(0.9, 200, 6000, lambda u: u ** 2), chega - 0.9, 0.3)
    por(baque(1.0, 140, 35), chega, 0.7)
    t = eixo(cenas["fibra"]["fim"] - chega)
    por(np.sin(2 * np.pi * (60 * t + 45 * t ** 2)) * 0.5 + 0.3 * np.sign(np.sin(2 * np.pi * 120 * t)) * 0.3, chega, 0.12)
    # nó: a carta sai, a assinatura acende, a caneta risca, o carimbo bate
    n = fala["no"][1]
    por(vento(0.7, 300, 3000, lambda u: np.sin(np.pi * u) ** 2), cenas["no"]["inicio"] + 0.4, 0.13)
    por(metal(1.0, (1046, 1568, 2093), 5), n + 0.75, 0.12)
    por(vento(0.38, 1500, 7000, lambda u: np.sin(np.pi * u) * (0.6 + 0.4 * np.sin(u * 60))), n + 2.15, 0.09)
    por(baque(0.5, 190, 62), n + 2.15 + 14 / 24, 0.75)
    por(vento(1.2, 250, 4000, lambda u: u * np.exp(-3 * (u - 0.6) ** 2)), n + 3.7, 0.18)
    # rede: cada grupo de casas é uma nota
    r = cenas["rede"]
    for k in range(12):
        nota = 392 * 2 ** ([0, 3, 5, 7, 10, 12, 15, 17, 19, 22, 24, 27][k] / 12)
        por(metal(1.1, (nota, nota * 2.01), 5), r["inicio"] + (4 + (((r["fim"] - r["inicio"]) * 24 - 27) * k / 11)) / 24, 0.055, (-1) ** k * 0.5)
    # minerador: ventoinhas e rolos; depois a trava e as moedas
    m = cenas["minerador"]
    acha = m["fala_ate"] + 0.25
    s = m["fim"] - m["inicio"]
    por(vento(s, 90, 520, lambda u: np.minimum(1, u * 6) * np.minimum(1, (1 - u) * 8)), m["inicio"], 0.13)
    q = m["inicio"] + 1
    while q < acha:
        por(metal(0.03, (2300, 3100), 160), q, 0.045, float(ruido.uniform(-0.5, 0.5)))
        q += 0.055
    for k in range(10):
        por(baque(0.12, 420, 170), acha - (14 - 1.6 * k) / 24 if k < 9 else acha, 0.22)
    por(metal(1.8, (523, 659, 784, 1046, 1568), 2.6), acha + 0.08, 0.3)
    for k in range(26):
        por(metal(0.35, (ruido.uniform(2600, 4200), ruido.uniform(4500, 6500)), 16), acha + 0.65 + k * 0.045 + ruido.uniform(0, 0.05), 0.05, float(ruido.uniform(-0.6, 0.6)))
    # corrente: porta, volante, elos, alarme e a quebra
    c = fala["corrente"]
    tranca, mexe, quebra = c[0] + 1.2, c[1] + 0.7, c[1] + 2.1
    por(baque(0.8, 130, 42), tranca, 0.8)
    por(metal(0.6, (310, 517, 890, 1400), 9), tranca, 0.2)
    for k in range(9):
        por(metal(0.05, (1700, 2600), 90), tranca + 0.06 + k * 0.085, 0.08)
    for k in range(6):
        por(metal(0.3, (900 + 70 * k, 1710, 2850), 18), tranca + (6 + 2 * k) / 24, 0.09)
    t = eixo(c and cenas["corrente"]["fim"] - mexe - 0.4)
    por(np.sin(2 * np.pi * 440 * t + 2.5 * np.sin(2 * np.pi * 2 * t)) * (np.sin(2 * np.pi * 2 * t) > 0) * np.exp(-t * 0.5), mexe + 0.4, 0.05)
    por(metal(0.9, (240, 611, 1130, 2210, 3300), 6), quebra, 0.45)
    por(vento(0.25, 1000, 9000, lambda u: np.exp(-u * 9)), quebra, 0.3)
    for k in range(9):
        por(metal(0.4, (ruido.uniform(700, 1300), ruido.uniform(1900, 3200)), 14), quebra + 0.42 + 0.11 * k + ruido.uniform(0, 0.06), 0.13 * 0.86 ** k, float(ruido.uniform(-0.5, 0.5)))
    # chegada e título
    for k, nota in enumerate((784, 1175, 1568)):
        por(metal(1.2, (nota, nota * 2), 4), cenas["final"]["inicio"] + 0.1 + 0.11 * k, 0.13)
    por(vento(1.8, 100, 2500, lambda u: u ** 3), fala["final"][3] - 1.8, 0.2)
    por(baque(2.4, 80, 32), fala["final"][3], 0.6)
    som_ = np.clip(som * 0.8, -1, 1)
    with wave.open(sys.argv[2], "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(T)
        w.writeframes((som_ * 32767).astype("<i2").tobytes())
    print(f"efeitos: {len(som) / T:.1f} s, pico {np.abs(som_).max():.2f}")


if __name__ == "__main__":
    main()
