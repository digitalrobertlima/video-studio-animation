"""Um YouTube de mentira, neste computador. Nenhum teste fala com o Google."""
import contextlib
import http.server
import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import enviar  # noqa: E402

FICHA = {"titulo": "Teste", "descricao": "Olá", "infantil": False}


class Falso(http.server.BaseHTTPRequestHandler):
    def responder(self, codigo, corpo=None, **cab):
        dados = json.dumps(corpo or {}).encode()
        self.send_response(codigo)
        for k, v in {**cab, "Content-Length": str(len(dados))}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(dados)

    def do_POST(self):
        s, corpo = self.server, self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path == "/token":
            q = dict(urllib.parse.parse_qsl(corpo.decode()))
            s.tokens.append(q)
            if s.recusa:
                return self.responder(400, {"error": "invalid_grant"})
            return self.responder(200, {"access_token": f"passe{len(s.tokens)}", "refresh_token": "longo", "scope": enviar.PERMISSAO})
        if self.path == "/revoke":
            return self.responder(200)
        if self.headers["Authorization"] in s.vencidos:
            return self.responder(401)
        if self.path.startswith("/up/thumbnails"):
            s.capas.append(corpo)
            return self.responder(*s.capa)
        s.pedidos.append(json.loads(corpo))
        s.recebido = b""
        self.responder(200, Location=f"http://127.0.0.1:{s.server_port}/envio/{len(s.pedidos)}")

    def do_PUT(self):
        s, corpo = self.server, self.rfile.read(int(self.headers.get("Content-Length") or 0))
        faixa, total = self.headers["Content-Range"].removeprefix("bytes ").split("/")
        if self.path in s.mortos:
            return self.responder(404)
        if faixa != "*":
            assert int(faixa.split("-")[0]) == len(s.recebido), "pedaço fora do lugar"
            falha = s.falhas.pop(0) if s.falhas else None
            s.recebido += corpo[:falha[1]] if falha else corpo
            if falha:
                return self.responder(falha[0])
        if len(s.recebido) == int(total):
            return self.responder(200, {"id": "abc", "status": {"privacyStatus": s.privacidade}, "snippet": {"channelTitle": "Canal"}})
        self.responder(308, **({"Range": f"bytes=0-{len(s.recebido) - 1}"} if s.recebido else {}))

    def log_message(self, *_):
        pass


class ComServidor(unittest.TestCase):
    def setUp(self):
        s = self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Falso)
        s.tokens, s.pedidos, s.capas, s.falhas, s.mortos, s.vencidos = [], [], [], [], [], []
        s.recusa, s.privacidade, s.capa, s.recebido = False, "private", (200, {}), b""
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t, base = Path(t.name), f"http://127.0.0.1:{s.server_port}"
        for nome, valor in {"PASTA": self.t / "p", "TOKEN": base + "/token", "SAIR": base + "/revoke", "ENVIO": base + "/up", "PEDACO": 10, "ESPERAS": (0, 0),
                            "REDE": urllib.request.build_opener(urllib.request.ProxyHandler({}), enviar.SemDesvio)}.items():
            m = mock.patch.object(enviar, nome, valor)
            m.start()
            self.addCleanup(m.stop)
        (self.t / "v.mp4").write_bytes(bytes(range(35)))
        (self.t / "c.jpg").write_bytes(b"capa")
        (self.t / "f.json").write_text(json.dumps(FICHA), encoding="utf-8")
        enviar.guardar("autorizacao.json", {"client_id": "i", "client_secret": "s", "refresh_token": "longo"})

    def rodar(self, *mais):
        saida = io.StringIO()
        with mock.patch.object(sys, "argv", ["enviar.py", str(self.t / "f.json"), str(self.t / "v.mp4"), *map(str, mais)]), contextlib.redirect_stdout(saida):
            enviar.main()
        return saida.getvalue()


