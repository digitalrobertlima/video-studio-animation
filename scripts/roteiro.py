"""Transforma um texto em filme: divide em cenas, escolhe um modelo para cada uma e confere tudo. Só regras simples, nenhuma IA.

Uso: python scripts/roteiro.py texto.txt    (mostra a divisão)
Os desenhos ficam em mapa/modelos.js, com os mesmos nomes. Quem chega aqui pode ser um texto comum ou a resposta de qualquer IA.
"""
import json
import re
import sys
import time
from pathlib import Path

import criar

RAIZ = Path(__file__).resolve().parent.parent
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".ttf": "font/ttf", ".json": "application/json", ".jpg": "image/jpeg"}
FORMATOS = {"em-pe": [1080, 1920], "deitado": [1920, 1080]}
FPS, MAX_CENAS, MAX_FALA = 24, 60, 160
QUEM = {"senhora": "Senhora", "jovem": "Rapaz"}
HUMOR = {"alegre": "Alegre", "normal": "Séria", "preocupada": "Preocupada", "assustada": "Assustada"}
# campo: (rótulo, letras no máximo ou lista de opções, valor inicial, pode ficar vazio)
MODELOS = {
    "mensagem": ("Mensagem no celular", {"nome": ("Quem mandou", 16, "Desconhecido", 0), "texto": ("Mensagem", 90, "Oi, preciso de ajuda.", 0), "resposta": ("Resposta", 40, "", 1)}),
    "dinheiro": ("Dinheiro", {"valor": ("Valor", 14, "R$ 500", 0), "acao": ("O que acontece", {"chega": "Chega", "some": "Vai embora"}, "chega", 0)}),
    "contas": ("De conta em conta", {"a": ("Primeiro cofre", 10, "Conta 1", 0), "b": ("Segundo cofre", 10, "Conta 2", 0), "c": ("Terceiro cofre", 10, "Conta 3", 1)}),
    "parte": ("Quantos de cada 100", {"parte": ("Quantos ficam", (0, 100), "10", 0), "total": ("De quantos", (2, 100), "100", 0), "rotulo": ("Palavra embaixo", 16, "", 1)}),
    "numero": ("Número grande", {"valor": ("Número", 16, "100", 0), "rotulo": ("Palavra embaixo", 24, "", 1)}),
    "golpista": ("Golpista", {"texto": ("Palavra na frente", 14, "Golpe", 1)}),
    "pessoa": ("Pessoa", {"quem": ("Quem", QUEM, "senhora", 0), "humor": ("Como está", HUMOR, "normal", 0)}),
    "porta": ("A porta abre", {"placa": ("Placa da porta", 10, "", 1), "quem": ("Quem entra", QUEM, "jovem", 0), "humor": ("Como está", HUMOR, "alegre", 0)}),
    "botao": ("Botão no celular", {"app": ("Nome do aplicativo", 18, "Seu banco", 0), "titulo": ("O que aparece", 30, "", 1), "botao": ("Texto do botão", 24, "Confirmar", 0)}),
    "cadeado": ("Cofre trancado", {"placa": ("Placa do cofre", 10, "Conta", 1), "texto": ("Palavra embaixo", 16, "Protegido", 0)}),
    "prova": ("Papel com a prova", {"fonte": ("De onde vem", 28, "", 1), "data": ("Data", 14, "", 1), "frase": ("Frase", 120, "", 0), "destaque": ("Parte marcada", 60, "", 1)}),
    "palavra": ("Palavra gigante", {"texto": ("Palavras", 34, "Atenção", 0)}),
    "pergunta": ("Pergunta", {"quem": ("Quem", QUEM, "senhora", 0)}),
}
VAZIAS = set("a à ao aos as às o os e é em um uma uns umas de do da dos das no na nos nas que se por para pra pro com sem mas ou eu ele ela eles elas você vocês seu sua seus "
             "suas meu minha isso isto esse essa este esta aquele aquela já não nem só mais muito muita também quando como onde porque então foi ser são está estão era vai vão tem têm "
             "ter há lhe me te nós lá aí aqui sobre entre até depois antes hoje agora todo toda todos todas cada outro outra pode podem fica faz ainda sempre nunca tudo nada".split())




