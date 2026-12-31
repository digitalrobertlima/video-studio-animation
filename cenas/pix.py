"""Siga o dinheiro, abertura de "Caiu no golpe do Pix?": a câmera entra no Pix atrás do dinheiro.

Uso:
  blender --background --python-exit-code 1 --python cenas/pix.py -- --spec specs/pix/01-abertura.json --out-blend saida/c.blend

A cozinha da Dona Cida é um cenário de teatro: a parede sobe e atrás dela está o caminho do Pix, com uma porta para cada
conta. A câmera passa entre os dois personagens sem corte e corre atrás da moeda. Os quadros de cada fala vêm de "marcas".
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caderno as C  # noqa: E402
import fibra as F  # noqa: E402
import filme as V  # noqa: E402
from fibra import AZUL, FPS, OURO, caixa, fios, luz, solido, texto  # noqa: E402
from filme import CORTES, VERMELHO, aceso, camera, cilindro, juntar, mover, vazio  # noqa: E402

NADA, TUDO = (0.001,) * 3, (1,) * 3
s_ = lambda seg: round(seg * FPS)
TX = 0.0  # meio do caminho
LARANJA = (1.0, 0.24, 0.02)


def moeda(m, tam=1.0):
    """Real com cifrão nos dois lados, de frente para -Y, centro na origem."""
    g = vazio()
    ouro, fundo, letra = solido("moeda", (1, 0.55, 0.1), 0.22, 1, relevo=0.02, escala=6), solido("miolo da moeda", (0.62, 0.28, 0.04), 0.4, 1), aceso("cifrao", (1, 0.7, 0.25), 2.2)
    juntar(g, cilindro("disco", (0, 0, 0), 0.42, 0.12, ouro, "y", 64, 0.025), cilindro("miolo", (0, 0, 0), 0.34, 0.126, fundo, "y", 64, 0.01),
           texto("R$", (0, -0.072, 0), 0.36, letra, espessura=0.012), texto("R$", (0, 0.072, 0), 0.36, letra, (90, 0, 180), 0.012))
    g.scale = (tam,) * 3
    return g


def corredor(m):
    """O caminho do Pix: portas cor de laranja dos dois lados, cada uma uma conta. Devolve as portas."""
    y0, y1 = 5.2, 75
    meio = (y0 + y1) / 2
    escuro = solido("parede do corredor", (0.025, 0.03, 0.055), 0.5, relevo=0.05, escala=3)
    caixa("chao do corredor", (TX, (1.9 + y1) / 2, -0.1), (9, y1 - 1.9, 0.2), solido("chao do corredor", (0.03, 0.035, 0.06), 0.18, relevo=0.02, escala=1.5))
    for lado in (-1, 1):
        caixa("lateral", (TX + 3.0 * lado, (2.1 + y1) / 2, 2.5), (0.2, y1 - 2.1, 5.4), escuro)
        fios("faixa", [[(TX + 1.55 * lado, 5.2, 0.012), (TX + 1.55 * lado, y1, 0.012)]], 0.022, aceso("faixa", (0.05, 0.5, 1), 5), 1, "POLY")
        fios("tubos", [[(TX + (2.2 + 0.25 * k) * lado, y0, 4.2 + 0.2 * k), (TX + (2.2 + 0.25 * k) * lado, y1, 4.2 + 0.2 * k)] for k in range(3)], 0.07, m["latao"], 3, "POLY")
    caixa("teto", (TX, meio, 5.2), (6.2, y1 - y0, 0.2), escuro)
    laranja, moldura = solido("porta laranja", (0.95, 0.26, 0.02), 0.4, relevo=0.02, escala=8, verniz=0.4), solido("batente", (0.09, 0.05, 0.03), 0.5)
    caixa("fim do corredor", (TX, y1, 2.5), (6, 0.1, 5.2), aceso("fim do corredor", (0.05, 0.3, 0.9), 0.13))
    portas = []
    for i in range(15):
        y = 7.2 + 4.2 * i
        fios("arco", [[(TX - 2.88, y + 2.1, 0), (TX - 2.88, y + 2.1, 5.05), (TX + 2.88, y + 2.1, 5.05), (TX + 2.88, y + 2.1, 0)]], 0.05, aceso("arco", (0.1, 0.45, 1) if i % 2 else (0.35, 0.2, 1), 2.6), 2, "POLY")
        for lado in (-1, 1):
            x = TX + 2.88 * lado
            caixa("batente", (x, y, 1.6), (0.12, 2.0, 3.2), moldura, 0.02)
            eixo = vazio((x - 0.08 * lado, y + 0.85, 0))
            juntar(eixo, caixa("porta", (0, -0.85, 1.5), (0.1, 1.7, 2.9), laranja, 0.02), C.bola("macaneta", 0.09, m["latao"], (-0.1 * lado, -1.5, 1.45)),
                   caixa("fenda", (-0.06 * lado, -0.85, 1.9), (0.03, 0.8, 0.1), m["preto"]))
            caixa("lampada", (x - 0.12 * lado, y, 3.4), (0.1, 0.7, 0.12), aceso("luz da porta", (1, 0.55, 0.18), 6), 0.03)
            caixa("la dentro", (x - 0.055 * lado, y, 1.5), (0.02, 1.7, 2.9), aceso("la dentro", LARANJA, 1.6))
            portas.append((lado, y, eixo))
    for y in range(9, 74, 8):
        luz((TX, y, 4.9), (TX, y, 0), 150, 2.4, (0.75, 0.82, 1))
        luz((TX, y + 4, 4.7), (TX, y + 4, 0), 90, 2, (1, 0.72, 0.45))
    return portas


def cozinha(m, marcas):
    """Dona Cida manda o dinheiro para uma foto do filho. A foto cai, e quem está lá é outro."""
    fala, filho, nao, foge = (marcas[k] for k in ("saiu", "filho", "nao", "foge"))
    parede = vazio((TX, 5.0, 0))
    azulejo = solido("azulejo", (0.16, 0.42, 0.4), 0.3, verniz=0.6)
    juntar(parede, caixa("fundo", (0, 0, 2.5), (5.7, 0.12, 5.2), solido("rejunte", (0.65, 0.68, 0.6), 0.8)))
    for i in range(9):
        for j in range(8):
            juntar(parede, caixa("azulejo", (-2.48 + 0.62 * i, -0.075, 0.32 + 0.62 * j), (0.58, 0.05, 0.58), azulejo, 0.02))
    juntar(parede, caixa("prateleira", (-1.2, -0.3, 3.0), (1.9, 0.5, 0.09), m["madeira clara"], 0.02))
    for k, cor in enumerate(((0.8, 0.12, 0.05), (0.9, 0.6, 0.08), (0.1, 0.4, 0.2), (0.85, 0.8, 0.7))):
        juntar(parede, cilindro("pote", (-1.9 + 0.45 * k, -0.3, 3.26), 0.16, 0.42, solido("pote", cor, 0.3, verniz=0.5), "z", 28, 0.03))
    juntar(parede, caixa("janela", (0.1, -0.1, 3.35), (1.7, 0.1, 1.5), m["madeira clara"], 0.03), caixa("ceu", (0.1, -0.16, 3.35), (1.45, 0.02, 1.25), aceso("fim de tarde", (1, 0.42, 0.14), 2.2)),
           caixa("travessa", (0.1, -0.18, 3.35), (0.07, 0.05, 1.25), m["madeira clara"], 0.01), caixa("travessa", (0.1, -0.18, 3.35), (1.45, 0.05, 0.07), m["madeira clara"], 0.01),
           cilindro("relogio", (1.75, -0.13, 3.4), 0.36, 0.08, m["papel"], "y", 40, 0.02), cilindro("aro", (1.75, -0.1, 3.4), 0.42, 0.07, m["cera"], "y", 40, 0.02),
           fios("ponteiros", [[(1.75, -0.19, 3.66), (1.75, -0.19, 3.4), (1.92, -0.19, 3.3)]], 0.02, m["preto"], 1, "POLY"))
    caixa("piso da cozinha", (TX, 0.6, -0.04), (5.8, 8.8, 0.1), m["madeira"])
    sobe = nao + s_(1.35)  # a cozinha sobe como cenário de teatro e abre o corredor
    mover(parede, "location", [(1, (TX, 5.0, 0)), (sobe, (TX, 5.0, 0)), (sobe + 20, (TX, 5.0, 6.2))])
    cida = C.Boneco(m, (0.5, 0.1, 0.32), C.PELES[4], "coque", (0.5, 0.48, 0.46), avental=True)
    cida.g.location, cida.g.scale, cida.g.rotation_euler = (TX - 1.3, 3.55, 0), (0.95,) * 3, (0, 0, 0.62)
    cel = vazio((0.02, -0.62, 1.0), cida.g)
    cel.rotation_euler = (0.55, 0, 0)
    tela = aceso("tela do celular", (0.35, 0.7, 1), 3)
    juntar(cel, caixa("celular", (0, 0, 0), (0.34, 0.05, 0.6), m["preto"], 0.02), caixa("tela", (0, 0.03, 0), (0.3, 0.01, 0.54), tela), caixa("capa", (0, -0.03, 0), (0.32, 0.02, 0.58), m["cera"], 0.01))
    for lado in (-1, 1):
        cida.bracos[lado].rotation_euler = (0.15, 0, -0.42 * lado)
    assusta = nao + 8
    for f in range(1, s_(14), 3):
        t = f / FPS
        if f < fala + 34:
            rot = (0.32, 0, 0.04 * math.sin(t * 3))
        elif f < assusta:
            rot = (0.02 + 0.03 * math.sin(t * 4), 0, 0.25)
        else:
            rot = (-0.12, 0, 0.28 + 0.14 * math.sin((f - assusta) * 0.55) * math.exp(-(f - assusta) / 22))
        cida.cabeca.rotation_euler = rot
        cida.cabeca.keyframe_insert("rotation_euler", frame=f)
    # o sorriso dela vira do avesso quando a foto cai
    mover(cida.boca, "scale", [(1, TUDO), (assusta, TUDO), (assusta + 5, (0.9, 1, -1))])
    mover(cida.boca, "location", [(1, (0, 0, 0)), (assusta, (0, 0, 0)), (assusta + 5, (0, 0, 0.445))])
    # o golpista, de capuz, atrás da foto do filho
    preto = (0.02, 0.018, 0.03)
    ladrao = C.Boneco(m, (0.05, 0.045, 0.075), (0.03, 0.025, 0.035), "curto", preto)
    ladrao.g.location, ladrao.g.scale, ladrao.g.rotation_euler = (TX + 1.3, 3.55, 0), (1.0,) * 3, (0, 0, -0.5)
    capuz = solido("capuz", (0.05, 0.045, 0.075), 0.7, relevo=0.05, escala=20)
    juntar(ladrao.cabeca, C.bola("capuz", 0.56, capuz, (0, 0.13, 0.44), (1, 1, 1.05)))
    olho = aceso("olho do golpista", VERMELHO, 9)  # a foto na frente esconde até a hora certa
    for o in [o for o in ladrao.cabeca.children if o.name.startswith(("olho", "brilho", "boca", "nariz"))]:
        bpy.data.objects.remove(o)
    for x in (-0.15, 0.15):
        juntar(ladrao.cabeca, C.bola("olho aceso", 0.08, olho, (x, -0.42, 0.45), (1.3, 0.6, 0.62)))
    foto = vazio((0, -0.74, 1.8), ladrao.g)
    pele, cab = solido("pele da foto", C.PELES[4], 0.6), solido("cabelo da foto", (0.03, 0.02, 0.015), 0.7)
    juntar(foto, caixa("papel da foto", (0, 0, 0), (1.12, 0.04, 1.3), m["papel"], 0.02), caixa("ceu da foto", (0, -0.025, 0.05), (0.98, 0.01, 1.02), solido("ceu da foto", (0.25, 0.55, 0.8), 0.7)),
           C.bola("cabelo", 0.36, cab, (0, -0.03, 0.14), (1, 0.06, 1.02)), C.bola("rosto", 0.32, pele, (0, -0.045, 0.06), (1, 0.08, 1.05)), C.bola("camisa", 0.42, solido("camisa", (0.85, 0.35, 0.08), 0.7), (0, -0.03, -0.42), (1, 0.05, 0.42)),
           C.bola("olho", 0.035, m["preto"], (-0.11, -0.075, 0.1), (1, 0.4, 1.2)), C.bola("olho", 0.035, m["preto"], (0.11, -0.075, 0.1), (1, 0.4, 1.2)),
           fios("sorriso", [[(-0.13, -0.075, -0.04), (0, -0.08, -0.12), (0.13, -0.075, -0.04)]], 0.016, m["cera"], 3))
    mover(foto, "rotation_euler", [(1, (0, 0, 0)), (nao - 2, (0, 0, 0)), (nao + 7, (0.3, 1.1, 0.1)), (nao + 16, (1.5, 2.6, 0.2))])
    mover(foto, "location", [(1, (0, -0.74, 1.8)), (nao - 2, (0, -0.74, 1.8)), (nao + 7, (0.15, -0.95, 1.3)), (nao + 16, (0.3, -1.0, 0.05))])
    for lado in (-1, 1):
        mover(ladrao.bracos[lado], "rotation_euler", [(1, (1.0, 0, -0.5 * lado)), (nao - 2, (1.0, 0, -0.5 * lado)), (nao + 10, (0.2, 0, 0))])
    luz((TX - 0.4, 1.0, 4.6), (TX, 3.8, 1.2), 230, 1.6, (1, 0.86, 0.68))
    luz((TX + 2.6, 2.4, 3.2), (TX + 0.6, 3.6, 1.2), 60, 1, (0.6, 0.75, 1))


def fuga(m, marcas, fim, portas):
    """A moeda sai do celular, passa pela mão do golpista e rola corredor adentro. Lá na frente, vira três."""
    fala, nao = marcas["saiu"], marcas["nao"]
    fora, c = vazio(), moeda(m)
    c.parent = fora
    sai, chega, cai = fala + 14, fala + 56, nao + s_(0.75)
    a, b = Vector((TX - 1.0, 2.95, 1.25)), Vector((TX + 0.42, 2.7, 0.95))
    chao = Vector((TX + 0.1, 3.4, 0.42))
    parte, racha = cai + s_(0.95), fim - s_(3.1)
    y, pos = chao.y, {}
    for f in range(1, fim + 1):
        rola, tam = 0, 1
        if f < chega:
            u = F.suave(max(0, (f - sai) / (chega - sai)))
            p, vira, tam = a.lerp(b, u) + Vector((0, 0, 1.15 * math.sin(math.pi * u))), 2 * math.pi * u, max(0.001, min(1, (f - sai) / 8))
        elif f < cai:
            p, vira = b + Vector((0, 0, 0.05 * math.sin((f - chega) / 6))), 0.4 * math.sin((f - chega) / 9)
        elif f < parte:  # cai e quica duas vezes
            u = (f - cai) / (parte - cai)
            pulo = abs(math.cos(u * 2.5 * math.pi)) * (1 - u) ** 1.4
            p, vira = Vector((b.x + (chao.x - b.x) * u, b.y + (chao.y - b.y) * u, 0.42 + (b.z - 0.42) * pulo)), math.pi / 2 * F.suave(u)
        else:
            t = (f - parte) / FPS
            y += min(6.4, 1.6 + 3.2 * t) / FPS
            p = Vector((TX + 0.1 + 0.55 * math.sin(t * 1.7) * min(1, t), y, 0.42 + 0.06 * abs(math.sin(t * 9))))
            vira, rola = math.pi / 2 - 0.25 * math.cos(t * 1.7) * min(1, t), (y - chao.y) / 0.42
        pos[f] = p
        # de lado, a moeda gira no eixo dela mesma: é assim que uma roda anda
        fora.location, fora.rotation_euler, c.rotation_euler = p, (0, 0, vira), (0, -rola, 0)
        fora.scale = NADA if f >= racha else (tam,) * 3
        for o, canal in ((fora, "location"), (fora, "rotation_euler"), (fora, "scale"), (c, "rotation_euler")):
            o.keyframe_insert(canal, frame=f)
    # três pedaços, três contas
    yr = pos[racha].y
    prox = sorted((p for p in portas if p[1] > yr + 5), key=lambda p: p[1])
    alvos = [next(p for p in prox if p[0] == -1), next(p for p in prox if p[0] == 1), None]
    for k, alvo in enumerate(alvos):
        g, d = vazio(), moeda(m, 0.72)
        d.parent = g
        g.scale = NADA
        g.keyframe_insert("scale", frame=1)
        g.keyframe_insert("scale", frame=racha - 1)
        leva = s_(1.35) + 5 * k
        for f in range(racha, fim + 1):
            u = (f - racha) / leva
            z = 0.31 + 0.55 * abs(math.sin(min(1, u) * 3 * math.pi)) * (1 - min(1, u))
            if alvo:
                q = min(1.0, u)
                x = pos[racha].x + (TX + 3.6 * alvo[0] - pos[racha].x) * q ** 2.2
                p, vira = Vector((x, yr + (alvo[1] - yr) * (1 - (1 - q) ** 1.5), z)), math.pi / 2 - 1.2 * alvo[0] * q ** 2
            else:
                p, vira = Vector((pos[racha].x * (1 - min(1, u)) + TX * min(1, u), yr + 6.8 * (f - racha) / FPS, z)), math.pi / 2
            g.location, g.rotation_euler, d.rotation_euler = p, (0, 0, vira), (0, -(p.y - yr) / 0.3, 0)
            g.scale = NADA if alvo and u > 1.02 else TUDO
            for o, canal in ((g, "location"), (g, "rotation_euler"), (g, "scale"), (d, "rotation_euler")):
                o.keyframe_insert(canal, frame=f)
        if alvo:  # a porta abre para fora do caminho e bate depois que a moeda passa
            aberta = (0, 0, 1.75 * alvo[0])
            mover(alvo[2], "rotation_euler", [(1, (0, 0, 0)), (racha + 2, (0, 0, 0)), (racha + 14, aberta), (racha + leva, aberta), (racha + leva + 7, (0, 0, 0))])
    return pos, parte, racha


def montar(spec):
    F.preparar(spec["resolucao"], spec["amostras"], spec["titulo"])
    cena = bpy.context.scene
    fundo = next(n for n in cena.world.node_tree.nodes if n.type == "BACKGROUND")
    fundo.inputs[0].default_value, fundo.inputs[1].default_value = (0.05, 0.055, 0.09, 1), 0.5
    m, k, fim = V.materiais(), spec["marcas"], spec["frames"]["fim"]
    cena.frame_end = fim
    portas = corredor(m)
    antes = set(bpy.data.objects)
    cozinha(m, k)
    V.so_nesta_cena(antes, (1, k["vem"] - 1))
    pos, parte, racha = fuga(m, k, fim, portas)
    cam = cena.camera
    p1, p2, p4 = k["filho"] - 4, k["nao"] + s_(1.3), k["vem"] + s_(0.9)
    p5 = p4 + s_(1.9)
    # ela, o celular e o dinheiro saindo; depois os dois, até a foto cair
    camera(cam, (1, p1), [(0, (TX + 1.1, 0.2, 1.9), (TX - 1.15, 3.4, 1.35), 38, 2), (1, (TX + 0.5, -0.9, 1.9), (TX - 0.15, 3.4, 1.5), 34, 2)], F.suave)
    camera(cam, (p1 + 1, p2), [(0, (TX - 0.5, -1.9, 2.0), (TX, 3.4, 1.5), 32, 2.4), (0.6, (TX - 0.2, -1.1, 1.95), (TX + 0.3, 3.3, 1.5), 32, 2.2), (1, (TX - 0.1, 0.4, 1.9), (TX + 0.75, 3.2, 1.55), 33, 2)])
    # uma tomada só: a parede sobe, a câmera passa entre os dois e acelera pelo corredor
    pts, n, y = [], p4 - p2 - 1, 0
    for i in range(17):
        f = p2 + 1 + round(n * i / 16)
        u = F.suave(min(1, max(0, (f - p2 - 1) / (k["vem"] - p2 - 1))))
        yy = (1 - u) * -2.0 + u * (pos[f].y - 5.4)
        pts.append((i / 16, (TX + 0.12, yy, 1.95 - 0.55 * u), (TX + 0.08, max(4.2, pos[f].y + 1.0 * u), 1.35 - 0.55 * u), 30 - 4 * u, 2.6))
    camera(cam, (p2 + 1, p4), pts)
    # de frente, bem baixo: a moeda vem para cima da câmera
    n, pts = p5 - p4 - 1, []
    for i in range(9):
        f = p4 + 1 + round(n * i / 8)
        pts.append((i / 8, (TX + 1.5 - 0.3 * i / 8, pos[f].y + 3.0 - 0.9 * i / 8, 0.55), (pos[f].x * 0.7, pos[f].y - 0.3, 0.75), 27, 2.4))
    camera(cam, (p4 + 1, p5), pts)
    n, pts = fim - p5 - 1, []
    for i in range(13):
        f = p5 + 1 + round(n * i / 12)
        yy = pos[f].y if f <= racha else pos[racha].y + 0.8 * (1 - math.exp(-(f - racha) / 14))
        pts.append((i / 12, (TX + 0.45, yy - 4.9, 1.6), (TX + 0.05, yy + 2.5, 1.35), 28, 2.8))
    camera(cam, (p5 + 1, fim), pts)
    # o nome da série fecha a abertura
    y = pos[racha].y + 0.4
    letreiro = vazio((TX + 0.1, y + 1.2, 2.15))
    ouro = aceso("letreiro", (1, 0.6, 0.08), 3.2)
    juntar(letreiro, texto("SIGA O", (0, 0, 0.42), 0.62, ouro, espessura=0.05), texto("DINHEIRO", (0, 0, -0.32), 0.86, ouro, espessura=0.06))
    q = racha + s_(1.45)
    mover(letreiro, "scale", [(1, NADA), (q, NADA), (q + 7, (1.12,) * 3), (q + 11, TUDO)])
    CORTES.update((p1, p2, p4, p5, fim))
    for bloco in (cam, cam.data):
        F.cortar(bloco, CORTES)
    cena.frame_set(1)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="pix.py")
    p.add_argument("--spec", required=True)
    p.add_argument("--out-blend", required=True)
    a = p.parse_args(argv)
    destino = Path(a.out_blend).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    montar(json.loads(Path(a.spec).read_text(encoding="utf-8")))
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(destino))
    print(f"[estudio] cena salva em {destino}", flush=True)


if __name__ == "__main__":
    main()
