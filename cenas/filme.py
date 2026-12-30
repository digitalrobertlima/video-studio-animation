"""Filme "Você é o bit": 60 segundos em primeira pessoa, do celular de quem paga ao celular de quem recebe.

Uso:
  blender --background --python-exit-code 1 --python cenas/filme.py -- --out-blend saida/filme.blend

A duração de cada cena vem de cenas/bitcoin-tempos.json, que scripts/narrar.py escreve: mudou a voz, a imagem acompanha.
Cada conceito é um objeto que volta sempre: carta com lacre = pagamento; computador com livro de contas = nó;
máquina com segredo de cofre = minerador; cofre acorrentado = bloco.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fibra as F  # noqa: E402
from fibra import AZUL, BITS, FPS, OURO, caixa, fios, ligar, luz, luz_de_bits, novo_material, solido, texto, torno, vidro  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
VERDE, VERMELHO = (0.05, 0.9, 0.3), (1.0, 0.06, 0.03)
rnd = random.Random(2100)
CORTES = set()


# ---------- ferramentas ----------
def aceso(nome, cor, forca):
    m, n, l, s = novo_material(nome)
    e = n.new("ShaderNodeEmission")
    e.inputs[0].default_value, e.inputs[1].default_value = (*cor, 1), forca
    l.new(e.outputs[0], s.inputs[0])
    return m


def aceso_que_some(nome, cor, forca):
    """Luz somada ao que está atrás: com força zero fica invisível, e não preta."""
    m, n, l, s = novo_material(nome)
    e, t, soma = n.new("ShaderNodeEmission"), n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeAddShader")
    e.inputs[0].default_value, e.inputs[1].default_value = (*cor, 1), forca
    l.new(e.outputs[0], soma.inputs[0])
    l.new(t.outputs[0], soma.inputs[1])
    l.new(soma.outputs[0], s.inputs[0])
    return m


def forca(mat, chaves):
    """Anima o brilho de um material aceso: [(quadro, força)]."""
    e = next(n for n in mat.node_tree.nodes if n.type == "EMISSION").inputs[1]
    for q, v in chaves:
        e.default_value = v
        e.keyframe_insert("default_value", frame=q)


def madeira(nome, cor=(0.16, 0.07, 0.03), escala=1.5):
    m, n, l, s = novo_material(nome)
    b, c, mp, w, r = (n.new(x) for x in ("ShaderNodeBsdfPrincipled", "ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeValToRGB"))
    mp.inputs["Scale"].default_value = (escala * 0.12, escala * 2.4, escala * 2.4)
    w.inputs["Scale"].default_value, w.inputs["Detail"].default_value, w.inputs["Distortion"].default_value = 2.2, 8, 0.8
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.3, 0.72
    r.color_ramp.elements[0].color = (*[k * 0.35 for k in cor], 1)
    r.color_ramp.elements[1].color = (*[min(1, k * 1.7) for k in cor], 1)
    b.inputs["Roughness"].default_value, b.inputs["Coat Weight"].default_value = 0.42, 0.25
    l.new(c.outputs["Object"], mp.inputs[0])
    l.new(mp.outputs[0], w.inputs["Vector"])
    l.new(w.outputs[0], r.inputs[0])
    l.new(r.outputs[0], b.inputs["Base Color"])
    l.new(b.outputs[0], s.inputs[0])
    return m


def vazio(pos=(0, 0, 0), pai=None):
    o = ligar(bpy.data.objects.new("grupo", None), pai=pai)
    o.location = pos
    return o


def juntar(pai, *objs):
    for o in objs:
        o.parent = pai
    return pai


def cilindro(nome, centro, raio, altura, mat, eixo="z", lados=48, quina=0.0):
    q = quina
    o = torno(nome, [(-altura / 2, 0), (-altura / 2, raio - q), (-altura / 2 + q, raio), (altura / 2 - q, raio), (altura / 2, raio - q), (altura / 2, 0)] if q else
              [(-altura / 2, 0), (-altura / 2, raio), (altura / 2, raio), (altura / 2, 0)], mat, lados)
    o.rotation_euler = {"x": (0, 0, 0), "y": (0, 0, math.pi / 2), "z": (0, -math.pi / 2, 0)}[eixo]
    o.location = centro
    return o


def mover(o, canal, chaves, suave=True):
    """[(quadro, valor)], com arranque e chegada macios. Escreve uma chave por quadro só onde há movimento."""
    for (qa, va), (qb, vb) in zip(chaves, chaves[1:]):
        parado = tuple(va) == tuple(vb)
        for q in ([qa, qb] if parado or not suave else range(qa, qb + 1)):
            u = (q - qa) / max(1, qb - qa)
            u = F.suave(u) if suave else u
            setattr(o, canal, [a + (b - a) * u for a, b in zip(va, vb)])
            o.keyframe_insert(canal, frame=q)


def cair(o, q0, de, ate, segundos_max=2.0, quica=0.35, gira=(0, 0, 0), g=9.8, vel=(0, 0)):
    """Queda de verdade: gravidade, quique com perda de energia e giro. Unidades em metros da cena."""
    x, y, z = de
    vz, chao, rot = 0.0, ate, Vector(o.rotation_euler)
    w = Vector(gira)
    o.location = de
    for k in range(int(segundos_max * FPS) + 1):
        o.location, o.rotation_euler = (x, y, z), rot
        o.keyframe_insert("location", frame=q0 + k)
        o.keyframe_insert("rotation_euler", frame=q0 + k)
        for _ in range(8):
            dt = 1 / FPS / 8
            vz -= g * dt
            z += vz * dt
            x += vel[0] * dt
            y += vel[1] * dt
            rot = rot + w * dt
            if z < chao:
                z, vz, w = chao, -vz * quica, w * 0.5
                vel = (vel[0] * 0.6, vel[1] * 0.6)


def camera(cam, quadros, pontos, ritmo=lambda t: t):
    CORTES.add(quadros[1])
    F.caminho(cam, quadros, pontos, ritmo)


def so_nesta_cena(antes, quadros):
    """O que a cena criou só existe nos quadros dela: o render não gasta tempo com o resto do filme."""
    for o in set(bpy.data.objects) - antes:
        if o.type == "CAMERA":
            continue
        for q, escondido in ((0, True), (quadros[0], False), (quadros[1] + 1, True)):
            o.hide_render = o.hide_viewport = escondido if q or quadros[0] > 1 else False
            o.keyframe_insert("hide_render", frame=q)
            o.keyframe_insert("hide_viewport", frame=q)


def luzes_ao_longe(o, n, x, y, z, forcas=(3, 14), tam=0.3, cores=(AZUL, OURO, (1, 0.8, 0.5))):
    for _ in range(n):
        r = tam * rnd.uniform(0.6, 1.4)
        torno("ponto", [(-r * math.cos(t), r * math.sin(t)) for t in [math.pi * i / 8 for i in range(9)]], aceso("ao longe", rnd.choice(cores), rnd.uniform(*forcas)), 16,
              (o.x + rnd.uniform(*x), o.y + rnd.uniform(*y), o.z + rnd.uniform(*z)))


# ---------- objetos que voltam ----------
def carta(m, tam=1.0):
    """O pagamento: envelope com lacre de cera e o B do Bitcoin. Largura 2,2; de frente para -Y."""
    g = vazio()
    juntar(g, caixa("envelope", (0, 0, 0), (2.2, 0.07, 1.4), m["papel"], 0.02))
    aba = bpy.data.meshes.new("aba")
    aba.from_pydata([(-1.1, -0.045, 0.7), (1.1, -0.045, 0.7), (0, -0.075, -0.12), (-1.1, -0.036, 0.7), (1.1, -0.036, 0.7), (0, -0.06, -0.14)], [],
                    [(0, 2, 1), (0, 3, 5, 2), (1, 2, 5, 4)])
    juntar(g, ligar(bpy.data.objects.new("aba", aba), m["papel2"]))
    juntar(g, fios("dobras", [[(-1.1, -0.04, -0.7), (0, -0.045, 0.02)], [(1.1, -0.04, -0.7), (0, -0.045, 0.02)]], 0.006, m["papel2"], 1, "POLY"))
    juntar(g, cilindro("lacre", (0, -0.1, -0.08), 0.3, 0.07, m["cera"], "y", 40, 0.025))
    juntar(g, texto("₿", (0, -0.137, -0.08), 0.36, m["cera2"], espessura=0.012))
    g.scale = (tam,) * 3
    return g


def cofre(m, cor, hashes):
    """O bloco: um cofre de 2 x 2 x 2, com volante, dobradiças e a plaqueta da digital. Porta para -Y."""
    g = vazio()
    aco = m[cor]
    for nome, c, t in (("fundo", (0, 0.94, 0), (2, 0.12, 2)), ("esq", (-0.94, 0, 0), (0.12, 2, 2)), ("dir", (0.94, 0, 0), (0.12, 2, 2)),
                       ("teto", (0, 0, 0.94), (2, 2, 0.12)), ("piso", (0, 0, -0.94), (2, 2, 0.12))):
        juntar(g, caixa(nome, c, t, aco, 0.035))
    porta = vazio((-0.86, -0.98, 0), g)
    juntar(porta, caixa("porta", (0.86, 0, 0), (1.72, 0.14, 1.72), aco, 0.035))
    juntar(porta, caixa("moldura", (0.86, -0.075, 0), (1.45, 0.03, 1.45), m["latao"], 0.01), caixa("painel", (0.86, -0.085, 0), (1.36, 0.04, 1.36), aco, 0.01))
    volante = vazio((0.86, -0.2, 0.18), porta)
    juntar(volante, cilindro("miolo", (0, 0, 0), 0.13, 0.14, m["latao"], "y", 32, 0.02))
    aro = torno("aro", [(0.035 * math.cos(a), 0.33 + 0.035 * math.sin(a)) for a in [2 * math.pi * k / 12 for k in range(13)]], m["latao"], 48)
    aro.rotation_euler = (0, 0, math.pi / 2)
    juntar(volante, aro)
    for k in range(4):
        r = cilindro("raio", (0, 0, 0), 0.025, 0.66, m["latao"], "z", 12)
        r.rotation_euler = (0, math.pi / 4 * k, 0) if k else (0, -math.pi / 2, 0)
        juntar(volante, r)
    juntar(porta, caixa("plaqueta", (0.86, -0.12, -0.45), (1.2, 0.03, 0.26), m["latao"], 0.01),
           texto(hashes, (0.86, -0.137, -0.455), 0.17, m["gravado"], espessura=0.004))
    for z in (-0.6, 0.6):
        juntar(g, cilindro("dobradica", (-0.93, -1.0, z), 0.06, 0.3, m["latao"], "z", 20, 0.01))
    rebites = [(sx * 0.9, -1.0, sz * 0.9) for sx in (-1, 1) for sz in (-1, 1)]
    for p in rebites:
        juntar(g, cilindro("rebite", p, 0.04, 0.05, m["latao"], "y", 16, 0.01))
    return g, porta, volante


def elo(m, comp=0.62, larg=0.36, r=0.06, mat="ferro"):
    pts = []
    for k in range(33):
        a = 2 * math.pi * k / 32
        pts.append(((comp - larg) / 2 * (1 if math.cos(a) >= 0 else -1) + larg / 2 * math.cos(a), 0, larg / 2 * math.sin(a)))
    c = bpy.data.curves.new("elo", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution = "3D", r, 4
    s = c.splines.new("POLY")
    s.points.add(len(pts) - 2)
    for p, q in zip(s.points, pts):
        p.co = (*q, 1)
    s.use_cyclic_u, s.use_smooth = True, True
    return ligar(bpy.data.objects.new("elo", c), m[mat])


def materiais():
    return {
        "papel": solido("papel", (0.78, 0.7, 0.55), 0.75, relevo=0.05, escala=30), "papel2": solido("papel dobra", (0.66, 0.57, 0.42), 0.75),
        "cera": solido("cera", (0.55, 0.02, 0.015), 0.28, verniz=0.6), "cera2": solido("cera relevo", (0.75, 0.06, 0.04), 0.25, verniz=0.6),
        "latao": solido("latao", (0.95, 0.6, 0.22), 0.26, 1, relevo=0.03, escala=14), "gravado": solido("gravado", (0.05, 0.03, 0.01), 0.5),
        "aco": solido("aco", (0.13, 0.15, 0.18), 0.36, 0.85, relevo=0.05, escala=9), "azulado": solido("aco azul", (0.07, 0.17, 0.32), 0.34, 0.8, relevo=0.05, escala=9),
        "ferro": solido("ferro", (0.32, 0.33, 0.35), 0.3, 1, relevo=0.08, escala=20), "preto": solido("preto", (0.012, 0.012, 0.014), 0.4),
        "fosco": solido("fosco", (0.02, 0.022, 0.026), 0.6), "branco": solido("branco", (0.8, 0.8, 0.78), 0.5),
        "chao": solido("chao", (0.02, 0.022, 0.028), 0.25, relevo=0.04, escala=2), "pele": solido("pele", (0.62, 0.34, 0.22), 0.45, relevo=0.05, escala=45),
        "unha": solido("unha", (0.8, 0.5, 0.42), 0.2, verniz=0.8), "madeira": madeira("madeira"), "madeira clara": madeira("madeira clara", (0.32, 0.17, 0.08)),
        "prata": solido("prata", (0.75, 0.77, 0.8), 0.25, 1, relevo=0.08, escala=12)}


def celular(m, o, linhas):
    """Celular em pé, 7 x 14,6 (centímetros), tela para -Y. linhas: (texto, z, tamanho, cor, força)."""
    g = vazio(o)
    juntar(g, caixa("corpo", (0, 0, 0), (7.4, 0.8, 15), m["aco"], 0.38), caixa("vidro", (0, -0.33, 0), (7.05, 0.2, 14.6), m["preto"], 0.09))
    juntar(g, caixa("tela", (0, -0.432, 0), (6.7, 0.01, 14.2), aceso("tela", (0.012, 0.02, 0.045), 1.0)))
    juntar(g, cilindro("camera", (0, -0.44, 6.7), 0.14, 0.02, m["preto"], "y", 24))
    for corpo, z, tam, cor, f in linhas:
        juntar(g, texto(corpo, (0, -0.445, z), tam, aceso("texto da tela", cor, f)))
    return g


# ---------- cena 1: o dedo aperta enviar ----------
def cena_celular(m, cam, q, fala):
    o = Vector((0, 0, 0))
    a, b = q
    toque = fala[0] + round(0.75 * FPS)
    celular(m, o, [("Pagar", 5.4, 0.62, (0.6, 0.7, 0.9), 1.2), ("0,00021", 2.7, 1.5, (1, 1, 1), 2.2), ("bitcoin", 1.35, 0.55, OURO, 2.5),
                   ("para: Ana", -0.6, 0.5, (0.6, 0.7, 0.9), 1.0)])
    cor_botao = aceso("botao", (1.0, 0.36, 0.03), 1.6)
    forca(cor_botao, [(a, 1.6), (toque - 2, 1.6), (toque + 3, 7), (toque + 14, 3), (b, 30)])
    caixa("botao", (0, -0.47, -4.3), (5.2, 0.1, 1.5), cor_botao, 0.045)
    texto("ENVIAR", (0, -0.53, -4.32), 0.72, aceso("letra do botao", (0.02, 0.01, 0), 0.2))
    for k in range(3):  # onda que o toque abre na tela
        anel = torno("onda", [(0, 0.96), (0, 1.0)], aceso_que_some(f"onda {k}", OURO, 4), 64)
        anel.rotation_euler = (0, 0, math.pi / 2)
        anel.location = (0, -0.6, -4.3)
        q0 = toque + 4 * k
        mover(anel, "scale", [(a, (0.001,) * 3), (q0, (0.001,) * 3), (q0 + 20, (5.5,) * 3)])
        forca(anel.data.materials[0], [(a, 0), (q0, 3), (q0 + 20, 0)])
    dedo = vazio()
    perfil = [(-0.82, 0), (-0.8, 0.22), (-0.7, 0.42), (-0.5, 0.62), (-0.2, 0.76), (0.3, 0.83), (1.2, 0.84), (1.8, 0.9), (2.2, 0.93), (2.7, 0.89), (4, 0.92), (8, 1.05)]
    polpa = torno("dedo", perfil, m["pele"], 48)
    unha = torno("unha", [(-0.86, 0.0), (-0.72, 0.42), (-0.4, 0.62), (0.1, 0.73), (0.5, 0.75)], m["unha"], 40)
    unha.scale, unha.location = (1, 0.72, 0.5), (0.05, 0, -0.44)
    juntar(dedo, polpa, unha)
    dedo.rotation_euler = (math.radians(-90), math.radians(38), math.radians(-90))
    longe, perto = (1.3, -6.5, -8.5), (0.15, -1.18, -4.75)
    mover(dedo, "location", [(a, longe), (toque - 9, (0.4, -2.6, -5.4))])
    mover(dedo, "location", [(toque - 9, (0.4, -2.6, -5.4)), (toque, perto), (toque + 5, perto), (toque + 20, longe)])
    caixa("mesa", (0, 10, -9), (120, 60, 0.6), m["madeira"])
    luzes_ao_longe(o, 40, (-40, 40), (45, 70), (-8, 28), tam=0.9)
    luz((-14, -16, 14), (0, 0, 0), 5200, 9, (1, 0.86, 0.7))
    luz((16, 8, 8), (0, 0, 0), 4200, 7, (0.4, 0.6, 1))
    luz((5, -14, -6), (0, -3, -5), 900, 5, (1, 0.8, 0.6))
    camera(cam, (a, toque + 10), [(0, (-7.5, -25, 3.5), (0, 0, -0.4), 42, 0.6), (0.5, (-4.4, -20, 0), (0, 0, -1.6), 44, 0.6), (1, (-2.2, -15.5, -2.4), (0, 0, -3.2), 46, 0.7)], F.suave)
    CORTES.discard(toque + 10)
    camera(cam, (toque + 10, b), [(0, (-2.2, -15.5, -2.4), (0, 0, -3.2), 46, 0.7), (0.45, (-0.8, -8, -3.9), (0, 0, -4.2), 40, 0.9), (1, (0, -0.62, -4.3), (0, 0, -4.3), 28, 4)], lambda t: t ** 2.4)


# ---------- cena 2: entrar no vidro e viajar ----------
def curva_do_tunel(s):
    return Vector((s, 6 * math.sin(s / 52) + 1.6 * math.sin(s / 21 + 1), 4.5 * math.sin(s / 44 + 2) + 1.1 * math.sin(s / 19)))


def parede_de_luz(nome, cor, f, ondas, fundo=0.0, limiar=(0.55, 0.8)):
    """Riscos de luz esticados no sentido da viagem: reflexos e impurezas do vidro vistos em alta velocidade."""
    m, n, l, s = novo_material(nome)
    uv, mp, r, faixa, vezes, em, tr, add = (n.new(x) for x in ("ShaderNodeUVMap", "ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeMapRange", "ShaderNodeMath",
                                                               "ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeAddShader"))
    mp.inputs["Scale"].default_value = (*ondas, 1)
    r.inputs["Scale"].default_value, r.inputs["Detail"].default_value = 1, 3
    faixa.inputs["From Min"].default_value, faixa.inputs["From Max"].default_value = limiar
    faixa.inputs["To Min"].default_value, faixa.inputs["To Max"].default_value = fundo, 1
    vezes.operation, vezes.inputs[1].default_value = "MULTIPLY", f
    em.inputs[0].default_value = (*cor, 1)
    l.new(uv.outputs[0], mp.inputs[0])
    l.new(mp.outputs[0], r.inputs["Vector"])
    l.new(r.outputs[0], faixa.inputs["Value"])
    l.new(faixa.outputs["Result"], vezes.inputs[0])
    l.new(vezes.outputs[0], em.inputs[1])
    l.new(em.outputs[0], add.inputs[0])
    l.new(tr.outputs[0], add.inputs[1])
    l.new(add.outputs[0], s.inputs[0])
    return m


def tubo_curvo(nome, o, raio, ate, mat, lados=40, passo=2.0):
    vs, fs, uvs = [], [], []
    total = int(ate / passo) + 1
    for i in range(total):
        s = i * passo
        c, t = curva_do_tunel(s), (curva_do_tunel(s + 0.5) - curva_do_tunel(s - 0.5)).normalized()
        lado = t.cross(Vector((0, 0, 1))).normalized()
        cima = lado.cross(t)
        for k in range(lados + 1):
            a = 2 * math.pi * k / lados
            vs.append(o + c + raio * (math.cos(a) * lado + math.sin(a) * cima))
            # u dá a volta numa circunferência: o desenho não mostra emenda
            uvs.append((k / lados, s))
    L = lados + 1
    for i in range(total - 1):
        for k in range(lados):
            fs.append((i * L + k, i * L + k + 1, (i + 1) * L + k + 1, (i + 1) * L + k))
    malha = bpy.data.meshes.new(nome)
    malha.from_pydata(vs, [], fs)
    camada = malha.uv_layers.new(name="UVMap")
    for li in malha.loops:
        camada.data[li.index].uv = uvs[li.vertex_index]
    malha.shade_smooth()
    return ligar(bpy.data.objects.new(nome, malha), mat)


def cena_fibra(m, cam, q, fala, img):
    a, b = q
    entra = fala[0] + round(2.0 * FPS)  # "Agora você é um bit, dentro..." e já estamos lá
    chega = fala[3] + round(2.75 * FPS)  # a luz bate no sensor
    # 2a, por fora: o cabo aberto, o fio de cabelo e o mergulho na ponta do vidro
    antes = set(bpy.data.objects)
    F.P1 = (a, entra)
    F.plano_cabo(img, cam, sentido=-1, camera=False)
    fim = Vector((20.5, 0, 0))
    CORTES.add(entra)
    camera(cam, (a, entra), [
        (0.0, (10, -13, 5), (13.5, 0, 0), 40, 0.3), (0.45, (20.6, -4.2, 1.7), (19.7, 0, 0), 50, 0.25),
        (0.72, (21.9, -0.8, 0.32), (20.42, 0, 0), 52, 0.4), (0.88, (20.95, -0.02, 0.01), fim, 45, 1.2), (1.0, (20.508, 0, 0), (20.4, 0, 0), 30, 8)],
        lambda t: 1 - (1 - t) ** 1.7 if t < 0.999 else 1)
    so_nesta_cena(antes, (a, entra))
    # 2b, por dentro: a câmera é um dos bits e anda junto com a fila
    antes = set(bpy.data.objects)
    o, V = Vector((0, 3000, 0)), 46.0
    seg = (chega - entra) / FPS
    compr = 20 + V * seg + 60
    tubo_curvo("nucleo", o, 1.0, compr, parede_de_luz("riscos do nucleo", (0.15, 0.5, 1), 1.5, (17, 0.10)))
    tubo_curvo("nucleo fino", o, 1.03, compr, parede_de_luz("riscos finos", (0.6, 0.85, 1), 2.4, (60, 0.22), limiar=(0.66, 0.85)))
    tubo_curvo("casca", o, 4.5, compr, parede_de_luz("riscos da casca", (0.05, 0.2, 0.9), 1.1, (22, 0.035), fundo=0.03, limiar=(0.5, 0.85)))
    um, zero = aceso("um", (0.7, 0.9, 1), 6), aceso("zero", (0.3, 0.45, 0.75), 0.7)
    bola = aceso("pulso", (0.45, 0.8, 1), 14)
    nevoa, n, l, s = novo_material("nevoa do pulso")
    fac, pot, em, tr, add = (n.new(x) for x in ("ShaderNodeLayerWeight", "ShaderNodeMath", "ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeAddShader"))
    inv = n.new("ShaderNodeMath")
    inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1
    pot.operation, pot.inputs[1].default_value = "POWER", 3
    em.inputs[0].default_value = (0.1, 0.45, 1, 1)
    l.new(fac.outputs["Facing"], inv.inputs[1])
    l.new(inv.outputs[0], pot.inputs[0])
    l.new(pot.outputs[0], em.inputs[1])
    l.new(em.outputs[0], add.inputs[0])
    l.new(tr.outputs[0], add.inputs[1])
    l.new(add.outputs[0], s.inputs[0])
    vagoes = []
    for k in range(1, 19):
        g = vazio()
        d = 2.3 + 2.3 * (k - 1)
        bit = BITS[k % len(BITS)]
        if bit == "1":
            e1 = torno("pulso", [(0.26 * math.cos(t), 0.12 * math.sin(t)) for t in [math.pi * i / 12 for i in range(13)]], bola, 24)
            e2 = torno("nevoa", [(0.6 * math.cos(t), 0.36 * math.sin(t)) for t in [math.pi * i / 12 for i in range(13)]], nevoa, 24)
            juntar(g, e1, e2)
        else:  # zero: o lugar do pulso, vazio
            anel = torno("vaga", [(0.0, 0.12), (0.0, 0.135)], zero, 40)
            juntar(g, anel)
        juntar(g, texto(bit, (0, 0, 0.36), 0.5, um if bit == "1" else zero, (90, 0, -90), 0.01))
        vagoes.append((g, d))
        if k <= 2:  # a voz diz "acesa é um", "apagada é zero", e o bit certo cresce
            q0 = fala[k] + 12
            mover(g, "scale", [(entra + 1, (1,) * 3), (q0, (1,) * 3), (q0 + 8, (1.75,) * 3), (q0 + 26, (1.75,) * 3), (q0 + 38, (1,) * 3)])

    def no_trilho(obj, s, rola=0.0):
        c, t = curva_do_tunel(s), (curva_do_tunel(s + 0.5) - curva_do_tunel(s - 0.5)).normalized()
        lado = t.cross(Vector((0, 0, 1))).normalized()
        cima = lado.cross(t)
        return c, t, lado, cima
    for f in range(entra + 1, chega + 1):
        s0 = 20 + V * (f - entra - 1) / FPS
        for g, d in vagoes:
            c, t, lado, cima = no_trilho(g, s0 + d)
            g.location = o + c + lado * 0.42 - cima * 0.18
            g.rotation_euler = Matrix((t, -lado, cima)).transposed().to_euler()
            g.keyframe_insert("location", frame=f)
            g.keyframe_insert("rotation_euler", frame=f)
        c, t, lado, cima = no_trilho(cam, s0)
        alvo = curva_do_tunel(s0 + 11)
        cam.location = o + c + cima * (0.12 + 0.05 * math.sin(f / 13)) - lado * (0.42 + 0.06 * math.sin(f / 21))
        olhar = (o + alvo - cam.location).normalized()
        cam.rotation_euler = (olhar.to_track_quat("-Z", "Y") @ Matrix.Rotation(0.16 * math.sin(f / 26), 3, "Z").to_quaternion()).to_euler()
        cam.data.lens, cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = 23, 4, 4
        for alvo_, canal in ((cam, "location"), (cam, "rotation_euler"), (cam.data, "lens"), (cam.data, "dof.focus_distance"), (cam.data, "dof.aperture_fstop")):
            alvo_.keyframe_insert(canal, frame=f)
    # o fim do vidro: a luz bate no sensor e tudo fica branco
    final = 20 + V * (chega - entra - 1) / FPS
    c, t, lado, cima = no_trilho(None, final + 3)
    clarao = aceso("clarao", (0.75, 0.9, 1), 0)
    forca(clarao, [(entra, 0), (chega - 9, 0.0), (chega, 40)])
    disco = torno("sensor", [(0, 0), (0, 0.98)], clarao, 48)
    disco.location, disco.rotation_euler = o + c, Matrix((t, -lado, cima)).transposed().to_euler()
    CORTES.add(chega)
    so_nesta_cena(antes, (entra + 1, chega))
    # 2c: agora em eletricidade, rente à placa
    antes = set(bpy.data.objects)
    cena_placa(m, cam, (chega + 1, b), img)
    so_nesta_cena(antes, (chega + 1, b))


def cena_placa(m, cam, q, img):
    a, b = q
    o = Vector((0, 4000, 0))
    v = lambda x, y, z=0: (o.x + x, o.y + y, o.z + z)
    dur = (b - a) / FPS
    placa = solido("placa do filme", (0.006, 0.05, 0.035), 0.32, relevo=0.04, escala=8, verniz=0.7)
    ouro = solido("ouro do filme", (1.0, 0.62, 0.22), 0.2, 1)
    silicio = solido("silicio do filme", (0.06, 0.05, 0.13), 0.12, 0.8)
    ceramica = solido("ceramica do filme", (0.42, 0.27, 0.13), 0.5)
    caixa("placa", v(35, 0, -0.25), (110, 70, 0.5), placa)
    vel = 58 / dur
    trilha = luz_de_bits("corrente eletrica", img, OURO, 12, 1.5, vel / 1.5, q, fundo=0.02)
    acesas, frias = [], []
    for k in range(-9, 10):
        if abs(k) <= 1:
            pts = [v(0, k * 0.55, 0.012), v(62, k * 0.55, 0.012)]
        else:
            s, y0, y1, x0 = (1 if k > 0 else -1), k * 0.55, k * 1.25, 9 + 2.2 * (9 - abs(k))
            pts = [v(0, y0, 0.012), v(x0, y0, 0.012), v(x0 + abs(y1 - y0), y1, 0.012), v(62, y1, 0.012)]
        (acesas if k in (-7, -5, -1, 0, 1, 3, 6, 8) else frias).append(pts)
    fios("trilhas acesas", acesas, 0.075, trilha, 2, "POLY")
    fios("trilhas", frias, 0.075, ouro, 2, "POLY")
    ocupado = []
    for _ in range(420):  # a cidade de peças dos dois lados
        x, y = rnd.uniform(2, 60), rnd.choice([-1, 1]) * rnd.uniform(2.2, 17)
        if abs(y) < 13 and x < 30 and abs(y) < 0.7 * 9:
            continue
        r = rnd.choice([0.8, 0.8, 1.2, 1.7])
        if any((x - X) ** 2 + (y - Y) ** 2 < (r + R) ** 2 for X, Y, R in ocupado):
            continue
        ocupado.append((x, y, r))
        tipo = rnd.random()
        if r == 1.7:
            h = rnd.uniform(0.5, 0.9)
            caixa("chip", v(x, y, h / 2 + 0.1), (2.2, 2.2, h), m["fosco"], 0.05)
            for k in range(8):
                for s in (-1, 1):
                    caixa("perna", v(x - 0.95 + 0.27 * k, y + s * 1.25, 0.1), (0.12, 0.4, 0.08), m["prata"], 0.01)
        elif r == 1.2 or tipo < 0.25:
            alt = rnd.uniform(1.6, 3.0)
            cilindro("capacitor", v(x, y, alt / 2), r * 0.62, alt, rnd.choice([m["prata"], m["azulado"], m["fosco"]]), "z", 40, 0.06)
            cilindro("tampa", v(x, y, alt + 0.005), r * 0.5, 0.02, m["prata"], "z", 32)
        else:
            g = rnd.random() < 0.5
            dx, dy = (1.0, 0.5) if g else (0.5, 1.0)
            caixa("peca", v(x, y, 0.24), (dx * 0.96, dy * 0.96, 0.44), rnd.choice([ceramica, m["fosco"]]), 0.03)
            for s in (-1, 1):
                caixa("ponta", v(x + (s * 0.45 if g else 0), y + (0 if g else s * 0.45), 0.24), (0.24 if g else 0.54, 0.54 if g else 0.24, 0.5), m["prata"], 0.04)
    # no fim da trilha, o processador do nó, como um portal
    caixa("processador", v(68, 0, 3), (12, 15, 5), m["fosco"], 0.12)
    for k in range(-9, 10):
        caixa("pata", v(61.4, k * 0.78, 0.5), (1.4, 0.36, 1.0), m["prata"], 0.05)
    porta = aceso("portal", OURO, 1)
    forca(porta, [(a, 2), (b - 14, 5), (b, 45)])
    caixa("portal", v(61.9, 0, 2.2), (0.3, 3.4, 2.2), porta, 0.05)
    for x in range(-4, 66, 14):
        luz(v(x, -12, 11), v(x + 4, 0), 900, 6, (1, 0.86, 0.7))
        luz(v(x + 7, 13, 9), v(x + 4, 0), 1200, 6, (0.35, 0.6, 1))
    camera(cam, q, [(0, v(1, 0, 3.4), v(9, 0, 0.6), 24, 1.5), (0.25, v(12, 0.3, 1.0), v(22, 0, 0.6), 22, 2), (0.7, v(38, -0.3, 0.75), v(50, 0, 1.0), 22, 2), (1, v(60.6, 0, 2.1), v(64, 0, 2.2), 24, 3)])


# ---------- cena 3: o nó ----------
def cena_no(m, cam, q, fala, fim_fala):
    a, b = q
    o = Vector((0, 5000, 0))
    v = lambda x, y, z=0: (o.x + x, o.y + y, o.z + z)
    assina = fala[1] + round(0.75 * FPS)
    livro_q = fala[1] + round(2.15 * FPS)
    segue = fala[1] + round(3.7 * FPS)
    caixa("estante", v(0, 0, -0.3), (60, 9, 0.6), m["madeira clara"], 0.08)
    caixa("estante de cima", v(0, 1, 13.5), (60, 7, 0.6), m["madeira clara"], 0.08)
    caixa("parede", v(0, 5.2, 6), (90, 0.4, 40), solido("parede", (0.11, 0.075, 0.05), 0.9, relevo=0.15, escala=6))
    # o computador: caixinha comum, com respiros, luzes e a placa de latão
    caixa("computador", v(-3.6, 0.6, 2.6), (6.4, 5, 5.2), m["fosco"], 0.25)
    for k in range(9):
        caixa("respiro", v(-6.0 + 0.6 * k, -1.93, 4.25), (0.28, 0.06, 1.0), m["preto"], 0.02)
    caixa("placa de latao", v(-3.6, -1.95, 1.0), (3.0, 0.1, 1.0), m["latao"], 0.04)
    texto("NÓ", v(-3.6, -2.02, 1.0), 0.75, m["gravado"], espessura=0.02)
    led = aceso("led", VERDE, 6)
    forca(led, [(k, 9 if (k // 3) % 2 else 1.5) for k in range(a, b + 1, 3)])
    for k in range(4):
        cilindro("led", v(-5.9 + 0.42 * k, -1.95, 2.6), 0.11, 0.08, led, "y", 16)
    fenda = aceso("fenda", OURO, 4)
    caixa("fenda", v(-3.6, -1.94, 3.0), (2.7, 0.05, 0.22), fenda)
    # o livro de contas aberto, com linhas escritas
    livro = vazio(v(4.6, -0.6, 0.05))
    livro.rotation_euler = (math.radians(24), 0, math.radians(-7))
    juntar(livro, caixa("capa", (0, 0, 0.1), (8.6, 5.8, 0.18), solido("couro", (0.13, 0.035, 0.02), 0.5, relevo=0.2, escala=18), 0.05))
    for s in (-1, 1):
        n_ = 14
        vs = []
        for i in range(n_ + 1):
            u = i / n_
            for y in (-2.65, 2.65):
                vs.append((s * (0.02 + 4.05 * u), y, 0.24 + 0.62 * math.sin(math.pi * min(1, u * 0.62 + 0.12)) * (1 - 0.55 * u)))
        malha = bpy.data.meshes.new("pagina")
        malha.from_pydata(vs, [], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) if s > 0 else (2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n_)])
        malha.shade_smooth()
        juntar(livro, ligar(bpy.data.objects.new("pagina", malha), m["papel"]))
    tinta = solido("tinta", (0.03, 0.02, 0.05), 0.6)
    certo = aceso("linha certa", VERDE, 0)
    forca(certo, [(a, 0), (livro_q, 0), (livro_q + 6, 5), (b, 3)])
    nomes = [("Ana", "0,013"), ("Léo", "0,200"), ("Você", "0,050"), ("Rui", "1,040"), ("Eva", "0,075"), ("Téo", "0,310")]
    altura_pag = lambda x: 0.27 + 0.62 * math.sin(math.pi * min(1, (abs(x) / 4.05) * 0.62 + 0.12)) * (1 - 0.55 * abs(x) / 4.05)
    for s in (-1, 1):
        for i in range(6):
            y = 1.95 - 0.78 * i
            for x, t in ((s * 2.1 - 0.9, nomes[(i + (3 if s > 0 else 0)) % 6][0]), (s * 2.1 + 0.85, nomes[(i + (3 if s > 0 else 0)) % 6][1])):
                juntar(livro, texto(t, (x, y, altura_pag(x) + 0.03), 0.42, tinta, (0, 0, 0)))
            juntar(livro, caixa("pauta", (s * 2.05, y - 0.32, altura_pag(2.05) + 0.0), (3.6, 0.02, 0.01), tinta))
    risca = vazio(pai=livro)
    risca.location = (-3.9, 0, 0)
    mover(risca, "scale", [(a, (0.001, 1, 0.001)), (livro_q - 1, (0.001, 1, 0.001)), (livro_q + 9, (1, 1, 1))])  # o risco verde corre como caneta
    juntar(risca, caixa("linha certa", (1.85, 1.95 - 0.78 * 2 - 0.3, altura_pag(2.05) + 0.03), (3.7, 0.07, 0.03), certo))
    # a casa: caneca, planta, livros e luminária
    cilindro("caneca", v(11.3, -1.2, 1.2), 1.0, 2.4, solido("caneca", (0.5, 0.08, 0.05), 0.25, verniz=0.7), "z", 48, 0.08)
    cilindro("cafe", v(11.3, -1.2, 2.41), 0.85, 0.02, solido("cafe", (0.03, 0.012, 0.005), 0.1), "z", 40)
    for k, (c, h) in enumerate([((0.3, 0.05, 0.04), 7), ((0.05, 0.12, 0.25), 8), ((0.35, 0.22, 0.05), 6.4), ((0.05, 0.2, 0.12), 7.6), ((0.25, 0.23, 0.2), 6.9)]):
        caixa("livro em pe", v(-9.2 - 1.15 * k, 1.6, h / 2), (1.05, 4.4, h), solido(f"lombada {k}", c, 0.55, relevo=0.1, escala=14), 0.06)
    cilindro("vaso", v(14.5, 1.2, 1.3), 1.4, 2.6, solido("vaso", (0.45, 0.2, 0.1), 0.7), "z", 40, 0.1)
    folha = solido("folha", (0.03, 0.16, 0.04), 0.45)
    ramos = []
    for k in range(26):
        ang, alc = rnd.uniform(0, 6.28), rnd.uniform(2, 4.4)
        ramos.append([v(14.5, 1.2, 2.5), v(14.5 + alc * 0.4 * math.cos(ang), 1.2 + alc * 0.3 * math.sin(ang), 5 + alc * 0.5), v(14.5 + alc * math.cos(ang), 1.2 + alc * 0.6 * math.sin(ang), 4.2 + alc * 0.45)])
    fios("folhas", ramos, 0.13, folha, 1)
    # a carta chega, é conferida e segue
    c = carta(m, 1.45)
    c.rotation_euler = (math.radians(-8), 0, 0)
    entrada, meio = v(-3.6, -1.7, 3.0), v(-0.4, -4.4, 4.7)
    mover(c, "location", [(a, entrada), (a + 8, entrada), (a + 40, meio)])
    for f in range(a + 41, segue):
        c.location = (meio[0], meio[1], meio[2] + 0.12 * math.sin((f - a - 40) / 11))
        c.keyframe_insert("location", frame=f)
    mover(c, "location", [(segue, meio), (b, v(7, -13, 7.5))])
    mover(c, "rotation_euler", [(a, (-0.14, 0, 1.2)), (a + 40, (-0.14, 0, 0.12)), (segue, (-0.14, 0, -0.1)), (b, (-0.2, 0.3, -0.9))])
    mover(c, "scale", [(a, (0.02,) * 3), (a + 8, (0.02,) * 3), (a + 34, (1.45,) * 3)])
    halo = aceso("halo do lacre", VERDE, 0)  # a assinatura é verdadeira
    forca(halo, [(a, 0), (assina, 0), (assina + 5, 14), (assina + 22, 5), (b, 5)])
    aro = torno("aro do lacre", [(0, 0.36), (0, 0.42)], halo, 48)
    aro.rotation_euler, aro.location = (0, 0, math.pi / 2), (0, -0.13, -0.08)
    juntar(c, aro)
    mover(aro, "scale", [(a, (0.001,) * 3), (assina - 1, (0.001,) * 3), (assina + 5, (1,) * 3)])
    # o carimbo desce de verdade: acelera, bate e volta
    carimbo = vazio()
    juntar(carimbo, cilindro("base", (0, 0, 0), 0.62, 0.3, m["madeira"], "y", 40, 0.05), cilindro("cabo", (0, -0.95, 0), 0.2, 1.7, m["madeira"], "y", 32, 0.05),
           cilindro("pomo", (0, -1.8, 0), 0.38, 0.5, m["madeira"], "y", 32, 0.14), cilindro("borracha", (0, 0.2, 0), 0.56, 0.12, m["cera"], "y", 40))
    bate = livro_q + 14
    alvo = Vector(meio) + Vector((0.98, -0.42, 0.55))
    for f in range(a, b + 1):
        d = 7 if f <= bate - 9 else max(0.0, 7 * (1 - ((f - bate + 9) / 9) ** 2)) if f <= bate else 0 if f <= bate + 3 else min(12, 0.09 * (f - bate - 3) ** 2)
        carimbo.location = alvo + Vector((0.6 * d, -d, 0.75 * d))
        carimbo.keyframe_insert("location", frame=f)
    marca = vazio(pai=c)
    ok = solido("tinta do carimbo", (0.01, 0.28, 0.09), 0.5)
    anel = torno("anel ok", [(0, 0.27), (0, 0.32)], ok, 40)
    anel.rotation_euler = (0, 0, math.pi / 2)
    juntar(marca, anel, fios("visto", [[(-0.13, 0, 0), (-0.03, 0, -0.12), (0.17, 0, 0.14)]], 0.035, ok, 2, "POLY"))
    marca.location, marca.rotation_euler = (0.72, -0.085, 0.4), (0, 0.2, 0)
    mover(marca, "scale", [(a, (0.001,) * 3), (bate - 1, (0.001,) * 3), (bate, (1,) * 3)], False)
    luz(v(-9, -11, 13), v(0, 0, 2), 2600, 5, (1, 0.72, 0.42))
    luz(v(12, -9, 9), v(4, 0, 1), 1500, 6, (1, 0.8, 0.6))
    luz(v(0, -16, 4), v(0, 0, 3), 500, 8, (0.45, 0.65, 1))
    luz(v(-3.6, -4, 3), v(-3.6, 0, 3), 60, 1, OURO)
    camera(cam, q, [(0, v(-3.6, -2.6, 3.0), v(-3.2, -8, 3.2), 24, 3), (0.001, v(-3.6, -2.7, 3.0), v(-3.6, 0, 3.0), 24, 3), (0.2, v(-2.2, -15, 5.2), v(-1.6, 0, 3.0), 30, 1.2),
                    (0.5, v(0.2, -13.2, 6.0), v(-0.2, -2, 3.7), 34, 0.9), (0.85, v(2.2, -12.4, 6.4), v(0.6, -2, 3.4), 34, 0.9), (1, v(5.5, -15.5, 7.2), v(4.8, -8, 6.2), 30, 1.2)])


# ---------- cena 4: a rede ----------
def cena_rede(m, cam, q):
    a, b = q
    o = Vector((0, 6000, 0))
    v = lambda x, y, z=0: (o.x + x, o.y + y, o.z + z)
    caixa("chao da cidade", v(0, 60, -0.1), (500, 500, 0.2), solido("chao da cidade", (0.008, 0.011, 0.02), 0.6))
    parede = [solido(f"casa {k}", c, 0.8) for k, c in enumerate([(0.42, 0.38, 0.34), (0.26, 0.32, 0.42), (0.45, 0.3, 0.22)])]
    telha = solido("telha", (0.36, 0.1, 0.05), 0.7)
    grupos, casas = 12, []
    dur = b - a
    luzes = []
    for k in range(grupos):
        q0 = a + 4 + round((dur - 26) * k / (grupos - 1))
        am = aceso(f"janela {k}", (1, 0.62, 0.22), 0.05)
        forca(am, [(a, 0.05), (q0, 0.05), (q0 + 4, 9), (q0 + 14, 3), (b, 3)] if q0 > a else [(a, 3)])
        luzes.append((am, q0))
    telhados, corpos = [], {k: [] for k in range(3)}
    for i in range(-9, 10):
        for j in range(-1, 19):
            x, y = i * 9 + rnd.uniform(-1.6, 1.6) + (4.5 if j % 2 else 0), j * 9 + rnd.uniform(-1.6, 1.6)
            if abs(x) < 2.5 and y < 10:
                continue
            l, h, r = rnd.uniform(3.6, 5), rnd.uniform(2.6, 4.2), rnd.uniform(-0.15, 0.15)
            casas.append((x, y, l, h, r))
    dist = lambda c: math.hypot(c[0], c[1] - 6)
    maior = max(map(dist, casas))

    def malha(nome, faces, mat):
        vs, fs = [], []
        for pts, idx in faces:
            n0 = len(vs)
            vs += pts
            fs += [tuple(n0 + i for i in f) for f in idx]
        me = bpy.data.meshes.new(nome)
        me.from_pydata(vs, [], fs)
        return ligar(bpy.data.objects.new(nome, me), mat)
    janelas = {k: [] for k in range(grupos)}
    for c in casas:
        x, y, l, h, r = c
        R = Matrix.Rotation(r, 3, "Z")
        p = lambda a_, b_, z: tuple(Vector(v(x, y)) + R @ Vector((a_, b_, z)))
        L = l / 2
        corpos[rnd.randrange(3)].append(([p(sx * L, sy * L, z) for z in (0, h) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                                        [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]))
        B = L + 0.35
        telhados.append(([p(-B, -B, h), p(B, -B, h), p(B, B, h), p(-B, B, h), p(-B * 0.35, 0, h + l * 0.42), p(B * 0.35, 0, h + l * 0.42)],
                         [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)]))
        g = min(grupos - 1, int(grupos * dist(c) / maior))
        for sx in (-0.45, 0.45):
            w, z0, z1 = 0.55, h * 0.36, h * 0.72
            janelas[g].append(([p(sx * l * 0.55 - w, -L - 0.02, z0), p(sx * l * 0.55 + w, -L - 0.02, z0), p(sx * l * 0.55 + w, -L - 0.02, z1), p(sx * l * 0.55 - w, -L - 0.02, z1)], [(0, 1, 2, 3)]))
            janelas[g].append(([p(L + 0.02, sx * l * 0.55 - w, z0), p(L + 0.02, sx * l * 0.55 + w, z0), p(L + 0.02, sx * l * 0.55 + w, z1), p(L + 0.02, sx * l * 0.55 - w, z1)], [(0, 1, 2, 3)]))
            janelas[g].append(([p(-L - 0.02, sx * l * 0.55 - w, z0), p(-L - 0.02, sx * l * 0.55 + w, z0), p(-L - 0.02, sx * l * 0.55 + w, z1), p(-L - 0.02, sx * l * 0.55 - w, z1)], [(0, 1, 2, 3)]))
    for k in range(3):
        malha("casas", corpos[k], parede[k])
    malha("telhados", telhados, telha)
    for k in range(grupos):
        if janelas[k]:
            malha("janelas", janelas[k], luzes[k][0])
    # fios de luz de telhado em telhado: cada nó avisa os vizinhos, sem ninguém no centro
    por_grupo = {k: [c for c in casas if min(grupos - 1, int(grupos * dist(c) / maior)) == k] for k in range(grupos)}
    for k in range(1, grupos):
        arcos = []
        for c in por_grupo[k]:
            anteriores = por_grupo[k - 1] or [(0, 6, 4, 3, 0)]
            for d in sorted(anteriores, key=lambda d: math.hypot(d[0] - c[0], d[1] - c[1]))[:1 if rnd.random() < 0.6 else 2]:
                p0, p3 = Vector(v(d[0], d[1], d[3] + d[2] * 0.4)), Vector(v(c[0], c[1], c[3] + c[2] * 0.4))
                topo = Vector((0, 0, 1.2 + 0.28 * (p3 - p0).length))
                arcos.append([p0, p0.lerp(p3, 0.25) + topo * 0.8, p0.lerp(p3, 0.5) + topo, p0.lerp(p3, 0.75) + topo * 0.8, p3])
        q0 = luzes[k][1]
        am = aceso(f"arco {k}", AZUL, 0)
        forca(am, [(a, 0), (max(a + 1, q0 - 5), 0), (q0 + 2, 9), (q0 + 14, 2.6), (b, 2.6)] if q0 - 5 > a else [(a, 2.6)])
        obj = fios("arcos", arcos, 0.045, am, 1)
        obj.data.bevel_factor_end = 0
        for f, val in ((a, 0), (max(a + 1, q0 - 6), 0), (q0 + 5, 1)):
            obj.data.bevel_factor_end = val
            obj.data.keyframe_insert("bevel_factor_end", frame=f)
    luz(v(-60, -30, 70), v(0, 40), 110000, 40, (0.4, 0.55, 1))
    luz(v(60, 160, 40), v(0, 60), 70000, 40, (0.55, 0.42, 1))
    camera(cam, q, [(0, v(0, -7, 3.4), v(0, 10, 4), 26, 6), (0.3, v(-1, 3, 10), v(2, 26, 3), 25, 6), (1, v(-7, 2, 27), v(2, 44, 0), 26, 8)], lambda t: t ** 1.15)


# ---------- cena 5: o minerador ----------
def cena_minerador(m, cam, q, fala, fim_fala):
    a, b = q
    o = Vector((0, 7000, 0))
    v = lambda x, y, z=0: (o.x + x, o.y + y, o.z + z)
    acha = fim_fala + 6
    caixa("piso", v(0, 20, -0.15), (60, 120, 0.3), m["chao"])
    caixa("teto", v(0, 20, 13), (60, 120, 0.3), m["fosco"])
    # corredor de máquinas: caixas com duas ventoinhas, como as de verdade
    caixa_m, ventos = m["aco"], []
    for s in (-1, 1):
        for i in range(9):
            y = 1 + 4.0 * i
            for z in (0, 3.5):
                caixa("prateleira", v(s * 6.2, y, 0.55 + z), (3.6, 3.9, 0.14), m["ferro"], 0.02)
                caixa("maquina", v(s * 6.2, y, 2.05 + z), (3.0, 3.0, 2.6), caixa_m, 0.08)
                x = s * 6.2 - s * 1.55
                for dy in (-0.72, 0.72):
                    aro = torno("aro", [(-0.05, 0.62), (0.05, 0.62), (0.05, 0.69), (-0.05, 0.69), (-0.05, 0.62)], m["preto"], 32)
                    aro.location = v(x, y + dy, 2.05 + z)
                    pas = vazio(v(x, y + dy, 2.05 + z))
                    vs, fs = [], []
                    for k in range(7):
                        t = 2 * math.pi * k / 7
                        base = len(vs)
                        for r_, d_, xx in ((0.14, 0, 0.05), (0.58, 0.1, 0.07), (0.58, 0.62, -0.07), (0.14, 0.7, -0.05)):
                            vs.append((xx, r_ * math.cos(t + d_), r_ * math.sin(t + d_)))
                        fs.append((base, base + 1, base + 2, base + 3))
                    me = bpy.data.meshes.new("pas")
                    me.from_pydata(vs, [], fs)
                    juntar(pas, ligar(bpy.data.objects.new("pas", me), m["ferro"]), cilindro("cubo", (0, 0, 0), 0.16, 0.12, m["preto"], "x", 20))
                    giro = rnd.uniform(15, 19) * s
                    for f in (a, b):
                        pas.rotation_euler = (rnd.uniform(0, 1) if f == a else giro * (b - a) / FPS, 0, 0)
                        pas.keyframe_insert("rotation_euler", frame=f)
                led = aceso("led da maquina", rnd.choice([VERDE, VERDE, AZUL, OURO]), 10)
                caixa("led", v(x, y + 1.25, 3.05 + z), (0.05, 0.22, 0.1), led)
        caixa("coluna", v(s * 4.35, 18, 7.6), (0.2, 38, 0.2), m["ferro"], 0.02)
    # no fim do corredor: a máquina do segredo
    y0 = 40
    caixa("fundo", v(0, y0 + 2.6, 6), (60, 0.4, 14), m["fosco"])
    caixa("painel", v(0, y0 + 0.6, 4.7), (13.5, 2.4, 8.6), m["azulado"], 0.2)
    caixa("moldura", v(0, y0 - 0.62, 6.9), (12.2, 0.2, 2.5), m["latao"], 0.06)
    caixa("janela", v(0, y0 - 0.68, 6.9), (11.7, 0.2, 2.0), m["preto"], 0.03)
    texto("MINERADOR", v(0, y0 - 0.66, 8.55), 0.55, m["latao"], espessura=0.03)
    # dez rolos com 0-9 e a-f: cada volta é um palpite; o certo começa com muitos zeros
    resultado, simbolos = "0000004b7e", "0123456789abcdef"
    raio = 1.55
    for k, alvo in enumerate(resultado):
        rolo = vazio(v(-5.18 + 1.15 * k, y0 + 0.62, 6.9))
        juntar(rolo, cilindro("rolo", (0, 0, 0), raio, 1.05, m["papel"], "x", 64))
        for i, ch in enumerate(simbolos):
            t = 2 * math.pi * i / 16
            juntar(rolo, texto(ch, (0, -(raio + 0.012) * math.cos(t), (raio + 0.012) * math.sin(t)), 0.62, m["cera"] if ch == "0" else m["gravado"], (90 - math.degrees(t), 0, 0), 0.008))
        para = acha - 14 + round(1.6 * k) if k < 9 else acha
        final = 2 * math.pi * simbolos.index(alvo) / 16
        ritmo = rnd.uniform(1.5, 2.3) * 2 * math.pi
        for f in range(a, b + 1):
            falta = max(0, para - f) / FPS
            giro = ritmo * falta if falta > 0.4 else ritmo * falta * falta / 0.4 * (1 - falta / 0.8) * 2 if falta else 0
            rolo.rotation_euler = (final + giro, 0, 0)
            rolo.keyframe_insert("rotation_euler", frame=f)
    vidro_ = caixa("vidro da janela", v(0, y0 - 1.0, 6.9), (11.7, 0.04, 2.0), vidro("vidro da janela", reflexo=0.6))
    # o segredo do cofre, girando junto
    disco = vazio(v(0, y0 - 0.75, 3.3))
    juntar(disco, cilindro("disco", (0, 0, 0), 1.9, 0.35, m["latao"], "y", 96, 0.06), cilindro("miolo", (0, -0.3, 0), 0.75, 0.5, m["ferro"], "y", 48, 0.08), caixa("ponteiro", (0, -0.58, 0.42), (0.1, 0.08, 0.5), m["cera"], 0.02))
    for k in range(60):
        t = 2 * math.pi * k / 60
        c_ = caixa("risco", (1.72 * math.sin(t), -0.19, 1.72 * math.cos(t)), (0.03, 0.03, 0.26 if k % 5 == 0 else 0.13), m["gravado"])
        c_.rotation_euler = (0, t, 0)
        juntar(disco, c_)
        if k % 5 == 0:
            juntar(disco, texto(str(k), (1.32 * math.sin(t), -0.19, 1.32 * math.cos(t)), 0.3, m["gravado"], (90, math.degrees(t), 0), 0.006))
    ang = 0
    for f in range(a, b + 1, 1):
        vai = 0.0 if f > acha else 0.17 * math.sin((f - a) / 9) + 0.06 * math.sin((f - a) / 3.1)
        ang += vai
        disco.rotation_euler = (0, ang, 0)
        disco.keyframe_insert("rotation_euler", frame=f)
    premio = aceso("premio", OURO, 0)
    forca(premio, [(a, 0.3), (acha - 1, 0.3), (acha + 3, 30), (acha + 16, 12), (b, 12)])
    for z in (5.62, 8.18):
        caixa("faixa", v(0, y0 - 0.75, z), (12.2, 0.08, 0.08), premio)
    for s in (-1, 1):
        lampada = cilindro("lampada", v(s * 5.9, y0 - 0.3, 9.5), 0.35, 0.7, premio, "z", 32, 0.1)
    moeda = solido("moeda", (1, 0.6, 0.12), 0.18, 1)
    for k in range(34):  # a recompensa: moedas que caem com gravidade de verdade
        g = vazio(v(0, 0, 0))
        juntar(g, cilindro("moeda", (0, 0, 0), 0.34, 0.07, moeda, "z", 32, 0.015))
        x = rnd.uniform(-2.4, 2.4)
        g.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), 0)
        q0 = acha + 2 + rnd.randrange(12)
        mover(g, "scale", [(a, (0.001,) * 3), (q0 - 1, (0.001,) * 3), (q0, (1,) * 3)], False)
        cair(g, q0, v(x, y0 - 1.3, 5.3 + rnd.uniform(-0.2, 0.3)), 0.06 + rnd.uniform(0, 0.15), (b - q0) / FPS + 0.1, 0.38, (rnd.uniform(-9, 9), rnd.uniform(-9, 9), 0), 22, (rnd.uniform(-1.4, 1.4), rnd.uniform(-5, -1)))
    for i in range(5):
        luz(v(0, 3 + 8 * i, 12), v(0, 3 + 8 * i, 0), 1100, 3, (0.55, 0.72, 1) if i % 2 else (0.9, 0.9, 1))
    luz(v(-9, y0 - 9, 11), v(0, y0, 4), 900, 5, (1, 0.78, 0.5)).visible_glossy = False
    luz(v(6, y0 - 8, 3), v(0, y0, 5), 700, 4, (0.5, 0.7, 1))
    camera(cam, q, [(0, v(-0.6, -6, 3.6), v(0.4, 14, 3.6), 24, 1.6), (0.35, v(0.8, 13, 3.4), v(0, 34, 4.6), 26, 1.6), (0.62, v(-0.6, 26.5, 4.6), v(0, y0, 5.4), 28, 1.8),
                    (0.8, v(0.4, 28.8, 5.6), v(0, y0, 5.9), 30, 2), (1, v(0, 27.4, 5.2), v(0, y0, 5.0), 30, 2)], lambda t: t)


# ---------- cena 6: a corrente de blocos ----------
def cena_corrente(m, cam, q, fala, fim_fala):
    a, b = q
    o = Vector((0, 8000, 0))
    v = lambda x, y, z=0: (o.x + x, o.y + y, o.z + z)
    tranca = fala[0] + round(1.2 * FPS)
    mexe = fala[1] + round(0.7 * FPS)
    quebra = fala[1] + round(2.1 * FPS)
    caixa("palco", v(0, 0, -0.25), (200, 40, 0.5), m["madeira"])
    caixa("fundo do palco", v(0, 9, 10), (200, 0.4, 40), m["fosco"])
    digitais = ["91c0…2fa", "2fa8…d07", "d07e…4b7", "4b7e…a90"]
    X = [-9, -4.5, 0, 4.5]
    for k in range(4):
        g, porta, volante = cofre(m, "azulado" if k == 3 else "aco", digitais[k])
        g.location = v(X[k], 0, 1.02)
        g.scale = (1.0,) * 3
        if k == 3:  # o bloco novo: a porta fecha, o volante tranca
            for dx, dz in ((-0.25, -0.35), (0.2, -0.1), (0, 0.2)):
                c = carta(m, 0.6)
                c.parent = g
                c.location, c.rotation_euler = (dx, 0.2 + dz * 0.6, dz - 0.05), (0.15, 0.05 * dx, 0.2 * dx)
            mover(porta, "rotation_euler", [(a, (0, 0, math.radians(-105))), (tranca - 14, (0, 0, math.radians(-105))), (tranca, (0, 0, 0))])
            mover(volante, "rotation_euler", [(a, (0, 0, 0)), (tranca + 1, (0, 0, 0)), (tranca + 20, (0, 5.2, 0))])
        if k == 1:  # alguém mexe no passado: a porta abre e o cofre fica vermelho
            mover(porta, "rotation_euler", [(a, (0, 0, 0)), (mexe, (0, 0, 0)), (mexe + 16, (0, 0, math.radians(-70)))])
            c = carta(m, 0.5)
            c.parent = g
            c.rotation_euler = (0, 0, 0.1)
            mover(c, "location", [(a, (0.05, 0.1, -0.1)), (mexe + 8, (0.05, 0.1, -0.1)), (mexe + 34, (0.1, -1.7, -0.3))])
            alarme = aceso("alarme", VERMELHO, 0)
            ch = [(a, 0), (mexe + 8, 0)] + [(f, 26 if ((f - mexe) // 6) % 2 else 4) for f in range(mexe + 10, b + 1, 6)]
            forca(alarme, ch)
            juntar(g, cilindro("sirene", (0, 0, 1.14), 0.24, 0.3, alarme, "z", 32, 0.09))
            for dx, dz, w, h in ((0, 1.03, 2.1, 0.05), (0, -1.0, 2.1, 0.05), (1.03, 0, 0.05, 2.1), (-1.03, 0, 0.05, 2.1)):
                juntar(g, caixa("aviso", (dx, -1.02, dz), (w, 0.05, h), alarme))
            farol = luz(v(X[1], -4, 5), v(X[1], 0, 1), 1, 1.5, VERMELHO)
            for f, val in ch:
                farol.data.energy = val * 45
                farol.data.keyframe_insert("energy", frame=f)
    # correntes entre os cofres
    for k in range(3):
        x0, x1 = X[k] + 1.0, X[k + 1] - 1.0
        n = 6
        for i in range(n):
            u = (i + 0.5) / n
            z = 1.35 - 0.5 * (1 - (2 * u - 1) ** 2)
            incl = math.atan(0.5 * 4 * (2 * u - 1) / (x1 - x0) * 1.0)
            e = elo(m, 0.60, 0.34, 0.055)
            pos, rot = v(x0 + (x1 - x0) * u, -0.55, z), (math.pi / 2 * (i % 2) + 0.35, -incl, 0)
            e.location, e.rotation_euler = pos, rot
            if k == 2:  # o elo novo só prende depois da tranca
                q0 = tranca + 6 + 2 * i
                mover(e, "scale", [(a, (0.001,) * 3), (q0, (0.001,) * 3), (q0 + 5, (1, 1, 1))])
            if k == 1:  # daqui para a frente nada mais bate: estala e cai
                for f in (a, quebra - 1):
                    e.keyframe_insert("location", frame=f)
                    e.keyframe_insert("rotation_euler", frame=f)
                lado = -1 if i < n / 2 else 1
                cair(e, quebra, pos, 0.07 + 0.02 * (i % 3), (b - quebra) / FPS, 0.42, (rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-5, 5)), 9.8, (lado * rnd.uniform(0.3, 1.5), rnd.uniform(-2.2, -0.4)))
    faisca = aceso("faisca", (1, 0.7, 0.3), 40)
    for _ in range(46):
        g = torno("faisca", [(-0.028, 0), (0, 0.018), (0.028, 0)], faisca, 6)
        mover(g, "scale", [(a, (0.001,) * 3), (quebra - 1, (0.001,) * 3), (quebra, (1,) * 3), (quebra + 20, (0.05,) * 3)], False)
        ang, f_ = rnd.uniform(0, 6.28), rnd.uniform(1, 5)
        z, vz = 0.95, rnd.uniform(0.5, 5)
        for f in range(20):
            t = f / FPS
            g.location = v((X[1] + X[2]) / 2 + f_ * math.cos(ang) * t, -0.55 + f_ * math.sin(ang) * t - 0.5 * t, max(0.02, z + vz * t - 4.9 * t * t))
            g.keyframe_insert("location", frame=quebra + f)
    luz(v(3, -9, 9), v(3, 0, 1), 2200, 4, (1, 0.8, 0.55))
    luz(v(-8, -8, 8), v(-5, 0, 1), 1700, 4, (1, 0.85, 0.65))
    luz(v(-2, 6, 7), v(-2, 0, 1), 1900, 5, (0.4, 0.6, 1))
    camera(cam, q, [(0, v(5.2, -5.2, 2.1), v(4.4, 0, 1.0), 32, 1.2), (0.28, v(3.4, -6.4, 2.2), v(3.4, 0, 1.0), 32, 1.2), (0.5, v(-3.4, -7.0, 2.2), v(-3.0, 0, 1.0), 32, 1.2),
                    (0.68, v(-2.6, -5.8, 1.7), v(-2.9, 0, 1.0), 32, 1.2), (1, v(-2.0, -11.5, 3.6), v(-2.0, 0, 1.2), 32, 2)], lambda t: t)


# ---------- cena 7: a chegada ----------
def cena_final(m, cam, q, fala, fim_fala):
    a, b = q
    o = Vector((0, 9000, 0))
    v = lambda x, y, z=0: (o.x + x, o.y + y, o.z + z)
    titulo = fala[3] - 4
    celular(m, o, [("Recebido", 5.0, 0.8, VERDE, 2.6), ("0,00021", 2.4, 1.5, (1, 1, 1), 2.4), ("bitcoin", 1.05, 0.55, OURO, 2.5), ("Ana", -5.6, 0.5, (0.6, 0.7, 0.9), 1.0)])
    visto = aceso("visto da chegada", VERDE, 6)
    selo = vazio(v(0, -0.5, -2.4))
    roda = torno("roda", [(0, 1.7), (0, 1.84)], visto, 64)
    roda.rotation_euler = (0, 0, math.pi / 2)
    juntar(selo, roda, fios("visto", [[(-0.8, 0, 0.05), (-0.22, 0, -0.55), (0.95, 0, 0.8)]], 0.13, visto, 4, "POLY"))
    caixa("mesa", v(0, 6, -8.1), (160, 70, 1.2), m["madeira"])
    luzes_ao_longe(o, 60, (-60, 60), (55, 90), (-8, 40), tam=1.1)
    # a moeda do título
    moeda = solido("moeda do titulo", (1, 0.58, 0.12), 0.24, 1, relevo=0.02, escala=6)
    face = solido("face da moeda", (0.62, 0.3, 0.05), 0.5, 1, relevo=0.05, escala=3)
    g = vazio(v(12.5, -3, 0.2))
    aro = torno("aro da moeda", [(-0.5, 4.2), (-0.5, 5.0), (-0.35, 5.15), (0.35, 5.15), (0.5, 5.0), (0.5, 4.2), (0.3, 4.1), (-0.3, 4.1), (-0.5, 4.2)], moeda, 128)
    aro.rotation_euler = (0, 0, math.pi / 2)
    juntar(g, aro, cilindro("face", (0, 0, 0), 4.2, 0.5, face, "y", 96), texto("₿", (0, -0.3, -0.05), 6.6, aceso("letra da moeda", (1, 0.6, 0.16), 1.5), espessura=0.25))
    for k in range(120):
        t = 2 * math.pi * k / 120
        c = caixa("serrilha", (5.15 * math.sin(t), 0, 5.15 * math.cos(t)), (0.1, 0.8, 0.12), moeda)
        c.rotation_euler = (0, t, 0)
        juntar(g, c)
    mover(g, "rotation_euler", [(a, (0, 0, -2.6)), (titulo, (0, 0, -1.2)), (min(b, titulo + 40), (0, 0, 0.12)), (b, (0, 0, 0.2))])
    letra = aceso("credito", (0.8, 0.85, 1), 0.9)
    for k, linha in enumerate(("Voz gerada por máquina (Supertonic 3)", "Trilha: Gerador de músicas")):
        t = texto(linha, v(5.6, -9, -4.9 - 0.85 * k), 0.62, letra)
        mover(t, "scale", [(a, (0.001,) * 3), (titulo + 27, (0.001,) * 3), (titulo + 28, (1,) * 3)], False)
    luz(v(-8, -18, 14), v(2, 0, 0), 6000, 8, (1, 0.86, 0.7))
    luz(v(26, 6, 10), v(10, 0, 0), 5200, 7, (0.4, 0.6, 1))
    luz(v(16, -20, 2), v(12, 0, 0), 3200, 9, (1, 0.75, 0.45))
    camera(cam, q, [(0, v(0, -1.6, -2.4), v(0, 0, -2.4), 24, 3), (0.12, v(-0.6, -9, -1.4), v(0, 0, -0.9), 32, 0.9), (0.42, v(-2.4, -21, 1.4), v(0, 0, 0), 38, 0.7), (0.72, v(3, -30, 2.0), v(5.2, -2, -0.3), 38, 1.2), (1, v(5.4, -33, 1.6), v(5.8, -2, -0.4), 38, 1.4)],
           lambda t: 1 - (1 - t) ** 1.6)


def montar(spec, tempos):
    F.preparar(spec["resolucao"], spec["amostras"], "Você é o bit")
    cena = bpy.context.scene
    cam = cena.camera
    img = F.faixa_de_bits()
    m = materiais()
    quadro = lambda s: 1 + round(s * FPS)
    total = quadro(tempos["cenas"][-1]["fim"]) - 1
    cena.frame_end = total
    if spec["frames"] != {"inicio": 1, "fim": total}:
        raise SystemExit(f"specs/filme.json precisa ter frames de 1 a {total}, que é a duração da voz")
    feitas = {"celular": lambda q, f, z: cena_celular(m, cam, q, f), "fibra": lambda q, f, z: cena_fibra(m, cam, q, f, img), "no": lambda q, f, z: cena_no(m, cam, q, f, z),
              "rede": lambda q, f, z: cena_rede(m, cam, q), "minerador": lambda q, f, z: cena_minerador(m, cam, q, f, z), "corrente": lambda q, f, z: cena_corrente(m, cam, q, f, z),
              "final": lambda q, f, z: cena_final(m, cam, q, f, z)}
    for c in tempos["cenas"]:
        q = (quadro(c["inicio"]), quadro(c["fim"]) - 1)
        antes = set(bpy.data.objects)
        feitas[c["id"]](q, [quadro(f["inicio"]) for f in tempos["frases"] if f["cena"] == c["id"]], quadro(c["fala_ate"]))
        if c["id"] != "fibra":  # a fibra já separa os três trechos dela
            so_nesta_cena(antes, q)
        CORTES.add(q[1])
        cena.timeline_markers.new(c["id"], frame=q[0])
    for bloco in (cam, cam.data):
        F.cortar(bloco, CORTES)
    cena.frame_set(1)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="filme.py")
    p.add_argument("--spec", default=RAIZ / "specs" / "filme.json")
    p.add_argument("--out-blend", required=True)
    a = p.parse_args(argv)
    destino = Path(a.out_blend).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    montar(json.loads(Path(a.spec).read_text(encoding="utf-8")), json.loads((RAIZ / "cenas" / "bitcoin-tempos.json").read_text(encoding="utf-8")))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(destino))
    print(f"[estudio] cena salva em {destino}", flush=True)


if __name__ == "__main__":
    main()
