"""Dá o acabamento num vídeo pronto: legenda que acende palavra por palavra, versão em pé e capas. Não renderiza a cena de novo.

Uso: python scripts/acabar.py ACABAMENTO.json video.mp4 palavras.json PASTA [--tempos tempos.json]
     python scripts/acabar.py ACABAMENTO.json video.mp4 - PASTA --so-capas deitada|em-pe|igual    só as capas, em segundos, sem precisar das palavras

Saem na PASTA: deitado.mp4 (1920x1080), em-pe.mp4 (1080x1920), capa-1.jpg (1280x720), capa-1-em-pe.jpg (1080x1920) e assim por diante.
O palavras.json vem do legendas.py. O ACABAMENTO.json tem (tudo opcional):
  "chamada": "Quem prova o *fiado*?"      título no alto do vídeo em pé; o que está entre *asteriscos* sai grande, em destaque
  "estilo": "folha"                        jeito do título e das capas: "folha" (papel de caderno rasgado) ou "letreiro" (letra de placa, com relevo)
  "foco": [["mentira", 0.5], ["mentira+0.8", 0.66]]   em cada instante, que parte da largura fica no centro do vídeo em pé
                                                   (0 esquerda, 1 direita). Entre um ponto e outro, desliza; repita o valor para ficar parado
  "capas": [{"texto": "E se arrancarem *a folha*?", "quando": "folha+0.8", "foco": 0.5, "lugar": "base", "lado": 0.7}]
                                           na capa deitada, "lugar" é "base" ou "topo", e "lado" vai de 0 (esquerda) a 1 (direita)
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
JANELA = 300  # no vídeo em pé, a imagem quadrada vai de 300 a 1380: sobra lugar para o título em cima e a legenda embaixo
# Título: letra, tamanho da linha comum e da linha em destaque, giro em graus, maior largura do texto.
ESTILOS = {"folha": ("Caveat Brush", 118, 215, 2, 850), "letreiro": ("Lilita One", 96, 205, 3, 920)}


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


# ---------- título ----------

def linhas_do_titulo(texto):
    """"E se arrancarem *a folha*?" -> [("E se arrancarem", False), ("a folha?", True)]. Sem asteriscos, tudo é destaque."""
    if "*" not in texto:
        return [(limpo(texto.strip()), True)]
    linhas = []
    for i, x in enumerate(texto.split("*")):
        x = limpo(x)
        ponto = re.match(r"[^\w\s]+", x)
        if linhas and linhas[-1][1] and not i % 2 and ponto:  # a pontuação colada fica com o destaque
            linhas[-1] = (linhas[-1][0] + ponto[0], True)
            x = x[ponto.end():]
        if x.strip():
            linhas.append((x.strip(), bool(i % 2)))
    return linhas


def titulo(estilo, texto, x, y, medir, entra=0, fim=9):
    """O título centrado em x, com a base em y. medir(texto, letra, tamanho) dá a largura. entra: segundos descendo do alto."""
    letra, comum, grande, giro, cabe = ESTILOS[estilo]
    partes = []
    for t, destaque in linhas_do_titulo(texto):
        t = t.upper() if destaque and estilo == "letreiro" else t
        corpo = grande if destaque else comum
        largura = medir(t, letra, corpo)
        aperto = min(1, cabe / largura)
        partes.append((t, destaque, corpo * aperto, largura * aperto))
    folga = 46 if estilo == "folha" else 20
    altura = sum(c * 0.8 for _, _, c, _ in partes) + folga
    saida = []

    def por(dx, dy, tags, conteudo):
        a, b = x + dx, y - altura + dy
        lugar = f"\\move({a:.0f},{b - 500:.0f},{a:.0f},{b:.0f},0,{entra * 1000:.0f})" if entra else f"\\pos({a:.0f},{b:.0f})"
        saida.append(fala("Titulo", 0, fim, f"{{{lugar}\\an5\\frz{giro}{tags}}}{conteudo}"))

    def forma(dx, dy, cor, desenho, mais=""):
        por(dx, dy, f"\\bord0\\shad0\\1c&H{cor}&{mais}\\p1", desenho)

    if estilo == "folha":
        w, h = max(p[3] for p in partes) + 130, altura
        dentes = max(8, round(w / 32))
        papel = f"m 0 0 l {w:.0f} 0 " + " ".join(f"l {w * (1 - i / dentes):.0f} {h - (18 if i % 2 else 0):.0f}" for i in range(dentes + 1))
        forma(9, h / 2 + 14, "000000", papel, "\\1a&H80&\\blur8")
        forma(0, h / 2, "DCF1FA", papel)
        for i in range(1, 4):
            forma(0, h * i / 4, "E0C8A8", f"m 0 0 l {w:.0f} 0 {w:.0f} 4 0 4")
    topo = 10
    for t, destaque, corpo, largura in partes:
        meio = topo + corpo * 0.4
        fonte = f"\\fn{letra}\\fs{corpo:.0f}"
        if estilo == "folha":
            if destaque:  # a passada do marca-texto, um pouco torta
                w, h = largura + 56, corpo * 0.44
                forma(0, meio + corpo * 0.07, "3CDCFF", f"m 0 {h * .12:.0f} l {w - 12:.0f} 0 l {w:.0f} {h * .9:.0f} l 8 {h:.0f}")
            por(0, meio, f"{fonte}\\bord0\\shad0\\1c&H{'2222D0' if destaque else '6B2A1E'}&", t)
        elif destaque:
            for k in range(18, 0, -1):  # camadas vermelhas empilhadas fazem o relevo
                por(k / 2, meio + k, f"{fonte}\\shad0\\bord12\\1c&H1E1EC8&\\3c&H1E1EC8&", t)
            por(0, meio, f"{fonte}\\shad0\\bord7\\1c&H2BC4FF&\\3c&HF2FAFF&", t)
        else:
            por(0, meio, f"{fonte}\\shad0\\bord10\\1c&HF2FAFF&\\3c&H241410&", t)
        topo += corpo * 0.8
    return saida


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


def medida(video):
    """Largura e altura do vídeo, ditas pelo próprio ffmpeg, já com o giro que o celular anota."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(video)], stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace").stderr
    m = re.search(r"Video:.*?\b(\d{2,5})x(\d{2,5})\b", r)
    if not m:
        sys.exit("[acabar] não consegui ler o vídeo")
    largura, altura = int(m[1]), int(m[2])
    return (altura, largura) if re.search(r"rotation of -?90", r) else (largura, altura)


