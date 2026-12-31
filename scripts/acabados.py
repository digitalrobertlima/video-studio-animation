"""Os vídeos que ganham legenda, versão em pé e capas pelo celular. Aqui fica só a guarda dos arquivos e a conferência do que chega.

Cada um tem uma pasta em estudio-video/acabados, fora do repositório: a voz e as palavras de uma pessoa não podem ir para lugar público.
"""
import json
import math
import re
import secrets
import shutil
import time
from pathlib import Path

import saude
from criar import Recusado

ESTILOS = ("folha", "letreiro")
LUGARES = {"esquerda": 0.3, "meio": 0.5, "direita": 0.7}
LADOS = {"esquerda": 0.27, "meio": 0.5, "direita": 0.74}
MAIOR = {"video": 2 * 10**9, "voz": 300 * 10**6}
SAIDAS = re.compile(r"(deitado|em-pe)\.mp4|capa-[12](-em-pe)?\.jpg")
RAIZ = Path(__file__).resolve().parent.parent


def frase(texto, tamanho):
    """Uma linha, sem os sinais que o acabar.py usa para marcar destaque."""
    if not isinstance(texto, str):
        return ""
    limpa = " ".join("".join(c if c.isprintable() else " " for c in texto).replace("*", "").split())
    if len(limpa) > tamanho:
        raise Recusado(f"Cada texto do título pode ter até {tamanho} letras.")
    return limpa


def com_destaque(d):
    comum, destaque = frase(d.get("texto"), 40), frase(d.get("destaque"), 24)
    return " ".join(p for p in (comum, f"*{destaque}*" if destaque else "") if p)


def roteiro_pronto(cena):
    """O texto do episódio, quando o repositório já tem. Serve para a pessoa não digitar de novo."""
    if not re.fullmatch(r"[\w-]+", cena or "", re.A):
        return ""
    for arquivo in (RAIZ / "cenas" / "episodios" / f"{cena}.json", *([RAIZ / "cenas" / "bitcoin-roteiro.json"] if cena == "filme" else [])):
        d = saude.ler(arquivo, None)
        if isinstance(d, dict) and d.get("cenas"):
            return "\n".join(re.sub(r"\s*\[[\d.]+\]\s*", " ", c["fala"]).strip() for c in d["cenas"])
    return ""


