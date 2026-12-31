"""Ouve a narração pronta e marca quando cada palavra é dita, para a legenda acender junto com a voz.

Uso: python scripts/legendas.py cenas/episodios/01-caderno.json voz.wav palavras.json

Precisa de: pip install faster-whisper (baixa o modelo uma vez) e do ffmpeg. Roda no processador, sem placa de vídeo.
Use a voz limpa, sem trilha. A escrita vem do roteiro; onde a pessoa falou diferente, vale o que ela falou.
Leia o palavras.json antes de seguir: dá para corrigir uma palavra ou um tempo à mão. O acabar.py usa esse arquivo.
"""
import difflib
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

FFMPEG = os.environ.get("FFMPEG") or "ffmpeg"


def letras(t):
    return "".join(x for x in unicodedata.normalize("NFD", t.lower()) if x.isalnum())


def do_roteiro(roteiro):
    """As palavras do roteiro, sem as pausas [0.6]."""
    return [p for c in roteiro["cenas"] for p in re.sub(r"\[[\d.]+\]", " ", c["fala"]).split() if letras(p)]


def alinhar(escritas, ouvidas):
    """Junta a escrita do roteiro com os tempos do que foi ouvido. Devolve (palavras, avisos)."""
    saida, avisos = [], []
    casar = difflib.SequenceMatcher(None, [letras(p) for p in escritas], [letras(o["p"]) for o in ouvidas], autojunk=False)
    for tipo, a0, a1, b0, b1 in casar.get_opcodes():
        texto, som = escritas[a0:a1], ouvidas[b0:b1]
        dito = " ".join(o["p"] for o in som)
        if tipo == "equal":
            saida += [{**o, "p": p} for p, o in zip(texto, som)]
        elif tipo == "delete":
            avisos.append(f"está no roteiro, mas não foi ouvido: {' '.join(texto)}")
        elif tipo == "replace" and difflib.SequenceMatcher(None, letras("".join(texto)), letras(dito)).ratio() >= 0.6:
            # A mesma fala, escrita de outro jeito ("quem é" e "queme"): vale a escrita do roteiro, dividida pelo tamanho.
            t, fim, total = som[0]["t"], som[-1]["ate"], sum(map(len, texto))
            for i, p in enumerate(texto, 1):
                dura = (fim - t) if i == len(texto) else (fim - som[0]["t"]) * len(p) / total
                saida.append({"p": p, "t": round(t, 3), "ate": round(t + dura, 3)})
                t += dura
            if len(texto) == len(som):
                avisos.append(f"aos {som[0]['t']:.1f} s ouvi “{dito}”, e deixei como no roteiro: “{' '.join(texto)}”")
        else:
            if saida and not texto and som[0]["t"] - saida[-1]["ate"] < 0.25 and re.search(r"[.!?]$", som[-1]["p"]):
                saida[-1]["p"] = saida[-1]["p"].rstrip(".!?")  # a frase continuou: o ponto fica só no fim novo
            saida += som
            avisos.append(f"aos {som[0]['t']:.1f} s foi ouvido “{dito}”" + (f", e o roteiro diz “{' '.join(texto)}”" if texto else ", fora do roteiro"))
    return saida, avisos


def ouvir(voz):
    import numpy as np
    from faster_whisper import WhisperModel
    som = subprocess.run([FFMPEG, "-v", "error", "-i", str(voz), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], check=True, stdout=subprocess.PIPE).stdout
    som = np.frombuffer(som, np.float32)
    fim = len(som) / 16000
    # Sem um respiro de silêncio no fim, o reconhecedor engole as últimas palavras. O que ele "ouvir" no respiro não vale.
    trechos, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(
        np.concatenate([som, np.zeros(3 * 16000, np.float32)]), language="pt", word_timestamps=True, beam_size=5)
    return [{"p": w.word.strip(), "t": round(float(w.start), 3), "ate": round(min(float(w.end), fim), 3)}
            for x in trechos for w in x.words if letras(w.word) and w.start < fim and w.end > w.start]


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    roteiro = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    palavras, avisos = alinhar(do_roteiro(roteiro), ouvir(sys.argv[2]))
    if not palavras:
        sys.exit("[legendas] nenhuma palavra ouvida. O arquivo é mesmo o da voz?")
    Path(sys.argv[3]).write_text("[\n" + ",\n".join(" " + json.dumps(p, ensure_ascii=False) for p in palavras) + "\n]\n", encoding="utf-8")
    for a in avisos:
        print(f"[legendas] confira: {a}")
    print(f"[legendas] {len(palavras)} palavras em {sys.argv[3]}")


if __name__ == "__main__":
    main()
