"""O caminho sem IA: texto, cenas, voz e filme. Não abre navegador nem baixa nada."""
import json
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "tests"))
import criar  # noqa: E402
import filmar  # noqa: E402
import painel  # noqa: E402
import roteiro  # noqa: E402
from test_painel import Base  # noqa: E402


class Texto(unittest.TestCase):
    def test_exemplos_viram_filme_sem_repetir_a_cena(self):
        for texto in roteiro.EXEMPLOS.values():
            cenas = roteiro.ler(texto)
            self.assertEqual(len(cenas), len(texto.splitlines()) + (0 if "Pare. " not in texto else 1))
            for a, b in zip(cenas, cenas[1:]):
                self.assertNotEqual(a["tipo"], b["tipo"])
            self.assertEqual(roteiro.conferir(cenas), cenas)  # abrir de novo não muda nada

    def test_a_frase_escolhe_o_modelo(self):
        for frase, tipo, campo, valor in (
                ('Ele escreveu: "Preciso de ajuda"', "mensagem", "texto", "Preciso de ajuda."),
                ("Ela perdeu R$ 1.200 na hora.", "dinheiro", "acao", "some"),
                ("Só 13 de cada 100 voltam.", "parte", "parte", "13"),
                ("De cada R$ 100 roubados, só R$ 13 voltaram.", "parte", "parte", "13"),
                ("O prejuízo foi de R$ 6,49 bilhões.", "numero", "valor", "R$ 6,49 bilhões"),
                ("Isso atinge 42% das famílias.", "numero", "valor", "42%"),
                ("O dinheiro vai de conta em conta.", "contas", "a", "Conta 1"),
                ("Você já ligou hoje?", "pergunta", "quem", "senhora"),
                ("Respire fundo.", "palavra", "texto", "Respire fundo")):
            with self.subTest(frase):
                c = roteiro.ler(frase)[0]
                self.assertEqual((c["tipo"], c["campos"][campo]), (tipo, valor))

    def test_frase_comprida_e_dividida_sem_perder_palavra(self):
        t = "Quando alguém liga dizendo que é do banco e pede para você fazer uma transferência de teste, desligue na mesma hora, respire, e procure o número oficial que está atrás do cartão."
        fs = roteiro.frases(t)
        self.assertGreater(len(fs), 1)
        self.assertEqual(" ".join(fs), t)
        self.assertTrue(all(len(f) <= roteiro.MAX_FALA for f in fs))
        self.assertEqual(roteiro.frases("- Um 😀 item.\n2. Outro **forte**.\n\n"), ["Um item.", "Outro forte."])

    def test_qualquer_ia_serve_mas_tudo_e_conferido(self):
        cena = {"tipo": "palavra", "fala": "Pare.", "campos": {"texto": "Pare", "outro": "x"}, "cena": "../x.py"}
        for embrulho in ("%s", "Claro! Aqui está:\n```json\n%s\n```\nEspero que ajude."):
            self.assertEqual(roteiro.ler(embrulho % json.dumps({"cenas": [cena]}, indent=1)), [{"tipo": "palavra", "fala": "Pare.", "campos": {"texto": "Pare"}}])
        exemplo = re.search(r"\{\"cenas\".*\}\]\}", roteiro.pedido())[0]
        self.assertEqual(len(roteiro.ler(exemplo)), 2)
        for ruim in ('{"cenas": [{"tipo": "palavra", "fala": "Cort', json.dumps({"cenas": [{**cena, "tipo": "explosao"}]}), json.dumps({"cenas": [{**cena, "campos": {"texto": "x" * 200}}]}),
                     json.dumps({"cenas": [{"tipo": "parte", "fala": "a", "campos": {"parte": "50", "total": "20"}}]}), json.dumps({"cenas": []}), "", "...", None):
            with self.assertRaises(criar.Recusado):
                roteiro.ler(ruim)

    def test_todo_modelo_tem_desenho_e_foto(self):
        js = (RAIZ / "mapa" / "modelos.js").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"^(\w+)\(c?\)\{const (?:C|N|nomes)=", js, re.M)), set(roteiro.MODELOS))
        for t in roteiro.MODELOS:
            self.assertTrue((RAIZ / "mapa" / "fotos" / f"{t}.jpg").is_file(), t)

    def test_nada_do_filme_vem_da_internet(self):
        for f in [*(RAIZ / "mapa").glob("modelos.*"), RAIZ / "mapa" / "estudio.js", *(RAIZ / "mapa" / "tres").rglob("*.js")]:
            self.assertNotRegex(f.read_text(encoding="utf-8"), r"(?:from|import)\s*\(?[\"']https?:")


