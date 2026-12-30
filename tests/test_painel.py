"""python -m unittest discover tests   (não precisa do Blender nem da internet)"""
import http.client
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import criar  # noqa: E402
import painel  # noqa: E402
import saude  # noqa: E402

FORM = {"frases": ["Olá, mundo", "tudo bem?"], "objeto": "aneis", "cor": "azul", "formato": "em-pe"}


class Base(unittest.TestCase):
    comandar = True

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.pasta = Path(t.name)
        antigos = criar.MEUS, painel.Estudio.comecar
        self.addCleanup(lambda: (setattr(criar, "MEUS", antigos[0]), setattr(painel.Estudio, "comecar", antigos[1])))
        criar.MEUS = self.pasta / "meus"

        def de_mentira(e, item, codigo="import time; time.sleep(60)"):
            e.processo = subprocess.Popen([sys.executable, "-c", codigo], start_new_session=True)
            e.atual, item["estado"] = item, "rodando"
        painel.Estudio.comecar = de_mentira
        self.e = painel.Estudio(self.pasta, self.comandar)
        self.addCleanup(self.e.encerrar)


class Fila(Base):
    def estados(self):
        return [(i["cena"], i["estado"]) for i in self.e.fila]

    def test_um_por_vez_e_na_ordem(self):
        for c in ("exemplo", "portal", "fibra"):
            self.e.pedir(c, "previa")
        self.e.mexer(self.e.fila[2]["id"], "primeiro")
        self.e.girar()
        self.e.girar()
        self.assertEqual(self.estados(), [("fibra", "rodando"), ("exemplo", "espera"), ("portal", "espera")])
        self.e.render("parar")
        self.e.girar()
        self.assertEqual(self.estados()[:2], [("fibra", "parado"), ("exemplo", "rodando")])

    def test_pedido_repetido_ou_desconhecido(self):
        self.e.pedir("exemplo", "previa")
        for pedido in (("exemplo", "previa"), ("nada", "previa"), ("../exemplo", "final"), ("exemplo", "x"), ("exemplo", "final", 999)):
            with self.assertRaises(painel.Recusa):
                self.e.pedir(*pedido)

    def test_janela_fechada_no_meio_volta_para_a_fila(self):
        self.e.pedir("exemplo", "previa")
        self.e.girar()
        self.e.guardar()
        self.assertEqual(painel.Estudio(self.pasta, True).fila[0]["estado"], "espera")

    def test_sem_parar_trabalha_sozinho_e_da_a_vez(self):
        self.e.girar()
        self.assertEqual(self.e.fila, [])
        self.e.ajustar(sem_parar=True)
        self.e.girar()
        sozinho = self.e.processo
        self.assertTrue(self.e.atual["sozinho"])
        self.e.pedir("exemplo", "previa")
        self.assertIsNotNone(sozinho.poll())
        self.e.girar()
        self.assertEqual(self.estados(), [("exemplo", "rodando")])

    def test_sem_parar_nao_insiste_no_que_deu_erro(self):
        self.e.ajustar(sem_parar=True)
        vistos = []
        for _ in range(20):
            self.e.girar()
            if not self.e.processo:
                break
            vistos.append(self.e.atual["cena"])
            self.e.processo.kill()
            self.e.processo.wait()
        self.assertEqual(len(vistos), len(set(vistos)))
        self.assertNotIn("teste-rapido", vistos)
        self.assertGreaterEqual(len(vistos), 4)

    def test_pausado_nao_comeca_e_a_pausa_vence(self):
        self.e.pedir("exemplo", "previa")
        self.e.render("pausar")
        self.assertTrue(saude.pausa_valida(self.pasta))
        self.e.girar()
        self.assertIsNone(self.e.processo)
        self.e.render("continuar")
        self.assertFalse(saude.pausa_valida(self.pasta))
        self.e.girar()
        self.assertIsNotNone(self.e.processo)

    def test_espera_o_render_do_github(self):
        saude.gravar(self.pasta / "progresso.json", {"estado": "renderizando", "origem": "github", "atualizado": time.time()})
        self.e.pedir("exemplo", "previa")
        self.e.girar()
        self.assertIsNone(self.e.processo)


