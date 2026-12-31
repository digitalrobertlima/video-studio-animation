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
import acabados  # noqa: E402
import ajudar  # noqa: E402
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


class Endereco(unittest.TestCase):
    def test_so_rede_de_casa(self):
        self.assertEqual(ajudar.arrumar_endereco(" 192.168.1.10 "), "http://192.168.1.10:8765")
        self.assertEqual(ajudar.arrumar_endereco("http://10.0.0.2:9000/x"), "http://10.0.0.2:9000")
        for ruim in ("8.8.8.8", "https://192.168.1.10", "site.com", "", "192.168.1.10:abc"):
            with self.assertRaises(ValueError):
                ajudar.arrumar_endereco(ruim)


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


class Acabamento(Base):
    def novo(self):
        (self.pasta / "v1").mkdir()
        (self.pasta / "v1" / "video.mp4").write_bytes(b"filme")
        return self.e.novo_acabamento("v1")["id"]

    def ouvido(self):
        qual = self.novo()
        saude.gravar(self.e.acabados.pasta(qual) / "palavras.json", [{"p": "Seu", "t": 0, "ate": 0.3}, {"p": "Ze", "t": 0.4, "ate": 0.7}])
        return qual

    def test_passa_na_frente_e_o_render_volta(self):
        qual = self.novo()
        self.e.pedir("portal", "final")
        self.e.pedir("exemplo", "final")
        self.e.girar()
        render = self.e.processo
        self.e.ouvir({"id": qual, "roteiro": "Seu Zé\nanota"})
        self.assertIsNotNone(render.poll())
        self.assertEqual([(i.get("etapa"), i["cena"], i["estado"]) for i in self.e.fila], [("ouvir", "V1", "espera"), (None, "portal", "espera"), (None, "exemplo", "espera")])
        self.e.girar()
        self.assertEqual(self.e.atual["acabado"], qual)
        for mexer in (lambda: self.e.ouvir({"id": qual, "roteiro": ""}), lambda: self.e.apagar_acabado(qual), lambda: self.e.corrigir({"id": qual, "palavras": []})):
            with self.assertRaises(painel.Recusa):
                mexer()

    def test_corrigir_muda_texto_e_guarda_o_tempo(self):
        qual = self.ouvido()
        with self.assertRaises(criar.Recusado):
            self.e.corrigir({"id": qual, "palavras": ["só uma"]})
        self.e.corrigir({"id": qual, "palavras": ["", " Zé "]})
        self.assertEqual(self.e.acabados.detalhe(qual)["palavras"], [{"p": "Zé", "t": 0.4, "ate": 0.7}])

    def test_final_confere_o_que_chega(self):
        qual = self.ouvido()
        bom = {"id": qual, "texto": "Quem *prova*", "destaque": "o fiado?", "estilo": "folha", "foco": "direita", "capas": [{"texto": "", "destaque": "Olha", "quando": 2.5, "lado": "meio"}]}
        capa = bom["capas"][0]
        for ruim in ({"estilo": "x"}, {"estilo": []}, {"foco": {}}, {"texto": "a" * 41}, {"capas": [capa] * 3}, {"capas": [{**capa, "quando": float("nan")}]},
                     {"capas": [{**capa, "quando": "folha"}]}, {"capas": [{**capa, "destaque": " "}]}, {"capas": [3]}):
            with self.assertRaises(criar.Recusado, msg=ruim):
                self.e.acabar({**bom, **ruim})
        self.e.acabar(bom)
        d = self.e.acabados.detalhe(qual)["acabamento"]
        self.assertEqual((d["chamada"], d["foco"], d["capas"][0]["texto"]), ("Quem prova *o fiado?*", [[0, 0.7]], "*Olha*"))

    def test_roteiro_do_episodio_ja_vem_pronto(self):
        self.assertIn("Seu Zé anota o fiado num caderno.\n", acabados.roteiro_pronto("01-caderno"))
        self.assertNotIn("[", acabados.roteiro_pronto("01-caderno"))
        self.assertEqual(acabados.roteiro_pronto("../../x"), "")


