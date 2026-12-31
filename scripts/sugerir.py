"""Já deixa prontos o título, a descrição, as palavras de busca e as capas de um vídeo. A pessoa só confere e muda o que quiser.

Os vídeos do repositório têm as ideias escritas em cenas/ideias/NOME.json. Nos outros, as ideias saem do que é falado no vídeo.
As capas são imagens do próprio vídeo. Tudo é feito neste computador, sem mandar nada para fora.
"""
import colorsys
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from collections import Counter
from pathlib import Path

import estudio
import saude
from acabados import com_destaque
from criar import Recusado

RAIZ = Path(__file__).resolve().parent.parent
FORMATO = {"deitado.mp4": "deitada", "em-pe.mp4": "em-pe", "origem.mp4": "igual"}
SUGERIDA = re.compile(r"sugestao-[12]\.jpg")
AVISO = "Vídeo educativo. Não é recomendação de investimento."
COMUNS = set("""agora ainda algum alguém alguma antes aquele aquela aqui assim cada coisa como depois dele dela deles dentro desse dessa deste desta dizer então entre
essa esse está estão estava existe fazer feito ficar fica gente hoje isso isto lugar mais mesmo mesma muito muita nada nele nela ninguém nossa nosso nunca onde outra outro
outros para pela pelo pode podem porque precisa pouco quando quanto quase quem qual quer sempre seja sem sobre também tanto tem todo toda todos todas tudo você vocês vai vamos""".split())


def cortar(texto, tamanho):
    """Corta numa palavra inteira."""
    if len(texto) <= tamanho:
        return texto
    return texto[:tamanho + 1].rsplit(" ", 1)[0][:tamanho].rstrip(" ,;:")


def capa_do_titulo(titulo):
    """Poucas palavras, para ler no celular: o fim da frase vai grande."""
    palavras = re.sub(r"[<>*]", "", titulo).split()
    if len(palavras) > 7:  # frase comprida: fica o último pedaço, que costuma ser a pergunta
        palavras = palavras[-4:]
    grande = []
    while palavras and len(" ".join([palavras[-1], *grande])) <= 14 and len(grande) < 2:
        grande.insert(0, palavras.pop())
    if not grande and palavras:
        grande = [palavras.pop()[:24]]
    return {"texto": cortar(" ".join(palavras), 30), "destaque": " ".join(grande)}


def do_texto(nome, texto):
    """Sem ideias escritas: usa as frases do próprio vídeo."""
    texto = " ".join(re.sub(r"[<>*]", "", texto).split())
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto) if len(f.split()) > 2]
    perguntas = [f for f in frases if f.endswith("?")]
    titulos = list(dict.fromkeys(cortar(f.rstrip("."), 90) for f in [*perguntas[:2], *frases[:2]]))[:3] or [cortar(nome, 90)]
    descricao = cortar(" ".join(frases[:3]), 600)
    if re.search(r"bitcoin|cripto|blockchain", texto, re.I):
        descricao += f"\n\n{AVISO}"
    achadas = Counter(p for p in re.findall(r"[^\W\d_]{5,}", texto.lower()) if p not in COMUNS)
    return {"titulos": titulos, "descricao": descricao.strip(), "tags": [p for p, _ in achadas.most_common(5)], "capas": [capa_do_titulo(t) for t in titulos[:2]]}


def ideias(cena, nome, texto):
    escritas = saude.ler(RAIZ / "cenas" / "ideias" / f"{cena}.json", None) if re.fullmatch(r"[\w-]+", cena or "", re.A) else None
    if isinstance(escritas, dict) and escritas.get("titulos"):
        return {"titulos": escritas["titulos"], "descricao": escritas.get("descricao", ""), "tags": escritas.get("tags", []),
                "capas": escritas.get("capas") or [capa_do_titulo(t) for t in escritas["titulos"][:2]], "de": "roteiro"}
    return {**do_texto(nome, texto), "de": "fala" if texto.strip() else "nome"}


# ---------- capas ----------

def nota(pontos):
    """Imagem com contraste e cor chama mais atenção do que uma escura ou lavada."""
    luz = [(3 * r + 6 * g + b) / 10 for r, g, b in pontos]
    media = sum(luz) / len(luz)
    contraste = (sum((x - media) ** 2 for x in luz) / len(luz)) ** 0.5
    cor = sum(colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[1] * max(r, g, b) / 255 for r, g, b in pontos) / len(pontos)
    return contraste * (0.4 + cor) * (0.3 if media < 25 or media > 235 else 1)


