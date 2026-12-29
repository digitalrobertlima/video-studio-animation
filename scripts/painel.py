"""Página para acompanhar o render, no próprio computador ou no celular ligado à mesma rede Wi-Fi.

O estudio.py liga esta página sozinho. Ela só mostra: não aceita comandos, não usa a internet e recusa quem não é da rede local.
Desliga sozinha depois de 2 horas sem render e sem ninguém olhando.
"""
import ipaddress
import json
import os
import re
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORTA = 8765
VERSAO = "1"
PARADO = 2 * 3600
pasta = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "estudio-video").resolve()
pagina = (Path(__file__).with_name("painel.html")).read_bytes()  # lida uma vez: a pasta do script pode sumir depois
vista = {"pagina": 0.0, "qualquer": time.time()}


def endereco():
    """IP deste computador na rede local. O connect em UDP só escolhe a rota, não envia nada."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def ler_progresso():
    try:
        return json.loads((pasta / "progresso.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"estado": "vazio"}


def videos():
    achados = [(v.stat().st_mtime, v.parent.name) for v in pasta.glob("*/video.mp4")]
    return [{"id": nome, "quando": quando} for quando, nome in sorted(achados, reverse=True)[:12]]


class Pagina(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def responder(self, corpo, tipo, codigo=200, **extra):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for nome, valor in extra.items():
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
        with open(arquivo, "rb") as f:
            f.seek(ini)
            dados = f.read(fim - ini + 1)
        extra = {"Content_Range": f"bytes {ini}-{fim}/{total}"} if m else {}
        self.responder(dados, "video/mp4", 206 if m else 200, Accept_Ranges="bytes", **extra)

    def do_GET(self):
        if not ipaddress.ip_address(self.client_address[0]).is_private:
            return self.responder(b"", "text/plain", 403)
        caminho = self.path.split("?")[0]
        if caminho == "/versao":  # o estudio.py pergunta se já está no ar e se alguém olha
            corpo = {"estudio": VERSAO, "olhando": time.time() - vista["pagina"] < 15}
            return self.responder(json.dumps(corpo).encode(), "application/json")
        vista["qualquer"] = time.time()
        if caminho == "/":
            return self.responder(pagina, "text/html; charset=utf-8")
        if caminho == "/progresso.json":
            vista["pagina"] = time.time()
            corpo = {**ler_progresso(), "agora": time.time(), "videos": videos(),
                     "endereco": f"http://{endereco()}:{PORTA}"}
            return self.responder(json.dumps(corpo).encode(), "application/json")
        # Só dois tipos de arquivo saem daqui, e o nome não aceita barras nem "..".
        m = re.fullmatch(r"/(?:quadro/([\w-]+)/(\d{5})\.png|video/([\w-]+)\.mp4)", caminho)
        if m:
            arquivo = pasta / m[1] / "frames" / f"{m[2]}.png" if m[1] else pasta / m[3] / "video.mp4"
            if arquivo.is_file():
                return self.responder(arquivo.read_bytes(), "image/png") if m[1] else self.video(arquivo)
        self.responder(b"", "text/plain", 404)


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # no Windows isso deixaria dois programas na mesma porta


def desligar_parado(servidor):
    while True:
        time.sleep(60)
        if time.time() - max(vista["qualquer"], ler_progresso().get("atualizado", 0)) > PARADO:
            return servidor.shutdown()


if __name__ == "__main__":
    s = Servidor(("0.0.0.0", PORTA), Pagina)
    threading.Thread(target=desligar_parado, args=(s,), daemon=True).start()
    s.serve_forever()
