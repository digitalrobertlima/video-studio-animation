"""Rode com: python -m unittest discover tests"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import acabar  # noqa: E402
import legendas  # noqa: E402


def ditas(texto, passo=0.4):
    return [{"p": p, "t": round(i * passo, 3), "ate": round(i * passo + 0.3, 3)} for i, p in enumerate(texto.split())]


def textos(blocos):
    return [" ".join(p["p"] for p in b) for b in blocos]


class Alinhar(unittest.TestCase):
    def test_a_escrita_vem_do_roteiro(self):
        palavras, avisos = legendas.alinhar("Seu Zé anota, hoje.".split(), ditas("Seusé anota hoje"))
        self.assertEqual([p["p"] for p in palavras], ["Seu", "Zé", "anota,", "hoje."])
        self.assertEqual((palavras[0]["t"], palavras[1]["ate"], avisos), (0, 0.3, []))

    def test_palavra_repetida_no_trecho_trocado(self):
        palavras, _ = legendas.alinhar("a casa a".split(), ditas("acasaa"))
        self.assertEqual([p["t"] for p in palavras], sorted({p["t"] for p in palavras}))
        self.assertEqual(palavras[-1]["ate"], 0.3)

    def test_avisa_o_que_sobrou_faltou_ou_mudou(self):
        palavras, avisos = legendas.alinhar("ninguém manda.".split(), ditas("ninguém manda nele."))
        self.assertEqual([p["p"] for p in palavras], ["ninguém", "manda", "nele."])
        self.assertIn("nele", avisos[0])
        self.assertIn("sozinho", legendas.alinhar("manda sozinho".split(), ditas("manda"))[1][0])
        self.assertIn("imagina", legendas.alinhar(["imagine"], ditas("imagina"))[1][0])

    def test_pausa_do_roteiro_nao_vira_palavra(self):
        self.assertEqual(legendas.do_roteiro({"cenas": [{"fala": "assim: [0.4] um"}]}), ["assim:", "um"])


class Legenda(unittest.TestCase):
    def test_quebra_na_pontuacao_e_no_tamanho(self):
        b = acabar.blocos(ditas("Seu Zé anota. Se alguém arranca uma folha inteira"), 20)
        self.assertEqual(textos(b)[0], "Seu Zé anota.")
        self.assertTrue(all(len(t) <= 20 for t in textos(b)))
        self.assertEqual(" ".join(textos(b)), "Seu Zé anota. Se alguém arranca uma folha inteira")

    def test_uma_palavra_acesa_por_vez_sem_sobrepor(self):
        linhas = acabar.legenda(ditas("um dois três. quatro"), 30)
        self.assertEqual(len(linhas), 4)
        self.assertTrue(all(x.count(acabar.AMARELO) == 1 for x in linhas))
        tempos = [x.split(",")[1:3] for x in linhas]
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(tempos, tempos[1:])))

    def test_texto_nao_vira_comando(self):
        self.assertEqual(acabar.limpo("{\\b1}oi"), "(/b1)oi")
        self.assertEqual(acabar.relogio(61.239), "0:01:01.24")


class Titulo(unittest.TestCase):
    def test_separa_o_destaque(self):
        self.assertEqual(acabar.linhas_do_titulo("E se arrancarem *a folha*?"), [("E se arrancarem", False), ("a folha?", True)])
        self.assertEqual(acabar.linhas_do_titulo("*Mentiu*! E agora?"), [("Mentiu!", True), ("E agora?", False)])
        self.assertEqual(acabar.linhas_do_titulo("Oi"), [("Oi", True)])

    def test_texto_comprido_encolhe_para_caber(self):
        for estilo, (_, _, grande, _, cabe) in acabar.ESTILOS.items():
            linhas = acabar.titulo(estilo, "*comprido*", 540, 300, lambda t, letra, corpo: cabe * 2)
            self.assertIn(f"\\fs{grande / 2:.0f}\\", linhas[-1])


class Imagem(unittest.TestCase):
    def test_marcas(self):
        self.assertEqual(acabar.segundo("folha+0.8", {"folha": 4}), 4.8)
        self.assertEqual(acabar.segundo("inicio", {}), 0)
        with self.assertRaises(SystemExit):
            acabar.segundo("nada", {"folha": 4})

    def test_foco_desliza_entre_os_pontos(self):
        foco = [(2, 0.6), (1, 0.4)]
        self.assertEqual([round(acabar.centro(foco, t), 2) for t in (0, 1, 1.5, 2, 9)], [0.4, 0.4, 0.5, 0.6, 0.6])
        self.assertEqual(acabar.centro([], 3), 0.5)

    @unittest.skipUnless(shutil.which("ffmpeg"), "precisa do ffmpeg")
    def test_do_comeco_ao_fim(self):
        for estilo in acabar.ESTILOS:
            with self.subTest(estilo):
                self.acabar(estilo)

    def acabar(self, estilo):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:r=12:d=1", "-f", "lavfi", "-i", "sine=d=1", "-shortest", t / "v.mp4"], check=True)
            (t / "p.json").write_text(json.dumps(ditas("olá rua")), encoding="utf-8")
            (t / "t.json").write_text('{"meio": 0.5}', encoding="utf-8")
            (t / "a.json").write_text(json.dumps({"chamada": "E *aí*?", "estilo": estilo, "foco": [["inicio", 0.2], ["meio", 0.8]], "capas": [{"texto": "*Oi*", "quando": "meio"}]}), encoding="utf-8")
            subprocess.run([sys.executable, RAIZ / "scripts/acabar.py", t / "a.json", t / "v.mp4", t / "p.json", t / "s", "--tempos", t / "t.json"], check=True, stdout=subprocess.DEVNULL)
            for nome, tamanho in {"deitado.mp4": "1920,1080", "em-pe.mp4": "1080,1920", "capa-1.jpg": "1280,720", "capa-1-em-pe.jpg": "1080,1920"}.items():
                r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-of", "csv=p=0", t / "s" / nome], stdout=subprocess.PIPE, text=True, check=True).stdout
                self.assertIn(tamanho, r)
                self.assertEqual("audio" in r, nome.endswith("mp4"))


if __name__ == "__main__":
    unittest.main()
