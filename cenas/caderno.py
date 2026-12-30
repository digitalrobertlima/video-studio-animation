"""Episódio 1, "O caderno do Seu Zé": bonecos de madeira contam o que é o Bitcoin, sem depender de nada escrito.

Uso:
  blender --background --python-exit-code 1 --python cenas/caderno.py -- --spec specs/episodios/01-caderno.json --out-blend saida/c.blend

Quem não lê acompanha pelos risquinhos do fiado: cinco risquinhos é o certo; dois é a mentira.
Os quadros de cada fala vêm da spec, no campo "marcas".
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fibra as F  # noqa: E402
import filme as V  # noqa: E402
from fibra import FPS, OURO, caixa, fios, ligar, luz, solido, texto, torno  # noqa: E402
from filme import CORTES, VERDE, VERMELHO, aceso_que_some, camera, cilindro, forca, juntar, mover, vazio  # noqa: E402

NADA, TUDO = (0.001,) * 3, (1,) * 3
rnd = random.Random(5)
s_ = lambda seg: round(seg * FPS)
PELES = [(0.62, 0.36, 0.2), (0.36, 0.18, 0.09), (0.78, 0.52, 0.34), (0.2, 0.095, 0.05), (0.5, 0.27, 0.14)]


def em_pe(nome, perfil, mat, lados=48):
    """Peça torneada de pé: perfil em (altura, raio)."""
    o = torno(nome, perfil, mat, lados)
    o.rotation_euler = (0, -math.pi / 2, 0)
    return o


def bola(nome, r, mat, pos=(0, 0, 0), escala=(1, 1, 1)):
    o = torno(nome, [(-r * math.cos(t), r * math.sin(t)) for t in [math.pi * i / 20 for i in range(21)]], mat, 40)
    o.location, o.scale = pos, escala
    return o


def aparecer(o, q, em=7, tam=1.0):
    mover(o, "scale", [(1, NADA), (max(2, q), NADA), (max(2, q) + em, (tam * 1.12,) * 3), (max(2, q) + em + 4, (tam,) * 3)])


class Boneco:
    """Boneco de madeira torneada, com 2,3 de altura, de frente para -Y. A cabeça e os braços se mexem."""

    def __init__(self, m, roupa, pele, cabelo="curto", cor_cabelo=(0.03, 0.02, 0.015), avental=False, bigode=False):
        self.g = vazio()
        r = solido("roupa", roupa, 0.5, relevo=0.05, escala=20, verniz=0.25)
        p = solido("pele", pele, 0.42, verniz=0.3)
        c = solido("cabelo", cor_cabelo, 0.55, relevo=0.15, escala=16)
        self.p, self.r = p, r
        juntar(self.g, em_pe("corpo", [(0, 0), (0, 0.5), (0.06, 0.56), (0.5, 0.52), (1.0, 0.42), (1.25, 0.32), (1.36, 0.16), (1.38, 0)], r))
        self.cabeca = vazio((0, 0, 1.36), self.g)
        k = self.cabeca
        juntar(k, bola("cabeca", 0.44, p, (0, 0, 0.4), (1, 1, 1)))
        for x in (-0.15, 0.15):
            juntar(k, bola("olho", 0.052, m["preto"], (x, -0.405, 0.45), (1, 0.6, 1.25)), bola("brilho do olho", 0.014, m["branco"], (x + 0.015, -0.44, 0.475)))
        juntar(k, bola("nariz", 0.055, p, (0, -0.445, 0.36)))
        for x in (-0.44, 0.44):
            juntar(k, bola("orelha", 0.085, p, (x, 0, 0.4), (0.5, 1, 1)))
        self.boca = fios("boca", [[(-0.1, -0.425, 0.245), (0, -0.445, 0.2), (0.1, -0.425, 0.245)]], 0.014, m["cera"], 3)
        juntar(k, self.boca)
        if bigode:
            juntar(k, fios("bigode", [[(-0.24, -0.37, 0.235), (-0.12, -0.45, 0.3), (0, -0.465, 0.27), (0.12, -0.45, 0.3), (0.24, -0.37, 0.235)]], 0.045, solido("bigode", (0.55, 0.53, 0.5), 0.6, relevo=0.2, escala=30), 3))
        topo = lambda a0, raio=0.465: [(raio * math.cos(t), raio * math.sin(t)) for t in [a0 * i / 12 for i in range(13)]][::-1]
        if cabelo == "bone":
            b = solido("bone", (0.09, 0.2, 0.42), 0.6, relevo=0.05, escala=30)
            cap = em_pe("bone", topo(1.2, 0.475), b)
            cap.location, cap.rotation_euler = (0, 0.02, 0.44), (0.12, -math.pi / 2, 0)
            juntar(k, cap, bola("aba", 0.3, b, (0, -0.4, 0.66), (1.05, 0.85, 0.1)), bola("botao", 0.04, b, (0, 0, 0.88)))
        else:
            cap = em_pe("cabelo", topo(1.45), c)
            cap.location, cap.rotation_euler = (0, 0.035, 0.42), (0.3, -math.pi / 2, 0)
            juntar(k, cap)
            if cabelo == "coque":
                juntar(k, bola("coque", 0.2, c, (0, 0.18, 0.93)))
            if cabelo == "comprido":
                for x in (-0.36, 0.36):
                    juntar(k, bola("mecha", 0.17, c, (x, 0.14, 0.18), (0.8, 1, 2.0)))
                juntar(k, bola("nuca", 0.36, c, (0, 0.2, 0.22), (1, 0.7, 1.2)))
            if cabelo == "crespo":
                for i in range(46):
                    t, a = rnd.uniform(0, 1.35), rnd.uniform(0, 6.28)
                    x, y, z = 0.46 * math.sin(t) * math.cos(a), 0.46 * math.sin(t) * math.sin(a), 0.46 * math.cos(t)
                    if y > -0.3 or z > 0.28:
                        juntar(k, bola("cacho", 0.115, c, (x, y + 0.04, 0.44 + z)))
        if avental:
            # pano curvo que acompanha o corpo, mais estreito no peito, com alças
            perfil = [(0.06, 0.56), (0.5, 0.52), (1.0, 0.42), (1.25, 0.32), (1.36, 0.16)]

            def pele_do_corpo(z, ang, folga=0.022):
                (z0, r0), (z1, r1) = next(par for par in zip(perfil, perfil[1:]) if z <= par[1][0])
                raio = r0 + (r1 - r0) * (z - z0) / (z1 - z0) + folga
                return (raio * math.sin(ang), -raio * math.cos(ang), z)

            nz, na, pontos = 24, 20, []
            for i in range(nz + 1):
                z = 0.1 + 0.95 * i / nz
                aberto = 1.05 - 0.45 * min(1, max(0, (z - 0.6) / 0.25)) ** 2
                pontos += [pele_do_corpo(z, aberto * (2 * j / na - 1)) for j in range(na + 1)]
            me = bpy.data.meshes.new("avental")
            me.from_pydata(pontos, [], [(i * (na + 1) + j, i * (na + 1) + j + 1, (i + 1) * (na + 1) + j + 1, (i + 1) * (na + 1) + j) for i in range(nz) for j in range(na)])
            pano = ligar(bpy.data.objects.new("avental", me), m["branco"])
            for f in me.polygons:
                f.use_smooth = True
            juntar(self.g, pano, fios("alcas", [[pele_do_corpo(z, lado * 0.55, 0.03) for z in (1.03, 1.12, 1.2, 1.28)] for lado in (-1, 1)], 0.025, m["branco"], 3))
        self.bracos = {}
        for lado in (-1, 1):
            b = vazio((0.38 * lado, 0, 1.12), self.g)
            juntar(b, fios("manga", [[(0, 0, 0), (0.1 * lado, -0.12, -0.2), (0.1 * lado, -0.34, -0.3)]], 0.1, r, 4), bola("mao", 0.115, p, (0.1 * lado, -0.42, -0.31)))
            self.bracos[lado] = b


class Caderno:
    """Caderno aberto com cinco risquinhos em cada linha. Deitado, com o topo para +Y; 2 de largura, 1,3 de altura."""

    def __init__(self, m, linhas=3, certos=5):
        self.g = vazio()
        capa, papel = solido("capa do caderno", (0.45, 0.05, 0.04), 0.45, relevo=0.1, escala=25, verniz=0.3), m["papel"]
        juntar(self.g, caixa("capa", (0, 0, 0), (2.1, 1.4, 0.05), capa, 0.02), caixa("folhas e", (-0.5, 0, 0.045), (0.96, 1.3, 0.05), papel, 0.012), caixa("folhas d", (0.5, 0, 0.035), (0.96, 1.3, 0.03), papel, 0.01))
        self.folha = vazio((0.03, 0, 0.068), self.g)  # a folha que pode ser arrancada; gira pela costura
        juntar(self.folha, caixa("folha solta", (0.475, 0, 0), (0.94, 1.28, 0.012), papel, 0.004))
        anel = [[(-0.05, y, 0.03), (-0.03, y, 0.12), (0.03, y, 0.12), (0.05, y, 0.03)] for y in [-0.56 + 0.16 * i for i in range(8)]]
        juntar(self.g, fios("espiral", anel, 0.012, m["prata"], 2))
        tinta = solido("tinta azul", (0.012, 0.03, 0.22), 0.5)
        self.riscos = []
        for lado, pai, x0, z in ((-1, self.g, -0.88, 0.078), (1, self.folha, 0.12, 0.014)):
            for i in range(linhas):
                y = 0.4 - 0.4 * i
                juntar(pai, caixa("pauta", (x0 + 0.38, y - 0.17, z - 0.004), (0.84, 0.008, 0.003), tinta))
                for k in range(certos):
                    if k < 4:
                        r = fios("risco", [[(0, 0.11, 0), (0.012, -0.11, 0)]], 0.017, tinta, 1, "POLY")
                        r.location = (x0 + 0.13 * k, y, z)
                    else:  # o quinto risquinho corta os outros quatro
                        r = fios("risco", [[(-0.24, -0.09, 0.004), (0.24, 0.09, 0.004)]], 0.017, tinta, 1, "POLY")
                        r.location = (x0 + 0.195, y, z)
                    r.parent = pai
                    self.riscos.append((lado, i, k, r))


def loja(m, q, marcas):
    """O mercadinho: prateleiras cheias, balcão, balança, e o Seu Zé anotando."""
    antes = set(bpy.data.objects)
    a, b = q
    parede = solido("parede da venda", (0.1, 0.27, 0.25), 0.85, relevo=0.1, escala=5)
    caixa("parede", (0, 3.6, 3), (18, 0.2, 9), parede)
    caixa("piso", (0, 0, -1.6), (18, 16, 0.2), m["madeira clara"])
    caixa("tampo", (0, 0, -0.06), (8.6, 2.2, 0.16), m["madeira"], 0.05)
    caixa("frente", (0, -0.85, -0.9), (8.3, 0.2, 1.5), solido("balcao", (0.5, 0.2, 0.06), 0.55, relevo=0.1, escala=6), 0.03)
    cores = [(0.75, 0.1, 0.05), (0.9, 0.55, 0.05), (0.08, 0.35, 0.12), (0.08, 0.2, 0.5), (0.8, 0.75, 0.6), (0.45, 0.12, 0.4)]
    mats = [solido("mercadoria", c, 0.35, relevo=0.02, verniz=0.4) for c in cores]
    for z in (0.7, 2.05, 3.4, 4.75):
        caixa("prateleira", (0, 3.05, z), (9.4, 0.95, 0.1), m["madeira clara"], 0.02)
        x = -4.4
        while x < 4.3:
            tipo, mat = rnd.randrange(3), rnd.choice(mats)
            for _ in range(rnd.randint(2, 4)):
                if x > 4.4:
                    break
                if tipo == 0:  # lata
                    cilindro("lata", (x, 2.9, z + 0.4), 0.19, 0.66, mat, "z", 28, 0.02)
                    cilindro("tampa da lata", (x, 2.9, z + 0.735), 0.17, 0.02, m["prata"], "z", 28)
                    x += 0.43
                elif tipo == 1:  # pacote
                    caixa("pacote", (x, 2.95, z + 0.47), (0.4, 0.3, 0.8), mat, 0.05)
                    caixa("rotulo", (x, 2.79, z + 0.5), (0.26, 0.02, 0.3), m["branco"], 0.01)
                    x += 0.47
                else:  # garrafa
                    g = em_pe("garrafa", [(0, 0), (0, 0.15), (0.55, 0.15), (0.72, 0.06), (0.92, 0.055), (0.92, 0)], mat, 28)
                    g.location = (x, 2.9, z + 0.06)
                    x += 0.38
            x += 0.16
    # balança de feira, com um cacho de bananas
    bal = vazio((-2.7, 0.15, 0.02))
    juntar(bal, caixa("base", (0, 0, 0.2), (1.1, 0.8, 0.4), m["azulado"], 0.08), cilindro("coluna", (0, 0, 0.55), 0.08, 0.4, m["prata"], "z", 24), em_pe("prato", [(0.72, 0), (0.74, 0.45), (0.86, 0.68), (0.88, 0.68), (0.76, 0.43), (0.76, 0)], m["prata"], 48),
           cilindro("mostrador", (0, -0.41, 0.22), 0.15, 0.03, m["branco"], "y", 32))
    banana = solido("banana", (0.9, 0.62, 0.05), 0.45, relevo=0.03, verniz=0.2)
    for k in range(6):
        t = -0.55 + 0.22 * k
        juntar(bal, fios("banana", [[(0.3 * t, 0.2, 1.22), (0.5 * t, -0.02, 0.98), (0.85 * t, -0.28, 0.95), (1.1 * t, -0.46, 1.12)]], 0.075, banana, 4))
    # a compra do fiado: pão e leite
    pao = solido("pao", (0.62, 0.3, 0.08), 0.6, relevo=0.2, escala=8)
    corte_pao = solido("corte do pao", (0.85, 0.6, 0.3), 0.8)
    for x, y, z, r in ((2.15, -0.35, 0.18, 0.15), (2.25, 0.12, 0.18, 0.05), (2.2, 0.56, 0.18, 0.12), (2.2, -0.1, 0.47, 0.1)):
        p = vazio((x, y, z))
        p.rotation_euler = (0, 0, r)
        juntar(p, bola("pao", 0.19, pao, (0, 0, 0), (2.5, 1.1, 0.95)), fios("corte do pao", [[(-0.3, -0.02, 0.15), (0, 0.02, 0.19), (0.3, -0.02, 0.15)]], 0.028, corte_pao, 3))
    caixa("leite", (3.3, 0.2, 0.52), (0.55, 0.55, 1.0), m["branco"], 0.03)
    caixa("faixa do leite", (3.3, -0.08, 0.45), (0.56, 0.02, 0.4), mats[3], 0.01)
    # Seu Zé e o caderno
    ze = Boneco(m, (0.06, 0.24, 0.5), PELES[0], "bone", avental=True, bigode=True)
    ze.g.location, ze.g.scale = (0.2, 1.75, -0.95), (1.45,) * 3
    c = Caderno(m)
    c.g.location, c.g.rotation_euler, c.g.scale = (0.15, -0.05, 0.06), (0, 0, 0.06), (1.05,) * 3
    lapis = vazio()
    amarelo = solido("lapis", (0.9, 0.5, 0.03), 0.35, verniz=0.5)
    juntar(lapis, cilindro("corpo do lapis", (0, 0, 0.75), 0.055, 1.1, amarelo, "z", 6), em_pe("ponta", [(0, 0), (0.05, 0.012), (0.2, 0.055)], m["madeira clara"], 16), cilindro("borracha", (0, 0, 1.35), 0.055, 0.12, m["cera"], "z", 16))
    # o lápis faz os risquinhos da última linha, um por um
    ultimos = [r for lado, i, k, r in c.riscos if lado == 1 and i == 2]
    bpy.context.view_layer.update()
    q0, passo = marcas["venda"] + 8, 11
    pos = []
    for k, r in enumerate(ultimos):
        n = q0 + passo * k
        mover(r, "scale", [(1, NADA), (n, NADA), (n + 6, TUDO)])
        ponto = r.matrix_world.translation.copy()
        d = Vector((0.012, 0.12, 0)) if k < 4 else Vector((-0.25, -0.09, 0))
        pos += [(n, tuple(ponto + d)), (n + 6, tuple(ponto - d))]
    longe = (1.75, -0.35, 0.12)
    mover(lapis, "location", [(1, (pos[0][1][0] + 0.3, pos[0][1][1] + 0.2, 0.6))] + pos + [(pos[-1][0] + 14, longe)])
    mover(lapis, "rotation_euler", [(1, (0.45, 0.5, 0)), (pos[-1][0], (0.45, 0.5, 0)), (pos[-1][0] + 14, (0, 1.52, 0.5))])
    for f in range(1, b + 1, 4):  # ele acompanha com a cabeça e depois estranha
        t = f / FPS
        if f < marcas["folha"]:
            rot = (0.34 + 0.03 * math.sin(t * 5), 0, 0.05 * math.sin(t * 2))
        elif f < marcas["prova"]:
            rot = (0.28, 0, 0.0)
        else:
            rot = (0.08, 0.1 * math.sin(t * 2.2), 0.42 * math.sin((f - marcas["prova"]) / 9))
        ze.cabeca.rotation_euler = rot
        ze.cabeca.keyframe_insert("rotation_euler", frame=f)
    for lado in (-1, 1):
        ze.bracos[lado].rotation_euler = (0.25, 0, 0)
        mover(ze.bracos[lado], "rotation_euler", [(1, (0.25, 0, 0)), (marcas["prova"], (0.25, 0, 0)), (marcas["prova"] + 12, (0.9, 0, 0.9 * lado)), (b, (0.95, 0, 0.95 * lado))])
    # a folha é arrancada e some pelo alto
    rasga = marcas["folha"] + s_(0.85)
    for f in range(rasga, b + 1):
        t = (f - rasga) / FPS
        u = min(1, t / 0.45)
        c.folha.rotation_euler = (0.25 * math.sin(7 * t) * min(1, t), -1.35 * F.suave(u) - 0.5 * max(0, t - 0.45), 0.5 * max(0, t - 0.4))
        s = max(0, t - 0.4)
        c.folha.location = (0.03 + 1.0 * s + 0.9 * s * s, 0.2 * math.sin(4 * s), 0.068 + 1.7 * s + 1.1 * s * s)
        c.folha.keyframe_insert("location", frame=f)
        c.folha.keyframe_insert("rotation_euler", frame=f)
    c.folha.rotation_euler, c.folha.location = (0, 0, 0), (0.03, 0, 0.068)
    for f in (1, rasga - 1):
        c.folha.keyframe_insert("location", frame=f)
        c.folha.keyframe_insert("rotation_euler", frame=f)
    # a dúvida: um ponto de interrogação que todo mundo reconhece
    duvida = V.aceso("duvida", OURO, 4)
    p = texto("?", (1.75, 0.9, 2.55), 1.7, duvida, espessura=0.1)
    aparecer(p, marcas["prova"] + 2)
    luz((-4, -5, 5.5), (0, 0, 0.8), 620, 2.6, (1, 0.82, 0.6))
    luz((4.5, -4, 4.5), (0, 0.5, 0.8), 420, 2.6, (1, 0.9, 0.78))
    luz((0, 1.2, 6.2), (0, 2.9, 2), 420, 3, (1, 0.78, 0.5))
    u = lambda f: (f - a) / (b - a)
    cam = bpy.context.scene.camera
    camera(cam, q, [(0, (-2.6, -8.2, 3.0), (0.1, 0.8, 1.25), 34, 2.4), (u(marcas["venda"] + 30), (-0.8, -5.4, 2.9), (0.2, 0.3, 0.75), 34, 2), (u(marcas["folha"]), (0.25, -3.5, 2.9), (0.3, 0.05, 0.2), 34, 2),
                    (u(rasga + 10), (0.3, -4.2, 2.7), (0.5, 0.2, 0.6), 34, 2.2), (u(marcas["prova"] + 14), (0.4, -6.0, 2.4), (0.45, 0.8, 1.35), 34, 2.4), (1, (0.5, -6.6, 2.3), (0.45, 0.8, 1.4), 34, 2.4)])
    V.so_nesta_cena(antes, q)


def rua(m, q, marcas):
    """A rua inteira: cada vizinho com um caderno igual ao do Seu Zé."""
    antes = set(bpy.data.objects)
    a, b = q
    o = Vector((0, 200, 0))
    v = lambda x, y, z=0.0: (o.x + x, o.y + y, o.z + z)
    caixa("chao", v(0, 6, -0.1), (120, 90, 0.2), solido("chao de terra", (0.3, 0.17, 0.09), 0.9, relevo=0.2, escala=2))
    caixa("ceu", v(0, 44, 12), (150, 0.2, 60), V.aceso("fim de tarde", (1.0, 0.56, 0.34), 1.0))
    for k in range(9):  # morros ao fundo
        bola("morro", 9, solido("morro", (0.1, 0.2 + 0.02 * (k % 3), 0.1), 0.95, relevo=0.4, escala=0.7), v(-40 + 10 * k, 36 + 3 * (k % 2), -3.5), (1.1, 0.4, 0.8 + 0.25 * (k % 3)))
    # bandeirinhas de festa junina, de um lado ao outro da rua
    papeis = [solido("bandeirinha", c, 0.8) for c in ((0.85, 0.08, 0.06), (0.95, 0.65, 0.05), (0.06, 0.4, 0.15), (0.05, 0.25, 0.65), (0.9, 0.9, 0.85))]
    for y, z in ((3.0, 6.2), (7.0, 7.0)):
        corda = [Vector(v(-13 + 26 * i / 40, y, z - 1.5 * (1 - ((i - 20) / 20) ** 2) + 0.25 * math.sin(i * 0.9))) for i in range(41)]
        fios("corda", [corda], 0.015, m["branco"], 2, "POLY")
        for i, p in enumerate(corda[1:-1]):
            me = bpy.data.meshes.new("bandeirinha")
            me.from_pydata([(-0.22, 0, 0), (0.22, 0, 0), (0.22, 0, -0.55), (0, 0, -0.36), (-0.22, 0, -0.55)], [], [(0, 1, 2, 3), (0, 3, 4)])
            bandeira = ligar(bpy.data.objects.new("bandeirinha", me), papeis[(i + (2 if y > 5 else 0)) % 5])
            bandeira.location = p
            for f in range(a, b + 1, 8):
                bandeira.rotation_euler = (0.35 * math.sin(f / 13 + i * 0.7), 0, 0.12 * math.sin(f / 17 + i))
                bandeira.keyframe_insert("rotation_euler", frame=f)
    verde = solido("copa", (0.05, 0.22, 0.05), 0.8, relevo=0.5, escala=5)
    for x, y in ((-13.5, 4.5), (13.5, 4.5), (-10.5, -1.5), (10.8, -1.2)):
        cilindro("tronco", v(x, y, 1.1), 0.2, 2.2, m["madeira"], "z", 20)
        for dx, dy, dz, r in ((0, 0, 3.0, 1.25), (0.8, 0.2, 2.6, 0.85), (-0.75, -0.1, 2.7, 0.9), (0.1, -0.5, 3.6, 0.8)):
            bola("copa", r, verde, v(x + dx, y + dy, dz))
    paredes = [(0.85, 0.3, 0.14), (0.1, 0.42, 0.55), (0.92, 0.66, 0.16), (0.55, 0.16, 0.28), (0.22, 0.5, 0.25), (0.82, 0.78, 0.68), (0.4, 0.24, 0.55), (0.12, 0.3, 0.6), (0.85, 0.45, 0.4)]
    roupas = [(0.1, 0.35, 0.6), (0.85, 0.35, 0.08), (0.75, 0.08, 0.07), (0.12, 0.45, 0.25), (0.6, 0.2, 0.5), (0.9, 0.7, 0.2), (0.15, 0.2, 0.45), (0.8, 0.4, 0.45), (0.3, 0.5, 0.5)]
    penteados = ["comprido", "curto", "curto", "crespo", "coque", "bone", "crespo", "comprido", "curto"]
    cabelos = [(0.05, 0.025, 0.012), (0.03, 0.02, 0.015), (0.12, 0.05, 0.02), (0.02, 0.014, 0.01), (0.5, 0.48, 0.46), (0.03, 0.02, 0.015), (0.03, 0.018, 0.01), (0.25, 0.1, 0.03), (0.45, 0.43, 0.4)]
    telha = solido("telha", (0.5, 0.16, 0.07), 0.8, relevo=0.4, escala=10)
    gente, n, mente = [], 9, 2
    certo, falso, liga = aceso_que_some("certo", VERDE, 0), aceso_que_some("falso", VERMELHO, 0), aceso_que_some("ligacao", OURO, 0)
    ze = Boneco(m, (0.06, 0.24, 0.5), PELES[0], "bone", avental=True, bigode=True)
    ze.g.location = v(0, 1.4)
    centro = Caderno(m, 2)

    def segurar(c, dono, levanta=0.0):
        c.g.parent = dono.g
        c.g.location, c.g.rotation_euler, c.g.scale = (0, -0.62, 0.92 + levanta), (math.radians(62), 0, 0), (0.52,) * 3
    segurar(centro, ze)
    sai, chega = marcas["rua"] + s_(1.7), marcas["copia"] + s_(0.55)
    mentira, verdade = marcas["mentira"] + s_(0.55), marcas["outros"]
    for i in range(n):
        ang = math.radians(172 - 164 * i / (n - 1))
        x, y = 7.4 * math.cos(ang), 1.2 + 5.6 * math.sin(ang)
        d = Boneco(m, roupas[i], PELES[(i * 2 + 1) % 5], penteados[i], cabelos[i])
        olhar = math.atan2(-x * 0.55, y + 9)
        d.g.location, d.g.rotation_euler = v(x, y), (0, 0, olhar)
        # a casa de cada um
        h = vazio(v(x * 1.62, y * 1.25 + 4.2))
        h.rotation_euler = (0, 0, olhar * 1.3)
        w = solido("parede da casa", paredes[i], 0.85, relevo=0.08, escala=10)
        juntar(h, caixa("casa", (0, 0, 1.6), (3.5, 2.6, 3.2), w, 0.03), caixa("porta", (-0.7, -1.32, 1.0), (0.85, 0.08, 2.0), m["madeira"], 0.02), caixa("janela", (0.8, -1.32, 1.75), (0.95, 0.06, 0.95), V.aceso("janela", (1, 0.7, 0.35), 2.2), 0.02),
               caixa("batente", (0.8, -1.35, 1.24), (1.15, 0.12, 0.09), m["branco"], 0.02), caixa("cruz", (0.8, -1.36, 1.75), (0.06, 0.05, 0.95), m["branco"]))
        me = bpy.data.meshes.new("telhado")
        me.from_pydata([(-2.05, -1.75, 3.1), (2.05, -1.75, 3.1), (2.05, 1.75, 3.1), (-2.05, 1.75, 3.1), (-2.05, 0, 4.3), (2.05, 0, 4.3)], [], [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)])
        juntar(h, ligar(bpy.data.objects.new("telhado", me), telha))
        # a cópia do caderno voa do Seu Zé até o vizinho
        c = Caderno(m, 2)
        segurar(c, d)
        fim = Vector(c.g.location)
        bpy.context.view_layer.update()
        ini = d.g.matrix_world.inverted() @ Vector(v(0, 0.8, 1.0))
        q0 = sai + 2 * abs(i - 4)
        q1 = max(q0 + 22, chega + 2 * abs(i - 4))
        for f in range(q0, q1 + 1):
            u = F.suave((f - q0) / (q1 - q0))
            c.g.location = ini.lerp(fim, u) + Vector((0, 0, 2.3 * 4 * u * (1 - u) * 0.6))
            c.g.rotation_euler = (math.radians(62) + 2 * math.pi * u * (1 if i % 2 else -1), 0, 0)
            c.g.keyframe_insert("location", frame=f)
            c.g.keyframe_insert("rotation_euler", frame=f)
        mover(c.g, "scale", [(1, NADA), (q0, NADA), (q0 + 8, (0.52,) * 3)])
        # quem fala a verdade levanta o caderno; quem mente fica com o dele vermelho
        sobe = verdade + 2 * abs(i - mente)
        cor = falso if i == mente else certo
        contorno = [[(-1.09, -0.74, 0.02), (1.09, -0.74, 0.02), (1.09, 0.74, 0.02), (-1.09, 0.74, 0.02), (-1.09, -0.74, 0.02)]]
        juntar(c.g, fios("contorno", contorno, 0.05, cor, 2, "POLY"))
        if i != mente:
            mover(c.g, "location", [(q1, fim), (sobe, fim), (sobe + 9, fim + Vector((0, -0.12, 0.38))), (b, fim + Vector((0, -0.12, 0.38)))])
            for f in range(q1, b + 1, 5):
                k = 1 if f < verdade + 60 else 0
                alvo = (n - 1) / 2
                vira = 0.5 * (1 if x > gente[mente][1] else -1) * k if len(gente) > mente and f > verdade + 6 else 0.06 * math.sin(f / 11 + i)
                d.cabeca.rotation_euler = (0.05 * math.sin(f / 8 + i * 2), 0, vira * -1)
                d.cabeca.keyframe_insert("rotation_euler", frame=f)
        else:
            for lado, linha, k, r in c.riscos:  # ele apaga três risquinhos do fiado
                if linha == 0 and k >= 2:
                    mover(r, "scale", [(1, TUDO), (mentira + 5 * (k - 2), TUDO), (mentira + 5 * (k - 2) + 6, NADA)])
            mover(d.cabeca, "rotation_euler", [(1, (0, 0, 0)), (mentira - 14, (0, 0, 0)), (mentira - 6, (0.1, 0, 0.55)), (mentira + 2, (0.1, 0, -0.55)), (mentira + 10, (0.3, 0, 0)), (verdade, (0.3, 0, 0)), (verdade + 16, (0.5, 0, 0)), (b, (0.5, 0, 0))])
        for lado in (-1, 1):
            mover(d.bracos[lado], "rotation_euler", [(1, (0.0, 0, 0)), (q1 - 8, (0.0, 0, 0)), (q1, (0.12, 0, -0.35 * lado)), (sobe, (0.12, 0, -0.35 * lado)), (sobe + 9, ((0.75 if i != mente else 0.1), 0, -0.35 * lado))])
        gente.append((d, x, y, fim))
    nome = marcas["nome"]
    forca(certo, [(1, 0), (verdade, 0), (verdade + 12, 7), (nome, 7), (nome + 20, 0)])
    forca(falso, [(1, 0), (mentira + 12, 0), (mentira + 22, 9), (nome - 6, 9), (nome + 12, 0)])
    # ninguém manda sozinho: os cadernos se ligam uns aos outros, e no meio aparece a moeda
    pontos = [Vector(v(x, y - 0.5, 1.75)) for _, x, y, _ in gente] + [Vector(v(0, 0.8, 1.6))]
    arcos = []
    for i in range(len(pontos)):
        for j in range(i + 1, len(pontos)):
            if j == i + 1 or (i + j) % 3 == 0:
                p0, p3 = pontos[i], pontos[j]
                alto = Vector((0, 0, 0.5 + 0.2 * (p3 - p0).length))
                arcos.append([p0, p0.lerp(p3, 0.25) + alto * 0.8, p0.lerp(p3, 0.5) + alto, p0.lerp(p3, 0.75) + alto * 0.8, p3])
    teia = fios("ligacoes", arcos, 0.026, liga, 2)
    for f, val in ((1, 0), (nome + 6, 0), (nome + 46, 1)):
        teia.data.bevel_factor_end = val
        teia.data.keyframe_insert("bevel_factor_end", frame=f)
    forca(liga, [(1, 0), (nome + 6, 0), (nome + 16, 5), (b, 4)])
    moeda = solido("moeda", (1, 0.55, 0.1), 0.24, 1, relevo=0.02, escala=6)
    g = vazio(v(0, 3.4, 5.6))
    juntar(g, cilindro("disco", (0, 0, 0), 1.35, 0.26, moeda, "y", 96, 0.05), cilindro("miolo", (0, -0.03, 0), 1.12, 0.26, solido("miolo", (0.62, 0.28, 0.04), 0.45, 1), "y", 96, 0.02), texto("₿", (0, -0.18, -0.02), 1.75, V.aceso("letra", (1, 0.65, 0.2), 1.8), espessura=0.05))
    aparecer(g, nome + 8, 10)
    mover(g, "rotation_euler", [(1, (0, 0, -3)), (nome + 8, (0, 0, -3)), (nome + 44, (0, 0, 0)), (b, (0, 0, 0.35))])
    luz(v(-12, -12, 13), v(0, 3, 0), 5200, 5, (1, 0.72, 0.45))
    luz(v(12, -10, 10), v(0, 3, 1), 2600, 6, (1, 0.85, 0.7))
    luz(v(0, 22, 14), v(0, 4, 0), 4200, 8, (0.6, 0.6, 1))
    u = lambda f: (f - a) / (b - a)
    L = gente[mente]
    alvo = v(L[1], L[2] - 0.6, 1.15)
    cam = bpy.context.scene.camera
    camera(cam, q, [(0, v(0.2, -5.0, 2.2), v(0, 1.4, 1.25), 34, 2.4), (u(sai), v(0, -8.0, 3.0), v(0, 2.4, 1.5), 30, 3), (u(chega + 16), v(0, -9.8, 3.7), v(0, 3.4, 1.7), 30, 5), (u(mentira - 4), v(L[1] * 0.72, L[2] - 5.0, 2.75), alvo, 34, 2.4),
                    (u(verdade - 6), v(L[1] * 0.76, L[2] - 4.4, 2.6), alvo, 34, 2.4), (u(verdade + 26), v(-0.9, -8.6, 2.9), v(-0.3, 3.4, 1.6), 30, 5), (u(nome), v(0, -9.8, 3.1), v(0, 3.4, 2.0), 30, 5), (1, v(0.6, -15.5, 6.2), v(0, 4, 2.6), 30, 6)])
    V.so_nesta_cena(antes, q)


def montar(spec):
    F.preparar(spec["resolucao"], spec["amostras"], spec["titulo"])
    cena = bpy.context.scene
    fundo = next(n for n in cena.world.node_tree.nodes if n.type == "BACKGROUND")
    fundo.inputs[0].default_value, fundo.inputs[1].default_value = (0.5, 0.36, 0.28, 1), 0.22
    m, marcas, total = V.materiais(), spec["marcas"], spec["frames"]["fim"]
    cena.frame_end = total
    corte = marcas["rua"] - 8
    loja(m, (1, corte), marcas)
    rua(m, (corte + 1, total), marcas)
    CORTES.update((corte, total))
    for bloco in (cena.camera, cena.camera.data):
        F.cortar(bloco, CORTES)
    cena.frame_set(1)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="caderno.py")
    p.add_argument("--spec", required=True)
    p.add_argument("--out-blend", required=True)
    a = p.parse_args(argv)
    destino = Path(a.out_blend).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    montar(json.loads(Path(a.spec).read_text(encoding="utf-8")))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(destino))
    print(f"[estudio] cena salva em {destino}", flush=True)


if __name__ == "__main__":
    main()