class Rede(Base):
    def setUp(self):
        super().setUp()
        painel.Pagina.estudio, painel.Pagina.portaria, painel.Pagina.html = self.e, painel.Portaria(self.pasta), b"oi"
        painel.Pagina.maquinas = painel.Maquinas(self.pasta)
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
        for caminho in ("/tudo.json", "/prompt.txt", "/video/x.mp4", "/modelos.json", "/mapa/modelos.html", "/filme/x.json"):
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

    def test_enviar_video_e_so_o_dono_ve(self):
        def mandar(caminho, dados, **cab):
            c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=5)
            c.request("POST", caminho, dados, {"X-Estudio": "1", **cab})
            with c.getresponse() as r:
                saida = r.status, json.loads(r.read())
            c.close()
            return saida
        chave = self.entrar()
        self.assertEqual(mandar("/enviar/video?nome=a.mp4", b"x")[0], 401)
        self.assertEqual(self.pedir("POST", "/enviar/video", {}, Cookie=chave)[0], 403)
        codigo, r = mandar("/enviar/video?nome=o-caderno.mp4", b"0123456789", Cookie=chave)
        self.assertEqual(codigo, 200)
        qual = r["id"]
        self.assertEqual(mandar(f"/enviar/voz?id={qual}", b"voz", Cookie=chave)[0], 200)
        for caminho in ("/enviar/voz?id=../x", "/enviar/outro", "/enviar/voz"):
            self.assertEqual(mandar(caminho, b"x", Cookie=chave)[0], 400, caminho)
        self.assertEqual(self.pedir("GET", f"/acabado/{qual}/origem.mp4", Range="bytes=1-2")[0], 401)
        self.assertEqual(self.pedir("GET", f"/acabado/{qual}/origem.mp4", Cookie=chave, Range="bytes=1-2")[1], b"12")
        d = json.loads(self.pedir("GET", f"/acabado/{qual}/tudo.json", Cookie=chave)[1])
        self.assertEqual((d["nome"], d["tem_voz"], d["estado"]), ("o caderno", True, "comeco"))
        for nome in ("ficha.json", "palavras.json", "voz.mp4", "x.mp4"):
            self.assertEqual(self.pedir("GET", f"/acabado/{qual}/{nome}", Cookie=chave)[0], 404, nome)
        self.assertEqual(self.pedir("POST", "/api/apagar-acabado", {"id": qual}, Cookie=chave, X_Estudio="1")[0], 200)
        self.assertEqual(self.pedir("GET", f"/acabado/{qual}/tudo.json", Cookie=chave)[0], 404)

    def ligar_ajudante(self):
        local = f"http://127.0.0.1:{self.s.server_port}"
        _, chave = ajudar.mandar(local, "entrar", {"codigo": painel.Pagina.portaria.codigo, "ajudante": "PC da sala"})
        return local, chave

    def test_ajudante_so_conta_o_que_faz(self):
        local, chave = self.ligar_ajudante()
        cookie = f"estudio={chave}"
        self.assertEqual(self.pedir("GET", "/tudo.json", Cookie=cookie)[0], 401)
        for acao in (*painel.ACOES, "maquina", "esquecer"):
            self.assertEqual(self.pedir("POST", f"/api/{acao}", {}, Cookie=cookie, X_Estudio="1")[0], 401)
        dono = self.entrar()
        self.assertEqual(self.pedir("POST", "/api/estado", {}, Cookie=dono, X_Estudio="1")[0], 401)
        for ruim in ({}, {"medida": 3, "estado": [], "segurando": {}, "feitos": "x", "tarefa": 1}, {"medida": {"placa": [], "energia": 1}}):
            ajudar.mandar(local, "estado", ruim, chave)
        ajudar.mandar(local, "estado", {"tarefa": "portal", "estado": "renderizando", "feitos": 3, "total": 9, "medida": {"placa": {"graus": 60}}}, chave)
        m = json.loads(self.pedir("GET", "/tudo.json", Cookie=dono)[1])["maquinas"][0]
        self.assertEqual((m["nome"], m["tarefa"], m["feitos"], m["placa"], m["pausado"]), ("PC da sala", "portal", 3, 60, False))

    def test_pausa_e_ritmo_chegam_no_ajudante(self):
        local, chave = self.ligar_ajudante()
        dono = self.entrar()
        qual = json.loads(self.pedir("GET", "/tudo.json", Cookie=dono)[1])["maquinas"][0]["id"]
        self.assertEqual(self.pedir("POST", "/api/maquina", {"id": qual, "pausado": True, "ritmo": "leve"}, Cookie=dono, X_Estudio="1")[0], 200)
        self.assertEqual(self.pedir("POST", "/api/maquina", {"id": "outra", "pausado": True}, Cookie=dono, X_Estudio="1")[0], 404)
        saude.gravar(self.pasta / "central.json", {"endereco": local, "chave": chave})
        fim, ordem = threading.Event(), {}
        fim.set()
        ajudar.avisar(self.pasta, type("P", (), {"dados": {"estado": "pronto", "cena": "portal"}}), ordem, fim)
        self.assertEqual((ordem["pausado"], ordem["ritmo"]), (True, "leve"))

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

    test_arquivos_de_fora_nao_saem = test_enviar_video_e_so_o_dono_ve = None


if __name__ == "__main__":
    unittest.main()