class Acabados:
    def __init__(self, pasta):
        self.raiz = pasta / "acabados"

    def pasta(self, qual):
        if not isinstance(qual, str) or not re.fullmatch(r"[0-9a-f]{8}", qual) or not (self.raiz / qual / "ficha.json").is_file():
            raise Recusado("Esse acabamento não existe mais.")
        return self.raiz / qual

    def anotar(self, qual, **novos):
        ficha = self.pasta(qual) / "ficha.json"
        saude.gravar(ficha, {**saude.ler(ficha, {}), **novos})

    def novo(self, nome, cena=""):
        qual = secrets.token_hex(4)
        (self.raiz / qual).mkdir(parents=True)
        saude.gravar(self.raiz / qual / "ficha.json", {"nome": nome, "cena": cena, "estado": "comeco", "quando": time.time()})
        return qual

    def do_painel(self, video, nome, cena):
        qual = self.novo(nome, cena)
        shutil.copyfile(video, self.raiz / qual / "origem.mp4")  # cópia: dá para apagar o vídeo de origem sem perder este
        return qual

    def receber(self, tipo, qual, nome, tamanho, ler):
        """Guarda um arquivo que vem do celular, em pedaços, e só dá o nome final quando chega inteiro."""
        if tipo not in MAIOR or not 0 < tamanho <= MAIOR[tipo]:
            raise Recusado("Esse arquivo é grande demais." if tipo in MAIOR else "Não conheço esse tipo de arquivo.")
        self.raiz.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.raiz).free < tamanho + 2 * 10**9:
            raise Recusado("Falta espaço no notebook. Libere na tela PCs.")
        if tipo == "video":
            nome = re.sub(r"\.\w{2,4}$", "", nome).replace("-", " ").replace("_", " ")
            qual = self.novo("".join(c for c in nome if c.isprintable()).strip()[:60] or "Vídeo enviado")
        pasta = self.pasta(qual)
        parte, falta = pasta / f"{tipo}.parte", tamanho
        try:
            with open(parte, "wb") as f:
                while falta:
                    pedaco = ler(min(falta, 1 << 20))
                    if not pedaco:
                        raise Recusado("O envio parou no meio. Tente de novo.")
                    f.write(pedaco)
                    falta -= len(pedaco)
            parte.replace(pasta / ("origem.mp4" if tipo == "video" else "voz"))
        except BaseException:
            parte.unlink(missing_ok=True)
            if tipo == "video":
                shutil.rmtree(pasta, ignore_errors=True)
            raise
        return qual

    def preparar_escuta(self, qual, roteiro):
        if not isinstance(roteiro, str) or len(roteiro) > 60_000:
            raise Recusado("O roteiro é grande demais.")
        pasta = self.pasta(qual)
        if not (pasta / "origem.mp4").is_file():
            raise Recusado("Falta o vídeo. Envie de novo.")
        saude.gravar(pasta / "roteiro.json", {"cenas": [{"fala": f.strip()} for f in roteiro.splitlines() if f.strip()]})

    def corrigir(self, qual, textos):
        """Só o texto muda; o tempo de cada palavra fica. Palavra apagada sai da legenda."""
        pasta = self.pasta(qual)
        palavras = saude.ler(pasta / "palavras.json", [])
        if not isinstance(textos, list) or len(textos) != len(palavras) or not all(isinstance(t, str) and len(t) <= 60 for t in textos):
            raise Recusado("As palavras mudaram desde que você abriu. Volte e abra de novo.")
        novas = [{**p, "p": " ".join(t.split())} for p, t in zip(palavras, textos) if t.strip()]
        if not novas:
            raise Recusado("Precisa sobrar pelo menos uma palavra.")
        saude.gravar(pasta / "palavras.json", novas)
        self.anotar(qual, estado="titulo")

    def preparar_final(self, qual, d):
        pasta = self.pasta(qual)
        if not (pasta / "palavras.json").is_file():
            raise Recusado("Falta conferir as palavras antes.")
        if d.get("estilo") not in ESTILOS or not isinstance(d.get("foco"), str) or d["foco"] not in LUGARES:
            raise Recusado("Escolha o estilo e o lugar da imagem.")
        capas = d.get("capas", [])
        if not isinstance(capas, list) or len(capas) > 2 or not all(isinstance(c, dict) for c in capas):
            raise Recusado("Dá para fazer até duas capas.")
        prontas = []
        for c in capas:
            texto, quando = com_destaque(c), c.get("quando")
            if not texto:
                raise Recusado("Escreva o texto da capa, ou tire a capa.")
            if isinstance(quando, bool) or not isinstance(quando, (int, float)) or not math.isfinite(quando) or not 0 <= quando <= 36_000:
                raise Recusado("Escolha o momento da capa no vídeo.")
            if not isinstance(c.get("lado"), str) or c["lado"] not in LADOS:
                raise Recusado("Escolha o lado do texto da capa.")
            prontas.append({"texto": texto, "quando": round(quando, 2), "lado": LADOS[c["lado"]]})
        saude.gravar(pasta / "acabamento.json", {"chamada": com_destaque(d), "estilo": d["estilo"], "foco": [[0, LUGARES[d["foco"]]]], "capas": prontas})

    def apagar(self, qual):
        shutil.rmtree(self.pasta(qual))

    def ficha(self, qual):
        pasta = self.pasta(qual)
        f = saude.ler(pasta / "ficha.json", {})
        prontos = sorted(a.name for a in (pasta / "pronto").glob("*") if SAIDAS.fullmatch(a.name))
        return {"id": qual, **{k: f.get(k) for k in ("nome", "estado", "quando")}, "prontos": prontos, "tem_voz": (pasta / "voz").is_file()}

    def lista(self):
        achados = []
        for f in self.raiz.glob("*/ficha.json"):
            try:
                achados.append(self.ficha(f.parent.name))
            except (Recusado, OSError):
                continue
        return sorted(achados, key=lambda a: -(a["quando"] or 0))[:50]

    def detalhe(self, qual):
        pasta = self.pasta(qual)
        falas = [c["fala"] for c in saude.ler(pasta / "roteiro.json", {"cenas": []})["cenas"]]
        return {**self.ficha(qual), "roteiro": "\n".join(falas) or roteiro_pronto(saude.ler(pasta / "ficha.json", {}).get("cena")),
                "palavras": saude.ler(pasta / "palavras.json", []), "avisos": saude.ler(pasta / "avisos.json", []),
                "acabamento": saude.ler(pasta / "acabamento.json", None)}

    def arquivo(self, qual, nome):
        pasta = self.pasta(qual)
        if re.fullmatch(r"sugestao-[12]\.jpg", nome):
            return pasta / "sugeridas" / nome
        return pasta / "origem.mp4" if nome == "origem.mp4" else pasta / "pronto" / nome if SAIDAS.fullmatch(nome) else None