def momentos(ffmpeg, video):
    """Olha doze pontos do vídeo e devolve os segundos, do melhor para o pior."""
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(video)], stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    if not m:
        raise Recusado("Não consegui ler esse vídeo para fazer as capas.")
    dura, notas = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]), []
    for i in range(12):
        t = dura * (i + 0.5) / 12
        b = subprocess.run([ffmpeg, "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=48:48", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE, stdin=subprocess.DEVNULL).stdout
        if len(b) == 48 * 48 * 3:
            notas.append((nota(list(zip(b[::3], b[1::3], b[2::3]))), round(t, 2)))
    if not notas:
        raise Recusado("Não consegui tirar imagens desse vídeo.")
    return [t for _, t in sorted(notas, reverse=True)]


FAZENDO = threading.Lock()


def capas(pasta, video, pedidas, trocar=0):
    """Faz até duas capas em pasta/sugeridas, no formato do vídeo escolhido. Só tira duas imagens: não precisa esperar a fila."""
    if video not in FORMATO:
        raise Recusado("Escolha o vídeo da lista.")
    if not isinstance(pedidas, list) or not 1 <= len(pedidas) <= 2 or not all(isinstance(c, dict) for c in pedidas):
        raise Recusado("Dá para fazer até duas capas.")
    textos = [com_destaque(c) for c in pedidas]
    if not all(textos):
        raise Recusado("Escreva o texto das capas.")
    if isinstance(trocar, bool) or not isinstance(trocar, int) or not 0 <= trocar <= 1000:
        raise Recusado("Valor inválido.")
    if not FAZENDO.acquire(blocking=False):
        raise Recusado("Já estou fazendo capas. Espere um pouco.")
    nova = pasta / "sugeridas.nova"
    try:
        try:
            ffmpeg = Path(estudio.achar("ffmpeg", "FFMPEG", [], "No Windows: winget install Gyan.FFmpeg, e abra o painel de novo.")).as_posix()
        except estudio.Falha as erro:
            raise Recusado(str(erro)) from None
        origem = pasta / "origem.mp4"
        for _ in range(2):
            fixos = [c.get("quando") for c in pedidas]
            if trocar or not all(isinstance(q, (int, float)) and not isinstance(q, bool) and 0 <= q <= 36_000 for q in fixos):
                bons = momentos(ffmpeg, origem)
                fixos = [bons[(trocar * 2 + i) % len(bons)] for i in range(len(textos))]
            shutil.rmtree(nova, ignore_errors=True)
            nova.mkdir()
            saude.gravar(nova / "pedido.json", {"estilo": "folha", "capas": [{"texto": t, "quando": q} for t, q in zip(textos, fixos)]})
            r = subprocess.run([sys.executable, str(RAIZ / "scripts" / "acabar.py"), str(nova / "pedido.json"), str(origem), "-", str(nova), "--so-capas", FORMATO[video]],
                               stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1", "FFMPEG": ffmpeg}, timeout=80)
            feitas = sorted(nova.glob("capa-*.jpg"))
            if r.returncode or len(feitas) != len(textos):
                if fixos == [c.get("quando") for c in pedidas]:  # o vídeo é mais curto do que o previsto nas ideias
                    pedidas = [{**c, "quando": None} for c in pedidas]
                    continue
                print(f"[painel] capas: {(r.stderr or r.stdout)[-600:]}", flush=True)
                raise Recusado("Não consegui fazer as capas deste vídeo.")
            pronta = pasta / "sugeridas"
            shutil.rmtree(pronta, ignore_errors=True)
            pronta.mkdir()
            for i, f in enumerate(feitas, 1):
                f.replace(pronta / f"sugestao-{i}.jpg")
            return [f"sugestao-{i}.jpg" for i in range(1, len(feitas) + 1)]
    except subprocess.TimeoutExpired:
        raise Recusado("As capas demoraram demais. O notebook deve estar ocupado; tente daqui a pouco.") from None
    finally:
        shutil.rmtree(nova, ignore_errors=True)
        FAZENDO.release()