def limpo(t):
    """Só o que as letras do estúdio sabem desenhar: sem emoji nem marcas invisíveis."""
    t = t.translate({0x201c: '"', 0x201d: '"', 0x2018: "'", 0x2019: "'", 0x2013: "-", 0x2014: ",", 0x2026: "...", 0xa0: " "})
    return " ".join("".join(c if c.isspace() or 32 <= ord(c) < 127 or 0xa1 <= ord(c) <= 0xff else "" for c in t).split())


def frases(texto):
    """Uma cena por frase. Frase comprida demais é cortada na vírgula."""
    saida = []
    for linha in texto.splitlines():
        linha = limpo(re.sub(r"^\s*(?:[-*#>•]+|\d+[.)])\s+", "", linha)).replace("**", "")
        for f in re.split(r"(?<=[.!?])[\"']?\s+(?=[\"'\w])", linha):
            # "R$ 5. mil" não existe, mas "Sr. José" sim: um pedaço de até 3 letras não é frase.
            if saida and re.search(r"\b(?:Sr|Sra|Dr|Dra|art|n)\.$", saida[-1], re.I):
                saida[-1] += " " + f
            elif re.search(r"\w", f):
                saida += _encurtar(f)
    return saida


def _encurtar(f, alvo=95):
    if len(f) <= alvo:
        return [f]
    cortes = [m.end() for m in re.finditer(r"[,;:]\s+", f)] or [m.start() for m in re.finditer(r"\s(?:e|mas|porque|que)\s", f)] or [m.start() for m in re.finditer(r"\s", f)]
    if not cortes:
        return [f[:MAX_FALA]]
    c = min(cortes, key=lambda i: abs(i - len(f) / 2))
    if len(f) <= MAX_FALA and min(c, len(f) - c) < 20:
        return [f]
    return _encurtar(f[:c].strip()) + _encurtar(f[c:].strip())


def _forte(f, letras=24, quantas=4):
    """O fim da frase, que é onde costuma estar a força dela, sem começar por palavra pequena."""
    p = [re.sub(r"[^\w$%-]", "", x) for x in f.split()]
    p = [x for x in p if x][-quantas:]
    while len(p) > 1 and (p[0].lower() in VAZIAS or len(" ".join(p)) > letras):
        p.pop(0)
    return " ".join(p)[:letras]


VALOR = r"R\$\s?\d[\d.]*(?:,\d+)?(?:\s(?:mil|milhões|milhão|bilhões|bilhão))?"