class Voz(unittest.TestCase):
    def test_leitura_em_voz_alta(self):
        for escrito, dito in (("Ele pede R$ 800.", "Ele pede 800 reais."), ("R$ 1.250,50 hoje", "1250 reais e 50 centavos hoje"), ("R$ 6,49 bilhões", "6,49 bilhões de reais"),
                              ("R$ 5 mil", "5 mil reais"), ("São 42% de 1.000", "São 42 por cento de 1000"), ("Só R$ 1", "Só 1 real")):
            self.assertEqual(filmar.falado(escrito), dito)

    def test_encaixa_a_gravacao_no_texto(self):
        cenas = [{"fala": "Ele pede R$ 800 agora."}, {"fala": "Ela quase manda."}]
        ditas = [{"p": p, "t": i * 0.5, "ate": i * 0.5 + 0.4} for i, p in enumerate("ele pede 800 reais agora ela quase manda".split())]
        a, b = filmar.encaixar(cenas, ditas, 4)
        self.assertEqual((a["inicio"], a["palavras"][-1], b["inicio"], len(a["palavras"])), (0, 2.0, 2.5, 5))
        self.assertEqual(a["palavras"], sorted(a["palavras"]))
        self.assertLessEqual(a["ate"], b["inicio"])
        with self.assertRaisesRegex(filmar.Falha, "não parece ser deste texto"):
            filmar.encaixar(cenas, [{**d, "p": "outra"} for d in ditas], 4)


class Painel(Base):
    def test_pedir_um_filme(self):
        cenas = painel.ACOES["roteiro"][0](self.e, {"texto": "Pare. Pense bem."})["cenas"]
        pedido = {"cenas": cenas, "formatos": ["em-pe", "deitado"], "voz": "legenda", "titulo": "Teste"}
        self.e.filmar(pedido)
        self.assertEqual([i["estado"] for i in self.e.fila], ["espera"] * 2)
        achadas = self.e.cenas()
        self.assertEqual(sorted(c["resolucao"] for c in achadas.values() if c.get("filme")), [[1080, 1920], [1920, 1080]])
        for ruim in ({"formatos": []}, {"formatos": ["em-pe"] * 2}, {"formatos": ["redondo"]}, {"voz": "clone"}, {"voz": "minha", "gravacao": "../../x"}, {"voz": "minha", "gravacao": "0" * 8}, {"cenas": [{}]}):
            with self.assertRaises((painel.Recusa, criar.Recusado)):
                self.e.filmar({**pedido, **ruim})
        partes = [b"abc", b""]
        qual = self.e.receber_fala(3, lambda n: partes.pop(0))
        self.e.filmar({**pedido, "formatos": ["em-pe"], "voz": "minha", "gravacao": qual})
        with self.assertRaises(painel.Recusa):
            self.e.receber_fala(3, lambda n: b"")
        self.assertEqual([p.name for p in (self.pasta / "vozes").iterdir()], [qual])

    def test_postar_ja_sabe_o_texto(self):
        self.e.filmar({"cenas": roteiro.ler("Pare. Pense bem."), "formatos": ["em-pe"], "voz": "legenda", "titulo": "Pare já"})
        v = self.pasta / f"{self.e.fila[0]['cena']}-0123abcd"
        v.mkdir()
        (v / "video.mp4").write_bytes(b"x")
        (v / "ficha.json").write_text(json.dumps({"cena": self.e.fila[0]["cena"], "qualidade": "final"}))
        d = self.e.acabados.detalhe(self.e.novo_acabamento(v.name)["id"])
        self.assertEqual((d["nome"], d["roteiro"]), ("Pare já", "Pare.\nPense bem."))

    def test_so_sai_o_que_a_previa_precisa(self):
        for bom in ("mapa/modelos.html", "mapa/tres/addons/loaders/TTFLoader.js", "fontes/Nunito-Black.ttf", "mapa/fotos/palavra.jpg"):
            self.assertIsNotNone(roteiro.da_pagina(bom), bom)
        for ruim in ("mapa/../scripts/painel.py", "mapa/..%2f", "scripts/painel.html", "specs/exemplo.json", "mapa", "mapa//etc/passwd", "mapa/.git", "mapa/trilha.m4a", "mapa/x\\..\\..\\a.js"):
            self.assertIsNone(roteiro.da_pagina(ruim), ruim)


if __name__ == "__main__":
    unittest.main()