class Envio(ComServidor):
    def test_sem_a_palavra_enviar_nada_sai(self):
        self.assertIn("Nada foi enviado", self.rodar())
        self.assertEqual((self.s.pedidos, self.s.tokens), ([], []))

    def test_envia_privado_com_capa_e_nao_repete(self):
        self.assertIn("privado, no canal Canal", self.rodar("--enviar", "--capa", self.t / "c.jpg"))
        self.assertEqual(self.s.recebido, bytes(range(35)))
        self.assertEqual(self.s.pedidos[0]["status"], {"privacyStatus": "private", "selfDeclaredMadeForKids": False})
        self.assertEqual(self.s.capas, [b"capa"])
        self.assertIn("já subiu", self.rodar("--enviar"))
        self.assertEqual(len(self.s.pedidos), 1)

    def test_continua_do_byte_que_chegou(self):
        self.s.falhas = [(503, 4)]
        self.rodar("--enviar")
        self.assertEqual(self.s.recebido, bytes(range(35)))

    def test_rodar_de_novo_continua_o_mesmo_envio(self):
        self.s.falhas = [(503, 3), (503, 0), (503, 0), (503, 0)]
        with self.assertRaisesRegex(SystemExit, "continua de onde parou"):
            self.rodar("--enviar")
        self.assertIn("enviado como privado", self.rodar("--enviar"))
        self.assertEqual((len(self.s.pedidos), self.s.recebido), (1, bytes(range(35))))

    def test_endereco_vencido_comeca_outro(self):
        self.s.falhas = [(503, 3), (503, 0), (503, 0), (503, 0)]
        with self.assertRaises(SystemExit):
            self.rodar("--enviar")
        self.s.mortos = ["/envio/1"]
        self.rodar("--enviar")
        self.assertEqual((len(self.s.pedidos), self.s.recebido), (2, bytes(range(35))))

    def test_passe_vencido_e_renovado(self):
        self.s.vencidos = ["Bearer passe1"]
        self.rodar("--enviar")
        self.assertEqual(len(self.s.tokens), 2)

    def test_avisa_se_nao_ficou_privado_ou_se_a_capa_falhou(self):
        self.s.privacidade, self.s.capa = "public", (403, {"error": {"message": "sem permissão", "errors": [{"reason": "forbidden"}]}})
        saida = self.rodar("--enviar", "--capa", self.t / "c.jpg")
        self.assertIn("ATENÇÃO", saida)
        self.assertIn("a capa não: sem permissão", saida)

    def test_autorizacao_retirada(self):
        self.s.recusa = True
        with self.assertRaisesRegex(SystemExit, "--entrar"):
            self.rodar("--enviar")


class Autorizacao(ComServidor):
    def navegador(self, responder):
        def abrir(endereco):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(endereco).query))
            self.q = q

            def visitar():
                for extra in responder(q):
                    with contextlib.suppress(urllib.error.HTTPError):
                        enviar.REDE.open(q["redirect_uri"] + "/?" + urllib.parse.urlencode(extra), timeout=5).read()
            threading.Thread(target=visitar, daemon=True).start()
        (self.t / "app.json").write_text('{"installed": {"client_id": "i", "client_secret": "s"}}', encoding="utf-8")
        return mock.patch.object(enviar.webbrowser, "open", abrir)

    def test_entra_e_ignora_visita_estranha(self):
        with self.navegador(lambda q: [{"state": "outro", "code": "falso"}, {"state": q["state"], "code": "bom"}]), contextlib.redirect_stdout(io.StringIO()):
            enviar.entrar(self.t / "app.json")
        self.assertEqual((self.s.tokens[0]["code"], self.q["scope"], self.q["code_challenge_method"]), ("bom", enviar.PERMISSAO, "S256"))
        self.assertEqual(enviar.ler("autorizacao.json")["refresh_token"], "longo")
        if sys.platform != "win32":
            self.assertEqual((enviar.PASTA / "autorizacao.json").stat().st_mode & 0o777, 0o600)

    def test_recusar_no_navegador_nao_guarda_nada(self):
        (enviar.PASTA / "autorizacao.json").unlink()
        with self.navegador(lambda q: [{"state": q["state"], "error": "access_denied"}]), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            enviar.entrar(self.t / "app.json")
        self.assertIsNone(enviar.ler("autorizacao.json"))

    def test_sair_apaga(self):
        with contextlib.redirect_stdout(io.StringIO()):
            enviar.sair()
        self.assertIsNone(enviar.ler("autorizacao.json"))

    def test_nunca_guarda_dentro_do_projeto(self):
        with mock.patch.object(enviar, "PASTA", RAIZ / "x"), self.assertRaises(SystemExit):
            enviar.guardar("autorizacao.json", {})
        self.assertFalse((RAIZ / "x").exists())


class Ficha(unittest.TestCase):
    def test_ficha_do_episodio_1(self):
        self.assertEqual(enviar.conferir(json.loads((RAIZ / "cenas/episodios/01-caderno-youtube.json").read_text(encoding="utf-8")))[1], [])

    def test_recusa(self):
        for mudanca in ({"titulo": "x" * 101}, {"descricao": "é" * 2501}, {"descricao": "<b>"}, {"infantil": None}, {"tags": "a"}, {"privacidade": "public"}):
            with self.subTest(mudanca):
                self.assertTrue(enviar.conferir({**FICHA, **mudanca})[1])


if __name__ == "__main__":
    unittest.main()
