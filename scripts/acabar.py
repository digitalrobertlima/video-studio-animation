"""Dá o acabamento num vídeo pronto: legenda que acende palavra por palavra, versão em pé e capas. Não renderiza a cena de novo.

Uso: python scripts/acabar.py ACABAMENTO.json video.mp4 palavras.json PASTA [--tempos tempos.json]

Saem na PASTA: deitado.mp4 (1920x1080), em-pe.mp4 (1080x1920), capa-1.jpg (1280x720), capa-1-em-pe.jpg (1080x1920) e assim por diante.
O palavras.json vem do legendas.py. O ACABAMENTO.json tem (tudo opcional):
  "chamada": "Quem prova o *fiado*?"      frase fixa no alto do vídeo em pé; *asteriscos* pintam de amarelo
  "foco": [["mentira", 0.5], ["mentira+0.8", 0.66]]   em cada instante, que parte da largura fica no centro do vídeo em pé
                                                   (0 esquerda, 1 direita). Entre um ponto e outro, desliza; repita o valor para ficar parado
  "capas": [{"texto": "E se arrancarem *a folha*?", "quando": "folha+0.8", "foco": 0.5, "lugar": "base"}]   "lugar": "base" ou "topo"
Um tempo é um número em segundos ou uma marca do tempos.json, como "folha" ou "folha+0.8".
Só precisa do ffmpeg, com qualquer placa de vídeo.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FFMPEG = os.environ.get("FFMPEG") or "ffmpeg"
AMARELO, BRANCO = r"\1c&H2BD4FF&", r"\1c&HFFFFFF&"  # o ASS escreve a cor ao contrário: azul, verde, vermelho
JANELA = 250  # no vídeo em pé, a imagem quadrada vai de 250 a 1330: sobra lugar para a chamada em cima e a legenda embaixo


# ---------- legenda ----------

def blocos(palavras, letras):
    """Divide a fala em pedaços curtos: quebra na pontuação, na pausa e quando passa do tamanho."""
    saida, atual = [], []
    for p, depois in zip(palavras, [*palavras[1:], None]):
        atual.append(p)
        texto = " ".join(x["p"] for x in atual)
        if (depois is None or re.search(r"[.!?;:]$", p["p"]) or (p["p"].endswith(",") and len(atual) > 1)
                or depois["t"] - p["ate"] > 0.6 or len(texto) + 1 + len(depois["p"]) > letras):
            saida.append(atual)
            atual = []
    # Palavra que sobrou sozinha no fim da frase puxa a anterior para perto.
    for antes, b in zip(saida, saida[1:]):
        if len(b) == 1 and len(antes) > 2 and not re.search(r"[.!?;:,]$", antes[-1]["p"]) and b[0]["t"] - antes[-1]["ate"] <= 0.6 \
                and len(antes[-1]["p"]) + 1 + len(b[0]["p"]) <= letras:
            b.insert(0, antes.pop())
    return saida


def relogio(s):
    c = max(0, round(s * 100))
    return f"{c // 360000}:{c // 6000 % 60:02d}:{c // 100 % 60:02d}.{c % 100:02d}"


def limpo(t):
    return t.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def pintado(t):
    """*isto* fica amarelo."""
    return "".join(f"{{{AMARELO}}}{limpo(x)}{{{BRANCO}}}" if i % 2 else limpo(x) for i, x in enumerate(t.split("*")))


def folha(largura, altura, estilos, linhas):
    """Um arquivo de legenda ASS. estilos: (nome, tamanho, contorno, alinhamento, margem lateral, margem vertical)."""
    return "\n".join([
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {largura}", f"PlayResY: {altura}", "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
        "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        *(f"Style: {n},Nunito Black,{t},&H00FFFFFF,&H00FFFFFF,&H00241410,&H90000000,0,0,0,0,100,100,0,0,1,{c},{c // 3},{al},{lado},{lado},{v},1"
          for n, t, c, al, lado, v in estilos),
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text", *linhas, ""])


def fala(estilo, a, b, texto):
    return f"Dialogue: 0,{relogio(a)},{relogio(b)},{estilo},,0,0,0,,{texto}"


def legenda(palavras, letras):
    """Um evento por palavra: o pedaço inteiro na tela, com a palavra dita agora em amarelo."""
    linhas, pedacos = [], blocos(palavras, letras)
    for b, depois in zip(pedacos, [*pedacos[1:], None]):
        fim = min(b[-1]["ate"] + 0.5, depois[0]["t"]) if depois else b[-1]["ate"] + 0.5
        for i, p in enumerate(b):
            ate = b[i + 1]["t"] if i + 1 < len(b) else max(fim, p["t"] + 0.05)
            if relogio(ate) == relogio(p["t"]):
                continue
            entra = r"{\fscx86\fscy86\t(0,130,\fscx100\fscy100)}" if i == 0 else ""
            linhas.append(fala("Legenda", p["t"], ate, entra + " ".join(
                f"{{{AMARELO}}}{limpo(x['p'])}{{{BRANCO}}}" if x is p else limpo(x["p"]) for x in b)))
    return linhas


# ---------- imagem ----------

def segundo(valor, tempos):
    if isinstance(valor, (int, float)):
        return float(valor)
    m = re.fullmatch(r"([^\d+-][^+-]*)([+-][\d.]+)?", valor.strip())
    if valor.strip() == "inicio":
        return 0.0
    if not m or m[1] not in tempos:
        sys.exit(f"[acabar] não achei a marca '{valor}'. Passe --tempos. Marcas: {', '.join(tempos) or 'nenhuma'}")
    return max(0.0, tempos[m[1]] + float(m[2] or 0))


def expressao(foco):
    """[(segundo, 0 a 1)] -> a conta que o ffmpeg faz em cada quadro para saber onde cortar."""
    foco = sorted(foco) or [(0.0, 0.5)]
    conta = f"{foco[-1][1]:.4f}"
    for (t0, x0), (t1, x1) in reversed(list(zip(foco, foco[1:]))):
        conta = f"if(lt(t,{t1:.3f}),{x0:.4f}+{x1 - x0:.4f}*max(t-{t0:.3f},0)/{max(t1 - t0, 0.001):.3f},{conta})"
    return f"clip(iw*({conta})-ih/2,0,iw-ih)"


def centro(foco, t):
    """A mesma conta, para um instante só: serve para a capa."""
    foco = sorted(foco) or [(0.0, 0.5)]
    for (t0, x0), (t1, x1) in zip(foco, foco[1:]):
        if t < t1:
            return x0 + (x1 - x0) * max(t - t0, 0) / max(t1 - t0, 0.001)
    return foco[-1][1]


def em_pe(foco):
    """Quadrado nítido no meio e a mesma cena, desfocada e mais escura, enchendo o resto da tela."""
    return (f"split[a][b];[a]crop=ih*9/16:ih,scale=108:192,boxblur=8:2,eq=brightness=-0.16:saturation=1.1,scale=1080:1920,setsar=1[fundo];"
            f"[b]crop=ih:ih:'{expressao(foco)}':0,scale=1080:1080:flags=lanczos,setsar=1[cena];[fundo][cena]overlay=0:{JANELA}")


def rodar(pasta, *args):
    # Roda dentro da pasta temporária: o filtro de legenda não aceita bem caminhos do Windows, com dois-pontos.
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *map(str, args)], cwd=pasta, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ("acabamento", "video", "palavras", "pasta"):
        p.add_argument(a, type=Path)
    p.add_argument("--tempos", type=Path)
    a = p.parse_args()
    ler = lambda c: json.loads(c.read_text(encoding="utf-8"))  # noqa: E731
    pedido, palavras, tempos = ler(a.acabamento), ler(a.palavras), ler(a.tempos) if a.tempos else {}
    if shutil.which(FFMPEG) is None:
        sys.exit("ffmpeg não encontrado. No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")
    video, destino = a.video.resolve(), a.pasta.resolve()
    destino.mkdir(parents=True, exist_ok=True)
    foco = [(segundo(t, tempos), float(x)) for t, x in pedido.get("foco", [])]
    capas = [(segundo(c["quando"], tempos), c) for c in pedido.get("capas", [])]
    fim = max(x["ate"] for x in palavras) + 3600

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        shutil.copy(RAIZ / "fontes" / "Nunito-Black.ttf", t)

        def escrever(nome, *folha_):
            (t / nome).write_text(folha(*folha_), encoding="utf-8")
            return f"ass={nome}:fontsdir=."

        def gravar(filtro, nome):
            rodar(t, "-i", video, "-vf", filtro, "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                  "-c:a", "copy", "-movflags", "+faststart", destino / nome)
            print(f"[acabar] pronto: {destino / nome}")

        ass = escrever("d.ass", 1920, 1080, [("Legenda", 84, 9, 2, 160, 64)], legenda(palavras, 34))
        gravar(f"scale=1920:1080:flags=lanczos:force_original_aspect_ratio=decrease,pad=1920:1080:-1:-1,setsar=1,{ass}", "deitado.mp4")

        linhas = legenda(palavras, 30)
        if pedido.get("chamada"):
            linhas.insert(0, fala("Chamada", 0, fim, pintado(pedido["chamada"])))
        # A legenda fica pendurada pelo alto (8), logo abaixo da imagem: os botões do YouTube cobrem o rodapé.
        ass = escrever("p.ass", 1080, 1920, [("Legenda", 98, 10, 8, 70, JANELA + 1080 + 26), ("Chamada", 88, 9, 2, 60, 1920 - JANELA + 24)], linhas)
        gravar(f"{em_pe(foco)},{ass}", "em-pe.mp4")

        for i, (quando, c) in enumerate(capas, 1):
            texto, base = pintado(c["texto"]), c.get("lugar", "base") == "base"
            ass = escrever("c.ass", 1280, 720, [("Capa", 122, 14, 2 if base else 8, 50, 26)], [fala("Capa", 0, 9, texto)])
            vivo = "eq=saturation=1.18:contrast=1.06"
            rodar(t, "-ss", quando, "-i", video, "-frames:v", 1, "-vf", f"setpts=0,scale=1280:720:flags=lanczos,setsar=1,{vivo},{ass}", "-q:v", 2, destino / f"capa-{i}.jpg")
            ass = escrever("c.ass", 1080, 1920, [("Capa", 150, 16, 8, 50, JANELA + 1080 - 60)], [fala("Capa", 0, 9, texto)])
            rodar(t, "-ss", quando, "-i", video, "-frames:v", 1, "-vf", f"setpts=0,{em_pe([(0.0, c.get("foco", centro(foco, quando)))])},{vivo},{ass}", "-q:v", 2, destino / f"capa-{i}-em-pe.jpg")
            print(f"[acabar] pronto: {destino / f'capa-{i}.jpg'} e a versão em pé")


if __name__ == "__main__":
    main()
