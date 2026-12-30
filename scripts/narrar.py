"""Grava a narração de um roteiro em português. Sai voz.wav e tempos.json: as imagens seguem a fala, não o contrário.

Uso: python scripts/narrar.py cenas/bitcoin-roteiro.json SAIDA [--voz NOME] [--modelo PASTA] [--gravadas PASTA]

Três caminhos:
  1. Vozes feitas no próprio PC, sem internet, que podem ir em vídeo comercial. --modelo aponta para a pasta dos arquivos:
     grave (padrão), media, leve, clara: Supertonic 3 (OpenRAIL-M: é obrigatório avisar que a voz é gerada por máquina).
       pip install sherpa-onnx soundfile ; arquivo sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2, já aberto, de
       https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models
     alex, santa, dora: Kokoro-82M (Apache 2.0).
       pip install kokoro-onnx soundfile ; arquivos kokoro-v1.0.onnx e voices-v1.0.bin, de
       https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0
  2. Vozes neurais da Microsoft: antonio, francisca, thalita (precisa de internet e de: pip install edge-tts).
  3. Voz de gente: --gravadas aponta para uma pasta com um áudio por cena, com o nome da cena (celular.m4a, bits.wav...).

Com --conferir (pip install faster-whisper), cada frase das vozes Supertonic é gravada várias vezes e fica a que um
programa de reconhecimento de fala entendeu melhor. Ele baixa o modelo uma vez, do Hugging Face.

No roteiro, "pronuncia" troca a escrita de uma palavra só na hora de falar, e [0.6] dentro da fala é uma pausa de 0,6 segundo, e "respiro" é o silêncio entre duas frases.

A voz é uma só do começo ao fim. Se uma cena falha, para tudo: nunca troca de voz no meio nem usa outra sem avisar.
O serviço das vozes da Microsoft não tem licença clara para vídeo comercial; leia o README antes de publicar.
"""
import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

TAXA, ENTRADA, FINAL = 48000, 1.2, 2.5  # segundos de respiro no começo e no fim
MICROSOFT = {"antonio": "pt-BR-AntonioNeural", "francisca": "pt-BR-FranciscaNeural", "thalita": "pt-BR-ThalitaMultilingualNeural"}
KOKORO = {"alex": "pm_alex", "santa": "pm_santa", "dora": "pf_dora"}
SUPERTONIC = {"grave": (6, 1.0), "media": (8, 1.0), "leve": (5, 1.0), "clara": (2, 1.15)}  # número da voz e ritmo dela


