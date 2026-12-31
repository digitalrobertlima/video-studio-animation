"""O botão do YouTube no painel, com um YouTube de mentira neste computador. Nenhum teste fala com o Google."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import http.server
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "scripts"), str(RAIZ / "tests")]
import enviar  # noqa: E402
import painel  # noqa: E402
import postar  # noqa: E402
import saude  # noqa: E402
import sugerir  # noqa: E402
from criar import Recusado  # noqa: E402
from test_enviar import Falso  # noqa: E402

# O enviar.py de verdade, só com os endereços trocados.
TROCADO = """import sys, urllib.request
sys.path.insert(0, {scripts!r})
import enviar
enviar.TOKEN, enviar.ENVIO, enviar.PEDACO, enviar.ESPERAS = {base!r} + "/token", {base!r} + "/up", 10, (0, 0)
enviar.REDE = urllib.request.build_opener(urllib.request.ProxyHandler({{}}), enviar.SemDesvio)
enviar.main()
"""
TEXTOS = {"titulo": "Seu Zé", "descricao": "Olá", "tags": "bitcoin, #caderno ,", "infantil": False}


class Base(unittest.TestCase):
    def setUp(self):
        s = self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Falso)
        s.tokens, s.pedidos, s.capas, s.falhas, s.mortos, s.vencidos = [], [], [], [], [], []
        s.recusa, s.privacidade, s.capa, s.recebido = False, "private", (200, {}), b""
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        pasta = Path(t.name)
        programa = pasta / "trocado.py"
        programa.write_text(TROCADO.format(scripts=str(RAIZ / "scripts"), base=f"http://127.0.0.1:{s.server_port}"), encoding="utf-8")
        for m in (mock.patch.object(postar, "ENVIAR", programa), mock.patch.dict(os.environ, ESTUDIO_YOUTUBE=str(pasta / "conta")), mock.patch.object(enviar, "PASTA", pasta / "conta")):
            m.start()
            self.addCleanup(m.stop)
        enviar.guardar("autorizacao.json", {"client_id": "i", "client_secret": "segredo", "refresh_token": "longo"})
        self.e = painel.Estudio(pasta / "estudio-video", True)
        self.addCleanup(self.e.postagens.parar)
        self.qual = self.e.acabados.novo("Caderno", "01-caderno")
        self.onde = self.e.acabados.pasta(self.qual)
        (self.onde / "origem.mp4").write_bytes(b"origem")
        (self.onde / "pronto").mkdir()
        (self.onde / "pronto" / "em-pe.mp4").write_bytes(bytes(range(35)))
        (self.onde / "pronto" / "capa-1-em-pe.jpg").write_bytes(b"capa")
        self.escolha = {"id": self.qual, "video": "em-pe.mp4", "capa": "capa-1-em-pe.jpg"}

    def conferir(self, **mais):
        return painel.ACOES["youtube-conferir"][0](self.e, {**self.escolha, **TEXTOS, **mais})

    def enviar(self, numero, **mais):
        return painel.ACOES["youtube-enviar"][0](self.e, {**self.escolha, "numero": numero, **mais})

    def esperar(self):
        limite = time.time() + 20
        while self.e.postagens.atual and time.time() < limite:
            time.sleep(0.05)
        return self.e.postagens.lidas(self.qual)["em-pe.mp4"]


class Postar(Base):
    def test_conferir_nao_envia_e_o_envio_sai_privado(self):
        c = self.conferir()
        self.assertEqual((self.s.pedidos, self.s.tokens, c["ja"], c["tags"]), ([], [], None, ["bitcoin", "caderno"]))
        self.enviar(c["numero"])
        p = self.esperar()
        self.assertEqual((p["estado"], p["pct"], p["canal"], p["avisos"]), ("enviado", 100, "Canal", []))
        self.assertTrue(p["link"].startswith("https://studio.youtube.com/video/"))
        self.assertEqual((self.s.recebido, self.s.capas), (bytes(range(35)), [b"capa"]))
        self.assertEqual(self.s.pedidos[0]["status"], {"privacyStatus": "private", "selfDeclaredMadeForKids": False})
        self.assertIn("link", self.conferir()["ja"])
        self.assertEqual(self.e.postagens.conta()["canal"], "Canal")

    def test_sem_conferir_ou_se_algo_mudou_nao_envia(self):
        numero = self.conferir()["numero"]
        for ruim in (None, "x", 3):
            with self.assertRaises(Recusado):
                self.enviar(ruim)
        with self.assertRaises(Recusado):
            self.enviar(numero, video="origem.mp4", capa=None)
        (self.onde / "pronto" / "em-pe.mp4").write_bytes(b"outro video")
        with self.assertRaises(Recusado):
            self.enviar(numero)
        numero = self.conferir()["numero"]
        self.conferir(titulo="Outro")
        with self.assertRaises(Recusado):
            self.enviar(numero)
        self.assertEqual(self.s.pedidos, [])

    def test_recusa_o_que_nao_esta_na_lista(self):
        for ruim in ({"infantil": None}, {"titulo": ""}, {"titulo": 3}, {"descricao": "<b>"}, {"tags": [1]}, {"video": "../x.mp4"}, {"video": "ficha.json"}, {"video": []},
                     {"video": "deitado.mp4"}, {"capa": "../capa.jpg"}, {"capa": 1}, {"id": "../x"}, {"id": {}}):
            with self.assertRaises(Recusado, msg=ruim):
                self.conferir(**ruim)

    def test_um_por_vez_nao_mexe_no_video_e_da_para_parar_e_continuar(self):
        self.s.falhas = [(503, 5)] + [(503, 0)] * 10**5
        numero = self.conferir()["numero"]
        with mock.patch.object(postar, "ENVIAR", postar.ENVIAR.with_name("lento.py")):
            postar.ENVIAR.write_text((postar.ENVIAR.with_name("trocado.py")).read_text(encoding="utf-8").replace("(0, 0)", "(30, 30)"), encoding="utf-8")
            self.enviar(numero)
        for mexer in (lambda: self.enviar(numero), lambda: self.e.apagar_acabado(self.qual), lambda: self.e.pedir_acabamento(self.qual, "acabar")):
            with self.assertRaises((painel.Recusa, Recusado)):
                mexer()
        limite = time.time() + 15
        while not self.e.postagens.lidas(self.qual)["em-pe.mp4"].get("espera") and time.time() < limite:
            time.sleep(0.05)
        self.assertIn("internet", self.e.tudo()["acabados"][0]["youtube"]["em-pe.mp4"]["espera"])
        self.e.parar_postagem(self.qual)
        p = self.esperar()
        self.assertEqual(p["estado"], "parado")
        self.s.falhas = []
        self.enviar(p["numero"])
        self.assertEqual(self.esperar()["estado"], "enviado")
        self.assertEqual((len(self.s.pedidos), self.s.recebido), (1, bytes(range(35))))

    def test_janela_fechada_no_meio_aparece_como_parado(self):
        saude.gravar(self.onde / "postagens.json", {"em-pe.mp4": {"estado": "enviando", "pct": 40, "quando": 1}})
        self.assertEqual(self.e.postagens.lidas(self.qual)["em-pe.mp4"]["estado"], "parado")

    def test_avisa_se_o_youtube_nao_confirmou_o_privado(self):
        self.s.privacidade, self.s.capa = "public", (403, {"error": {"message": "sem permissão"}})
        self.enviar(self.conferir()["numero"])
        avisos = self.esperar()["avisos"]
        self.assertIn("não confirmou", avisos[0])
        self.assertIn("capa não", avisos[1])

    def test_conta(self):
        self.assertEqual(self.e.postagens.conta()["conta"], "ligada")
        self.s.recusa = True
        r = self.e.postagens.conta()
        self.assertEqual(r["conta"], "venceu")
        self.assertNotIn("segredo", json.dumps(r))
        self.enviar(self.conferir()["numero"])
        p = self.esperar()
        self.assertEqual(p["estado"], "erro")
        self.assertIn("venceu", p["erro"])
        (enviar.PASTA / "autorizacao.json").unlink()
        self.assertEqual(self.e.postagens.conta()["conta"], "falta")

    def test_acha_a_autorizacao_do_python_da_loja(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, LOCALAPPDATA=t):
            del os.environ["ESTUDIO_YOUTUBE"]
            self.assertEqual(enviar.achar_pasta(), Path(t) / "estudio-youtube")
            loja = Path(t) / "Packages" / "PythonSoftwareFoundation.Python.3.13_x" / "LocalCache" / "Local" / "estudio-youtube"
            loja.mkdir(parents=True)
            (loja / "autorizacao.json").write_text("{}")
            self.assertEqual(enviar.achar_pasta(), loja)

    def test_episodio_ja_vem_com_os_textos(self):
        d = self.e.postagens.detalhe(self.qual)
        self.assertEqual(d["titulo"], "E se arrancarem a folha do caderno?")


class Sugestoes(Base):
    def test_ideias_escritas_da_fala_ou_do_nome(self):
        d = self.e.postagens.detalhe(self.qual)
        self.assertEqual((d["de"], d["infantil"], len(d["capas"])), ("roteiro", None, 2))
        for arquivo in (RAIZ / "cenas" / "ideias").glob("*.json"):  # o que vem pronto precisa passar na conferência
            i = json.loads(arquivo.read_text(encoding="utf-8"))
            for titulo in i["titulos"]:
                self.assertEqual(enviar.conferir({"titulo": titulo, "descricao": i["descricao"], "tags": i["tags"], "infantil": False})[1], [])
            self.assertTrue(all(len(c["texto"]) <= 40 and 0 < len(c["destaque"]) <= 24 for c in i["capas"]))
        i = sugerir.ideias("", "x", "Isto é um teste simples. Quem é que prova quanto você deve no caderno do Bitcoin?")
        self.assertEqual((i["titulos"][0], i["capas"][0]), ("Quem é que prova quanto você deve no caderno do Bitcoin?", {"texto": "no caderno", "destaque": "do Bitcoin?"}))
        self.assertIn(sugerir.AVISO, i["descricao"])
        for nome, texto in (("video", ""), ("x" * 60, "a" * 5000), ("*", "* * *. <b>! ?")):
            for c in sugerir.ideias("", nome, texto)["capas"]:
                self.assertLessEqual(len(c["destaque"]), 24)

    def test_o_que_a_pessoa_escreveu_vale_mais(self):
        self.conferir(titulo="Meu título")
        self.assertEqual(self.e.postagens.detalhe(self.qual)["titulo"], "Meu título")

    def test_capas_recusam_o_que_nao_presta(self):
        capa = {"texto": "Olha", "destaque": "isto"}
        for ruim in ({"capas": []}, {"capas": [capa] * 3}, {"capas": [{}]}, {"capas": 3}, {"capas": [capa], "trocar": -1}, {"capas": [capa], "trocar": "1"}, {"capas": [capa], "video": "../x"}):
            with self.assertRaises(Recusado, msg=ruim):
                self.e.postagens.fazer_capas({"id": self.qual, "video": "em-pe.mp4", **ruim})

    @unittest.skipUnless(shutil.which("ffmpeg"), "precisa do ffmpeg")
    def test_capas_saem_no_formato_do_video(self):
        for tamanho, formato in (("320x180", (1280, 720)), ("180x320", (1080, 1920))):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=s={tamanho}:r=5:d=3", "-pix_fmt", "yuv420p", str(self.onde / "origem.mp4")], check=True)
            feitas = self.e.postagens.fazer_capas({"id": self.qual, "video": "origem.mp4", "capas": [{"texto": "Olha", "destaque": "isto"}]})["capas"]
            self.assertEqual(feitas, ["sugestao-1.jpg"])
            self.assertEqual(postar.acabar.medida(self.e.acabados.arquivo(self.qual, feitas[0])), formato)
        self.conferir(video="origem.mp4", capa="sugestao-1.jpg")

    def test_enviar_de_novo_so_se_pedir(self):
        for de_novo, pedidos in ((False, 1), (False, 1), (True, 2)):
            self.enviar(self.conferir()["numero"], de_novo=de_novo)
            self.assertEqual(self.esperar()["estado"], "enviado")
            self.assertEqual(len(self.s.pedidos), pedidos)


if __name__ == "__main__":
    unittest.main()
