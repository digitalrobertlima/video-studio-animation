"""Transforma o que a pessoa escolheu no celular numa cena em specs/meus/. Só gera dados: nada daqui vira código."""
import json
import math
import re
import time
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MEUS = RAIZ / "specs" / "meus"
FORMATOS = {"deitado": [1280, 720], "em-pe": [720, 1280], "quadrado": [1080, 1080]}
CORES = {"ouro": [1, 0.55, 0.12], "azul": [0.12, 0.4, 1], "verde": [0.1, 0.8, 0.35], "vermelho": [1, 0.12, 0.08], "roxo": [0.5, 0.15, 1]}
OBJETOS = ("argola", "esfera", "cubo", "aneis", "palavra")
SEGUNDOS, FPS = 3, 24


class Recusado(ValueError):
    """A mensagem aparece para a pessoa, no celular."""


def apelido(texto):
    limpo = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", limpo).strip("-")[:32].strip("-") or "video"


def guardar(spec, base):
    MEUS.mkdir(parents=True, exist_ok=True)
    while (MEUS / f"{(nome := time.strftime(f'meu-{apelido(base)}-%d%m-%H%M%S'))}.json").exists():
        time.sleep(0.3)  # duas no mesmo segundo
    spec["nome"] = nome
    with open(MEUS / f"{nome}.json", "x", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    return nome


def assunto(objeto, cor, frase, fim, em_pe):
    metal = {"cor": cor, "metalico": 1, "aspereza": 0.22}
    voltas = fim / FPS * 45  # graus, devagar
    flutuar = {"altura": 0.12, "segundos": 3}

    def girar(ini, final):
        return {"keyframes": [{"frame": 1, "rotacao": ini}, {"frame": fim + 1, "rotacao": final}], "flutuar": flutuar}

    if objeto == "argola":
        return [{"nome": "Argola", "forma": "toro", "tamanho": 1, "posicao": [0, 0, 1.7], "material": metal, "animacao": girar([90, 0, 0], [90 + voltas, voltas / 2, 0])}]
    if objeto == "cubo":
        return [{"nome": "Cubo", "forma": "cubo", "tamanho": 1.6, "posicao": [0, 0, 1.8], "material": metal, "animacao": girar([35, 35, 0], [35, 35, voltas])}]
    if objeto == "palavra":
        tamanho = min(1.6, (10 if em_pe else 16) / len(frase))
        return [{"nome": "Palavra", "forma": "texto", "texto": frase, "tamanho": tamanho, "espessura": 0.12, "posicao": [0, 0, 1.6],
                 "rotacao": [90, 0, 0], "material": {"cor": cor, "brilho": 1.6}, "animacao": {"flutuar": flutuar}}]
    esfera = {"nome": "Esfera", "forma": "esfera", "tamanho": 1.1 if objeto == "esfera" else 0.5, "posicao": [0, 0, 1.7],
              "material": metal if objeto == "esfera" else {"cor": cor, "brilho": 2.5}, "animacao": {"flutuar": flutuar}}
    if objeto == "esfera":
        return [esfera]
    aneis = [{"nome": f"Anel {i}", "forma": "toro", "tamanho": 0.9 + i * 0.35, "espessura": 0.03, "posicao": [0, 0, 1.7], "material": metal,
              "animacao": girar([90, i * 40, 0], [90 + voltas * (-1) ** i, i * 40 + voltas, 0])} for i in range(3)]
    return [esfera, *aneis]


def do_formulario(d):
    frases = d.get("frases")
    if not isinstance(frases, list) or not all(isinstance(f, str) for f in frases):
        raise Recusado("Escreva pelo menos uma frase.")
    frases = [" ".join(f.split()) for f in frases if f.strip()]
    if not 1 <= len(frases) <= 5:
        raise Recusado("Escreva de uma a cinco frases.")
    if any(len(f) > 60 for f in frases):
        raise Recusado("Cada frase pode ter até 60 letras.")
    objeto, cor, formato = d.get("objeto"), d.get("cor"), d.get("formato")
    if objeto not in OBJETOS or cor not in CORES or formato not in FORMATOS:
        raise Recusado("Falta escolher o objeto, a cor ou o formato.")
    if objeto == "palavra" and len(frases[0]) > 14:
        raise Recusado("Para virar letra em 3D, a primeira frase precisa ter até 14 letras.")
    trecho, fim, rgb = SEGUNDOS * FPS, SEGUNDOS * FPS * len(frases), CORES[cor]
    em_pe = formato == "em-pe"
    colunas = [{"nome": f"Torre {i}", "forma": "cubo", "tamanho": 1, "posicao": [x, 9 + i % 3 * 2.5, h / 2], "escala": [1, 1, h],
                "material": {"cor": [0.04, 0.05, 0.09], "aspereza": 0.3, "metalico": 0.6}}
               for i, (x, h) in enumerate((n * 2.2, 2.5 + 2 * abs(math.sin(n * 1.7))) for n in range(-6, 7))]
    legendas = frases[1:] if objeto == "palavra" else frases  # a palavra 3D já mostra a primeira
    inicio = trecho if objeto == "palavra" else 0
    return guardar({
        "fps": FPS, "resolucao": FORMATOS[formato], "amostras": 48, "frames": {"inicio": 1, "fim": fim},
        "camera": {"tipo": "orbital", "alvo": [0, 0, 1.5], "raio": 15 if em_pe or objeto == "palavra" else 10, "altura": 1.2, "angulo": -12, "voltas": 24 / 360, "lente": 50},
        "iluminacao": {"fundo": [0.01, 0.012, 0.03], "luzes": [
            {"tipo": "AREA", "posicao": [4, -4, 5], "energia": 900, "cor": [1, 0.92, 0.8], "tamanho": 3},
            {"tipo": "AREA", "posicao": [-5, 3, 4], "energia": 900, "cor": [0.35, 0.5, 1], "tamanho": 3},
            {"tipo": "AREA", "posicao": [0, 6, 6], "energia": 700, "cor": rgb, "tamanho": 4}]},
        "objetos": [{"nome": "Chao", "forma": "plano", "tamanho": 400, "material": {"cor": [0.04, 0.05, 0.09], "aspereza": 0.28}},
                    *assunto(objeto, rgb, frases[0], fim, em_pe), *colunas],
        "beats": [{"nome": f"frase {i + 1}", "inicio": inicio + i * trecho + 1, "fim": inicio + (i + 1) * trecho, "legenda": f} for i, f in enumerate(legendas)],
        "audio": None}, frases[0])


def _numeros(valor):
    if isinstance(valor, dict):
        for v in valor.values():
            yield from _numeros(v)
    elif isinstance(valor, list):
        for v in valor:
            yield from _numeros(v)
    elif isinstance(valor, (int, float)) and not isinstance(valor, bool):
        yield valor


def _inteiro(n, minimo, maximo):
    return isinstance(n, int) and not isinstance(n, bool) and minimo <= n <= maximo


def da_ia(texto):
    """Aceita a cena que outra IA escreveu, com limites. Os campos "cena" e "audio" ficam de fora: eles apontam para arquivos."""
    if not isinstance(texto, str) or len(texto) > 200_000:
        raise Recusado("O texto é grande demais para uma cena.")
    m = re.search(r"\{.*\}", texto, re.S)  # a IA às vezes embrulha o JSON em ``` ou explica antes
    try:
        d = json.loads(m[0], parse_constant=lambda _: None) if m else None
    except (ValueError, RecursionError):
        d = None
    if not isinstance(d, dict):
        raise Recusado("Isso não é uma cena completa. Copie a resposta inteira da IA, do primeiro { ao último }.")
    spec = {c: d[c] for c in ("fps", "resolucao", "frames", "amostras", "camera", "iluminacao", "objetos", "beats") if c in d}
    faltam = [c for c in ("fps", "resolucao", "frames", "camera", "iluminacao", "objetos") if c not in spec]
    if faltam:
        raise Recusado(f"Falta na cena: {', '.join(faltam)}. Peça para a IA completar.")
    quadros, res = spec["frames"], spec["resolucao"]
    if not _inteiro(spec["fps"], 1, 60):
        raise Recusado("O fps precisa ser um número de 1 a 60.")
    if not (isinstance(res, list) and len(res) == 2 and all(_inteiro(n, 64, 1920) and n % 2 == 0 for n in res)):
        raise Recusado("A resolução precisa ter dois números pares, até 1920.")
    if not (isinstance(quadros, dict) and _inteiro(quadros.get("inicio"), 0, 1) and _inteiro(quadros.get("fim"), 1, 1800)):
        raise Recusado("Os quadros precisam começar em 1 e ir até no máximo 1800.")
    if not _inteiro(spec.setdefault("amostras", 32), 1, 128):
        raise Recusado("As amostras precisam ficar entre 1 e 128.")
    if not isinstance(spec["camera"], dict) or not isinstance(spec["iluminacao"], dict) or not isinstance(spec.get("beats", []), list):
        raise Recusado("A câmera, a luz ou a narrativa veio num formato errado. Peça para a IA corrigir.")
    if not (isinstance(spec["objetos"], list) and 1 <= len(spec["objetos"]) <= 120 and all(isinstance(o, dict) for o in spec["objetos"])):
        raise Recusado("A cena precisa ter de 1 a 120 objetos.")
    if any(abs(n) > 100_000 for n in _numeros(spec)):
        raise Recusado("Tem um número grande demais na cena.")
    return guardar(spec, d["nome"] if isinstance(d.get("nome"), str) else "cena-da-ia")