def _candidatas(f, ultima):
    """Os modelos que combinam com a frase, do mais certeiro para o mais geral."""
    m, achou = f.lower(), []
    def tem(p):
        return re.search(rf"\b(?:{p})", m)
    aspas = re.search(r"\"([^\"]{3,90})\"", f) or re.search(r"(?:mensagem|escreve\w*|manda\w*|diz\w*|disse|chega)[^:]{0,40}:\s*(.{3,90})$", f, re.I)
    valor = re.search(VALOR, f)
    de = re.search(r"\b(\d{1,3}) (?:de|em|a) cada (\d{1,3})\b", m), re.search(r"\bde cada (?:r\$ ?)?(\d{1,3})\D{1,60}?(\d{1,3})\b", m)
    pessoa = "jovem" if tem("filho|neto|rapaz|jovem|menino|amigo|homem|pai\\b") else "senhora"
    if aspas:
        achou.append(("mensagem", {"texto": aspas[1].strip(' ."') + ("?" if aspas[1].endswith("?") else "."), "nome": "Filho?" if tem("filho|mãe|pai\\b") else "Banco?" if tem("banco|gerente|conta") else "Desconhecido"}))
    if de[0] or de[1]:
        parte, total = (de[0][1], de[0][2]) if de[0] else (de[1][2], de[1][1])
        if 2 <= int(total) <= 100 and int(parte) <= int(total):
            achou.append(("parte", {"parte": parte, "total": total, "rotulo": "voltaram" if tem("volt|devolv") else ""}))
    if tem("banco central|segundo (?:o|a)|pesquisa|a lei|dados d|relatório"):
        achou.append(("prova", {"frase": f[:120], "fonte": "Banco Central" if tem("banco central") else "", "destaque": _forte(f, 40, 3)}))
    if tem("(?:de|em|uma) conta (?:em|para|a) (?:conta|outra)|passa\\w* (?:por|de)|transfer|rastr|outras? contas?"):
        achou.append(("contas", {}))
    if valor:
        achou.append(("numero" if re.search(r"mil|bi", valor[0]) else "dinheiro", {"valor": valor[0], **({} if re.search(r"mil|bi", valor[0]) else {"acao": "some" if tem("perd|some|sumi|foi embora|rouba|tir|lev|sai") else "chega"})}))
    n = re.search(r"\d[\d.]*(?:,\d+)?\s?%", f) or re.search(r"\b\d[\d.]{2,}\b", f)
    if n and not valor and not (de[0] or de[1]):
        achou.append(("numero", {"valor": n[0].replace(" ", ""), "rotulo": _forte(f[n.end():] or " ", 22, 2) if f[n.end():].strip(" .!?") else ""}))
    if tem("porta|chegou em casa|entr(?:a|ou) (?:em|na|pela)|visita"):
        achou.append(("porta", {"quem": pessoa}))
    if tem("golp|bandid|ladr|criminos|frauda|estelionat|falso"):
        achou.append(("golpista", {"texto": "Golpe" if tem("golp") else "Falso" if tem("falso") else "Cuidado"}))
    if tem("desligue|ligue|atend|telefon|lig(?:a|ou) (?:e|para|dizendo)|ligação"):
        achou.append(("botao", {"app": "Ligação", "titulo": "Número desconhecido" if not tem("ligue") else "", "botao": "Desligar" if tem("desligue") else "Ligar" if tem("ligue") else "Atender"}))
    if tem("apert|cliqu|clica|toque|toca\\w* em|botão|contest|aplicativo|site|link"):
        achou.append(("botao", {"botao": "Contestar" if tem("contest") else "Abrir o link" if tem("link") else "Confirmar", "app": "Seu banco" if tem("banco|pix|contest") else "Seu celular"}))
    if tem("bloque|senha|proteg|segur[oa]|tranc|cadeado"):
        achou.append(("cadeado", {"texto": "Bloqueado" if tem("bloque") else "Senha" if tem("senha") else "Protegido"}))
    if tem("mensage|whats|número novo") and not aspas:
        achou.append(("mensagem", {"texto": "Oi! Este é o meu número novo." if tem("número") else "Oi! Preciso falar com você."}))
    if ultima and f.endswith("?"):
        achou.insert(0, ("pergunta", {"quem": pessoa}))
    if tem("dinheiro|pix|pag(?:a|ou|ue)|salário|moeda"):
        achou.append(("dinheiro", {"valor": "Dinheiro", "acao": "some" if tem("perd|some|sumi") else "chega"}))
    humor = "assustada" if tem("susto|medo|desesper|golpe|perd") else "preocupada" if tem("preocup|perigo|dúvida|cuidado|triste|erro") else "alegre" if tem("feliz|alegr|consegui|parabéns|volt|bom|boa") else "normal"
    if tem("mãe|pai\\b|filh|avó|avô|net[oa]|famíli|pessoa|gente|senhora|vizinh|amig"):
        achou.append(("pessoa", {"quem": pessoa, "humor": humor}))
    if f.endswith("?"):
        achou.append(("pergunta", {"quem": pessoa}))
    return [*achou, ("palavra", {"texto": _forte(f)}), ("pessoa", {"quem": "jovem", "humor": humor}), ("dinheiro", {"valor": "Dinheiro"})]


def montar(texto):
    """O texto comum vira cenas. Duas cenas iguais nunca ficam lado a lado."""
    fs, cenas = frases(texto), []
    if not fs:
        raise criar.Recusado("Escreva ou cole o texto do vídeo.")
    if len(fs) > MAX_CENAS:
        raise criar.Recusado(f"O texto tem {len(fs)} frases. Um vídeo aceita até {MAX_CENAS}. Divida em dois.")
    for i, f in enumerate(fs):
        recentes = [c["tipo"] for c in cenas[-2:]]
        opcoes = _candidatas(f, i == len(fs) - 1)
        tipo, campos = next((o for o in opcoes if o[0] not in recentes[-1:] and (o[0] in ("mensagem", "parte", "numero") or o[0] not in recentes)), opcoes[-3])
        cenas.append(_cena({"tipo": tipo, "fala": f, "campos": campos}, i))
    return cenas


