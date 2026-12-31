import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import equipe_para_colar


class EquipeParaColar(unittest.TestCase):
    def test_arquivo_em_dia(self):
        guardado = (RAIZ / "equipe/PARA-COLAR.md").read_text(encoding="utf-8")
        self.assertEqual(guardado, equipe_para_colar.montar(), "rode scripts/equipe_para_colar.py")

    def test_tem_os_onze_cargos_e_nada_do_claude_code(self):
        texto = equipe_para_colar.montar()
        self.assertEqual(texto.count("## Cargo: "), 11)
        self.assertNotIn("$ARGUMENTS", texto)
        self.assertNotIn("\ntools:", texto)


if __name__ == "__main__":
    unittest.main()
