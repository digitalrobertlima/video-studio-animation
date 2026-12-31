"""Painel do estúdio, para usar no celular ligado à mesma rede Wi-Fi.

Dois modos:
  python scripts/painel.py --comandar    o painel completo, com fila (é o que o ligar.cmd abre). Fica no ar até você fechar a janela.
  python scripts/painel.py               só acompanha e pausa. O estudio.py liga sozinho; desliga depois de 2 horas parado.

Não usa a internet e recusa quem não é da rede local. Cada aparelho entra uma vez, com o código que aparece no computador.
Só existe a lista fechada de ações lá embaixo (ACOES): nenhum texto recebido vira comando.
"""
import argparse
import atexit
import hashlib
import ipaddress
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import acabados
import criar
import postar
import roteiro
import saude

PORTA = 8765
VERSAO = "2"
PARADO = 2 * 3600
RAIZ = Path(__file__).resolve().parent.parent
ATIVOS = ("montando", "renderizando", "juntando", "esperando", "baixando", "ouvindo", "acabando")
QUALIDADES = {"previa": "previa rapida", "final": "final"}


def endereco():
    """IP deste computador na rede local. O connect em UDP só escolhe a rota, não envia nada."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


class Recusa(Exception):
    def __init__(self, texto, codigo=400):
        super().__init__(texto)
        self.codigo = codigo


class Portaria:
    """Quem pode entrar. O código aparece só no computador, vale para um aparelho e troca depois de usado ou de cinco erros."""

    def __init__(self, pasta):
        self.arquivo = pasta / "aparelhos.json"
        self.trava = threading.Lock()
        self.erros, self.espera = 0, 0.0
        self.novo_codigo()

    def novo_codigo(self):
        self.codigo, self.erros = f"{secrets.randbelow(10**6):06d}", 0

    def lista(self):
        a = saude.ler(self.arquivo, [])
        return a if isinstance(a, list) else []

    def quem(self, cookie):
        """O aparelho dono deste cookie, ou None."""
        try:
            c = SimpleCookie(cookie or "").get("estudio")
        except CookieError:
            return None
        if not c:
            return None
        resumo = hashlib.sha256(c.value.encode()).hexdigest()
        return next((a for a in self.lista() if secrets.compare_digest(a["resumo"], resumo)), None)

    def entrar(self, codigo, navegador, ajudante=None):
        with self.trava:
            if time.time() < self.espera:
                raise Recusa("Muitos erros seguidos. Espere um minuto e use o código novo que está no computador.", 429)
            if not isinstance(codigo, str) or not secrets.compare_digest(re.sub(r"\D", "", codigo).encode(), self.codigo.encode()):
                self.erros += 1
                if self.erros >= 5:
                    self.espera = time.time() + 60
                    self.novo_codigo()
                raise Recusa("Código errado. Confira na tela do computador.", 403)
            chave = secrets.token_urlsafe(32)
            nome = next((n for n in ("iPhone", "iPad", "Android", "Windows", "Mac", "Linux") if n in navegador), "Aparelho")
            novo = {"id": secrets.token_hex(4), "nome": nome, "resumo": hashlib.sha256(chave.encode()).hexdigest(), "desde": time.time()}
            if ajudante:  # outro computador: só pode contar o que está fazendo
                novo.update(nome=limpar(ajudante, 40) or "Computador", ajudante=True)
            saude.gravar(self.arquivo, [*self.lista(), novo][-20:])
            self.novo_codigo()
            return chave

    def esquecer(self, qual):
        with self.trava:
            saude.gravar(self.arquivo, [a for a in self.lista() if a["id"] != qual])


def limpar(texto, tamanho):
    return "".join(c for c in texto if c.isprintable()).strip()[:tamanho] if isinstance(texto, str) else ""


def entre(n, maximo):
    return n if isinstance(n, (int, float)) and not isinstance(n, bool) and 0 <= n <= maximo else None


def dicionario(d):
    return d if isinstance(d, dict) else {}


class Maquinas:
    """Os outros computadores. Eles contam o que fazem; daqui só sai "pause" e o ritmo. As tarefas vêm do GitHub, não do painel."""

    def __init__(self, pasta):
        self.arquivo = pasta / "maquinas.json"
        self.trava = threading.Lock()
        self.estados = {}
        self.escolhas = dicionario(saude.ler(self.arquivo, {}))

    def ordem(self, qual):
        e = dicionario(self.escolhas.get(qual))
        return {"pausado": e.get("pausado") is True, "ritmo": e["ritmo"] if e.get("ritmo") in saude.RITMOS else None}

    def contar(self, qual, d):
        m = dicionario(d.get("medida"))
        placa, energia = dicionario(m.get("placa")), dicionario(m.get("energia"))
        with self.trava:
            self.estados[qual] = {
                "tarefa": limpar(d.get("tarefa"), 60), "estado": d["estado"] if d.get("estado") in (*ATIVOS, "pronto", "erro") else "vazio",
                "feitos": entre(d.get("feitos"), 10**7), "total": entre(d.get("total"), 10**7), "por_quadro": entre(d.get("por_quadro"), 10**5),
                "segurando": d["segurando"] if d.get("segurando") in ("calor", "bateria", "pausa") else None,
                "placa": entre(placa.get("graus"), 150), "processador": entre(m.get("processador"), 150),
                "bateria": entre(energia.get("bateria"), 100) if energia.get("tomada") is False else None, "visto": time.time()}
            return self.ordem(qual)

    def escolher(self, qual, d, conhecidas):
        if qual not in conhecidas:
            raise Recusa("Esse computador não está mais ligado ao painel.", 404)
        novo = {}
        if "pausado" in d:
            if not isinstance(d["pausado"], bool):
                raise Recusa("Valor inválido.")
            novo["pausado"] = d["pausado"]
        if "ritmo" in d:
            if not isinstance(d["ritmo"], str) or d["ritmo"] not in saude.RITMOS:
                raise Recusa("Escolha um ritmo da lista.")
            novo["ritmo"] = d["ritmo"]
        with self.trava:
            self.escolhas = {k: v for k, v in self.escolhas.items() if k in conhecidas}
            self.escolhas[qual] = {**self.ordem(qual), **novo}
            saude.gravar(self.arquivo, self.escolhas)

    def lista(self, aparelhos):
        with self.trava:
            return [{"id": a["id"], "nome": a["nome"], **self.estados.get(a["id"], {"estado": "vazio", "visto": None}), **self.ordem(a["id"])}
                    for a in aparelhos if a.get("ajudante")]


class Estudio:
    """A fila e o que está rodando. Só um render por vez: dois ao mesmo tempo brigam pela placa e esquentam mais."""

    def __init__(self, pasta, comandar):
        self.pasta, self.comandar = pasta, comandar
        self.trava = threading.RLock()
        self.processo = self.atual = None
        self.medida, self.visto, self.proxima = {}, time.time(), 0.0
        self.fila = saude.ler(pasta / "fila.json", []) if comandar else []
        for item in self.fila:
            if item["estado"] == "rodando":  # a janela fechou no meio: volta para a fila e continua do quadro que faltou
                item["estado"] = "espera"
        self.acabados = acabados.Acabados(pasta)
        self.postagens = postar.Postagens(self.acabados)
        self.guardar()

    def guardar(self):
        if self.comandar:
            fechados = [i for i in self.fila if i["estado"] not in ("espera", "rodando")]
            sobra = {i["id"] for i in fechados[:-60]}  # histórico curto
            self.fila = [i for i in self.fila if i["id"] not in sobra]
            saude.gravar(self.pasta / "fila.json", self.fila)

    def ajustar(self, **novos):
        with self.trava:
            saude.gravar(self.pasta / "ajustes.json", {**saude.ajustes(self.pasta), **novos})

    # ---- o que existe ----
    def cenas(self):
        achadas = {}
        for spec in [*sorted((RAIZ / "specs").glob("*.json")), *sorted(criar.MEUS.glob("*.json"), key=lambda p: -p.stat().st_mtime)]:
            d = saude.ler(spec, None)
            try:
                quadros, fps = d["frames"]["fim"] - d["frames"]["inicio"] + 1, d["fps"]
                achadas[spec.stem] = {"id": spec.stem, "minha": spec.parent == criar.MEUS, "segundos": round(quadros / fps, 1), "quadros": quadros,
                                      "fps": fps, "resolucao": d["resolucao"], "som": bool(d.get("audio") or d.get("filme")), "arquivo": spec,
                                      **({"filme": True, "titulo": d.get("titulo")} if d.get("filme") else {})}
            except (TypeError, KeyError, ZeroDivisionError):
                continue
        return achadas

    def videos(self):
        achados = []
        for v in self.pasta.glob("*/video.mp4"):
            try:
                f, onde = saude.ler(v.parent / "ficha.json", {}), v.stat()
            except OSError:
                continue
            achados.append({"id": v.parent.name, "quando": onde.st_mtime, "tamanho": onde.st_size, "capa": (v.parent / "capa.png").is_file(),
                            "cena": f.get("cena") or re.sub(r"(-previa|-\d+fps)?-[0-9a-f]{8}$", "", v.parent.name),
                            "qualidade": f.get("qualidade") or ("previa" if "-previa-" in v.parent.name else "final"),
                            "por_quadro": f.get("por_quadro"), "fps": f.get("fps")})
        return sorted(achados, key=lambda v: -v["quando"])

    def progresso(self):
        p = saude.ler(self.pasta / "progresso.json", {"estado": "vazio"})
        # O vigia do render escreve a cada 10 segundos. Dois minutos sem notícia: a janela fechou ou o computador dormiu.
        p["vivo"] = p.get("estado") in ATIVOS and time.time() - p.get("atualizado", 0) < 120
        return p

    # ---- filme feito com os modelos de cena ----
    def ler_roteiro(self, d):
        """Texto comum, resposta de IA ou cenas já mexidas: devolve sempre cenas conferidas e o tempo de cada uma."""
        cenas = roteiro.conferir(d["cenas"]) if "cenas" in d else roteiro.ler(d.get("texto"))
        return {"cenas": cenas, "tempos": roteiro.tempos(cenas)}

    def filmar(self, d):
        cenas, formatos, voz, gravacao = roteiro.conferir(d.get("cenas")), d.get("formatos"), d.get("voz"), d.get("gravacao")
        if not isinstance(formatos, list) or not 1 <= len(formatos) <= 2 or len(set(map(str, formatos))) != len(formatos) or not all(isinstance(f, str) for f in formatos):
            raise Recusa("Escolha onde o vídeo vai ser postado.")
        if voz not in ("computador", "minha", "legenda"):
            raise Recusa("Escolha a voz da lista.")
        if voz == "minha" and not (isinstance(gravacao, str) and re.fullmatch(r"[0-9a-f]{8}", gravacao) and (self.pasta / "vozes" / gravacao).is_file()):
            raise Recusa("Falta enviar a sua gravação.")
        titulo = roteiro.limpo(d["titulo"])[:60] if isinstance(d.get("titulo"), str) else ""
        titulo = titulo or cenas[0]["fala"][:60]
        specs = [{**roteiro.spec(cenas, f, titulo, voz), **({"gravacao": gravacao} if voz == "minha" else {})} for f in formatos]
        nomes = [criar.guardar(s, titulo + (" deitado" if s["formato"] == "deitado" and len(specs) > 1 else "")) for s in specs]
        for n in nomes:
            self.pedir(n, "final")
        return {"cena": nomes[0]}

    def receber_fala(self, tamanho, ler):
        """A gravação da pessoa, antes de o filme existir. Fica em estudio-video/vozes, fora do repositório."""
        pasta, qual = self.pasta / "vozes", secrets.token_hex(4)
        if not 0 < tamanho <= acabados.MAIOR["voz"]:
            raise Recusa("Esse arquivo é grande demais.")
        pasta.mkdir(exist_ok=True)
        if shutil.disk_usage(pasta).free < tamanho + 2 * 10**9:
            raise Recusa("Falta espaço no notebook. Libere na tela PCs.")
        parte = pasta / f"{qual}.parte"
        try:
            with open(parte, "wb") as f:
                while tamanho:
                    pedaco = ler(min(tamanho, 1 << 20))
                    if not pedaco:
                        raise Recusa("O envio parou no meio. Tente de novo.")
                    f.write(pedaco)
                    tamanho -= len(pedaco)
            parte.replace(pasta / qual)
        finally:
            parte.unlink(missing_ok=True)
        return qual

    # ---- fila ----
    def pedir(self, cena, qualidade, fps=None, sozinho=False):
        if cena not in self.cenas():
            raise Recusa("Essa cena não existe mais.", 404)
        if qualidade not in QUALIDADES or fps not in (None, 12, 24, 30):
            raise Recusa("Escolha a qualidade e os quadros por segundo da lista.")
        with self.trava:
            espera = [i for i in self.fila if i["estado"] == "espera" and not i["sozinho"]]
            if len(espera) >= 50:
                raise Recusa("A fila já tem 50 pedidos. Tire algum antes.")
            if not sozinho and any((i["cena"], i["qualidade"], i["fps"]) == (cena, qualidade, fps) for i in espera):
                raise Recusa("Esse vídeo já está na fila.")
            item = {"id": secrets.token_hex(4), "cena": cena, "qualidade": qualidade, "fps": fps, "estado": "espera", "sozinho": sozinho, "quando": time.time()}
            self.fila.append(item)
            if not sozinho:
                self.dar_a_vez()
            self.guardar()
            return item["id"]

    def pedir_acabamento(self, qual, etapa):
        """Ouvir e acabar levam pouco tempo: passam na frente. O render que estava rodando volta em seguida, do quadro que faltou."""
        with self.trava:
            ficha = self.acabados.ficha(qual)
            if any(i.get("acabado") == qual and i["estado"] in ("espera", "rodando") for i in self.fila):
                raise Recusa("Este vídeo já está na fila.")
            if self.postagens.ocupado(qual):
                raise Recusa("Este vídeo está subindo para o YouTube. Espere terminar.")
            self.dar_a_vez()
            if self.processo and not self.atual.get("acabado"):
                item = self.atual
                self.encerrar()
                self.atual, item["estado"] = None, "espera"
            self.fila = [i for i in self.fila if i.get("acabado") != qual]  # sai o erro da tentativa anterior
            na_frente = next((n for n, i in enumerate(self.fila) if i["estado"] == "espera" and not i.get("acabado")), len(self.fila))
            self.fila.insert(na_frente, {"id": secrets.token_hex(4), "cena": ficha["nome"], "acabado": qual, "etapa": etapa, "qualidade": None, "fps": None,
                                         "estado": "espera", "sozinho": False, "quando": time.time()})
            self.guardar()

    def parado(self, qual):
        """Confere que o acabamento existe e que nada está mexendo nele agora."""
        self.acabados.pasta(qual)
        if any(i.get("acabado") == qual and i["estado"] in ("espera", "rodando") for i in self.fila):
            raise Recusa("Este vídeo está sendo trabalhado agora. Espere terminar.")
        if self.postagens.ocupado(qual):
            raise Recusa("Este vídeo está subindo para o YouTube. Espere terminar.")

    def postar(self, d, fazer):
        with self.trava:
            self.parado(d.get("id"))
        return fazer(d)

    def parar_postagem(self, qual):
        self.acabados.pasta(qual)
        self.postagens.parar(qual)

    def novo_acabamento(self, video):
        origem = self.pasta_do_video(video)
        v = next(x for x in self.videos() if x["id"] == video)
        nome = re.sub(r"^meu-|-\d{4}-\d{6}$", "", v["cena"]).replace("-", " ")
        cena = self.cenas().get(v["cena"], {})
        qual = self.acabados.do_painel(origem / "video.mp4", cena.get("titulo") or nome[:1].upper() + nome[1:], v["cena"])
        if cena.get("filme"):  # o texto já é conhecido: título e descrição saem dele, sem precisar ouvir
            self.acabados.preparar_escuta(qual, "\n".join(c["fala"] for c in saude.ler(cena["arquivo"], {"cenas": []})["cenas"]))
        return {"id": qual}

    def ouvir(self, d):
        with self.trava:
            self.parado(d.get("id"))
            self.acabados.preparar_escuta(d["id"], d.get("roteiro", ""))
            self.pedir_acabamento(d["id"], "ouvir")

    def acabar(self, d):
        with self.trava:
            self.parado(d.get("id"))
            self.acabados.preparar_final(d["id"], d)
            self.postagens.esquecer_versoes(d["id"])
            self.pedir_acabamento(d["id"], "acabar")

    def corrigir(self, d):
        with self.trava:
            self.parado(d.get("id"))
            self.acabados.corrigir(d["id"], d.get("palavras"))

    def apagar_acabado(self, qual):
        with self.trava:
            self.parado(qual)
            self.acabados.apagar(qual)
            self.fila = [i for i in self.fila if i.get("acabado") != qual]
            self.guardar()

    def dar_a_vez(self):
        """O que o painel inventou de fazer sozinho sai da frente de um pedido seu. Os quadros prontos ficam guardados."""
        if self.processo and self.atual["sozinho"]:
            self.encerrar()
            self.atual = None
        self.fila = [i for i in self.fila if not (i["sozinho"] and i["estado"] in ("espera", "rodando"))]

    def mexer(self, qual, acao):
        with self.trava:
            item = next((i for i in self.fila if i["id"] == qual), None)
            if not item:
                raise Recusa("Esse pedido já saiu da fila.", 404)
            if acao == "repetir" and item["estado"] in ("erro", "parado"):
                self.fila.remove(item)
                if item.get("acabado"):
                    return self.pedir_acabamento(item["acabado"], item["etapa"])
                return self.pedir(item["cena"], item["qualidade"], item["fps"])
            if item["estado"] == "rodando":
                raise Recusa("Esse já está rodando. Para parar, use a tela Agora.")
            if acao == "tirar":
                self.fila.remove(item)
            elif acao == "primeiro" and item["estado"] == "espera":
                self.fila.remove(item)
                self.fila.insert(next((n for n, i in enumerate(self.fila) if i["estado"] == "espera"), len(self.fila)), item)
            else:
                raise Recusa("Não dá para fazer isso com este pedido.")
            self.guardar()

    def encerrar(self):
        """Fecha só o processo que este painel abriu, com os filhos dele (o Blender)."""
        p, self.processo = self.processo, None
        if not p or p.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(p.pid, signal.SIGKILL)
        p.wait(timeout=20)
        saude.gravar(self.pasta / "progresso.json", {**self.progresso(), "estado": "parado", "atualizado": time.time()})

    def render(self, acao):
        with self.trava:
            if acao in ("pausar", "continuar"):
                self.ajustar(pausado=acao == "pausar")
                self.soprar_pausa()
            elif acao == "parar":
                if not self.processo:
                    raise Recusa("Este render não foi pedido por aqui. Dá para pausar; para cancelar, use o GitHub ou a janela dele.")
                self.encerrar()
                self.atual["estado"], self.atual["fim"] = "parado", time.time()
                if self.atual["sozinho"]:
                    self.ajustar(sem_parar=False)  # senão ele começaria a mesma coisa de novo
                self.atual = None
                self.guardar()
            else:
                raise Recusa("Não conheço essa ação.")

    def soprar_pausa(self):
        """A pausa é um arquivo que precisa ser renovado: se o painel cair, ela vence e o render não fica preso."""
        marca = self.pasta / "pausa"
        if saude.ajustes(self.pasta)["pausado"]:
            marca.touch()
        else:
            marca.unlink(missing_ok=True)

    def comecar(self, item):
        saida = self.pasta / "saida-do-painel"
        env = {k: v for k, v in os.environ.items() if not k.startswith("ESTUDIO_") or k in ("ESTUDIO_BASH",)}
        env.update(ESTUDIO_PEDIDO=item["id"], ESTUDIO_PAINEL="0", ESTUDIO_QUALIDADE=QUALIDADES.get(item["qualidade"], ""), ESTUDIO_TRABALHO=str(self.pasta))
        comando = [sys.executable, str(RAIZ / "scripts" / "estudio.py"), "--spec", str(self.cenas()[item["cena"]]["arquivo"]), "--saida", str(saida)] if not item.get("acabado") else [
            sys.executable, str(RAIZ / "scripts" / "finalizar.py"), item["etapa"], str(self.acabados.pasta(item["acabado"])), str(saida)]
        if item["fps"]:
            comando += ["--fps", str(item["fps"])]
        self.processo = subprocess.Popen(comando, cwd=self.pasta, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                         **({} if os.name == "nt" else {"start_new_session": True}))
        self.atual, item["estado"], item["inicio"] = item, "rodando", time.time()
        self.guardar()
        print(f"[painel] começou: {item['cena']} ({item['qualidade'] or item['etapa']})", flush=True)

    def inventar(self):
        """Fila vazia e "não ficar parado" ligado: faz a versão final do que ainda não tem. Cada uma, uma vez só."""
        prontas = {v["cena"] for v in self.videos() if v["qualidade"] == "final"}
        ja_foi = {i["cena"] for i in self.fila if i["qualidade"] == "final" and i["estado"] in ("erro", "parado", "pronto")}
        faltam = [c for c in self.cenas().values() if c["id"] not in prontas | ja_foi | {"teste-rapido"}]
        if faltam:
            self.pedir(min(faltam, key=lambda c: c["quadros"] * c["resolucao"][0] * c["resolucao"][1])["id"], "final", sozinho=True)

    def girar(self):
        """Um passo do trabalho de fundo, a cada segundo."""
        agora = time.time()
        with self.trava:
            ajustes = saude.ajustes(self.pasta)
            if int(agora) % 5 == 0 or not ajustes["pausado"]:
                self.soprar_pausa()
            if not self.comandar:
                return
            try:
                outro_espera = agora - (self.pasta / "esperando").stat().st_mtime < 15
            except OSError:
                outro_espera = False
            if self.processo:
                codigo = self.processo.poll()
                if codigo is None:
                    if outro_espera and self.atual["sozinho"]:
                        self.dar_a_vez()
                        self.guardar()
                    return
                item, self.processo, self.atual = self.atual, None, None
                item["estado"], item["fim"] = "erro" if codigo else "pronto", agora
                if codigo:
                    try:
                        item["erro"] = (self.pasta / "saida-do-painel" / "erro.txt").read_text(encoding="utf-8")[-1500:]
                    except OSError:
                        item["erro"] = f"O render fechou com o código {codigo}."
                for copia in (self.pasta / "saida-do-painel").glob("*.mp4"):  # o vídeo já está guardado na pasta dele
                    copia.unlink(missing_ok=True)
                self.guardar()
                print(f"[painel] {item['estado']}: {item['cena']}", flush=True)
            if ajustes["pausado"] or outro_espera or self.progresso()["vivo"] and self.progresso().get("origem") != "painel":
                return
            espera = [i for i in self.fila if i["estado"] == "espera"]
            if not espera and ajustes["sem_parar"]:
                self.inventar()
                espera = [i for i in self.fila if i["estado"] == "espera"]
            for item in espera:
                if item.get("acabado") or item["cena"] in self.cenas():
                    return self.comecar(item)
                item.update(estado="erro", erro="A cena foi apagada.", fim=agora)
                self.guardar()

    def cuidar(self):
        while True:
            try:
                self.girar()
            except Exception as erro:
                print(f"[painel] {type(erro).__name__}: {erro}", flush=True)
            time.sleep(1)

    def medir_sempre(self):
        while True:
            if time.time() - self.visto < 30:  # sem ninguém olhando, não gasta com sensor
                try:
                    disco = shutil.disk_usage(self.pasta)
                    self.medida = {**saude.medir(), "memoria": saude.memoria(), "livre": disco.free, "disco": disco.total}
                except Exception as erro:
                    print(f"[painel] não consegui medir: {erro}", flush=True)
                time.sleep(9)
            time.sleep(1)

    # ---- arquivos ----
    def pasta_do_video(self, qual):
        if not isinstance(qual, str) or not re.fullmatch(r"[\w-]+", qual, re.A) or not (self.pasta / qual / "video.mp4").is_file():
            raise Recusa("Esse vídeo não existe mais.", 404)
        p = self.progresso()
        if p["vivo"] and p.get("pasta") == qual:
            raise Recusa("Esse vídeo está sendo refeito agora.")
        return self.pasta / qual

    def apagar_video(self, qual):
        with self.trava:
            shutil.rmtree(self.pasta_do_video(qual))

    def limpar_quadros(self):
        """Libera espaço: apaga as imagens soltas dos vídeos prontos. O vídeo e a capa ficam."""
        livre = shutil.disk_usage(self.pasta).free
        with self.trava:
            for v in self.videos():
                try:
                    pasta = self.pasta_do_video(v["id"])
                except Recusa:
                    continue
                shutil.rmtree(pasta / "frames", ignore_errors=True)
                (pasta / "cena.blend").unlink(missing_ok=True)
        return {"liberou": max(0, shutil.disk_usage(self.pasta).free - livre)}

    def apagar_cena(self, qual):
        with self.trava:
            cena = self.cenas().get(qual) if isinstance(qual, str) else None
            if not cena or not cena["minha"]:
                raise Recusa("Só dá para apagar cenas criadas por você.")
            if any(i["cena"] == qual and i["estado"] in ("espera", "rodando") for i in self.fila):
                raise Recusa("Essa cena está na fila. Tire de lá antes.")
            cena["arquivo"].unlink()

    def tudo(self):
        with self.trava:
            fila = [dict(i) for i in self.fila]
        fila_por_acabado = {i["acabado"]: i for i in fila if i.get("acabado")}
        feitos = [{**a, "youtube": self.postagens.lidas(a["id"]), "fila": {k: fila_por_acabado[a["id"]].get(k) for k in ("estado", "etapa", "erro")} if a["id"] in fila_por_acabado else None}
                  for a in self.acabados.lista()]
        videos = self.videos()
        cenas = []
        for c in self.cenas().values():
            capa = next((v["id"] for v in videos if v["cena"] == c["id"] and v["capa"]), None)
            cenas.append({**{k: v for k, v in c.items() if k != "arquivo"}, "capa": f"/capa/{capa}.png" if capa else
                          f"/cena/{c['id']}.jpg" if (RAIZ / "docs" / f"{c['id']}.jpg").is_file() else None})
        return {"agora": time.time(), "comandar": self.comandar, "progresso": self.progresso(), "fila": fila, "videos": videos[:100], "acabados": feitos, "maior": acabados.MAIOR, "cenas": cenas,
                "medida": self.medida, "ajustes": saude.ajustes(self.pasta), "ritmos": saude.RITMOS, "endereco": f"http://{endereco()}:{PORTA}"}


def ajustar(e, d):
    novos = {}
    if "ritmo" in d:
        if d["ritmo"] not in saude.RITMOS:
            raise Recusa("Escolha um ritmo da lista.")
        novos["ritmo"] = d["ritmo"]
    if "sem_parar" in d:
        if not isinstance(d["sem_parar"], bool):
            raise Recusa("Valor inválido.")
        novos["sem_parar"] = d["sem_parar"]
        if not d["sem_parar"]:
            with e.trava:
                e.dar_a_vez()
                e.guardar()
    e.ajustar(**novos)


# Tudo o que o celular pode mandar. O segundo valor diz se funciona também no modo que só acompanha.
ACOES = {
    "render": (lambda e, d: e.render(d.get("acao")), True),
    "ajustes": (ajustar, True),
    "pedir": (lambda e, d: {"id": e.pedir(d.get("cena"), d.get("qualidade"), d.get("fps"))}, False),
    "fila": (lambda e, d: e.mexer(d.get("id"), d.get("acao")), False),
    "roteiro": (lambda e, d: e.ler_roteiro(d), False),
    "filme": (lambda e, d: e.filmar(d), False),
    "criar": (lambda e, d: {"cena": criar.do_formulario(d)}, False),
    "colar": (lambda e, d: {"cena": criar.da_ia(d.get("texto"))}, False),
    "apagar-cena": (lambda e, d: e.apagar_cena(d.get("id")), False),
    "apagar-video": (lambda e, d: e.apagar_video(d.get("id")), False),
    "acabado-novo": (lambda e, d: e.novo_acabamento(d.get("video")), False),
    "ouvir": (lambda e, d: e.ouvir(d), False),
    "palavras": (lambda e, d: e.corrigir(d), False),
    "acabar": (lambda e, d: e.acabar(d), False),
    "apagar-acabado": (lambda e, d: e.apagar_acabado(d.get("id")), False),
    "youtube-conta": (lambda e, d: e.postagens.conta(), False),
    "youtube-capas": (lambda e, d: e.postar(d, e.postagens.fazer_capas), False),
    "youtube-conferir": (lambda e, d: e.postar(d, e.postagens.conferir), False),
    "youtube-enviar": (lambda e, d: e.postar(d, e.postagens.enviar), False),
    "youtube-parar": (lambda e, d: e.parar_postagem(d.get("id")), False),
    "limpar": (lambda e, d: e.limpar_quadros(), False),
}


class Pagina(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60
    estudio = portaria = maquinas = html = None  # preenchidos ao ligar

    def log_message(self, *_):
        pass

    def responder(self, corpo, tipo="application/json", codigo=200, tamanho=None, **extra):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo) if tamanho is None else tamanho))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for nome, valor in {"Cache_Control": "no-store", "X_Frame_Options": "DENY", **extra}.items():
            self.send_header(nome.replace("_", "-"), valor)
        self.end_headers()
        self.wfile.write(corpo)

    def video(self, arquivo):
        """Entrega em partes: sem isso o iPhone não toca o vídeo."""
        total = arquivo.stat().st_size
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        ini = int(m[1]) if m else 0
        fim = min(int(m[2]) if m and m[2] else total - 1, total - 1)
        if ini > fim:
            return self.responder(b"", "video/mp4", 416, Content_Range=f"bytes */{total}")
        extra = {"Content_Range": f"bytes {ini}-{fim}/{total}"} if m else {}
        falta = fim - ini + 1
        with open(arquivo, "rb") as f:  # aos poucos: um vídeo enviado do celular pode ter 2 GB
            f.seek(ini)
            self.responder(b"", "video/mp4", 206 if m else 200, tamanho=falta, Accept_Ranges="bytes", **extra)
            while falta and (pedaco := f.read(min(falta, 1 << 20))):
                self.wfile.write(pedaco)
                falta -= len(pedaco)

    def conferir(self):
        """Só rede local, e só pelo número do computador: um site na internet não consegue se passar por este endereço."""
        self.daqui = False
        try:
            ip = ipaddress.ip_address(self.client_address[0])
            nome = urlsplit(f"//{self.headers.get('Host', '')}").hostname or ""
            if nome != "localhost":
                ipaddress.ip_address(nome)
        except ValueError:
            return False
        self.daqui = ip.is_loopback
        return ip.is_private or ip.is_loopback

    def dono(self):
        if self.daqui:
            return True
        a = self.portaria.quem(self.headers.get("Cookie"))
        return bool(a) and not a.get("ajudante")

    def do_GET(self):
        if not self.conferir():
            return self.responder(b"", "text/plain", 403)
        caminho = self.path.split("?")[0]
        if caminho == "/versao":  # o estudio.py pergunta se já está no ar e se alguém olha
            return self.responder({"estudio": VERSAO, "olhando": time.time() - self.estudio.visto < 15, "comandar": self.estudio.comandar})
        if caminho == "/":
            return self.responder(self.html, "text/html; charset=utf-8",
                                  Content_Security_Policy="default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        if not self.dono():
            return self.responder({"erro": "Digite o código."}, codigo=401)
        if caminho == "/tudo.json":
            self.estudio.visto = time.time()
            corpo = self.estudio.tudo()
            corpo["aparelhos"] = [{k: a[k] for k in ("id", "nome", "desde")} for a in self.portaria.lista() if not a.get("ajudante")]
            corpo["maquinas"] = self.maquinas.lista(self.portaria.lista())
            corpo["eu"] = (self.portaria.quem(self.headers.get("Cookie")) or {}).get("id")
            if self.daqui:
                corpo["codigo"] = self.portaria.codigo  # só na tela do próprio computador
            return self.responder(corpo)
        if caminho == "/modelos.json":
            return self.responder(roteiro.catalogo())
        if caminho.startswith(("/mapa/", "/fontes/")):  # a prévia do filme, desenhada pelo próprio celular
            achado = roteiro.da_pagina(caminho[1:])
            if not achado:
                return self.responder(b"", "text/plain", 404)
            return self.responder(achado[0].read_bytes(), achado[1], Cache_Control="no-cache", X_Frame_Options="SAMEORIGIN",
                                  Content_Security_Policy="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'self'")
        m = re.fullmatch(r"/filme/([\w-]+)\.json", caminho, re.A)
        if m:
            cena = self.estudio.cenas().get(m[1], {})
            return self.responder(saude.ler(cena["arquivo"], {})) if cena.get("filme") else self.responder(b"", "text/plain", 404)
        if caminho == "/prompt.txt":
            return self.arquivo(RAIZ / "PROMPT-IA.md", "text/plain; charset=utf-8")
        m = re.fullmatch(r"/acabado/([0-9a-f]{8})/([\w-]+\.(?:mp4|jpg|json))", caminho, re.A)
        if m:
            try:
                if m[2] == "tudo.json":
                    return self.responder({**self.estudio.acabados.detalhe(m[1]), "youtube": self.estudio.postagens.detalhe(m[1])})
                onde = self.estudio.acabados.arquivo(m[1], m[2])
            except criar.Recusado:
                onde = None
            return self.arquivo(onde, "image/jpeg" if m[2].endswith("jpg") else None) if onde else self.responder(b"", "text/plain", 404)
        # Só estes arquivos saem daqui, e o nome não aceita barras nem "..".
        m = re.fullmatch(r"/(quadro|capa|video|cena)/([\w-]+)(?:/(\d{5}))?\.(png|mp4|jpg)", caminho, re.A)
        pasta = self.estudio.pasta
        onde = {("quadro", "png"): lambda: pasta / m[2] / "frames" / f"{m[3]}.png", ("capa", "png"): lambda: pasta / m[2] / "capa.png",
                ("video", "mp4"): lambda: pasta / m[2] / "video.mp4", ("cena", "jpg"): lambda: RAIZ / "docs" / f"{m[2]}.jpg"}.get((m[1], m[4])) if m else None
        if not onde:
            return self.responder(b"", "text/plain", 404)
        if m[1] == "quadro" and not onde().is_file():  # os quadros dos filmes por modelos são JPEG
            return self.arquivo(onde().with_suffix(".jpg"), "image/jpeg")
        return self.arquivo(onde(), {"png": "image/png", "jpg": "image/jpeg", "mp4": None}[m[4]])

    def arquivo(self, caminho, tipo):
        try:
            return self.responder(caminho.read_bytes(), tipo) if tipo else self.video(caminho)
        except (FileNotFoundError, PermissionError):
            self.responder(b"", "text/plain", 404)

    def receber(self):
        """Um vídeo ou uma voz que vem do celular. Vai direto para o disco, sem passar inteiro pela memória."""
        self.close_connection = True  # se algo for recusado, o resto do arquivo não é lido
        try:
            if not self.dono():
                raise Recusa("Digite o código.", 401)
            if not self.estudio.comandar:
                raise Recusa("Para isso, abra o ligar.cmd no computador.", 409)
            partes = urlsplit(self.path)
            dados = {k: v[0] for k, v in parse_qs(partes.query).items()}
            tipo, tamanho = partes.path.removeprefix("/enviar/"), self.headers.get("Content-Length", "")
            if tipo == "fala":
                return self.responder({"ok": True, "id": self.estudio.receber_fala(int(tamanho) if tamanho.isdecimal() else 0, self.rfile.read)})
            if tipo == "voz":
                self.estudio.parado(dados.get("id"))
            qual = self.estudio.acabados.receber(tipo, dados.get("id"), dados.get("nome", ""), int(tamanho) if tamanho.isdecimal() else 0, self.rfile.read)
            return self.responder({"ok": True, "id": qual})
        except Recusa as r:
            return self.responder({"erro": str(r)}, codigo=r.codigo)
        except criar.Recusado as r:
            return self.responder({"erro": str(r)}, codigo=400)
        except OSError as erro:
            print(f"[painel] envio: {type(erro).__name__}: {erro}", flush=True)
            return self.responder({"erro": "O envio não terminou. Tente de novo."}, codigo=500)

    def do_POST(self):
        # O cabeçalho próprio e a origem impedem que outro site, aberto no mesmo navegador, mande ordens para cá.
        origem = self.headers.get("Origin")
        if not self.conferir() or self.headers.get("X-Estudio") != "1" or origem and origem != f"http://{self.headers.get('Host')}":
            self.close_connection = True
            return self.responder({"erro": "Pedido recusado."}, codigo=403)
        if self.path.startswith("/enviar/"):
            return self.receber()
        try:
            tamanho = int(self.headers.get("Content-Length", ""))
            if not 0 <= tamanho <= 500_000:
                raise ValueError
            corpo = json.loads(self.rfile.read(tamanho) or b"{}")
            if not isinstance(corpo, dict):
                raise ValueError
        except (ValueError, RecursionError):
            self.close_connection = True
            return self.responder({"erro": "Pedido inválido."}, codigo=400)
        acao = self.path.removeprefix("/api/")
        try:
            if acao == "entrar":
                chave = self.portaria.entrar(corpo.get("codigo"), self.headers.get("User-Agent", ""), corpo.get("ajudante"))
                print("[painel] um aparelho novo entrou", flush=True)
                mostrar_codigo(self.portaria)
                return self.responder({"ok": True}, Set_Cookie=f"estudio={chave}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict")
            if acao == "estado":
                a = self.portaria.quem(self.headers.get("Cookie"))
                if not a or not a.get("ajudante"):
                    raise Recusa("Ligue este computador de novo, com o ajudar.py.", 401)
                return self.responder({"ok": True, **self.maquinas.contar(a["id"], corpo)})
            if not self.dono():
                raise Recusa("Digite o código.", 401)
            if acao == "maquina":
                self.maquinas.escolher(corpo.get("id"), corpo, [a["id"] for a in self.portaria.lista() if a.get("ajudante")])
                return self.responder({"ok": True})
            if acao == "esquecer":
                self.portaria.esquecer(corpo.get("id"))
                return self.responder({"ok": True})
            if acao not in ACOES:
                raise Recusa("Não conheço essa ação.", 404)
            fazer, sempre = ACOES[acao]
            if not sempre and not self.estudio.comandar:
                raise Recusa("Para isso, abra o ligar.cmd no computador.", 409)
            return self.responder({"ok": True, **(fazer(self.estudio, corpo) or {})})
        except Recusa as r:
            return self.responder({"erro": str(r)}, codigo=r.codigo)
        except criar.Recusado as r:
            return self.responder({"erro": str(r)}, codigo=400)
        except (OSError, subprocess.SubprocessError, TypeError) as erro:
            print(f"[painel] {acao}: {type(erro).__name__}: {erro}", flush=True)
            return self.responder({"erro": "O computador não conseguiu fazer isso agora. Tente de novo."}, codigo=500)


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # no Windows isso deixaria dois programas na mesma porta

    def handle_error(self, *quem):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):  # o celular trocar de tela no meio de um vídeo é normal
            super().handle_error(*quem)


def mostrar_codigo(portaria):
    c = portaria.codigo
    print(f"[painel] código para um aparelho novo: {c[:3]} {c[3:]}", flush=True)


def criar_atalho(pasta):
    """Na primeira vez, põe um ícone na área de trabalho do Windows. Se a pessoa apagar, não volta."""
    marca = pasta / "atalho-criado.txt"
    if os.name != "nt" or marca.exists():
        return
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "$a = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Estudio de video.lnk'));"
                        "$a.TargetPath = $env:ALVO; $a.WorkingDirectory = $env:CASA; $a.Save()"],
                       env={**os.environ, "ALVO": str(RAIZ / "ligar.cmd"), "CASA": str(RAIZ)}, capture_output=True, timeout=30, check=True)
        marca.write_text("Apague este arquivo para o ícone ser criado de novo.", encoding="utf-8")
        print("[painel] pus o ícone \"Estudio de video\" na área de trabalho. Da próxima vez, é só abrir por ele.", flush=True)
    except (OSError, subprocess.SubprocessError):
        pass


def desligar_parado(servidor, estudio):
    while True:
        time.sleep(60)
        if time.time() - max(estudio.visto, estudio.progresso().get("atualizado", 0)) > PARADO:
            return servidor.shutdown()


def quem_esta_no_ar():
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{PORTA}/versao", timeout=2) as r:
            v = json.load(r)
            return v if isinstance(v, dict) and "estudio" in v else None
    except (OSError, ValueError):
        return None


def abrir_porta(comandar):
    try:
        return Servidor(("0.0.0.0", PORTA), Pagina)
    except OSError:
        outro = quem_esta_no_ar()
        if not comandar:
            sys.exit(0 if outro else f"[painel] a porta {PORTA} está ocupada por outro programa")
        if outro and outro.get("comandar"):
            print(f"[painel] o painel já está ligado em outra janela: http://127.0.0.1:{PORTA}", flush=True)
            webbrowser.open(f"http://127.0.0.1:{PORTA}")
            sys.exit(0)
        if not outro or os.name != "nt":
            sys.exit(f"[painel] a porta {PORTA} está ocupada. Feche o outro programa e tente de novo.")
    # É a página que só acompanha, aberta por um render. Troca pela completa; o render continua, é outro processo.
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                    f"Get-NetTCPConnection -LocalPort {PORTA} -State Listen | ForEach-Object {{ Stop-Process -Id $_.OwningProcess -Force }}"], capture_output=True)
    for _ in range(20):
        time.sleep(0.5)
        try:
            return Servidor(("0.0.0.0", PORTA), Pagina)
        except OSError:
            pass
    sys.exit(f"[painel] não consegui usar a porta {PORTA}. Reinicie o computador e tente de novo.")


def main():
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("pasta", nargs="?", type=Path, default=os.environ.get("ESTUDIO_TRABALHO") or Path.home() / "estudio-video")
    p.add_argument("--comandar", action="store_true", help="liga a fila e os comandos")
    p.add_argument("--sem-navegador", action="store_true")
    a = p.parse_args()
    pasta = Path(a.pasta).resolve()
    pasta.mkdir(parents=True, exist_ok=True)
    servidor = abrir_porta(a.comandar)
    estudio = Estudio(pasta, a.comandar)
    Pagina.html = Path(__file__).with_name("painel.html").read_bytes()  # lida uma vez: a pasta do script pode sumir depois
    Pagina.estudio, Pagina.portaria, Pagina.maquinas = estudio, Portaria(pasta), Maquinas(pasta)
    for tarefa, dados in ((estudio.cuidar, ()), (estudio.medir_sempre, ()), *(() if a.comandar else ((desligar_parado, (servidor, estudio)),))):
        threading.Thread(target=tarefa, args=dados, daemon=True).start()
    if a.comandar:
        atexit.register(estudio.encerrar)
        print(f"\n  Painel do estúdio ligado. Deixe esta janela aberta.\n\n  Neste computador: http://127.0.0.1:{PORTA}\n  No celular, na mesma rede Wi-Fi: http://{endereco()}:{PORTA}\n\n"
              "  Para fazer vídeos, só esta janela é necessária. O run.cmd é outra coisa: serve só para pedir vídeos de fora de casa, pelo GitHub.\n", flush=True)
        criar_atalho(pasta)
        mostrar_codigo(Pagina.portaria)
        if not a.sem_navegador:
            webbrowser.open(f"http://127.0.0.1:{PORTA}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("[painel] desligando", flush=True)


if __name__ == "__main__":
    main()