def em_pcm(arquivo):
    """Qualquer áudio vira 48 kHz, mono, 16 bits, sem silêncio sobrando nas pontas."""
    corta = "silenceremove=start_periods=1:start_threshold=-50dB"
    r = subprocess.run([os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-i", str(arquivo), "-af",
                        f"{corta},areverse,{corta},areverse", "-ar", str(TAXA), "-ac", "1", "-f", "s16le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        sys.exit(f"não consegui ler o áudio {arquivo}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def em_partes(cenas, respiro, pronuncia):
    """Cada frase vira um áudio, para o silêncio entre elas ser escolha do roteiro e não da voz."""
    partes = []
    for c in cenas:
        pausa, pedacos = 0, re.split(r"\[([\d.]+)\]", c["fala"])
        for i, pedaco in enumerate(pedacos):
            if i % 2:
                pausa = float(pedaco)
                continue
            for frase in re.split(r"(?<=[.?!])\s+", pedaco.strip()):
                if frase:
                    dita = re.sub(r"\w+", lambda m: pronuncia.get(m[0].lower(), m[0]), frase)
                    partes.append({"id": f"{c['id']}-{len(partes)}", "cena": c["id"], "texto": frase, "fala": dita, "antes": pausa})
                    pausa = respiro
    return partes


def microsoft(cenas, voz, ritmo, pasta):
    try:
        import edge_tts
    except ImportError:
        sys.exit("falta a biblioteca: pip install edge-tts")

    async def falar():
        for c in cenas:
            for tentativa in range(4):
                try:
                    await edge_tts.Communicate(c["fala"], voz, rate=f"{round((ritmo - 1) * 100):+d}%",
                                              proxy=os.environ.get("HTTPS_PROXY")).save(str(pasta / f"{c['id']}.mp3"))
                    break
                except Exception as erro:
                    if tentativa == 3:
                        sys.exit(f"a voz {voz} não respondeu ({erro}). Confira a internet ou use --voz alex, que roda no PC.")
                    await asyncio.sleep(2 ** tentativa)
    asyncio.run(falar())
    return {c["id"]: pasta / f"{c['id']}.mp3" for c in cenas}


def ouvinte():
    """Devolve uma função que diz quanto do texto foi entendido, de 0 a 1."""
    import difflib
    import unicodedata

    import numpy as np
    from faster_whisper import WhisperModel
    modelo = WhisperModel("small", device="cpu", compute_type="int8")

    def letras(t):
        return "".join(x for x in unicodedata.normalize("NFD", t.lower()) if x.isalnum())

    def nota(arquivo, texto):
        r = subprocess.run([os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-i", str(arquivo), "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], capture_output=True)
        ouvido = " ".join(x.text for x in modelo.transcribe(np.frombuffer(r.stdout, np.float32), language="pt", beam_size=3)[0]).strip()
        return difflib.SequenceMatcher(None, letras(ouvido), letras(texto)).ratio(), ouvido
    return nota


def supertonic(cenas, voz, ritmo, pasta, modelo, conferir=False, memoria=None):
    try:
        import sherpa_onnx
        import soundfile
    except ImportError:
        sys.exit("faltam as bibliotecas: pip install sherpa-onnx soundfile")
    nomes = {"duration_predictor": "duration_predictor.int8.onnx", "text_encoder": "text_encoder.int8.onnx",
             "vector_estimator": "vector_estimator.int8.onnx", "vocoder": "vocoder.int8.onnx", "tts_json": "tts.json",
             "unicode_indexer": "unicode_indexer.bin", "voice_style": "voice.bin"}
    arquivos = {k: Path(modelo or ".") / n for k, n in nomes.items()}
    faltam = [a.name for a in arquivos.values() if not a.is_file()]
    if faltam:
        sys.exit(f"não achei {', '.join(faltam)}; aponte a pasta do Supertonic com --modelo")
    motor = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
        supertonic=sherpa_onnx.OfflineTtsSupertonicModelConfig(**{k: str(a) for k, a in arquivos.items()}), num_threads=4)))
    nota = ouvinte() if conferir else None
    prontas = {c["id"]: memoria / (hashlib.sha256(f"{voz}|{ritmo}|{conferir}|{c['fala']}".encode()).hexdigest()[:16] + ".wav") for c in cenas}
    memoria.mkdir(parents=True, exist_ok=True)
    for c in cenas:
        if prontas[c["id"]].is_file():  # mudou uma frase? só ela é gravada de novo
            continue
        melhor = -1
        for passos in (12, 16, 20, 24, 10, 14) if nota else (12,):
            g = sherpa_onnx.GenerationConfig()
            g.sid, g.num_steps, g.speed, g.extra["lang"] = voz[0], passos, ritmo * voz[1], "pt"
            som = motor.generate(c["fala"], g)
            tomada = pasta / "tomada.wav"
            soundfile.write(tomada, som.samples, som.sample_rate)
            valor, ouvido = nota(tomada, c["texto"]) if nota else (0, "")
            if valor > melhor:
                melhor, entendido = valor, ouvido
                tomada.replace(pasta / f"{c['id']}.wav")
            if melhor > 0.97:
                break
        (pasta / f"{c['id']}.wav").replace(prontas[c["id"]])
        if nota:
            print(f"{melhor:.2f} {c['texto']} => {entendido}", flush=True)
    return prontas


