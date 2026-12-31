"""Junta a equipe inteira num texto só, para colar em qualquer IA de conversa.

    python scripts/equipe_para_colar.py            grava equipe/PARA-COLAR.md
    python scripts/equipe_para_colar.py --cerebro  inclui o cérebro do canal e grava
                                                   equipe/trabalhos/para-colar.md (fora do Git)

Rode de novo sempre que mudar um cargo ou uma regra. Não usa IA nem internet.
"""
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

INICIO = """# A equipe de 12 num texto só

Copie este arquivo inteiro, cole em qualquer IA de conversa e escreva o seu pedido no fim. Gerado por `scripts/equipe_para_colar.py`: não edite aqui, mude o cargo e rode o script.

---

Você vai trabalhar como uma equipe de vídeo. Comece como o Diretor. Quando precisar de um cargo, avise em uma linha ("Agora sou o Roteirista"), faça só o trabalho dele e volte a ser o Diretor.

Como isto é uma conversa comum:
- Você não abre arquivos. Onde o texto manda ler um arquivo, use a parte dele que está aqui embaixo. O que não estiver aqui, peça ao dono.
- Onde manda gravar um arquivo, escreva o conteúdo na conversa, com o nome dele em cima, para o dono guardar.
- Você não roda programas. Não diga que renderizou, mediu ou conferiu algo que não viu.
- Sem internet, não invente fonte: marque "[sem fonte]" e diga ao dono o que procurar.
- Pare e espere a resposta dele nos quatro pontos de decisão.
"""


def corpo(caminho):
    """O texto sem o cabeçalho entre --- que só o Claude Code usa."""
    texto = caminho.read_text(encoding="utf-8")
    return re.sub(r"\A---\n.*?\n---\n", "", texto, flags=re.S).strip()


def rebaixar(texto):
    """Desce os títulos um nível, para caberem dentro de cada parte."""
    return re.sub(r"^(#+ )", r"#\1", texto, flags=re.M)


def montar(com_cerebro=False):
    partes = [INICIO.strip()]
    diretor = corpo(RAIZ / ".claude/skills/equipe/SKILL.md")
    diretor = diretor.replace("O pedido dele: $ARGUMENTS", "O pedido dele está no fim da mensagem.")
    partes.append("# PARTE 1: o Diretor\n\n" + rebaixar(diretor))
    for n, (titulo, arquivo) in enumerate((
        ("as regras (equipe/REGRAS.md)", "REGRAS.md"),
        ("a régua visual (equipe/regua-visual.md)", "regua-visual.md"),
        ("a direção de arte (equipe/direcao-de-arte.md)", "direcao-de-arte.md"),
    ), 2):
        partes.append(f"# PARTE {n}: {titulo}\n\n" + rebaixar(corpo(RAIZ / "equipe" / arquivo)))
    cargos = sorted((RAIZ / ".claude/agents").glob("*.md"))
    partes.append("# PARTE 5: os cargos")
    partes += [f"## Cargo: {c.stem}\n\n" + rebaixar(corpo(c)) for c in cargos]
    cerebro = RAIZ / "equipe" / ("cerebro.md" if com_cerebro else "cerebro-modelo.md")
    aviso = "" if com_cerebro else "Está em branco. Faça as cinco perguntas do Diretor antes da primeira peça.\n\n"
    partes.append("# PARTE 6: o cérebro do canal (equipe/cerebro.md)\n\n" + aviso + rebaixar(corpo(cerebro)))
    partes.append("# O pedido do dono\n\n(escreva aqui)")
    return "\n\n".join(partes) + "\n"


def main():
    com_cerebro = "--cerebro" in sys.argv[1:]
    if com_cerebro and not (RAIZ / "equipe/cerebro.md").exists():
        sys.exit("Falta o arquivo equipe/cerebro.md. Copie o cerebro-modelo.md e preencha.")
    saida = RAIZ / ("equipe/trabalhos/para-colar.md" if com_cerebro else "equipe/PARA-COLAR.md")
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(montar(com_cerebro), encoding="utf-8", newline="\n")
    print(f"Pronto: {saida}")


if __name__ == "__main__":
    main()