def _campo(nome, regra, v, onde):
    rotulo, limite, inicial, vazio = regra
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = f"{v:g}"
    if not isinstance(v, str) or not v.strip():
        return "" if vazio and v is not None else inicial
    v = limpo(v)
    if isinstance(limite, dict):
        return v if v in limite else inicial
    if isinstance(limite, tuple):
        if not v.isdecimal() or not limite[0] <= int(v) <= limite[1]:
            raise criar.Recusado(f"{onde}: “{rotulo}” precisa ser um número de {limite[0]} a {limite[1]}.")
        return str(int(v))
    if len(v) > limite:
        raise criar.Recusado(f"{onde}: “{rotulo}” pode ter até {limite} letras, e veio com {len(v)}.")
    return v or inicial


def _cena(c, i):
    onde = f"Cena {i + 1}"
    if not isinstance(c, dict) or not isinstance(c.get("tipo"), str) or c["tipo"] not in MODELOS:
        raise criar.Recusado(f"{onde}: não conheço esse modelo de cena.")
    fala = limpo(c["fala"]) if isinstance(c.get("fala"), str) else ""
    if not re.search(r"\w", fala):
        raise criar.Recusado(f"{onde}: falta escrever o que é falado.")
    if len(fala) > MAX_FALA:
        raise criar.Recusado(f"{onde}: a fala pode ter até {MAX_FALA} letras. Divida em duas cenas.")
    d = c.get("campos") if isinstance(c.get("campos"), dict) else {}
    regras = MODELOS[c["tipo"]][1]
    campos = {k: _campo(k, r, d.get(k), onde) for k, r in regras.items()}
    if c["tipo"] == "numero" and not re.search(r"\d", campos["valor"]):
        raise criar.Recusado(f"{onde}: “Número” precisa ter um número.")
    if c["tipo"] == "parte" and int(campos["parte"]) > int(campos["total"]):
        raise criar.Recusado(f"{onde}: “Quantos ficam” não pode passar de “De quantos”.")
    if c["tipo"] == "prova":
        campos["frase"] = campos["frase"] or fala[:120]
    return {"tipo": c["tipo"], "fala": fala, "campos": campos}


def conferir(cenas):
    if not isinstance(cenas, list) or not 1 <= len(cenas) <= MAX_CENAS:
        raise criar.Recusado(f"Um vídeo tem de 1 a {MAX_CENAS} cenas.")
    return [_cena(c, i) for i, c in enumerate(cenas)]


def ler(texto):
    """Texto comum ou resposta de IA: quem decide é o que veio. Devolve as cenas."""
    if not isinstance(texto, str) or len(texto) > 60_000:
        raise criar.Recusado("O texto é grande demais.")
    m = re.search(r"\{\s*\"cenas\".*\}|\[\s*\{.*\}\s*\]", texto, re.S)
    if not m:
        if re.search(r"\"(?:fala|tipo|cenas)\"\s*:", texto):
            raise criar.Recusado("A resposta da IA veio cortada. Copie ela inteira e cole de novo.")
        return montar(texto)
    try:
        d = json.loads(m[0])
    except (ValueError, RecursionError):
        raise criar.Recusado("A resposta da IA veio cortada ou com erro. Copie ela inteira e cole de novo.") from None
    return conferir(d["cenas"] if isinstance(d, dict) else d)


def segundos(fala):
    """Tempo de leitura em voz calma, para a prévia e para o vídeo sem voz."""
    return round(max(1.7, len(fala) / 14.5 + 0.35 + 0.15 * len(re.findall(r"[,;:]", fala))), 2)


def tempos(cenas):
    """Tempos sem voz. "corte" é quando a imagem troca, um pouco antes da fala."""
    t, fs = 0.25, []
    for c in cenas:
        d = segundos(c["fala"])
        fs.append({"inicio": round(t, 3), "ate": round(t + d - 0.25, 3), "corte": round(max(0, t - 0.15), 3), "fala": c["fala"]})
        t += d
    return {"frases": fs, "fim": round(t + 0.9, 3)}


def spec(cenas, formato, titulo, voz):
    if formato not in FORMATOS:
        raise criar.Recusado("Escolha onde o vídeo vai ser postado.")
    fim = tempos(cenas)["fim"]
    return {"filme": 1, "titulo": titulo, "formato": formato, "voz": voz, "cenas": cenas, "fps": FPS, "resolucao": FORMATOS[formato],
            "frames": {"inicio": 1, "fim": round(fim * FPS)}, "quando": time.time()}