class Calor(unittest.TestCase):
    def test_para_e_so_volta_frio(self):
        def m(graus, antes=None, **mais):
            return saude.motivo({"placa": {"graus": graus}, **mais}, "normal", antes)
        self.assertIsNone(m(77))
        self.assertEqual(m(78), "calor")
        self.assertEqual(m(72, "calor"), "calor")
        self.assertIsNone(m(69, "calor"))
        self.assertEqual(m(50, processador=90), "calor")
        self.assertEqual(m(50, energia={"tomada": False, "bateria": 25}), "bateria")
        self.assertIsNone(m(50, energia={"tomada": True, "bateria": 25}))
        self.assertIsNone(saude.motivo({}, "normal", None))


class Criar(Base):
    def test_todas_as_combinacoes_geram_cena_valida(self):
        for objeto in criar.OBJETOS:
            nome = criar.do_formulario({**FORM, "objeto": objeto, "frases": [f"{objeto} ../x", "b"]})
            d = json.loads((criar.MEUS / f"{nome}.json").read_text(encoding="utf-8"))
            self.assertRegex(nome, r"^[a-z0-9-]+$")
            self.assertTrue(all(1 <= b["inicio"] <= b["fim"] <= d["frames"]["fim"] for b in d["beats"]))
            nomes = [o["nome"] for o in d["objetos"]]
            self.assertEqual(len(nomes), len(set(nomes)))

    def test_cena_da_ia_nao_aponta_para_arquivos(self):
        boa = json.loads((criar.RAIZ / "specs" / "exemplo.json").read_text(encoding="utf-8"))
        nome = criar.da_ia("Aqui está:\n```json\n" + json.dumps({**boa, "cena": "cenas/filme.py", "audio": "/etc/passwd", "nome": "../../x"}) + "\n```")
        d = json.loads((criar.MEUS / f"{nome}.json").read_text(encoding="utf-8"))
        self.assertNotIn("cena", d)
        self.assertNotIn("audio", d)
        for ruim in ("oi", "{", "[" * 5000, json.dumps({**boa, "resolucao": [99999, 2]}), json.dumps({**boa, "frames": {"inicio": 1, "fim": 10**9}}), json.dumps({**boa, "objetos": []})):
            with self.assertRaises(criar.Recusado):
                criar.da_ia(ruim)


