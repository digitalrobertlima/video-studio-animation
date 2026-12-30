"""Cena "Os bits na fibra": o caminho de um pagamento por dentro de um cabo de internet, em três planos.

Uso:
  blender --background --python-exit-code 1 --python cenas/fibra.py -- --out-blend saida/fibra.blend

Medidas reais, para a imagem não mentir:
  plano 1, em milímetros: vidro de 0,125 mm, capa de 0,25 mm, fio de cabelo de 0,07 mm
  plano 2, em centésimos de milímetro: núcleo de 9 micrômetros dentro do vidro de 125
Duas licenças para dar para ver: a luz da fibra é infravermelha (invisível) e aqui ganhou cor; e cada pulso, que na
vida real tem centímetros de comprimento e passa rápido demais, foi encurtado e desacelerado.
Os pulsos não são enfeite: escrevem BTC em código de computador (01000010 01010100 01000011).
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

BITS = "010000100101010001000011"
FPS = 24
P1, P2, P3 = (1, 135), (136, 204), (205, 287)  # cortes nas pausas da narração (voz "leve")
AZUL, OURO = (0.10, 0.55, 1.0), (1.0, 0.62, 0.18)
rnd = random.Random(21)


# ---------- ferramentas ----------
def ligar(obj, mat=None, pai=None):
    bpy.context.scene.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if pai:
        obj.parent = pai
    return obj


def novo_material(nome):
    m = bpy.data.materials.new(nome)
    if m.node_tree is None:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    n, l = m.node_tree.nodes, m.node_tree.links
    saida = n.new("ShaderNodeOutputMaterial")
    return m, n, l, saida


def solido(nome, cor, aspereza=0.5, metal=0, relevo=0, escala=20, verniz=0):
    m, n, l, s = novo_material(nome)
    b = n.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*cor, 1)
    b.inputs["Roughness"].default_value = aspereza
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = verniz
    if relevo:
        coord, ruido, bump = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
        ruido.inputs["Scale"].default_value = escala
        ruido.inputs["Detail"].default_value = 6
        bump.inputs["Strength"].default_value = relevo
        l.new(coord.outputs["Object"], ruido.inputs["Vector"])
        l.new(ruido.outputs["Fac"], bump.inputs["Height"])
        l.new(bump.outputs["Normal"], b.inputs["Normal"])
    l.new(b.outputs[0], s.inputs[0])
    return m


def vidro(nome, cor=(0.75, 0.9, 1), reflexo=1.0, ior=1.45):
    """Vidro leve: transparente de frente, espelhado de lado. Desenha igual no EEVEE e no Cycles."""
    m, n, l, s = novo_material(nome)
    t, g, f, mix, mul = (n.new(x) for x in ("ShaderNodeBsdfTransparent", "ShaderNodeBsdfGlossy", "ShaderNodeFresnel",
                                            "ShaderNodeMixShader", "ShaderNodeMath"))
    t.inputs[0].default_value = (*[0.93 + 0.07 * c for c in cor], 1)
    g.inputs["Color"].default_value = (*cor, 1)
    g.inputs["Roughness"].default_value = 0.04
    f.inputs[0].default_value = ior
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = reflexo
    l.new(f.outputs[0], mul.inputs[0])
    l.new(mul.outputs[0], mix.inputs[0])
    l.new(t.outputs[0], mix.inputs[1])
    l.new(g.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], s.inputs[0])
    return m


def faixa_de_bits():
    """Uma tira com os 24 bits: cada 1 é um pulso com o brilho subindo e descendo suave, como o de um laser."""
    por_bit = 32
    larg = len(BITS) * por_bit
    img = bpy.data.images.new("bits", larg, 1, float_buffer=True)
    px = []
    for i in range(larg):
        v = 0.0
        for k in range(-1, len(BITS) + 1):
            if BITS[k % len(BITS)] == "1":
                v += math.exp(-(((i + 0.5) / por_bit - k - 0.5) / 0.23) ** 2)
        px += [v, v, v, 1]
    img.pixels = px
    img.pack()
    return img


def luz_de_bits(nome, img, cor, forca, por_bit, velocidade, quadros, fundo=0.0, halo=0):
    """Luz que corre no eixo X. por_bit: tamanho de um bit; velocidade: bits por segundo; halo > 0: névoa em volta."""
    m, n, l, s = novo_material(nome)
    geo, sep, div, sub, comb, tex, soma, vezes, em = (n.new(x) for x in (
        "ShaderNodeNewGeometry", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeCombineXYZ",
        "ShaderNodeTexImage", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeEmission"))
    tex.image, tex.extension, tex.interpolation = img, "REPEAT", "Linear"
    div.operation, sub.operation, soma.operation, vezes.operation = "DIVIDE", "SUBTRACT", "ADD", "MULTIPLY"
    div.inputs[1].default_value = por_bit * len(BITS)
    comb.inputs[1].default_value = 0.5
    l.new(geo.outputs["Position"], sep.inputs[0])
    l.new(sep.outputs[0], div.inputs[0])
    l.new(div.outputs[0], sub.inputs[0])
    l.new(sub.outputs[0], comb.inputs[0])
    l.new(comb.outputs[0], tex.inputs[0])
    for q in quadros:
        sub.inputs[1].default_value = (q - quadros[0]) / FPS * velocidade / len(BITS)
        sub.inputs[1].keyframe_insert("default_value", frame=q)
    l.new(tex.outputs[0], soma.inputs[0])
    soma.inputs[1].default_value = fundo
    l.new(soma.outputs[0], vezes.inputs[0])
    vezes.inputs[1].default_value = forca
    em.inputs[0].default_value = (*cor, 1)
    if not halo:
        l.new(vezes.outputs[0], em.inputs[1])
        l.new(em.outputs[0], s.inputs[0])
        return m
    camada, inv, pot, junta, transp, add = (n.new(x) for x in (
        "ShaderNodeLayerWeight", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeBsdfTransparent", "ShaderNodeAddShader"))
    camada.inputs[0].default_value = 0.5
    inv.operation, pot.operation, junta.operation = "SUBTRACT", "POWER", "MULTIPLY"
    inv.inputs[0].default_value = 1
    pot.inputs[1].default_value = halo
    l.new(camada.outputs["Facing"], inv.inputs[1])
    l.new(inv.outputs[0], pot.inputs[0])
    l.new(pot.outputs[0], junta.inputs[0])
    l.new(vezes.outputs[0], junta.inputs[1])
    l.new(junta.outputs[0], em.inputs[1])
    l.new(em.outputs[0], add.inputs[0])
    l.new(transp.outputs[0], add.inputs[1])
    l.new(add.outputs[0], s.inputs[0])
    return m


def torno(nome, perfil, mat, lados=64, centro=(0, 0, 0)):
    """Gira um perfil (x, raio) em volta do eixo X: serve para capa, tubo, vidro e núcleo."""
    vs, fs = [], []
    for x, r in perfil:
        vs += [(centro[0] + x, centro[1] + r * math.cos(2 * math.pi * k / lados), centro[2] + r * math.sin(2 * math.pi * k / lados)) for k in range(lados)]
    for a in range(len(perfil) - 1):
        for k in range(lados):
            j = (k + 1) % lados
            fs.append((a * lados + k, (a + 1) * lados + k, (a + 1) * lados + j, a * lados + j))
    malha = bpy.data.meshes.new(nome)
    malha.from_pydata(vs, [], fs)
    malha.shade_smooth()
    malha.set_sharp_from_angle(angle=math.radians(40))
    return ligar(bpy.data.objects.new(nome, malha), mat)


def fios(nome, linhas, raio, mat, resolucao=2, tipo="NURBS"):
    c = bpy.data.curves.new(nome, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = "3D", raio, resolucao, True
    for pts in linhas:
        s = c.splines.new(tipo)
        s.points.add(len(pts) - 1)
        for p, q in zip(s.points, pts):
            p.co = (*q, 1)
        if tipo == "NURBS":
            s.use_endpoint_u, s.order_u, s.resolution_u = True, 4, 8
    return ligar(bpy.data.objects.new(nome, c), mat)


def caixa(nome, centro, tam, mat, quina=0.0):
    x, y, z = (t / 2 for t in tam)
    malha = bpy.data.meshes.new(nome)
    malha.from_pydata([(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], [],
                      [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = ligar(bpy.data.objects.new(nome, malha), mat)
    o.location = centro
    if quina:
        b = o.modifiers.new("quina", "BEVEL")
        b.width, b.segments = quina, 3
    return o


def texto(corpo, pos, tam, mat, rot=(90, 0, 0), espessura=0.0, pai=None):
    c = bpy.data.curves.new(corpo, "FONT")
    letra = Path(bpy.utils.system_resource("DATAFILES", path="fonts") or ".") / "DejaVuSansMono.woff2"
    if letra.exists() and "₿" not in corpo:  # nela o 1 não se confunde com a letra I
        c.font = bpy.data.fonts.load(str(letra), check_existing=True)
    c.body, c.size, c.extrude, c.align_x, c.align_y = corpo, tam, espessura, "CENTER", "CENTER"
    o = ligar(bpy.data.objects.new("texto", c), mat, pai)
    o.location, o.rotation_euler = pos, [math.radians(g) for g in rot]
    return o


def luz(pos, alvo, energia, tam, cor=(1, 1, 1)):
    d = bpy.data.lights.new("luz", "AREA")
    d.energy, d.size, d.color = energia, tam, cor
    o = ligar(bpy.data.objects.new("luz", d))
    o.visible_camera = False
    o.location = pos
    o.rotation_euler = (Vector(alvo) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    return o


def suave(t):
    return t * t * t * (t * (6 * t - 15) + 10)


def caminho(cam, quadros, pontos, ritmo=suave):
    """Câmera por pontos (tempo 0 a 1, posição, mira, lente, abertura). Uma chave por quadro; o corte não mistura planos."""
    a, b = quadros
    for q in range(a, b + 1):
        t = ritmo((q - a) / (b - a))
        k = max(i for i in range(len(pontos) - 1) if pontos[i][0] <= t)
        p, r = pontos[k], pontos[k + 1]
        u = (t - p[0]) / (r[0] - p[0])

        def curva(j):  # Catmull-Rom: passa pelos pontos sem quina
            p0, p3 = pontos[max(0, k - 1)][j], pontos[min(len(pontos) - 1, k + 2)][j]
            f = lambda w, x, y, z: 0.5 * (2 * x + (y - w) * u + (2 * w - 5 * x + 4 * y - z) * u * u + (3 * x - w - 3 * y + z) * u ** 3)
            return Vector([f(*v) for v in zip(p0, p[j], r[j], p3)])
        pos, mira = curva(1), curva(2)
        cam.location = pos
        cam.rotation_euler = (mira - pos).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = p[3] + (r[3] - p[3]) * u
        cam.data.dof.focus_distance = (mira - pos).length
        cam.data.dof.aperture_fstop = p[4] * (r[4] / p[4]) ** u
        for alvo, canal in ((cam, "location"), (cam, "rotation_euler"), (cam.data, "lens"),
                            (cam.data, "dof.focus_distance"), (cam.data, "dof.aperture_fstop")):
            alvo.keyframe_insert(canal, frame=q)


def cortar(bloco, quadros):
    """No último quadro de cada plano a animação espera parada até o corte (vale também entre quadros, a 30 FPS)."""
    for camada in bloco.animation_data.action.layers:
        for tira in camada.strips:
            for saco in tira.channelbags:
                for fc in saco.fcurves:
                    for k in fc.keyframe_points:
                        if round(k.co.x) in quadros:
                            k.interpolation = "CONSTANT"


# ---------- plano 1: o cabo aberto na bancada (1 unidade = 1 mm) ----------
def plano_cabo(img, cam, sentido=1, camera=True):
    capa = solido("capa preta", (0.012, 0.012, 0.014), 0.42, relevo=0.12, escala=6)
    aramida = solido("aramida", (0.85, 0.5, 0.06), 0.45)
    bancada = solido("bancada", (0.018, 0.022, 0.03), 0.32, relevo=0.05, escala=3)
    cabelo = solido("cabelo", (0.055, 0.022, 0.01), 0.35, relevo=0.3, escala=90)
    cores = [("azul", (0.02, 0.16, 0.7)), ("laranja", (0.9, 0.23, 0.02)), ("verde", (0.03, 0.45, 0.1)),
             ("marrom", (0.22, 0.08, 0.03)), ("cinza", (0.35, 0.37, 0.4)), ("branca", (0.85, 0.85, 0.82))]
    torno("capa", [(-80, 3.2), (-0.12, 3.2), (0, 3.08), (0, 2.42), (-0.1, 2.35), (-80, 2.35)], capa, 96)
    caixa("mesa", (0, 0, -3.35), (400, 400, 0.3), bancada)
    # fios de aramida: seguram o puxão do cabo; soltos, abrem em leque e caem com o peso
    linhas = []
    for _ in range(420):
        a, r, comp = rnd.uniform(0, 2 * math.pi), rnd.uniform(2.02, 2.3), rnd.uniform(3.5, 8.5)
        abre, torce, pts = rnd.uniform(0.02, 0.2), rnd.uniform(-0.25, 0.25), []
        for i in range(7):
            x = -2 + (comp + 2) * i / 6
            livre = max(0, x)
            raio = r + abre * livre
            pts.append((x, raio * math.cos(a + torce * livre / 6), max(-3.17, raio * math.sin(a + torce * livre / 6) - 0.022 * livre ** 2)))
        linhas.append(pts)
    fios("aramida", linhas, 0.022, aramida, 1)
    vid = vidro("vidro nu")
    pulso = luz_de_bits("pulsos do cabo", img, AZUL, 60, 0.3, 7 * sentido, P1, fundo=0.03)
    fino = luz_de_bits("pulsos do nucleo", img, AZUL, 40, 0.075, 5 * sentido, P1, fundo=0.02)
    halo = luz_de_bits("brilho do nucleo", img, AZUL, 1.6, 0.075, 5 * sentido, P1, halo=3)
    for t, (nome, cor) in enumerate(cores):
        ang = 2 * math.pi * t / 6 + 0.3
        cy, cz = 1.32 * math.cos(ang), 1.32 * math.sin(ang)
        tubo = solido("tubo " + nome, cor, 0.35, verniz=0.4)
        fim = 7.5 + rnd.uniform(-0.6, 0.6)
        torno("tubo " + nome, [(-6, 0.62), (fim - 0.04, 0.62), (fim, 0.58), (fim, 0.44), (fim - 0.05, 0.42), (-6, 0.42)], tubo, 48, (0, cy, cz))
        capas, nus = [], []
        for f in range(6):
            b = 2 * math.pi * f / 6 + t
            y0, z0 = cy + 0.24 * math.cos(b), cz + 0.24 * math.sin(b)
            comp = 15 + rnd.uniform(-2.5, 1.5)
            dy, dz = 0.030 * y0 + rnd.uniform(-0.008, 0.008), 0.020 * z0 + rnd.uniform(-0.006, 0.006)
            ponto = lambda x: (x, y0 + dy * max(0, x - fim) ** 1.5, max(-3.0, z0 + dz * max(0, x - fim) ** 1.5 - 0.004 * max(0, x - fim) ** 2))
            capas.append([ponto(-3 + (comp + 3) * i / 9) for i in range(10)])
            nus.append([ponto(comp - 0.4 + 2.2 * i / 4) for i in range(5)])
        fios("fibras " + nome, capas, 0.125, solido("tinta " + nome, [min(1, c * 1.1 + 0.02) for c in cor], 0.3, verniz=0.6))
        fios("vidros " + nome, nus, 0.0625, vid)
        fios("nucleos " + nome, nus, 0.012, pulso, 1)
    # a fibra principal, reta, no meio: capa azul, vidro nu e o núcleo com a luz dos bits
    torno("fibra principal", [(-6, 0.125), (17.0, 0.125), (17.03, 0.11), (17.03, 0.0625)], solido("tinta principal", (0.03, 0.3, 0.9), 0.28, verniz=0.8), 48)
    torno("vidro principal", [(16.9, 0.0625), (20.5, 0.0625), (20.5, 0.0)], vid, 64)
    torno("nucleo principal", [(16.9, 0.0045), (20.502, 0.0045), (20.502, 0.0)], fino, 24)
    torno("brilho principal", [(16.9, 0.02), (20.5, 0.02)], halo, 32)
    # fio de cabelo de verdade, cruzando por cima do vidro
    fios("cabelo", [[(20.12 + 0.05 * math.sin(i * 1.3), -7 + 1.0 * i, 0.10 - 0.05 * (abs(i - 7) * 0.45) ** 2) for i in range(15)]], 0.035, cabelo, 4)
    luz((4, -12, 14), (6, 0, 0), 5200, 8, (1, 0.93, 0.84))
    luz((10, 16, 8), (8, 0, 0), 5200, 6, (0.45, 0.65, 1))
    luz((30, 5, 5), (18, 0, 0), 900, 4, (0.6, 0.8, 1))
    luz((20.3, -1.2, 2.2), (20, 0, 0), 9, 1.2, (1, 0.92, 0.82))
    for _ in range(26):  # luzes desfocadas ao fundo: outros aparelhos da sala
        cor = rnd.choice([AZUL, OURO, (0.1, 0.9, 0.5)])
        m, n, l, s = novo_material("fundo")
        e = n.new("ShaderNodeEmission")
        e.inputs[0].default_value, e.inputs[1].default_value = (*cor, 1), rnd.uniform(3, 14)
        l.new(e.outputs[0], s.inputs[0])
        torno("ponto", [(-0.3, 0), (0, 0.3), (0.3, 0)], m, 12, (rnd.uniform(-20, 70), rnd.uniform(45, 80), rnd.uniform(-1, 24)))
    if not camera:
        return
    caminho(cam, P1, [
        (0.00, (-7, -15, 7.5), (1.5, 0, 0), 42, 0.35),
        (0.40, (8, -15, 6.0), (9, 0, 0), 42, 0.25),
        (0.78, (19.5, -5.0, 2.0), (18.9, 0, 0.0), 52, 0.2),
        (1.00, (21.25, -1.55, 0.62), (20.2, 0, 0.01), 66, 0.35)], ritmo=lambda t: 1 - (1 - t) ** 1.8)


# ---------- plano 2: dentro do vidro (1 unidade = 10 micrômetros) ----------
def plano_dentro(img, cam):
    o = Vector((0, 1000, 0))
    vel, bit = 3.0, 3.2
    torno("casca", [(-140, 6.25), (200, 6.25)], vidro("casca de vidro", (0.35, 0.6, 1), 0.55), 128, o)
    torno("nucleo", [(-140, 0.45), (200, 0.45)], vidro("nucleo de vidro", (0.6, 0.85, 1), 1.6, 1.5), 64, o)
    torno("luz", [(-140, 0.2), (200, 0.2)], luz_de_bits("pulsos", img, (0.25, 0.68, 1), 16, bit, vel, P2, 0.004), 48, o)
    torno("nevoa", [(-140, 0.95), (200, 0.95)], luz_de_bits("nevoa", img, AZUL, 0.6, bit, vel, P2, halo=3.5), 48, o)
    torno("nevoa 2", [(-140, 2.3), (200, 2.3)], luz_de_bits("nevoa larga", img, (0.05, 0.3, 1), 0.09, bit, vel, P2, halo=3), 48, o)
    for r in (3.1, 4.6):  # o vidro cresce em camadas, como anel de árvore
        torno("camada", [(-140, r), (200, r)], vidro("camada", (0.25, 0.45, 0.9), 0.10), 96, o)
    # números que andam junto com cada pulso
    trem = ligar(bpy.data.objects.new("numeros", None))
    for q in P2:
        trem.location = (vel * bit * (q - P2[0]) / FPS, o.y, 0)
        trem.keyframe_insert("location", frame=q)
    acesa, n, l, s = novo_material("um")
    e = n.new("ShaderNodeEmission")
    e.inputs[0].default_value, e.inputs[1].default_value = (0.7, 0.9, 1, 1), 5
    l.new(e.outputs[0], s.inputs[0])
    apagada, n, l, s = novo_material("zero")
    e = n.new("ShaderNodeEmission")
    e.inputs[0].default_value, e.inputs[1].default_value = (0.28, 0.4, 0.6, 1), 0.35
    l.new(e.outputs[0], s.inputs[0])
    for k in range(-len(BITS), 2 * len(BITS)):
        b = BITS[k % len(BITS)]
        texto(b, ((k + 0.5) * bit, 0, 1.55), 1.15, acesa if b == "1" else apagada, (90, 0, -42), 0.03, trem)
    # impurezas minúsculas no vidro: dão profundidade quando a câmera anda
    po = solido("impureza", (0.5, 0.65, 0.9), 0.3)
    vs, fs = [], []
    for _ in range(900):
        a, r, x, t = rnd.uniform(0, 2 * math.pi), rnd.uniform(1.6, 6), rnd.uniform(-60, 130), rnd.uniform(0.008, 0.028)
        c, i = Vector((o.x + x, o.y + r * math.cos(a), r * math.sin(a))), len(vs)
        vs += [c + Vector(d) * t for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        fs += [(i + p, i + q, i + z) for p, q, z in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5))]
    malha = bpy.data.meshes.new("impurezas")
    malha.from_pydata(vs, [], fs)
    ligar(bpy.data.objects.new("impurezas", malha), po)
    for x in range(-40, 120, 26):
        luz((x, o.y + 16, 14), (x + 4, o.y, 0), 1500, 6, (0.25, 0.45, 1))
        luz((x + 10, o.y - 14, -10), (x + 8, o.y, 0), 500, 5, (0.9, 0.5, 0.25)).visible_glossy = False
    caminho(cam, P2, [
        (0.00, (0, o.y - 5.9, 1.9), (6, o.y, 0.6), 27, 0.9),
        (0.55, (11, o.y - 5.8, 1.5), (17.5, o.y, 0.7), 27, 0.9),
        (1.00, (21, o.y - 5.0, 1.2), (29.5, o.y, 0.6), 24, 0.9)], ritmo=lambda t: t)


# ---------- plano 3: a chegada, luz vira eletricidade (1 unidade = 1 mm) ----------
def plano_chegada(img, cam):
    o = Vector((0, 2000, 0))
    v = lambda x, y, z=0: (o.x + x, o.y + y, o.z + z)
    placa = solido("placa", (0.006, 0.05, 0.035), 0.35, relevo=0.04, escala=8, verniz=0.7)
    ouro = solido("ouro", (1.0, 0.62, 0.22), 0.2, 1)
    prata = solido("solda", (0.75, 0.77, 0.8), 0.25, 1, relevo=0.1, escala=12)
    preto = solido("chip", (0.012, 0.012, 0.014), 0.5, relevo=0.08, escala=40)
    silicio = solido("silicio", (0.06, 0.05, 0.13), 0.12, 0.8)
    ceramica = solido("ceramica", (0.42, 0.27, 0.13), 0.5)
    branco = solido("serigrafia", (0.8, 0.82, 0.8), 0.6)
    caixa("placa", v(10, 0, -0.25), (90, 60, 0.5), placa)
    trilha = luz_de_bits("bits eletricos", img, OURO, 14, 0.8, 11, P3, fundo=0.02)
    pulso = luz_de_bits("pulsos da chegada", img, AZUL, 60, 0.8, 11, P3, fundo=0.02)
    halo = luz_de_bits("brilho da chegada", img, AZUL, 3.5, 0.8, 11, P3, halo=3)
    # a fibra chega num trilho de metal e aponta para o sensor de luz
    caixa("trilho", v(-6.3, 0, 0.35), (9.4, 1.5, 0.7), prata, 0.06)
    torno("capa", [(-30, 0.25), (-4.2, 0.25), (-4.16, 0.22), (-4.16, 0.125)], solido("capa da chegada", (0.03, 0.3, 0.9), 0.28, verniz=0.8), 48, v(0, 0, 0.92))
    torno("vidro", [(-4.3, 0.125), (-0.75, 0.125), (-0.75, 0)], vidro("vidro da chegada"), 48, v(0, 0, 0.92))
    torno("nucleo", [(-4.3, 0.022), (-0.1, 0.022)], pulso, 24, v(0, 0, 0.92))
    torno("brilho", [(-4.3, 0.09), (-0.1, 0.09)], halo, 32, v(0, 0, 0.92))
    caixa("base do sensor", v(0.35, 0, 0.62), (0.7, 1.6, 1.24), ceramica, 0.03)
    caixa("sensor", v(-0.04, 0, 0.92), (0.08, 0.6, 0.55), silicio, 0.01)
    torno("anel do sensor", [(-0.09, 0.13), (-0.11, 0.13), (-0.11, 0.19), (-0.09, 0.19)], ouro, 48, v(0, 0, 0.92))
    # chip aberto, com o silício à mostra e os fios de ouro
    caixa("berco", v(4.2, 0, 0.12), (3.6, 3.6, 0.24), preto, 0.05)
    caixa("silicio", v(4.2, 0, 0.32), (2.0, 2.0, 0.16), silicio, 0.01)
    for _ in range(60):
        a, b = rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8)
        caixa("bloco do chip", v(4.2 + a, b, 0.402), (rnd.uniform(0.05, 0.35), rnd.uniform(0.05, 0.35), 0.006), rnd.choice([ouro, silicio, prata]))
    arcos = []
    for k in range(11):
        d = -0.85 + 0.17 * k
        for lx, ly in ((1, 0), (0, 1), (0, -1)):
            a = (4.2 + lx * 0.93 + (d if ly else 0), ly * 0.93 + (d if lx else 0))
            b = (4.2 + lx * 2.25 + (d * 1.75 if ly else 0), ly * 2.25 + (d * 1.75 if lx else 0))
            arcos.append([v(a[0], a[1], 0.4), v(a[0], a[1], 0.85), v((a[0] * 2 + b[0]) / 3, (a[1] * 2 + b[1]) / 3, 0.98), v((a[0] + 2 * b[0]) / 3, (a[1] + 2 * b[1]) / 3, 0.55), v(b[0], b[1], 0.03)])
            caixa("contato", v(b[0], b[1], 0.02), (0.5 if lx else 0.16, 0.16 if lx else 0.5, 0.05), ouro, 0.01)
    for k in (-0.4, 0, 0.4):
        arcos.append([v(0.5, k, 1.24), v(0.7, k, 1.75), v(1.6, k * 1.2, 1.7), v(2.7, k * 1.6, 0.9), v(3.28, k * 1.8, 0.41)])
    fios("fios de ouro", arcos, 0.018, ouro)
    fios("corrente", [[Vector(p) + Vector((0, 0, 0.001)) for p in arcos[-2]]], 0.026, trilha)
    # trilhas da placa, com os bits agora em eletricidade
    acesas, apagadas = [], []
    for k in range(11):
        y0, y1 = (-0.85 + 0.17 * k) * 1.75, (-0.85 + 0.17 * k) * 4.6
        meio = 8 + 0.35 * (5 - abs(k - 5))
        pts = [v(6.6, y0, 0.012), v(meio - 0.2, y0, 0.012), v(meio, y0, 0.012), v(meio + abs(y1 - y0), y1, 0.012), v(meio + abs(y1 - y0) + 0.2, y1, 0.012), v(50, y1, 0.012)]
        (acesas if k in (2, 4, 5, 8) else apagadas).append(pts)
    fios("trilhas acesas", acesas, 0.05, trilha, tipo="POLY")
    fios("trilhas", apagadas, 0.05, ouro, tipo="POLY")
    for _ in range(46):  # pecinhas da placa, longe do caminho principal
        x, y = rnd.uniform(-14, 34), rnd.choice([-1, 1]) * rnd.uniform(5.6, 16)
        g = rnd.random() < 0.5
        dx, dy = (1.0, 0.5) if g else (0.5, 1.0)
        caixa("peca", v(x, y, 0.27), (dx * 0.96, dy * 0.96, 0.46), rnd.choice([ceramica, preto]), 0.03)
        for s in (-1, 1):
            caixa("ponta", v(x + (s * 0.45 if g else 0), y + (0 if g else s * 0.45), 0.27), (0.25 if g else 0.54, 0.54 if g else 0.25, 0.52), prata, 0.04)
    caixa("processador", v(22, 9.5, 0.6), (8, 6, 1.0), preto, 0.08)
    for k in range(14):
        caixa("perna", v(18.6 + 0.52 * k, 6.2, 0.16), (0.24, 0.9, 0.1), prata, 0.02)
    texto("RX", v(-1.6, -2.4, 0.01), 0.7, branco, (0, 0, 0))
    texto("U7", v(4.2, -3.3, 0.01), 0.6, branco, (0, 0, 0))
    luz(v(-2, -10, 11), v(3, 0), 1100, 6, (1, 0.9, 0.78))
    luz(v(10, 14, 9), v(5, 0), 2000, 6, (0.4, 0.62, 1))
    luz(v(-8, 6, 5), v(0, 0), 120, 3, (0.5, 0.75, 1))
    caminho(cam, P3, [
        (0.00, v(-4.6, -4.6, 2.6), v(-1.4, 0, 0.9), 48, 0.10),
        (0.50, v(0.6, -5.2, 3.0), v(2.4, 0, 0.7), 44, 0.14),
        (1.00, v(5.0, -5.4, 3.0), v(8.2, 0, 0.1), 36, 0.2)])


def brilho_de_lente(cena):
    """Halo de cinema em volta do que é muito claro."""
    arvore = bpy.data.node_groups.new("Cinema", "CompositorNodeTree")
    cena.compositing_node_group = arvore
    arvore.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n, l = arvore.nodes, arvore.links
    entra, brilho, sai = n.new("CompositorNodeRLayers"), n.new("CompositorNodeGlare"), n.new("NodeGroupOutput")
    brilho.inputs["Type"].default_value = "Bloom"
    brilho.inputs["Threshold"].default_value = 1.2
    brilho.inputs["Strength"].default_value = 0.55
    brilho.inputs["Size"].default_value = 0.6
    l.new(entra.outputs["Image"], brilho.inputs["Image"])
    l.new(brilho.outputs["Image"], sai.inputs[0])


def preparar(resolucao, amostras, nome):
    """Arquivo vazio, com mundo escuro, câmera com foco de cinema e o acabamento do estúdio."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    cena = bpy.context.scene
    cena.name = nome
    cena.frame_start, cena.render.fps = 1, FPS
    cena.render.resolution_x, cena.render.resolution_y = resolucao
    cena["amostras"] = amostras
    mundo = bpy.data.worlds.new("Mundo")
    if mundo.node_tree is None:
        mundo.use_nodes = True
    f = next(n for n in mundo.node_tree.nodes if n.type == "BACKGROUND")
    f.inputs[0].default_value, f.inputs[1].default_value = (0.012, 0.022, 0.05, 1), 0.5
    cena.world = mundo
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    ligar(cam)
    cam.data.clip_start, cam.data.clip_end, cam.data.dof.use_dof = 0.002, 600, True
    cena.camera = cam
    cena.cycles.transparent_max_bounces = 24
    cena.cycles.max_bounces = 6
    cena.cycles.sample_clamp_indirect = 4
    cena.render.dither_intensity = 1.5  # evita degraus nos escuros
    cena.render.use_motion_blur = True
    cena.render.motion_blur_shutter = 0.4
    cena.view_settings.look = "AgX - Medium High Contrast"
    brilho_de_lente(cena)
    return cena, cam


def montar(resolucao=(854, 480), amostras=24):
    cena, cam = preparar(resolucao, amostras, "Os bits na fibra")
    cena.frame_end = P3[1]
    img = faixa_de_bits()
    plano_cabo(img, cam)
    plano_dentro(img, cam)
    plano_chegada(img, cam)
    for bloco in (cam, cam.data):
        cortar(bloco, (P1[1], P2[1]))
    cena.frame_set(P1[0])


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="fibra.py")
    p.add_argument("--spec", default=Path(__file__).resolve().parent.parent / "specs" / "fibra.json")
    p.add_argument("--out-blend", required=True)
    a = p.parse_args(argv)
    destino = Path(a.out_blend).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    montar(spec["resolucao"], spec["amostras"])
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(destino))
    print(f"[estudio] cena salva em {destino}", flush=True)


if __name__ == "__main__":
    main()