def pedido():
    """O texto que a pessoa copia para a IA que quiser. Serve para qualquer uma, porque a volta é conferida aqui."""
    def regra(r):
        rotulo, lim, _, vazio = r
        q = " ou ".join(f'"{k}"' for k in lim) if isinstance(lim, dict) else f"número de {lim[0]} a {lim[1]}" if isinstance(lim, tuple) else f"texto de até {lim} letras"
        return f"{q}{', pode ficar vazio' if vazio else ''}"
    modelos = "\n".join(f'- "{t}" ({nome}): ' + "; ".join(f'"{k}": {regra(r)}' for k, r in cs.items()) for t, (nome, cs) in MODELOS.items())
    return f"""Você escreve vídeos curtos em português do Brasil para gente comum, inclusive quem lê pouco. Escreva um vídeo de cerca de 60 segundos sobre o assunto que está no fim.

Regras:
1. Frases curtas, uma ideia em cada uma, com até {MAX_FALA} letras. Palavras do dia a dia.
2. Cada cena puxa a outra com causa e efeito. Comece por algo que a pessoa pode perder e termine com uma ação simples ou uma pergunta.
3. Não invente número, data nem fonte. Se não tiver certeza, não use.
4. Escolha para cada frase o modelo de cena que MOSTRA o que é dito. Não repita o mesmo modelo em cenas seguidas.

Modelos de cena e seus campos (textos curtos, sem emoji):
{modelos}

Responda só com o JSON, sem explicação, exatamente neste formato:
{{"cenas": [{{"tipo": "mensagem", "fala": "Chega uma mensagem de um número novo.", "campos": {{"nome": "Filho?", "texto": "Mãe, troquei de número.", "resposta": ""}}}}, {{"tipo": "palavra", "fala": "Pare e pense.", "campos": {{"texto": "Pare e pense"}}}}]}}

Assunto do vídeo: """


EXEMPLOS = {
    "Golpe do número novo": """Chega uma mensagem: "Mãe, troquei de número."
Logo depois ele pede R$ 800, com muita pressa.
Ela quase manda o dinheiro.
Mas a porta abre, e o filho está em casa.
Quem escreveu foi um golpista.
O dinheiro enviado passa de conta em conta, bem rápido.
Se isso acontecer, abra o aplicativo do banco e conteste o Pix na hora.
Quanto antes você avisar, maior a chance de bloquear.
Antes de mandar dinheiro, ligue para o número antigo.
Qual pergunta só a sua família sabe responder?""",
    "Senha é só sua": """Alguém liga e diz que é do seu banco.
Ele conta que a sua conta corre perigo.
Depois pede a sua senha.
Pare. Desligue o telefone.
O banco nunca pede a sua senha por telefone.
Quem pede é golpista.
Procure o número que está atrás do seu cartão.
Ligue você, de outro aparelho.
Sua senha é sua, e de mais ninguém.
Para quem você vai contar isso hoje?""",
}


def da_pagina(caminho):
    """Os únicos arquivos que a página do filme pode pedir: mapa/ e fontes/. Devolve (arquivo, tipo) ou None."""
    if not re.fullmatch(r"(?:mapa|fontes)(?:/[A-Za-z0-9_][\w.-]*)+", caminho, re.A):
        return None
    f = (RAIZ / caminho).resolve()
    return (f, TIPOS[f.suffix]) if f.suffix in TIPOS and f.is_relative_to(RAIZ) and f.is_file() else None


def catalogo():
    return {"modelos": {t: {"nome": n, "campos": [{"id": k, "rotulo": r[0], "limite": r[1] if isinstance(r[1], int) else None, "numero": r[1] if isinstance(r[1], tuple) else None,
                                                   "opcoes": r[1] if isinstance(r[1], dict) else None, "inicial": r[2], "vazio": bool(r[3])} for k, r in cs.items()]} for t, (n, cs) in MODELOS.items()},
            "exemplos": EXEMPLOS, "pedido": pedido(), "fala": MAX_FALA}


if __name__ == "__main__":
    for cena in ler(open(sys.argv[1], encoding="utf-8").read()):
        print(cena["tipo"].ljust(10), cena["fala"], {k: v for k, v in cena["campos"].items() if v})