class Rede(Base):
    def setUp(self):
        super().setUp()
        painel.Pagina.estudio, painel.Pagina.portaria, painel.Pagina.html = self.e, painel.Portaria(self.pasta), b"oi"
        self.s = painel.ThreadingHTTPServer(("127.0.0.1", 0), painel.Pagina)
        self.s.daemon_threads = True
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (self.s.shutdown(), self.s.server_close()))
        # O teste chega por 127.0.0.1, que é "o próprio computador". Aqui ele finge ser um celular na Wi-Fi.
        original = painel.Pagina.conferir

        def de_fora(p):
            certo = original(p)
            p.daqui = False
            return certo
        painel.Pagina.conferir = de_fora
        self.addCleanup(lambda: setattr(painel.Pagina, "conferir", original))

    def pedir(self, metodo, caminho, corpo=None, **cab):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=5)
        cab = {k.replace("_", "-"): v for k, v in cab.items()}
        c.request(metodo, caminho, None if corpo is None else json.dumps(corpo), cab)
        r = c.getresponse()
        dados = r.read()
        c.close()
        return r.status, dados, r.headers

    def entrar(self):
        codigo, _, cab = self.pedir("POST", "/api/entrar", {"codigo": painel.Pagina.portaria.codigo}, X_Estudio="1")
        self.assertEqual(codigo, 200)
        return cab["Set-Cookie"].split(";")[0]

    def test_sem_codigo_nao_ve_nem_manda(self):
        for caminho in ("/tudo.json", "/prompt.txt", "/video/x.mp4"):
            self.assertEqual(self.pedir("GET", caminho)[0], 401)
        for acao in (*painel.ACOES, "esquecer"):
            self.assertEqual(self.pedir("POST", f"/api/{acao}", {}, X_Estudio="1")[0], 401)

    def test_codigo_vale_uma_vez_e_aparelho_pode_sair(self):
        velho = painel.Pagina.portaria.codigo
        chave = self.entrar()
        self.assertNotIn(chave.split("=")[1], (self.pasta / "aparelhos.json").read_text())
        self.assertEqual(self.pedir("POST", "/api/entrar", {"codigo": velho}, X_Estudio="1")[0], 403)
        codigo, corpo, _ = self.pedir("GET", "/tudo.json", Cookie=chave)
        self.assertEqual(codigo, 200)
        d = json.loads(corpo)
        self.assertNotIn("codigo", d)
        self.assertEqual(self.pedir("POST", "/api/esquecer", {"id": d["eu"]}, X_Estudio="1", Cookie=chave)[0], 200)
        self.assertEqual(self.pedir("GET", "/tudo.json", Cookie=chave)[0], 401)

    def test_cinco_erros_travam_e_trocam_o_codigo(self):
        certo = painel.Pagina.portaria.codigo
        errado = "000000" if certo != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(self.pedir("POST", "/api/entrar", {"codigo": errado}, X_Estudio="1")[0], 403)
        self.assertEqual(self.pedir("POST", "/api/entrar", {"codigo": painel.Pagina.portaria.codigo}, X_Estudio="1")[0], 429)

    def test_outro_site_nao_consegue_mandar(self):
        chave = self.entrar()
        self.assertEqual(self.pedir("POST", "/api/render", {"acao": "pausar"}, Cookie=chave)[0], 403)
        self.assertEqual(self.pedir("POST", "/api/render", {"acao": "pausar"}, Cookie=chave, X_Estudio="1", Origin="http://mau.example")[0], 403)
        self.assertEqual(self.pedir("GET", "/tudo.json", Cookie=chave, Host="mau.example")[0], 403)
        self.assertFalse(saude.ajustes(self.pasta)["pausado"])
        self.assertEqual(self.pedir("POST", "/api/render", {"acao": "pausar"}, Cookie=chave, X_Estudio="1")[0], 200)

    def test_arquivos_de_fora_nao_saem(self):
        chave = self.entrar()
        (self.pasta / "v1").mkdir()
        (self.pasta / "v1" / "video.mp4").write_bytes(b"0123456789")
        self.assertEqual(self.pedir("GET", "/video/v1.mp4", Cookie=chave, Range="bytes=2-4")[1], b"234")
        for c in ("/video/../aparelhos.json", "/aparelhos.json", "/ajustes.json", "/quadro/../../x/00001.png", "/capa/%2e%2e.png", "/video/v1.png"):
            self.assertEqual(self.pedir("GET", c, Cookie=chave)[0], 404, c)
        for ruim in ("..", "../meus", "", None, 3):
            self.assertEqual(self.pedir("POST", "/api/apagar-video", {"id": ruim}, Cookie=chave, X_Estudio="1")[0], 404)
        self.assertEqual(self.pedir("POST", "/api/apagar-video", {"id": "v1"}, Cookie=chave, X_Estudio="1")[0], 200)
        self.assertFalse((self.pasta / "v1").exists())

    def test_corpo_estranho_nao_derruba(self):
        chave = self.entrar()
        for acao in painel.ACOES:
            if acao == "limpar":
                continue
            for corpo in ([], {}, {"id": {}, "cena": [], "acao": 1, "frases": 3, "texto": 4, "ritmo": [], "sem_parar": "x"}):
                codigo = self.pedir("POST", f"/api/{acao}", corpo, Cookie=chave, X_Estudio="1")[0]
                self.assertIn(codigo, (200, 400, 404, 409, 500), (acao, corpo))
        self.assertEqual(self.pedir("GET", "/tudo.json", Cookie=chave)[0], 200)


class SoAcompanha(Rede):
    comandar = False

    def test_so_pausa(self):
        chave = self.entrar()
        self.assertEqual(self.pedir("POST", "/api/pedir", {"cena": "exemplo", "qualidade": "previa"}, Cookie=chave, X_Estudio="1")[0], 409)
        self.assertEqual(self.pedir("POST", "/api/render", {"acao": "pausar"}, Cookie=chave, X_Estudio="1")[0], 200)

    test_arquivos_de_fora_nao_saem = None


if __name__ == "__main__":
    unittest.main()