def kokoro(cenas, voz, ritmo, pasta, modelo):
    try:
        import soundfile
        from kokoro_onnx import Kokoro
    except ImportError:
        sys.exit("faltam as bibliotecas: pip install kokoro-onnx soundfile")
    arquivos = [Path(modelo or ".") / n for n in ("kokoro-v1.0.onnx", "voices-v1.0.bin")]
    if not all(a.is_file() for a in arquivos):
        sys.exit(f"não achei {arquivos[0].name} e {arquivos[1].name}; aponte a pasta com --modelo")
    motor = Kokoro(*map(str, arquivos))
    for c in cenas:
        som, taxa = motor.create(c["fala"], voice=voz, speed=ritmo, lang="pt-br")
        soundfile.write(pasta / f"{c['id']}.wav", som, taxa)
    return {c["id"]: pasta / f"{c['id']}.wav" for c in cenas}


def gravadas(cenas, origem):
    achadas = {c["id"]: next((a for a in sorted(Path(origem).glob(f"{c['id']}.*")) if a.suffix.lower() != ".txt"), None) for c in cenas}
    faltam = [i for i, a in achadas.items() if not a]
    if faltam:
        sys.exit("faltam gravações para: " + ", ".join(faltam))
    return achadas


def main():
    p = argparse.ArgumentParser()
    p.add_argument("roteiro")
    p.add_argument("saida")
    p.add_argument("--voz", choices=[*SUPERTONIC, *KOKORO, *MICROSOFT], help="padrão: a do roteiro, ou grave")
    p.add_argument("--modelo", help="pasta com os arquivos da voz")
    p.add_argument("--gravadas", help="pasta com a sua voz gravada, um arquivo por cena")
    p.add_argument("--conferir", action="store_true", help="grava várias vezes e fica com a mais bem pronunciada")
    a = p.parse_args()
    roteiro = json.loads(Path(a.roteiro).read_text(encoding="utf-8"))
    cenas, ritmo = roteiro["cenas"], roteiro.get("velocidade", 1)
    voz = a.voz or roteiro.get("voz", "grave")
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    partes = [{**c, "texto": c["fala"], "cena": c["id"], "antes": 0} for c in cenas] if a.gravadas else em_partes(cenas, roteiro.get("respiro", 0.4), roteiro.get("pronuncia", {}))
    with tempfile.TemporaryDirectory() as t:
        if a.gravadas:
            audios, voz = gravadas(cenas, a.gravadas), "gravada"
        elif voz in MICROSOFT:
            audios = microsoft(partes, MICROSOFT[voz], ritmo, Path(t))
        elif voz in SUPERTONIC:
            audios = supertonic(partes, SUPERTONIC[voz], ritmo, Path(t), a.modelo, a.conferir, saida / "frases")
        else:
            audios = kokoro(partes, KOKORO[voz], ritmo, Path(t), a.modelo)
        # A conta é em amostras, não em segundos arredondados: a sincronia não escorrega.
        silencio = lambda s: bytes(2 * round(s * TAXA))
        trilha, tempos, frases = bytearray(silencio(ENTRADA)), [], []
        for c in cenas:
            inicio = len(trilha) / 2 / TAXA
            for parte in (x for x in partes if x["cena"] == c["id"]):
                antes = 0 if len(trilha) / 2 / TAXA == inicio else parte["antes"]
                trilha += silencio(antes)
                frases.append({"cena": c["id"], "inicio": round(len(trilha) / 2 / TAXA, 3), "fala": parte["texto"]})
                trilha += em_pcm(audios[parte["id"]])
            tempos.append({"id": c["id"], "inicio": round(inicio, 3), "fala_ate": round(len(trilha) / 2 / TAXA, 3)})
            trilha += silencio(c.get("depois", roteiro.get("pausa", 0.7)))
        trilha += silencio(FINAL)
    for t, depois in zip(tempos, [*tempos[1:], None]):
        t["fim"] = depois["inicio"] if depois else round(len(trilha) / 2 / TAXA, 3)
    tempos[0]["inicio"] = 0
    with wave.open(str(saida / "voz.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(TAXA)
        w.writeframes(bytes(trilha))
    (saida / "tempos.json").write_text(json.dumps({"cenas": tempos, "frases": frases}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"voz {voz}: {tempos[-1]['fim']:.1f} s de narração")


if __name__ == "__main__":
    main()