def preencher(largura, altura):
    """A cena inteira, com ela mesma desfocada enchendo o que sobra. Serve para qualquer formato de vídeo."""
    return (f"split[a][b];[a]scale={largura // 10}:{altura // 10}:force_original_aspect_ratio=increase,crop={largura // 10}:{altura // 10},boxblur=8:2,eq=brightness=-0.16,scale={largura}:{altura},setsar=1[fundo];"
            f"[b]scale={largura}:{altura}:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1[cena];[fundo][cena]overlay=(W-w)/2:(H-h)/2")


def rodar(pasta, *args):
    # Roda dentro da pasta temporária: o filtro de legenda não aceita bem caminhos do Windows, com dois-pontos.
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *map(str, args)], cwd=pasta, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for a in ("acabamento", "video", "palavras", "pasta"):
        p.add_argument(a, type=Path)
    p.add_argument("--tempos", type=Path)
    p.add_argument("--so-capas", choices=("deitada", "em-pe", "igual"), help="faz só as capas, neste formato (igual: o do vídeo)")
    a = p.parse_args()
    ler = lambda c: json.loads(c.read_text(encoding="utf-8"))  # noqa: E731
    pedido, palavras, tempos = ler(a.acabamento), [] if a.so_capas else ler(a.palavras), ler(a.tempos) if a.tempos else {}
    if shutil.which(FFMPEG) is None:
        sys.exit("ffmpeg não encontrado. No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")
    video, destino = a.video.resolve(), a.pasta.resolve()
    destino.mkdir(parents=True, exist_ok=True)
    foco = [(segundo(t, tempos), float(x)) for t, x in pedido.get("foco", [])]
    estilo = pedido.get("estilo", "folha")
    if estilo not in ESTILOS:
        sys.exit(f"[acabar] estilo '{estilo}' não existe. Use: {', '.join(ESTILOS)}")
    capas = [(segundo(c["quando"], tempos), c) for c in pedido.get("capas", [])]
    fim = max((x["ate"] for x in palavras), default=0) + 3600
    largura, altura = medida(video)
    formatos = ("deitada", "em-pe") if not a.so_capas else ("em-pe" if altura > largura else "deitada",) if a.so_capas == "igual" else (a.so_capas,)

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for f in (RAIZ / "fontes").glob("*.ttf"):
            shutil.copy(f, t)

        def escrever(nome, *folha_):
            (t / nome).write_text(folha(*folha_), encoding="utf-8")
            return f"ass={nome}:fontsdir=."

        def medir(texto, letra, corpo):
            """Escreve o texto num fundo preto, e o próprio ffmpeg diz quanto ele ocupou."""
            # Mede com 40 de altura num fundo largo, para nunca quebrar a linha, e devolve na proporção.
            filtro = escrever("m.ass", 4000, 100, [("Titulo", 40, 0, 5, 0, 0)], [fala("Titulo", 0, 9, f"{{\\q2\\fn{letra}\\fs40\\bord0\\shad0}}{texto}")])
            r = subprocess.run([FFMPEG, "-hide_banner", "-f", "lavfi", "-i", "color=black:s=4000x100:r=1:d=1", "-vf", f"{filtro},bbox", "-f", "null", "-"],
                               cwd=t, check=True, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace").stderr
            m = re.search(r" w:(\d+)", r)
            return max(1, int(m[1]) if m else 1) * corpo / 40

        def gravar(filtro, nome):
            rodar(t, "-i", video, "-vf", filtro, "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                  "-c:a", "copy", "-movflags", "+faststart", destino / nome)
            print(f"[acabar] pronto: {destino / nome}")

        if not a.so_capas:
            finais(gravar, escrever, medir, palavras, pedido, estilo, foco, fim)

        vivo = "eq=saturation=1.18:contrast=1.06"
        for i, (quando, c) in enumerate(capas, 1):
            if "deitada" in formatos:
                ass = escrever("c.ass", 1280, 720, [SOLTO], titulo(estilo, c["texto"], 1280 * c.get("lado", 0.5), 690 if c.get("lugar", "base") == "base" else 330, medir))
                imagem = preencher(1280, 720) if altura > largura else "scale=1280:720:flags=lanczos,setsar=1"
                rodar(t, "-ss", quando, "-i", video, "-frames:v", 1, "-vf", f"setpts=0,{imagem},{vivo},{ass}", "-q:v", 2, destino / f"capa-{i}.jpg")
            if "em-pe" in formatos:
                ass = escrever("c.ass", 1080, 1920, [SOLTO], titulo(estilo, c["texto"], 540, JANELA + 1080 + 220, medir))
                imagem = preencher(1080, 1920) if altura > largura else em_pe([(0.0, c.get("foco", centro(foco, quando)))])
                rodar(t, "-ss", quando, "-i", video, "-frames:v", 1, "-vf", f"setpts=0,{imagem},{vivo},{ass}", "-q:v", 2, destino / f"capa-{i}-em-pe.jpg")
            print(f"[acabar] capa {i} pronta em {destino}")


SOLTO = ("Titulo", 100, 0, 5, 0, 0)


def finais(gravar, escrever, medir, palavras, pedido, estilo, foco, fim):
    """Os dois vídeos com legenda: deitado e em pé."""
    ass = escrever("d.ass", 1920, 1080, [("Legenda", 84, 9, 2, 160, 64)], legenda(palavras, 34))
    gravar(f"scale=1920:1080:flags=lanczos:force_original_aspect_ratio=decrease,pad=1920:1080:-1:-1,setsar=1,{ass}", "deitado.mp4")

    linhas = legenda(palavras, 25)
    if pedido.get("chamada"):
        linhas += titulo(estilo, pedido["chamada"], 540, JANELA + 50, medir, entra=0.35, fim=fim)
    # A legenda fica pendurada pelo alto (8), logo abaixo da imagem: os botões do YouTube cobrem o rodapé.
    ass = escrever("p.ass", 1080, 1920, [("Legenda", 98, 10, 8, 40, JANELA + 1080 + 26), SOLTO], linhas)
    gravar(f"{em_pe(foco)},{ass}", "em-pe.mp4")


if __name__ == "__main__":
    main()
