"""O botão "Postar no YouTube" do painel. Quem fala com o YouTube é o enviar.py; aqui fica a conferência e o andamento.

Nada sobe sem dois passos: conferir devolve um número que vale só para aquele vídeo, com aqueles textos e aquela capa; enviar exige esse número.
O vídeo sobe sempre como privado. A autorização da conta é feita no computador, e nada dela passa por aqui.
"""
import atexit
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import acabar
import enviar
import saude
import sugerir
from criar import Recusado

RAIZ = Path(__file__).resolve().parent.parent
VIDEOS = ("deitado.mp4", "em-pe.mp4", "origem.mp4")
CAPA = re.compile(r"capa-[12](-em-pe)?\.jpg|sugestao-[12]\.jpg")
ENVIAR = RAIZ / "scripts" / "enviar.py"
CONTAS = {0: "ligada", 3: "falta", 4: "venceu", 5: "sem-internet"}
AMBIENTE = {"PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}


def estudio_do_video(qual):
    return f"https://studio.youtube.com/video/{qual}/edit"


class Postagens:
    """Um envio por vez. Não usa a placa de vídeo, então não espera nem para os renders."""

    def __init__(self, acabados):
        self.acabados = acabados
        self.trava = threading.Lock()
        self.processo = self.atual = None
        atexit.register(self.parar)

    # ---- o que já foi enviado ----
    def lidas(self, qual):
        d = saude.ler(self.acabados.pasta(qual) / "postagens.json", {})
        d, atual = d if isinstance(d, dict) else {}, self.atual
        for nome, p in d.items():
            if p["estado"] == "enviando":
                # Sem processo, a janela do painel fechou no meio. O YouTube guarda o que chegou.
                d[nome] = dict(atual) if atual and atual["chave"] == (qual, nome) else {**p, "estado": "parado"}
        return {n: {k: v for k, v in p.items() if k != "chave"} for n, p in d.items()}

    def anotar(self, qual, nome, post):
        arquivo = self.acabados.pasta(qual) / "postagens.json"
        saude.gravar(arquivo, {**saude.ler(arquivo, {}), nome: {k: v for k, v in post.items() if k != "chave"}})

    def ocupado(self, qual):
        atual = self.atual
        return bool(atual) and atual["chave"][0] == qual

    def esquecer_versoes(self, qual):
        """O vídeo final vai ser refeito: o que foi enviado era outro arquivo. O registro de tudo continua no enviar.py."""
        arquivo = self.acabados.pasta(qual) / "postagens.json"
        if arquivo.is_file():
            saude.gravar(arquivo, {n: p for n, p in saude.ler(arquivo, {}).items() if n == "origem.mp4"})

    def detalhe(self, qual):
        pasta = self.acabados.pasta(qual)
        ficha, d = saude.ler(pasta / "ficha.json", {}), self.acabados.detalhe(qual)
        texto = " ".join(p["p"] for p in d["palavras"]) or d["roteiro"]
        i = sugerir.ideias(ficha.get("cena"), ficha.get("nome", ""), texto)
        f = saude.ler(pasta / "youtube.json", None) or {"titulo": i["titulos"][0], "descricao": i["descricao"], "tags": i["tags"]}  # o que a pessoa já escreveu vale mais
        return {"titulo": f["titulo"], "descricao": f["descricao"], "tags": ", ".join(f["tags"]), "infantil": f.get("infantil"), "titulos": i["titulos"], "capas": i["capas"], "de": i["de"], "falado": texto[:6000]}

    def fazer_capas(self, d):
        return {"capas": sugerir.capas(self.acabados.pasta(d.get("id")), d.get("video"), d.get("capas"), d.get("trocar", 0))}

    # ---- conta ----
    def conta(self):
        """Pergunta ao Google se a autorização deste computador ainda vale. Não mostra nada dela."""
        try:
            r = subprocess.run([sys.executable, str(ENVIAR), "--conta"], capture_output=True, stdin=subprocess.DEVNULL,
                               timeout=25, env={**os.environ, **AMBIENTE}, encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return {"conta": "sem-internet"}
        enviar.PASTA = enviar.achar_pasta()  # a autorização pode ter chegado depois de o painel abrir
        ultimo = max(enviar.ler("enviados.json", {}).values(), key=lambda e: e.get("quando", ""), default={})
        return {"conta": CONTAS.get(r.returncode, "erro"), "canal": ultimo.get("canal"), "erro": (r.stdout + r.stderr).strip()[-600:] if r.returncode not in CONTAS else None}

    # ---- conferir e enviar ----
    def arquivos(self, qual, video, capa):
        if not isinstance(video, str) or video not in VIDEOS:
            raise Recusado("Escolha o vídeo da lista.")
        if capa is not None and not (isinstance(capa, str) and CAPA.fullmatch(capa)):
            raise Recusado("Escolha a capa da lista.")
        achados = [self.acabados.arquivo(qual, n) for n in (video, capa) if n]
        if not all(a.is_file() for a in achados):
            raise Recusado("Esse arquivo não existe mais. Volte e escolha de novo.")
        return achados

    def numero(self, qual, video, capa):
        """Muda se mudar qualquer coisa: o vídeo, a capa ou os textos."""
        partes = [video, capa, saude.ler(self.acabados.pasta(qual) / "youtube.json", None)]
        partes += [[a.stat().st_size, a.stat().st_mtime_ns] for a in self.arquivos(qual, video, capa)]
        return hashlib.sha256(json.dumps(partes, sort_keys=True).encode()).hexdigest()[:24]

    def conferir(self, d):
        qual, video, capa = d.get("id"), d.get("video"), d.get("capa")
        arquivo = self.arquivos(qual, video, capa)[0]
        tags = d.get("tags", "")
        ficha = {"titulo": d.get("titulo"), "descricao": d.get("descricao"), "categoria": 27, "infantil": d.get("infantil"),
                 "tags": [t.strip().lstrip("#") for t in tags.split(",") if t.strip(" #")] if isinstance(tags, str) else tags}
        _, problemas = enviar.conferir(ficha)
        if problemas:
            raise Recusado("Falta acertar: " + "; ".join(problemas) + ".")
        ficha["titulo"] = ficha["titulo"].strip()
        saude.gravar(self.acabados.pasta(qual) / "youtube.json", ficha)
        antes = enviar.ler("enviados.json", {}).get(enviar.digital(arquivo))
        try:
            medida = acabar.medida(arquivo)
        except (SystemExit, OSError):  # sem o tamanho, só não dá para avisar
            medida = None
        return {"medida": medida, "numero": self.numero(qual, video, capa), "tamanho": arquivo.stat().st_size, "tags": ficha["tags"],
                "ja": {"quando": antes["quando"], "link": estudio_do_video(antes["id"])} if antes else None}

    def enviar(self, d):
        qual, video, capa = d.get("id"), d.get("video"), d.get("capa")
        achados = self.arquivos(qual, video, capa)
        if d.get("numero") != self.numero(qual, video, capa):
            raise Recusado("Alguma coisa mudou depois da conferência. Confira de novo.")
        with self.trava:
            if self.atual:
                raise Recusado("Já tem um vídeo subindo. Espere ele terminar.")
            comando = [sys.executable, str(ENVIAR), str(self.acabados.pasta(qual) / "youtube.json"), str(achados[0]), "--enviar"]
            if d.get("de_novo") is True:
                comando.append("--de-novo")
            if capa:
                comando += ["--capa", str(achados[1])]
            post = {"chave": (qual, video), "estado": "enviando", "pct": 0, "capa": capa, "numero": d["numero"], "de_novo": d.get("de_novo") is True, "quando": time.time(), "avisos": []}
            self.anotar(qual, video, post)
            self.processo = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             env={**os.environ, **AMBIENTE}, encoding="utf-8", errors="replace")
            self.atual = post
            threading.Thread(target=self.acompanhar, args=(self.processo, post), daemon=True).start()

    def acompanhar(self, processo, post):
        """Lê o que o enviar.py conta, uma linha por vez."""
        saude.ficar_acordado(True)
        linhas, link = [], None
        for linha in processo.stdout:
            linha = linha.strip().removeprefix("[youtube] ")
            linhas.append(linha)
            if m := re.fullmatch(r"(\d{1,3})%", linha):
                post.update(pct=int(m[1]), espera=None)
            elif "Tento de novo em" in linha:
                post["espera"] = "A internet caiu. Ele tenta de novo sozinho."
            elif m := re.search(r"privado, no canal (.+)", linha):
                post["canal"] = m[1][:100]
            elif linha.startswith("ATENÇÃO"):
                post["avisos"].append("O YouTube não confirmou que o vídeo está privado. Abra o YouTube Studio agora e confira.")
            elif "a capa não" in linha:
                post["avisos"].append(linha[:1].upper() + linha[1:400])
            if m := re.search(r"studio\.youtube\.com/video/([\w-]{1,40})/edit", linha, re.A):
                link = estudio_do_video(m[1])
        processo.stdout.close()
        codigo = processo.wait()
        post.pop("espera", None)
        if codigo == 0 and link:
            post.update(estado="enviado", pct=100, link=link)
        elif post.get("cancelado"):
            post["estado"] = "parado"
        else:
            post.update(estado="erro", erro="\n".join(linhas[-4:])[-800:] or f"O envio fechou com o código {codigo}.")
        post["quando"] = time.time()
        try:
            self.anotar(*post["chave"], post)
        finally:
            with self.trava:
                self.processo = self.atual = None
            saude.ficar_acordado(False)
        print(f"[painel] YouTube: {post['estado']}", flush=True)

    def parar(self, qual=None):
        with self.trava:
            if not self.atual or qual is not None and self.atual["chave"][0] != qual:
                return
            self.atual["cancelado"] = True
            self.processo.terminate()
