"""Os capítulos novos da versão longa. Cada função monta uma cena: (materiais, câmera, (1, último quadro), quadros das frases, fim da fala).

Mesma regra do filme: carta com lacre = pagamento, computador com placa = nó, cofre = bloco.
"""
import math
import random

import bpy
from mathutils import Vector

import fibra as F
from fibra import AZUL, FPS, OURO, caixa, fios, ligar, luz, novo_material, solido, texto, torno
from filme import CORTES, VERDE, VERMELHO, aceso, cair, camera, carta, cilindro, cofre, elo, forca, juntar, luzes_ao_longe, mover, vazio

NADA, TUDO = (0.001,) * 3, (1,) * 3
s_ = lambda seg: round(seg * FPS)


def aparecer(o, a, q, em=6, tam=1.0):
    """Some até o quadro q e cresce em poucos quadros."""
    q = max(a + 1, q)
    mover(o, "scale", [(a, NADA), (q, NADA), (q + em, (tam * 1.12,) * 3), (q + em + 4, (tam,) * 3)])


def copia(o, pos, rot=(0, 0, 0)):
    """Copia um grupo sem duplicar as malhas: a cena fica leve."""
    novo = o.copy()
    ligar(novo)
    novo.parent, novo.location, novo.rotation_euler = None, pos, rot
    for f in o.children:
        c = copia(f, f.location, f.rotation_euler)
        c.parent = novo
    return novo


def palco(m, larg=200, fundo=9, mat="madeira"):
    caixa("palco", (0, 0, -0.25), (larg, 40, 0.5), m[mat])
    caixa("fundo do palco", (0, fundo, 10), (larg, 0.4, 60), m["fosco"])


def bola(nome, r, mat, pos=(0, 0, 0), estica=1.0):
    o = torno(nome, [(-r * estica * math.cos(t), r * math.sin(t)) for t in [math.pi * i / 16 for i in range(17)]], mat, 28)
    o.location = pos  # o centro fica na bola: girar não a leva para longe
    return o


# ---------- a chave assina e fica ----------
def cena_chave(m, cam, q, fala, fim):
    a, b = q
    palco(m)
    c = carta(m, 1.0)
    lacre = [o for o in c.children if o.name.startswith(("lacre", "Texto", "texto"))]
    bate = fala[2] + s_(0.5)
    c.location, c.rotation_euler = (0, -1.2, 0.06), (math.radians(-90), 0, 0.12)
    for o in lacre:
        o.scale = NADA
        mover(o, "scale", [(a, NADA), (bate, NADA), (bate + 1, TUDO)], False)
    derretida = cilindro("cera mole", (0, -0.08, -0.08), 0.27, 0.05, m["cera"], "y", 40, 0.02)
    juntar(c, derretida)
    mover(derretida, "scale", [(a, NADA), (fala[1], NADA), (fala[1] + 24, TUDO)])
    # a chave: cabeça redonda, haste e dentes; a cabeça é o sinete
    k = vazio()
    aro = torno("cabeca", [(-0.07, 0.24), (0.07, 0.24), (0.1, 0.3), (0.1, 0.46), (0.07, 0.52), (-0.07, 0.52), (-0.1, 0.46), (-0.1, 0.3), (-0.07, 0.24)], m["latao"], 64)
    juntar(k, cilindro("sinete", (0, 0, 0), 0.29, 0.16, m["latao"], "z", 48, 0.02), cilindro("anel", (0, 0, 0.2), 0.2, 0.12, m["latao"], "z", 40, 0.03),
           cilindro("haste", (0, 0, 1.1), 0.085, 1.8, m["latao"], "z", 32, 0.02), cilindro("gola", (0, 0, 0.5), 0.14, 0.1, m["latao"], "z", 32, 0.03))
    for z, l in ((1.45, 0.34), (1.66, 0.24), (1.87, 0.38)):
        juntar(k, caixa("dente", (0.08 + l / 2, 0, z), (l, 0.1, 0.13), m["latao"], 0.02))
    aro.location, aro.rotation_euler = (0, 0, 2.45), (0, 0, math.pi / 2)
    juntar(k, aro)
    alvo = (0.01, -1.27, 0.2)
    alto, porta_, guarda = (0.4, -1.9, 2.6), (3.15, -2.6, 1.25), (3.1, 0.92, 0.85)
    mover(k, "location", [(a, (1.5, -2, 6)), (fala[1], (1.5, -2, 6)), (fala[1] + 26, alto), (bate - 10, alto), (bate, alvo), (bate + 10, alvo), (bate + 26, alto), (fala[3], alto), (fala[3] + 16, porta_), (fala[3] + 30, guarda)])
    mover(k, "rotation_euler", [(a, (0.3, 0.2, -3)), (fala[1], (0.3, 0.2, -3)), (bate - 10, (0.25, 0.1, 0.4)), (bate, (0, 0, 0)), (bate + 10, (0, 0, 0)), (fala[3], (0.2, 0.1, 0.5)), (fala[3] + 16, (math.pi / 2, 0, 0))])
    mover(k, "scale", [(a, TUDO), (fala[3], TUDO), (fala[3] + 16, (0.56,) * 3)])
    g, porta, volante = cofre(m, "aco", "só sua")
    g.location = (3.1, 0.2, 1.02)
    fecha = fala[3] + 46
    aberta = (0, 0, math.radians(-112))
    mover(porta, "rotation_euler", [(a, aberta), (fala[3] + 31, aberta), (fecha, (0, 0, 0))])
    mover(volante, "rotation_euler", [(a, (0, 0, 0)), (fecha, (0, 0, 0)), (fecha + 16, (0, 5, 0))])
    vai = fala[4]
    mover(c, "location", [(a, c.location), (vai, (0, -1.2, 0.06)), (vai + 12, (-0.4, -2.6, 1.6)), (b, (-2.2, -9.5, 2.9))])
    mover(c, "rotation_euler", [(a, (math.radians(-90), 0, 0.12)), (vai, (math.radians(-90), 0, 0.12)), (vai + 14, (-0.2, 0.1, 0)), (b, (0.05, 0.2, -0.5))])
    brilho = aceso("brilho do lacre", OURO, 0)
    forca(brilho, [(a, 0), (bate + 9, 0), (bate + 14, 12), (bate + 40, 3), (b, 3)])
    halo = torno("halo", [(0, 0.34), (0, 0.375)], brilho, 48)
    halo.rotation_euler, halo.location = (0, 0, math.pi / 2), (0, -0.09, -0.08)
    juntar(c, halo)
    mover(halo, "scale", [(a, NADA), (bate + 9, NADA), (bate + 14, TUDO)])
    luzes_ao_longe(Vector((0, 0, 0)), 26, (-9, 9), (7.5, 8.4), (1.5, 7), tam=0.07)
    luz((-5, -7, 7), (0, -1, 0), 900, 3, (1, 0.8, 0.55))
    luz((6, -5, 6), (3, 0, 1), 650, 3, (1, 0.86, 0.7))
    luz((0, 6, 6), (0, 0, 0), 700, 4, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-1.6, -5.4, 3.0), (0, -1.1, 0), 36, 1.4), (p(fala[1] + 20), (-0.9, -4.6, 2.2), (0, -1.2, 0.5), 38, 1.4), (p(bate), (-0.6, -3.7, 1.25), (0, -1.2, 0.15), 42, 1.4),
                    (p(fala[3]), (0.6, -4.8, 1.9), (0.6, -0.8, 0.6), 34, 1.4), (p(fecha), (1.4, -5.4, 1.9), (2.2, -0.3, 0.9), 34, 1.6), (1, (-1.6, -11.8, 2.9), (0.3, -1, 1.5), 32, 2.4)])


# ---------- pelo fundo do mar ----------
def agua(nome, cor, asp=0.7, perto=14.0, fundo=(0.004, 0.045, 0.085)):
    """Material comum que some no azul com a distância, como debaixo d'água. Bem mais leve que névoa de verdade."""
    m, n, l, s = novo_material(nome)
    b, e, d, conta, mix, r = (n.new(x) for x in ("ShaderNodeBsdfPrincipled", "ShaderNodeEmission", "ShaderNodeCameraData", "ShaderNodeMapRange", "ShaderNodeMixShader", "ShaderNodeTexNoise"))
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*cor, 1), asp
    e.inputs[0].default_value, e.inputs[1].default_value = (*fundo, 1), 1
    conta.inputs["From Min"].default_value, conta.inputs["From Max"].default_value = 1, perto * 2.6
    conta.interpolation_type = "SMOOTHSTEP"
    r.inputs["Scale"].default_value, r.inputs["Detail"].default_value = 3, 6
    rel = n.new("ShaderNodeBump")
    rel.inputs["Strength"].default_value = 0.35
    l.new(r.outputs[0], rel.inputs["Height"])
    l.new(rel.outputs[0], b.inputs["Normal"])
    l.new(d.outputs["View Distance"], conta.inputs["Value"])
    l.new(conta.outputs["Result"], mix.inputs[0])
    l.new(b.outputs[0], mix.inputs[1])
    l.new(e.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], s.inputs[0])
    return m


def cena_mar(m, cam, q, fala, fim):
    a, b = q
    rnd = random.Random(77)
    fundo = (0.004, 0.045, 0.085)
    mundo = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == "BACKGROUND")
    mundo.inputs[0].default_value, mundo.inputs[1].default_value = (*fundo, 1), 1.0
    alt = lambda x, y: 0.5 * math.sin(x * 0.21 + y * 0.13) + 0.35 * math.sin(x * 0.47 - y * 0.36 + 1) + 0.9 * (1 - math.exp(-(y / 9) ** 2)) + 0.05 * math.sin(3 * x + 2 * y)
    linha = lambda x: 1.1 * math.sin(x / 9) + 0.5 * math.sin(x / 4.1 + 1)
    # areia
    vs, fs, nx, ny = [], [], 240, 80
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = -20 + 160 * i / nx, -26 + 52 * j / ny
            vs.append((x, y, alt(x, y)))
    for i in range(nx):
        for j in range(ny):
            k = i * (ny + 1) + j
            fs.append((k, k + ny + 1, k + ny + 2, k + 1))
    me = bpy.data.meshes.new("areia")
    me.from_pydata(vs, [], fs)
    me.shade_smooth()
    ligar(bpy.data.objects.new("areia", me), agua("areia", (0.3, 0.25, 0.16)))
    # o cabo, meio enterrado, com a luz correndo por dentro
    R = 0.2
    cabo = [(x, linha(x), alt(x, linha(x)) + R * 0.7) for x in [-20 + 0.8 * k for k in range(200)]]
    fios("cabo", [cabo], R, agua("borracha", (0.02, 0.022, 0.025), 0.35), 5)
    pulso = aceso("bit no cabo", (0.35, 0.75, 1), 22)
    halo = aceso("rastro", (0.1, 0.45, 1), 5)
    vel = 15.0
    fala_bits = [k for k, x in enumerate(F.BITS * 2) if x == "1"][:16]
    for k in fala_bits:  # um anel de luz por bit aceso
        g, antes, saltos = vazio(), -99, set()
        juntar(g, torno("anel de luz", [(-0.13, R + 0.012), (0.13, R + 0.012)], pulso, 32), torno("rastro", [(-0.9, R + 0.006), (-0.13, R + 0.006)], halo, 32))
        for f in range(a, b + 1, 2):
            x = -14 + (6.0 * k * 0.55 + vel * (f - a) / FPS) % 140
            if x < antes:  # deu a volta: o anel recomeça lá atrás sem riscar a tela
                saltos.add(f - 2)
            antes = x
            p0, p1 = Vector((x, linha(x), alt(x, linha(x)))), Vector((x + 0.2, linha(x + 0.2), alt(x + 0.2, linha(x + 0.2))))
            g.location = p0 + Vector((0, 0, R * 0.7))
            d = (p1 - p0).normalized()
            g.rotation_euler = (0, -math.asin(d.z), math.atan2(d.y, d.x))
            g.keyframe_insert("location", frame=f)
            g.keyframe_insert("rotation_euler", frame=f)
        F.cortar(g, saltos)
    # pedras, corais e estrelas
    pedra, coral = agua("pedra", (0.09, 0.09, 0.1)), [agua("coral 1", (0.5, 0.12, 0.08)), agua("coral 2", (0.45, 0.3, 0.06)), agua("coral 3", (0.25, 0.08, 0.3))]
    for _ in range(110):
        x, y = rnd.uniform(-10, 130), rnd.choice([-1, 1]) * rnd.uniform(1.6, 20)
        y += linha(x)
        r = rnd.uniform(0.12, 0.9) * (0.5 + abs(y) / 14)
        o = bola("pedra", r, pedra, (x, y, alt(x, y) + r * 0.2), rnd.uniform(0.8, 1.6))
        o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 3))
    for _ in range(46):
        x, y = rnd.uniform(-6, 125), rnd.choice([-1, 1]) * rnd.uniform(1.0, 7)
        y += linha(x)
        base, ramos = Vector((x, y, alt(x, y) - 0.05)), []
        for _k in range(9):
            ang, h = rnd.uniform(0, 6.28), rnd.uniform(0.4, 1.3)
            d = Vector((math.cos(ang), math.sin(ang), 0)) * h * 0.45
            ramos.append([base, base + d * 0.4 + Vector((0, 0, h * 0.5)), base + d + Vector((0, 0, h))])
        fios("coral", ramos, 0.045, rnd.choice(coral), 2)
    # cardume: cada peixe segue o grupo e bate o rabo
    pele = [agua("peixe 1", (0.5, 0.55, 0.6), 0.25), agua("peixe 2", (0.75, 0.42, 0.08), 0.3)]

    def malha_peixe():
        vs, fs, n = [], [], 10
        for i in range(13):
            u = i / 12
            h, w = 0.17 * math.sin(math.pi * u ** 0.7) + 0.012, 0.07 * math.sin(math.pi * u ** 0.6) + 0.008
            for k in range(n):
                t = 2 * math.pi * k / n
                vs.append((0.5 - u, w * math.cos(t), h * math.sin(t)))
        for i in range(12):
            for k in range(n):
                fs.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
        base = len(vs)
        vs += [(-0.45, 0, 0), (-0.78, 0, 0.22), (-0.68, 0, 0), (-0.78, 0, -0.22), (0.1, 0, 0.14), (-0.2, 0, 0.3), (-0.25, 0, 0.1)]
        fs += [(base, base + 1, base + 2), (base, base + 2, base + 3), (base + 4, base + 5, base + 6)]
        me = bpy.data.meshes.new("peixe")
        me.from_pydata(vs, [], fs)
        me.shade_smooth()
        return me
    malhas = [malha_peixe(), malha_peixe()]
    for i, me in enumerate(malhas):
        me.materials.append(pele[i])
    cx = lambda f: 2 + (118 * (f - a) / (b - a)) * 0.62  # a câmera anda nesse x
    for cardume, (n, dy, dz, adianta, tipo) in enumerate(((46, 4.5, 3.6, 13, 0), (30, -5, 2.4, 20, 1), (40, 2, 6.0, 26, 0))):
        for _ in range(n):
            o = ligar(bpy.data.objects.new("peixe", malhas[tipo]))
            o.scale = (rnd.uniform(0.7, 1.15),) * 3
            dx, ey, ez, fase = rnd.gauss(0, 2.2), rnd.gauss(0, 1.1), rnd.gauss(0, 0.7), rnd.uniform(0, 6.28)
            for f in range(a, b + 1, 3):
                t = (f - a) / FPS
                x = cx(f) + adianta + dx + 3 * math.sin(t * 0.35 + cardume)
                y = dy * math.cos(t * 0.28 + cardume) + ey + 0.3 * math.sin(t + fase)
                o.location = (x, y, max(alt(x, y) + 0.6, dz + ez + 0.25 * math.sin(t * 1.3 + fase)))
                o.rotation_euler = (0, 0, 0.32 * math.sin(t * 9 + fase) - 0.25 * math.sin(t * 0.28 + cardume))
                o.keyframe_insert("location", frame=f)
                o.keyframe_insert("rotation_euler", frame=f)
    # neve marinha: pontinhos claros parados na água
    po = aceso("neve marinha", (0.35, 0.6, 0.7), 0.5)
    vs, fs = [], []
    for _ in range(1500):
        c, r, k = Vector((rnd.uniform(-8, 120), rnd.uniform(-9, 9), rnd.uniform(0.4, 9))), rnd.uniform(0.006, 0.018), len(vs)
        vs += [c + Vector(d) * r for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        fs += [(k + i, k + j, k + z) for i in (0, 1) for j in (2, 3) for z in (4, 5)]
    me = bpy.data.meshes.new("neve")
    me.from_pydata(vs, [], fs)
    ligar(bpy.data.objects.new("neve", me), po)
    for x in range(-10, 130, 18):
        luz((x, rnd.uniform(-5, 5), 15), (x + 3, 0, 0), 2600, 5, (0.25, 0.7, 1))
    pts = []
    for i in range(13):
        t = i / 12
        x = cx(a + t * (b - a))
        if i < 4:  # começa alto, vê o fundo inteiro, e desce até o cabo
            u = i / 3
            pos = (x - 2, linha(x) - 5.5 + 4.6 * u, alt(x, linha(x)) + 5.6 - 4.6 * u)
        else:
            pos = (x, linha(x) - 0.75 - 0.35 * math.sin(i), alt(x, linha(x)) + 0.85 + 0.5 * (math.sin(i * 0.8) + 1) / 2)
        xa = x + 7
        pts.append((t, pos, (xa, linha(xa), alt(xa, linha(xa)) + 0.5 + (1.0 if i > 8 else 0)), 24, 4))
    camera(cam, q, pts)


# ---------- gastar duas vezes ----------
def no_de_mesa(m, x, a, b):
    """O computador do nó, visto antes, agora com uma cancela na entrada."""
    caixa("computador", (x, 1.4, 2.6), (6.4, 5, 5.2), m["fosco"], 0.25)
    for k in range(9):
        caixa("respiro", (x - 2.4 + 0.6 * k, -1.13, 4.45), (0.28, 0.06, 0.7), m["preto"], 0.02)
    caixa("placa de latao", (x - 1.7, -1.15, 3.35), (1.9, 0.1, 0.7), m["latao"], 0.04)
    texto("NÓ", (x - 1.7, -1.22, 3.35), 0.55, m["gravado"], espessura=0.02)
    caixa("vao", (x, -1.12, 1.35), (2.7, 0.1, 2.1), m["preto"], 0.03)


def cena_duplo(m, cam, q, fala, fim):
    a, b = q
    rnd = random.Random(8)
    palco(m, mat="madeira clara")
    X = 3.4
    no_de_mesa(m, X, a, b)
    dentro = aceso("luz do no", OURO, 1.2)
    caixa("luz de dentro", (X, -1.18, 1.35), (2.3, 0.04, 1.75), dentro)
    # semáforo e cancela, como em estacionamento
    verde, verm = aceso("verde", VERDE, 0.2), aceso("vermelho", VERMELHO, 0.2)
    passa, barra = fala[4] + s_(0.3), fala[5] + s_(0.55)
    forca(verde, [(a, 0.15), (passa - 1, 0.15), (passa, 14), (barra - 12, 14), (barra - 11, 0.15), (b, 0.15)])
    forca(verm, [(a, 6), (passa - 1, 6), (passa, 0.15), (barra - 12, 0.15), (barra - 11, 6)] + [(f, 22 if ((f - barra) // 6) % 2 == 0 else 3) for f in range(barra, b + 1, 6)])
    caixa("poste", (X + 2.0, -1.9, 1.5), (0.22, 0.22, 3.0), m["ferro"], 0.03)
    caixa("caixa do semaforo", (X + 2.0, -1.95, 3.35), (0.6, 0.4, 1.15), m["preto"], 0.06)
    cilindro("luz verde", (X + 2.0, -2.18, 3.08), 0.19, 0.06, verde, "y", 32)
    cilindro("luz vermelha", (X + 2.0, -2.18, 3.62), 0.19, 0.06, verm, "y", 32)
    cancela = vazio((X + 1.8, -2.1, 1.25))
    branco, verm_t = m["branco"], m["cera2"]
    for k in range(9):
        juntar(cancela, caixa("faixa", (-0.25 - 0.42 * k, 0, 0), (0.42, 0.1, 0.2), verm_t if k % 2 else branco))
    sobe, desce = (0, math.radians(78), 0), (0, 0, 0)
    mover(cancela, "rotation_euler", [(a, desce), (passa, desce), (passa + 10, sobe), (barra - 14, sobe), (barra - 7, desce), (b, desce)])
    # a mesma carta, e as cópias que o computador faria sem esforço
    um = carta(m, 0.95)
    para = (-1.0, -3.0, 1.1)
    mover(um, "location", [(a, (-6, -3.4, 1.1)), (a + 30, para), (passa + 2, para), (passa + 34, (X, -2.0, 1.35)), (passa + 44, (X, 0.6, 1.35))])
    mover(um, "scale", [(a, (0.95,) * 3), (passa + 26, (0.95,) * 3), (passa + 44, (0.6,) * 3)])
    dois = carta(m, 0.95)
    nasce = fala[2] + s_(1.1)
    espera = (-3.6, -3.0, 1.1)
    mover(dois, "scale", [(a, NADA), (nasce, NADA), (nasce + 1, (0.95,) * 3)], False)
    mover(dois, "location", [(a, para), (nasce, para), (nasce + 14, espera), (barra - 26, espera), (barra, (X - 0.2, -2.75, 1.25)), (barra + 9, (0.3, -3.3, 1.2)), (b, (-0.4, -3.4, 1.15))])
    mover(dois, "rotation_euler", [(a, (0, 0, 0)), (barra, (0, 0, 0)), (barra + 9, (0.1, 0.35, 0.3)), (b, (0.05, 0.28, 0.2))])
    for k in range(9):  # copiar é fácil: um leque de cópias aparece e se desfaz
        c = carta(m, 0.8)
        ang = math.radians(-70 + 17.5 * k)
        fim_ = (para[0] + 3.4 * math.sin(ang), -2.6 + 0.12 * k, 1.1 + 2.9 * math.cos(ang))
        mover(c, "location", [(a, para), (nasce + 3 * k // 2, para), (nasce + 16 + 3 * k // 2, fim_), (fala[3] - 6, fim_), (fala[3] + 10, para)])
        mover(c, "rotation_euler", [(a, (0, 0, 0)), (nasce + 16, (0, ang * 0.6, 0)), (fala[3] - 6, (0, ang * 0.6, 0)), (fala[3] + 10, (0, 0, 0))])
        mover(c, "scale", [(a, NADA), (nasce + 2, NADA), (nasce + 14, (0.8,) * 3), (fala[3] - 6, (0.8,) * 3), (fala[3] + 10, NADA)])
    # o livro de contas: a linha do pagamento é riscada quando o primeiro entra
    livro = vazio((-3.1, 1.6, 3.4))
    livro.rotation_euler = (math.radians(-12), 0, 0.12)
    juntar(livro, caixa("folha", (0, 0, 0), (4.6, 0.12, 3.4), m["papel"], 0.03), texto("LIVRO DE CONTAS", (0, -0.075, 1.25), 0.36, m["gravado"]))
    for i, (n, v) in enumerate((("Ana", "0,013"), ("Você", "0,050"), ("Rui", "1,040"))):
        juntar(livro, texto(n, (-1.2, -0.075, 0.5 - 0.75 * i), 0.42, m["gravado"]), texto(v, (1.1, -0.075, 0.5 - 0.75 * i), 0.42, m["gravado"]), caixa("pauta", (0, -0.066, 0.18 - 0.75 * i), (4.0, 0.01, 0.02), m["gravado"]))
    risco = vazio((-1.9, -0.09, -0.25), livro)
    juntar(risco, caixa("risco", (1.9, 0, 0), (3.8, 0.02, 0.07), m["cera"]))
    gasto = texto("GASTO", (0.1, -0.1, -0.25), 0.55, m["cera"], (90, -12, 0))
    juntar(livro, gasto)
    mover(risco, "scale", [(a, (0.001, 1, 1)), (passa + 40, (0.001, 1, 1)), (passa + 50, TUDO)])
    mover(gasto, "scale", [(a, NADA), (passa + 52, NADA), (passa + 54, (1.5,) * 3), (passa + 58, TUDO)])
    aparecer(livro, a, fala[3] - 2)
    selo = vazio(pai=dois)
    selo.location = (0.0, -0.16, -0.46)
    juntar(selo, texto("CÓPIA", (0, 0, 0), 0.62, aceso("copia", VERMELHO, 2.5), (90, -14, 0), 0.01))
    mover(selo, "scale", [(a, NADA), (barra + 4, NADA), (barra + 6, (1.7,) * 3), (barra + 10, TUDO)])
    luz((-6, -9, 9), (0, 0, 1), 1500, 4, (1, 0.8, 0.55))
    luz((8, -8, 7), (X, 0, 1), 1100, 4, (1, 0.86, 0.7))
    luz((0, 7, 9), (0, 0, 2), 900, 5, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-5.0, -9.5, 2.4), (-1.6, -2, 1.3), 34, 1.6), (p(nasce), (-1.6, -11.0, 2.6), (-1.0, -2, 2.0), 30, 2), (p(fala[3] + 6), (-1.2, -11.2, 3.2), (-1.0, 0, 2.6), 32, 2),
                    (p(passa + 10), (0.6, -10.4, 2.7), (1.0, -1, 2.0), 32, 2), (p(barra), (1.5, -9.4, 2.0), (1.8, -1.5, 1.7), 34, 2), (1, (0.4, -8.2, 1.9), (0.9, -2, 1.6), 34, 2)])


# ---------- a sala de espera ----------
def cena_espera(m, cam, q, fala, fim):
    a, b = q
    rnd = random.Random(15)
    caixa("piso", (0, 14, -0.2), (90, 90, 0.4), m["chao"])
    caixa("parede do fundo", (0, 31, 8), (90, 0.5, 40), solido("parede da estacao", (0.05, 0.06, 0.085), 0.7, relevo=0.06, escala=3))
    # painel de partidas
    caixa("painel", (0, 29.6, 9.6), (22, 0.8, 5.4), m["preto"], 0.15)
    ambar = aceso("letras do painel", (1, 0.55, 0.12), 2.4)
    texto("PRÓXIMO BLOCO", (-3.6, 29.1, 10.9), 1.5, ambar)
    texto("PORTÃO 1", (7.6, 29.1, 10.9), 1.1, ambar)
    texto("EMBARQUE: MAIOR TAXA PRIMEIRO", (0, 29.1, 8.4), 1.05, aceso("letras frias", (0.6, 0.8, 1), 1.5))
    # o cofre aberto no fim do corredor é o próximo bloco
    g, porta, volante = cofre(m, "azulado", "próximo")
    g.location, g.scale = (0, 26.5, 3.05), (3,) * 3
    porta.rotation_euler = (0, 0, math.radians(-115))
    brilho = aceso("dentro do bloco", OURO, 5)
    juntar(g, caixa("brilho", (0, 0.85, 0), (1.6, 0.03, 1.6), brilho))
    # as cartas esperam em fila, cada uma com a sua taxa em moedas
    molde, moeda = carta(m, 0.62), cilindro("moeda", (0, 0, 0), 0.16, 0.05, solido("moeda da taxa", (1, 0.6, 0.12), 0.2, 1), "z", 28, 0.01)
    molde.location = moeda.location = (0, -60, 0)
    cai, embarca = fala[2], fala[3] + s_(0.4)
    gente = []
    for j in range(13):
        for i in range(-7, 8):
            if i == 0:
                continue
            taxa = rnd.choices((1, 2, 3, 5, 9), (30, 26, 18, 10, 5))[0]
            gente.append((i * 1.75 + rnd.uniform(-0.12, 0.12), 1 + j * 1.75, taxa))
    gente = [(-1.75, 4.5, 9) if abs(x + 1.75) < 0.3 and abs(y - 4.5) < 0.1 else (1.75, 2.75, 1) if abs(x - 1.75) < 0.3 and abs(y - 2.75) < 0.1 else (x, y, t) for x, y, t in gente]
    ordem = sorted((p for p in gente if p[2] == 9), key=lambda p: -p[1])[:12]
    for x, y, taxa in gente:
        c = copia(molde, (x, y, 0.5), (0, 0, rnd.uniform(-0.12, 0.12)))
        c.scale = molde.scale
        pilha = [copia(moeda, (x + 0.42, y - 0.42, 0.03 + 0.055 * k), moeda.rotation_euler) for k in range(taxa)]
        perto = y < 9 and abs(x) < 6
        for k, mo in enumerate(pilha):
            if perto:  # as moedas caem uma a uma, de verdade
                pouso = mo.location.copy()
                q0 = cai + 2 * k + rnd.randrange(8)
                mover(mo, "scale", [(a, NADA), (q0, NADA), (q0 + 1, TUDO)], False)
                cair(mo, q0, (pouso.x, pouso.y, 1.8 + 0.1 * k), pouso.z, 0.9, 0.25)
        if (x, y, taxa) in ordem:
            q0 = embarca + 9 * ordem.index((x, y, taxa))
            for o in (c, *pilha):
                p0 = o.location.copy()
                d = p0 - Vector((x, y, 0))
                mover(o, "location", [(q0, p0), (q0 + 12, (x * 0.3 + d.x, y + 1 + d.y, 1.6 + d.z)), (q0 + 44, (d.x * 0.5, 26.0, 2.6 + d.z))])
        elif perto:
            for f in range(a, b + 1, 6):  # quem espera balança um pouco
                c.rotation_euler = (0, 0.03 * math.sin(f / 9 + x * 3), c.rotation_euler.z)
                c.keyframe_insert("rotation_euler", frame=f)
    for x in range(-14, 15, 7):
        for y in (4, 15, 26):
            luz((x, y, 13), (x, y, 0), 330, 2.5, (1, 0.85, 0.65))
    luz((0, 23, 5), (0, 27, 3), 260, 2, OURO)
    luz((-20, -6, 10), (0, 8, 0), 1500, 6, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (0.2, -5.5, 1.1), (0, 10, 2.6), 24, 3), (p(fala[1]), (0.4, -2.6, 2.2), (0, 14, 3.2), 24, 3), (p(fala[2]), (0.3, -0.6, 1.35), (-1.2, 4.2, 0.5), 28, 2),
                    (p(fala[3]), (0.2, 0.8, 1.2), (-1.4, 4.5, 0.6), 28, 2), (1, (0, 9.5, 3.0), (0, 26, 3.4), 24, 4)])


# ---------- dez minutos ----------
def cena_dez(m, cam, q, fala, fim):
    a, b = q
    rnd = random.Random(10)
    palco(m, fundo=14)
    # ampulheta com areia de ouro
    y0 = 0.0
    vid = F.vidro("vidro da ampulheta", (0.85, 0.93, 1), 0.7)
    perfil = [(0.42 + z, r) for z, r in ((0.0, 1.0), (0.25, 1.12), (0.7, 1.1), (1.15, 0.72), (1.42, 0.2), (1.5, 0.1), (1.58, 0.2), (1.85, 0.72), (2.3, 1.1), (2.75, 1.12), (3.0, 1.0))]
    v = torno("bulbo", perfil, vid, 64)
    v.rotation_euler, v.location = (0, -math.pi / 2, 0), (0, y0, 0)
    for z in (0.2, 3.65):
        cilindro("tampa", (0, y0, z), 1.45, 0.4, m["madeira"], "z", 64, 0.08)
    for k in range(3):
        t = 2 * math.pi * k / 3 + 0.5
        cilindro("coluna", (1.28 * math.cos(t), y0 + 1.28 * math.sin(t), 1.92), 0.07, 3.2, m["latao"], "z", 20)
    areia = solido("areia de ouro", (0.95, 0.55, 0.12), 0.45, 0.6, relevo=0.4, escala=60)
    # a areia de cima desce e a de baixo sobe, sempre dentro do vidro
    raio = lambda z: next(r0 + (r1 - r0) * (z - z0) / (z1 - z0) for (z0, r0), (z1, r1) in zip(perfil, perfil[1:]) if z0 <= z <= z1) - 0.05
    n = 12
    for f in range(a, b + 1, max(1, (b - a) // n)):
        pass
    passo = max(6, (b - a) // 40)
    quadros_ = list(range(a, b + 1, passo))
    for i, f in enumerate(quadros_):
        u = 0.12 + 0.8 * (f - a) / (b - a)
        zc, zb = 3.05 - 1.02 * u, 0.46 + 0.85 * u
        cima = torno("areia cima", [(1.95, 0.03)] + [(z, max(0.03, raio(z))) for z in [2.0 + (zc - 2.0) * k / 8 for k in range(1, 9)]] + [(zc - 0.12, 0.0)], areia, 40)
        baixo = torno("areia baixo", [(0.44, 0)] + [(z, raio(z)) for z in [0.45 + (zb - 0.45) * k / 6 for k in range(7)]] + [(zb + 0.32, 0.0)], areia, 40)
        for o in (cima, baixo):
            o.rotation_euler, o.location = (0, -math.pi / 2, 0), (0, y0, 0)
            for g_, esc in ((a - 1, True), (f, False), (f + passo, True)):
                o.hide_render = o.hide_viewport = esc
                o.keyframe_insert("hide_render", frame=g_)
                o.keyframe_insert("hide_viewport", frame=g_)
    cilindro("fio de areia", (0, y0, 1.35), 0.035, 1.5, areia, "z", 12)
    # as máquinas chegam, o segredo ganha mais rolos; vão embora, ele perde
    chega, duro, saem = fala[1] + s_(0.4), fala[2], fala[3]
    for s in (-1, 1):
        for i in range(12):
            x, y = s * (3.1 + 1.5 * (i % 4)), 3.6 + 1.7 * (i // 4)
            g = vazio((x, y, 0))
            juntar(g, caixa("maquina", (0, 0, 0.7), (1.25, 1.25, 1.35), m["aco"], 0.05), cilindro("aro", (0, -0.64, 0.7), 0.5, 0.06, m["preto"], "y", 32, 0.02), caixa("led", (0.45, -0.65, 1.26), (0.14, 0.04, 0.07), aceso("led", rnd.choice([VERDE, AZUL]), 9)))
            pas = vazio((0, -0.69, 0.7), g)
            for k in range(5):
                p_ = caixa("pa", (0, 0, 0), (0.86, 0.02, 0.16), m["ferro"])
                p_.rotation_euler = (0.4, math.pi * k / 5, 0)
                juntar(pas, p_)
            for f, r in ((a, 0), (b, 17 * (b - a) / FPS)):
                pas.rotation_euler = (0, r, 0)
                pas.keyframe_insert("rotation_euler", frame=f)
            if i >= 2:
                q0, q1 = chega + 3 * i + (2 if s > 0 else 0), saem + 2 * (12 - i)
                mover(g, "scale", [(a, NADA), (q0, NADA), (q0 + 8, TUDO), (q1, TUDO), (q1 + 8, NADA)])
    caixa("suporte do segredo", (0, 5.4, 5.6), (13.6, 0.5, 2.0), m["azulado"], 0.12)
    caixa("janela do segredo", (0, 5.12, 5.6), (13.0, 0.1, 1.5), m["preto"], 0.04)
    tinta = solido("tinta vermelha", (0.5, 0.01, 0.01), 0.8)
    for k in range(10):
        x = -5.6 + 1.245 * k
        juntar(vazio(), caixa("rolo", (x, 5.02, 5.6), (1.1, 0.08, 1.3), m["papel"], 0.03))
        zero = texto("0", (x, 4.96, 5.6), 1.0, tinta)
        livre = texto(rnd.choice("4b7e9a2f"), (x, 4.96, 5.6), 1.0, m["gravado"])
        if k < 4:
            livre.scale = NADA
        elif k < 8:
            q0, q1 = duro + 5 + 6 * (k - 4), saem + s_(1.2) + 6 * (7 - k)
            for o, l1, l2 in ((zero, NADA, TUDO), (livre, TUDO, NADA)):
                mover(o, "scale", [(a, l1), (q0, l1), (q0 + 4, l2), (q1, l2), (q1 + 4, l1)])
        else:
            zero.scale = NADA
    ajuste = aceso("ajuste", OURO, 0.6)
    forca(ajuste, [(a, 0.6), (duro, 0.6), (duro + 10, 9), (saem, 9), (saem + 30, 0.6), (fala[4], 0.6), (fala[4] + 12, 7), (b, 4)])
    for z in (4.55, 6.65):
        caixa("faixa", (0, 5.05, z), (13.4, 0.06, 0.07), ajuste)
    luz((-6, -8, 9), (0, 0, 2), 1500, 4, (1, 0.8, 0.55))
    luz((7, -6, 7), (0, 3, 2), 1100, 4, (1, 0.86, 0.7))
    luz((0, 11, 10), (0, 2, 2), 1300, 5, (0.4, 0.6, 1))
    luz((0, -5, 7), (0, 5, 5.6), 420, 4, (1, 0.9, 0.8))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-1.4, -4.4, 2.1), (0, 0, 1.9), 34, 1.2), (p(fala[1]), (-1.0, -6.6, 2.6), (0, 1, 2.4), 30, 2), (p(fala[2] + 20), (0.6, -9.5, 4.0), (0, 4, 3.7), 28, 4), (p(fala[4]), (1.2, -9.0, 3.6), (0, 4, 3.6), 28, 4), (1, (0.6, -5.4, 2.4), (0, 0.5, 2.4), 28, 2)])


# ---------- um bloco em cima do outro ----------
def cena_andares(m, cam, q, fala, fim):
    a, b = q
    caixa("chao da torre", (0, 0, -0.25), (120, 120, 0.5), m["madeira"])
    luzes_ao_longe(Vector((0, 0, 0)), 70, (-34, 34), (22, 40), (0, 30), tam=0.35)
    nosso, _, _ = cofre(m, "azulado", "4b7e…a90")
    nosso.location = (0, 0, 1.02)
    marca = aceso("nosso bloco", OURO, 5)
    for z in (0.1, 1.94):
        caixa("faixa do nosso", (0, -1.03, z), (2.0, 0.04, 0.05), marca)
    texto("SEU PAGAMENTO", (0, -1.75, 0.02), 0.34, marca, (0, 0, 0), 0.01)
    c = carta(m, 0.42)
    c.location, c.rotation_euler = (1.7, -1.1, 0.32), (-0.12, 0, 0.35)
    digitais = ["8c31…e07", "e07d…5f2", "5f29…b16", "b16a…0c4", "0c48…7d9", "7d93…f1e"]
    n0, n1 = a + 10, fala[2] + s_(1.8)
    for k in range(6):
        g, _, _ = cofre(m, "aco", digitais[k])
        pouso = 1.02 + 2.04 * (k + 1)
        q0 = n0 + round((n1 - n0) * k / 5)
        cai = math.ceil(math.sqrt(2 * 5 / 9.8) * FPS)
        mover(g, "scale", [(a, NADA), (q0 - 1, NADA), (q0, TUDO)], False)
        cair(g, q0, (0, 0, pouso + 5), pouso, 1.7, 0.12)
        num = aceso(f"numero {k}", VERDE, 0)
        forca(num, [(a, 0), (q0 + cai - 1, 0), (q0 + cai, 22), (q0 + cai + 14, 5), (b, 5)])
        t = texto(str(k + 1), (1.65, -0.7, pouso - 0.4), 1.15, num, espessura=0.03)
        mover(t, "scale", [(a, NADA), (q0 + cai - 1, NADA), (q0 + cai, TUDO)], False)
        for s in (-1, 1):  # um elo prende cada andar no de baixo
            e = elo(m, 0.62, 0.34, 0.055)
            e.location, e.rotation_euler = (s * 0.72, -1.12, pouso - 1.02), (0, math.pi / 2, 0)
            mover(e, "scale", [(a, NADA), (q0 + cai + 5, NADA), (q0 + cai + 11, TUDO)])
    luz((-9, -12, 12), (0, 0, 5), 3600, 5, (1, 0.8, 0.55))
    luz((10, -9, 5), (0, 0, 4), 2200, 5, (1, 0.86, 0.7))
    luz((-4, 9, 16), (0, 0, 7), 3400, 6, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-2.6, -6.4, 1.3), (0, 0, 1.3), 32, 1.6), (p(fala[1]), (-3.6, -9.5, 3.0), (0, 0, 3.4), 30, 2), (p((fala[1] + fala[2]) // 2), (2.8, -11.5, 6.8), (0.2, 0, 6.2), 30, 3),
                    (p(fala[2] + s_(1.5)), (4.2, -14.5, 9.8), (0.2, 0, 7.6), 30, 4), (1, (0.8, -19.5, 4.6), (0.2, 0, 7.4), 30, 4)])


# ---------- o prêmio cai pela metade ----------
def cena_metade(m, cam, q, fala, fim):
    a, b = q
    caixa("chao", (12, 0, -0.25), (160, 60, 0.5), m["madeira"])
    caixa("fundo", (12, 10, 10), (160, 0.4, 60), m["fosco"])
    moeda = cilindro("moeda", (0, -80, 0), 0.62, 0.1, solido("moeda do premio", (1, 0.58, 0.12), 0.22, 1, relevo=0.02, escala=8), "z", 44, 0.02)
    premios = [("2009", "50", 50), ("2012", "25", 25), ("2016", "12,5", 12.5), ("2020", "6,25", 6.25), ("2024", "3,125", 3.125)]
    dx = 4.6
    q_ini = [fala[1] - 6] + [fala[2] + s_(0.5) + s_(0.95) * k for k in range(4)]
    for k, (ano, valor, n) in enumerate(premios):
        x = k * dx
        cilindro("pedestal", (x, 0, 0.35), 1.5, 0.7, m["fosco"], "z", 64, 0.06)
        cilindro("filete", (x, 0, 0.66), 1.53, 0.05, m["latao"], "z", 64)
        caixa("placa", (x, -1.62, 0.3), (1.9, 0.08, 0.5), m["latao"], 0.03)
        texto(ano, (x, -1.68, 0.3), 0.42, m["gravado"], espessura=0.01)
        cheias, resto = int(n), n - int(n)
        por_pilha = 13
        for i in range(cheias + (1 if resto else 0)):
            col = i // por_pilha
            cx_, cy_ = ((0, 0), (-0.75, 0.55), (0.75, 0.55), (0, 1.1))[col] if n > por_pilha else (0, 0)
            z = 0.76 + 0.105 * (i % por_pilha)
            c = copia(moeda, (x + cx_ * 0.95, cy_ - 0.35, z), moeda.rotation_euler)
            cor = TUDO if i < cheias else (1, max(0.13, resto), max(0.13, resto))
            q0 = max(a + 1, q_ini[k] + round(i * (26 / max(8, cheias))))
            alvo = c.location.copy()
            mover(c, "scale", [(a, NADA), (q0, NADA), (q0 + 1, cor)], False)
            cair(c, q0, (alvo.x, alvo.y, alvo.z + 1.6), alvo.z, 0.75, 0.15)
        num = aceso(f"valor {k}", OURO, 3)
        alto = 0.76 + 0.105 * min(por_pilha, max(1, cheias)) + 0.75
        t = texto(valor, (x, -0.4, alto), 0.95, num, espessura=0.03)
        aparecer(t, a, q_ini[k] + 14)
    limite = aceso("limite", OURO, 0)
    vem = fala[3] + s_(1.7)
    forca(limite, [(a, 0), (vem, 0), (vem + 18, 5), (b, 4)])
    t = texto("21.000.000", (9.2, 6.5, 6.3), 4.2, limite, espessura=0.12)
    mover(t, "scale", [(a, NADA), (vem - 1, NADA), (vem, TUDO)], False)
    luz((-6, -10, 9), (0, 0, 1), 2000, 4, (1, 0.8, 0.55))
    luz((10, -11, 9), (9, 0, 1), 2400, 5, (1, 0.86, 0.7))
    luz((24, -9, 8), (18, 0, 1), 1500, 4, (1, 0.8, 0.55))
    luz((9, 8, 11), (9, 0, 1), 2600, 8, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-3.6, -6.2, 1.5), (0, 0, 1.0), 34, 1.6), (p(fala[1] + s_(1.5)), (-1.6, -7.2, 2.4), (0, 0, 1.5), 34, 2), (p(q_ini[2]), (5.6, -8.2, 2.4), (6.0, 0, 1.3), 32, 2),
                    (p(q_ini[4] + 10), (14.8, -7.6, 2.0), (15.6, 0, 1.2), 32, 2), (p(vem), (12.5, -15.5, 3.2), (10.2, 0, 2.8), 28, 4), (1, (9.4, -19.5, 3.6), (9.2, 0, 3.6), 28, 5)])


# ---------- o primeiro bloco ----------
def cena_origem(m, cam, q, fala, fim):
    a, b = q
    palco(m, larg=60, fundo=6.5)
    # a mesa de 2009: monitor antigo ligado, teclado, caneca e uma cadeira vazia
    bege = solido("plastico antigo", (0.42, 0.38, 0.29), 0.55, relevo=0.05, escala=30)
    g = vazio((-1.2, 1.6, 0))
    juntar(g, caixa("tubo", (0, 0.9, 1.75), (3.3, 2.4, 2.7), bege, 0.25), caixa("frente", (0, -0.35, 1.75), (3.6, 0.5, 3.0), bege, 0.16), caixa("pe", (0, 0.4, 0.14), (2.2, 1.9, 0.28), bege, 0.1),
           caixa("tela", (0, -0.61, 1.85), (2.9, 0.06, 2.2), aceso("tela antiga", (0.004, 0.02, 0.012), 1), 0.02))
    verde = aceso("fosforo", (0.2, 1, 0.45), 2.4)
    linhas = ["bloco 0", "03/jan/2009", "50 bitcoins", "procurando...", "achei: 000000000019d6"]
    for i, l_ in enumerate(linhas):
        t = texto(l_, (0, -0.66, 2.65 - 0.4 * i), 0.27, verde)
        juntar(g, t)
        aparecer(t, a, a + 8 + 13 * i, 1)
    cursor = caixa("cursor", (-0.9, -0.66, 0.92), (0.14, 0.02, 0.24), verde)
    juntar(g, cursor)
    for f in range(a, b + 1, 12):
        cursor.scale = TUDO if (f // 12) % 2 else NADA
        cursor.keyframe_insert("scale", frame=f)
    F.cortar(cursor, set(range(a, b + 1, 12)))
    caixa("teclado", (-1.2, -0.5, 0.12), (3.0, 1.0, 0.18), bege, 0.05)
    for i in range(4):
        for k in range(13):
            caixa("tecla", (-2.52 + 0.22 * k, -0.17 - 0.22 * i, 0.25), (0.18, 0.18, 0.1), m["branco"] if (i + k) % 7 else bege, 0.03)
    # o jornal do dia. Só o texto que está gravado de verdade no primeiro bloco, sem imitar o jornal
    j = vazio((2.0, -1.5, 0.05))
    papel = solido("papel de jornal", (0.6, 0.57, 0.5), 0.85, relevo=0.08, escala=40)
    juntar(j, caixa("folha", (0, 0, 0), (2.5, 3.1, 0.05), papel, 0.01))
    plano = lambda t_, x, y, tam, mat=m["gravado"]: juntar(j, texto(t_, (x, y, 0.032), tam, mat, (0, 0, 0), 0.001))
    plano("JORNAL DO DIA", 0, 1.28, 0.24)
    plano("03/Jan/2009", 0, 0.98, 0.17)
    plano("Chancellor on brink of", 0, 0.62, 0.17)
    plano("second bailout for banks", 0, 0.38, 0.17)
    plano("Ministro perto de socorrer", 0, 0.08, 0.13)
    plano("os bancos pela segunda vez", 0, -0.1, 0.13)
    for i in range(9):
        for x in (-0.6, 0.6):
            juntar(j, caixa("linha", (x, -0.36 - 0.12 * i, 0.03), (1.0 if (i * 3 + x * 5) % 4 else 0.7, 0.03, 0.004), m["fosco"]))
    # o cofre número zero, que engole a manchete
    k, porta, volante = cofre(m, "azulado", "bloco 0")
    k.location, k.rotation_euler, k.scale = (4.7, 0.9, 1.42), (0, 0, 0.25), (1.4,) * 3
    entra = fala[2] + s_(1.6)
    fecha = fala[2] + s_(4.4)
    aberta = (0, 0, math.radians(-115))
    mover(porta, "rotation_euler", [(a, aberta), (fecha - 16, aberta), (fecha, (0, 0, 0))])
    mover(volante, "rotation_euler", [(a, (0, 0, 0)), (fecha, (0, 0, 0)), (fecha + 20, (0, 5.5, 0))])
    mover(j, "location", [(a, (2.0, -1.5, 0.05)), (entra, (2.0, -1.5, 0.05)), (entra + 22, (3.7, -1.9, 1.6)), (fecha - 18, (4.75, 0.7, 1.42))])
    mover(j, "rotation_euler", [(a, (0, 0, 0.18)), (entra, (0, 0, 0.18)), (entra + 22, (math.radians(82), 0, 0.3)), (fecha - 18, (math.radians(88), 0, 0.25))])
    mover(j, "scale", [(a, TUDO), (entra, TUDO), (fecha - 18, (0.62,) * 3)])
    # cadeira vazia, girando devagar: alguém acabou de sair
    c = vazio((-1.4, -4.0, -1.6))
    couro = solido("couro da cadeira", (0.03, 0.02, 0.018), 0.45, relevo=0.2, escala=22, verniz=0.2)
    juntar(c, caixa("assento", (0, 0, 1.5), (2.0, 1.9, 0.35), couro, 0.15), caixa("encosto", (0, -0.95, 3.0), (1.9, 0.32, 2.6), couro, 0.14), cilindro("haste", (0, 0, 0.8), 0.12, 1.2, m["ferro"], "z", 20),
           caixa("braco e", (-1.1, -0.1, 2.15), (0.2, 1.4, 0.16), m["preto"], 0.06), caixa("braco d", (1.1, -0.1, 2.15), (0.2, 1.4, 0.16), m["preto"], 0.06))
    mover(c, "rotation_euler", [(a, (0, 0, 0.2)), (fala[3], (0, 0, 0.2)), (b, (0, 0, 1.0))])
    luz((-1.2, -0.4, 2.2), (-1.2, -4, 1.4), 60, 1.6, (0.3, 1, 0.55))
    luz((5, -5, 6.5), (3, -1, 0.5), 620, 2, (1, 0.72, 0.42))
    luz((-7, 2, 6), (0, 0, 1), 420, 3, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-1.0, -2.4, 2.3), (-1.2, 1, 1.85), 32, 1.4), (p(fala[1]), (-0.6, -4.4, 2.7), (-0.6, 1, 1.5), 30, 1.6), (p(fala[2]), (1.3, -4.6, 3.4), (1.8, -1.4, 0.2), 34, 1.4),
                    (p(entra), (1.9, -4.0, 3.5), (2.05, -1.4, 0.1), 38, 1.4), (p(fecha), (3.2, -5.6, 2.4), (3.9, 0, 1.3), 32, 1.8), (1, (-0.6, -9.4, 3.0), (-0.6, 0, 1.4), 32, 2)])


# ---------- os cuidados ----------
def cena_cuidado(m, cam, q, fala, fim):
    a, b = q
    # quatro quadros, um por frase
    cortes = [a, fala[2] - 6, fala[3] - 6, fala[4] - 6, b + 1]
    # 1. o preço: uma montanha-russa com o carrinho-moeda
    o1 = Vector((0, 0, 0))
    alt = lambda x: 3.4 + 1.9 * math.sin(x * 0.55) + 1.3 * math.sin(x * 1.13 + 1) + 0.8 * math.sin(x * 2.1) + 0.05 * x
    pista = [(x * 0.1, 0, alt(x * 0.1)) for x in range(-60, 330)]
    trilho = aceso("trilho do preco", OURO, 3)
    fios("trilhos", [[(x, y, z) for x, _, z in pista] for y in (-0.45, 0.45)], 0.05, trilho, 2, "POLY")
    fios("dormentes", [[(x, -0.6, z - 0.06), (x, 0.6, z - 0.06)] for x, _, z in pista[::4]], 0.04, m["ferro"], 1, "POLY")
    fios("pilares", [[(x, y, z - 0.1), (x, y * 1.6, 0)] for x, _, z in pista[::14] for y in (-0.5, 0.5)], 0.05, m["ferro"], 1, "POLY")
    caixa("chao da montanha", (13, 0, -0.25), (140, 90, 0.5), m["chao"])
    luzes_ao_longe(o1, 60, (-20, 50), (18, 34), (0.5, 16), tam=0.3)
    carro = vazio()
    juntar(carro, cilindro("moeda", (0, 0, 0.75), 0.7, 0.2, solido("moeda carro", (1, 0.58, 0.12), 0.22, 1), "y", 64, 0.04), texto("₿", (0, -0.115, 0.74), 0.95, m["gravado"], espessura=0.01),
           caixa("base", (0, 0, 0.1), (1.0, 0.8, 0.16), m["cera"], 0.05))
    x, fim1 = -4.0, cortes[1]
    dur1 = (fim1 - a) / FPS
    bruto = [x]
    for f in range(a, fim1 + 1):  # desce rápido e sobe devagar: a energia manda na velocidade
        bruto.append(bruto[-1] + math.sqrt(max(3.0, 2 * 9.8 * (8.2 - alt(bruto[-1])))) / FPS / math.hypot(1, (alt(bruto[-1] + 0.05) - alt(bruto[-1])) / 0.05))
    esc = 24 / max(1e-6, bruto[-1] - x)
    for i, f in enumerate(range(a, fim1 + 1)):
        xx = x + (bruto[i] - x) * min(1.0, esc)
        inc = math.atan((alt(xx + 0.1) - alt(xx - 0.1)) / 0.2)
        carro.location, carro.rotation_euler = (xx, 0, alt(xx)), (0, -inc, 0)
        carro.keyframe_insert("location", frame=f)
        carro.keyframe_insert("rotation_euler", frame=f)
        xc = xx - 4.6
        cam.location = (xc, -6.2 + 0.6 * math.sin(f / 30), alt(xx - 2) * 0.55 + 3.2)
        cam.rotation_euler = (Vector((xx + 1.6, 0, alt(xx + 1) * 0.8 + 0.6)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens, cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = 26, 7.6, 3
        for al, ca in ((cam, "location"), (cam, "rotation_euler"), (cam.data, "lens"), (cam.data, "dof.focus_distance"), (cam.data, "dof.aperture_fstop")):
            al.keyframe_insert(ca, frame=f)
    CORTES.add(fim1)
    luz((4, -14, 14), (8, 0, 3), 5200, 6, (1, 0.8, 0.55))
    luz((20, 12, 12), (10, 0, 3), 5200, 7, (0.4, 0.6, 1))
    # 2. não volta: a carta passa por uma porta que só abre para um lado
    X = 300
    v = lambda x, y, z=0: (X + x, y, z)
    q1, q2 = cortes[1] + 1, cortes[2]
    caixa("piso", v(0, 0, -0.25), (60, 60, 0.5), m["madeira"])
    caixa("parede e", v(-6.2, 0, 4), (10, 0.5, 8), m["fosco"], 0.02)
    caixa("parede d", v(6.2, 0, 4), (10, 0.5, 8), m["fosco"], 0.02)
    caixa("parede c", v(0, 0, 6.3), (2.6, 0.5, 5), m["fosco"], 0.02)
    caixa("luz do outro lado", v(0, 7, 3), (14, 0.1, 9), aceso("outro lado", (1, 0.75, 0.42), 2.2))
    folha = vazio(v(-1.18, -0.05, 0))
    juntar(folha, caixa("porta", (1.18, 0, 1.9), (2.34, 0.16, 3.78), m["azulado"], 0.04))  # sem maçaneta deste lado
    placa = caixa("placa", (1.18, -0.1, 2.5), (1.6, 0.05, 0.7), m["latao"], 0.03)
    juntar(folha, placa, texto("SEM VOLTA", (1.18, -0.135, 2.5), 0.28, m["gravado"], espessura=0.006))
    passa = q1 + round((q2 - q1) * 0.34)
    mover(folha, "rotation_euler", [(q1, (0, 0, 1.75)), (passa + 8, (0, 0, 1.75)), (passa + 22, (0, 0, 0))])
    c = carta(m, 0.8)
    mover(c, "location", [(q1, v(0.6, -4.2, 1.6)), (passa, v(0, 0.6, 1.7)), (passa + 14, v(0, 3.5, 1.7)), (q2, v(0, 5, 1.7))])
    luz(v(-5, -8, 7), v(0, 0, 2), 900, 3, (0.7, 0.8, 1))
    luz(v(4, -7, 5), v(0, 0, 2), 500, 3, (1, 0.8, 0.6))
    camera(cam, (q1, q2), [(0, v(1.5, -7.6, 2.2), v(0, 0, 1.9), 30, 2), (1, v(0.3, -4.6, 2.2), v(0, 0, 2.1), 32, 2)])
    # 3. as doze palavras: o papel some na beira da vela
    X3 = 600
    v3 = lambda x, y, z=0: (X3 + x, y, z)
    q1, q2 = cortes[2] + 1, cortes[3]
    caixa("mesa", v3(0, 0, -0.25), (40, 40, 0.5), m["madeira"])
    papel = vazio(v3(-0.3, -0.4, 0.03))
    papel.rotation_euler = (0, 0, 0.14)
    juntar(papel, caixa("folha", (0, 0, 0), (2.7, 3.3, 0.02), m["papel"]), texto("MINHAS 12 PALAVRAS", (0, 1.36, 0.02), 0.17, m["gravado"], (0, 0, 0)), texto("(exemplo)", (0, 1.13, 0.02), 0.11, m["cera"], (0, 0, 0)))
    for i, w in enumerate(("casa", "rio", "pipa", "bolo", "lua", "gato", "trem", "flor", "mapa", "sino", "uva", "vela")):
        juntar(papel, texto(f"{i + 1}. {w}", (-0.65 + 1.3 * (i // 6), 0.8 - 0.4 * (i % 6), 0.02), 0.22, m["gravado"], (0, 0, 0)))
    leva = q1 + round((q2 - q1) * 0.45)
    # um vento leva o papel, e a mesa fica vazia
    for f in range(leva, q2 + 1):
        t = (f - leva) / FPS
        papel.location = v3(-0.3 + 1.1 * t + 1.7 * t * t, -0.4 + 0.5 * t + 0.6 * t * t, 0.03 + 1.3 * t * t * (1 - 0.12 * t) + 0.12 * math.sin(5 * t) * t)
        papel.rotation_euler = (0.7 * math.sin(2.6 * t) * min(1, t), -0.9 * min(1.4, t) + 0.3 * math.sin(3.7 * t) * min(1, t), 0.14 + 0.7 * t)
        papel.keyframe_insert("location", frame=f)
        papel.keyframe_insert("rotation_euler", frame=f)
    papel.location, papel.rotation_euler = v3(-0.3, -0.4, 0.03), (0, 0, 0.14)
    papel.keyframe_insert("location", frame=q1)
    papel.keyframe_insert("rotation_euler", frame=q1)
    caneta = cilindro("caneta", v3(-2.1, -0.2, 0.09), 0.07, 2.0, m["preto"], "y", 24, 0.03)
    cilindro("caneca", v3(-2.6, 1.7, 0.65), 0.6, 1.3, solido("caneca azul", (0.05, 0.12, 0.3), 0.25, verniz=0.6), "z", 48, 0.05)
    luz(v3(-4, -3, 6), v3(0, 0, 0), 520, 2, (1, 0.75, 0.45))
    luz(v3(5, 4, 5), v3(0, 0, 0), 420, 3, (0.4, 0.6, 1))
    camera(cam, (q1, q2), [(0, v3(-0.4, -3.4, 3.2), v3(-0.3, -0.3, 0), 36, 2.4), (1, v3(-1.0, -4.8, 3.0), v3(0.1, 0, 0.5), 32, 2.4)])
    # 4. não existe gerente: um telefone antigo fora do gancho
    X4 = 900
    v4 = lambda x, y, z=0: (X4 + x, y, z)
    q1, q2 = cortes[3] + 1, b
    caixa("balcao", v4(0, 2, 1.6), (60, 4, 0.4), m["madeira"], 0.05)
    caixa("frente", v4(0, 0.35, -2), (60, 0.3, 7), m["fosco"])
    caixa("parede", v4(0, 4.2, 5), (60, 0.3, 16), m["fosco"])
    vermelho = solido("telefone", (0.42, 0.015, 0.012), 0.22, verniz=0.8)
    caixa("corpo", v4(0, 1.7, 2.15), (1.9, 1.5, 0.7), vermelho, 0.2)
    caixa("gancho e", v4(-0.55, 1.75, 2.6), (0.2, 0.6, 0.35), vermelho, 0.07)
    caixa("gancho d", v4(0.55, 1.75, 2.6), (0.2, 0.6, 0.35), vermelho, 0.07)
    d = cilindro("disco", v4(0, 0.93, 2.2), 0.3, 0.06, m["branco"], "y", 40, 0.01)
    fone = vazio()
    juntar(fone, cilindro("cabo", (0, 0, 0), 0.13, 1.5, vermelho, "z", 32, 0.05), cilindro("ouvido", (0, -0.14, 0.72), 0.3, 0.28, vermelho, "y", 40, 0.07), cilindro("boca", (0, -0.14, -0.72), 0.3, 0.28, vermelho, "y", 40, 0.07))
    pivo = Vector(v4(1.6, -0.1, 1.85))
    for f in range(q1, q2 + 1):  # pêndulo que perde força
        t = (f - q1) / FPS
        ang = 0.42 * math.exp(-0.22 * t) * math.cos(2.35 * t)
        fone.location = pivo + Vector((2.0 * math.sin(ang), 0, -2.0 * math.cos(ang)))
        fone.rotation_euler = (0, -ang, 0.5 + 0.3 * math.sin(1.1 * t))
        fone.keyframe_insert("location", frame=f)
        fone.keyframe_insert("rotation_euler", frame=f)
    fio = vazio(pivo)  # o fio espiral gira junto com o fone
    mola = [(0.09 * math.cos(k * 0.7), 0.09 * math.sin(k * 0.7), -1.22 * k / 150) for k in range(151)]
    juntar(fio, fios("fio", [mola], 0.025, m["preto"], 1, "POLY"))
    fios("fio no balcao", [[v4(0.9, 1.4, 1.95), v4(1.3, 0.7, 1.84), pivo]], 0.03, m["preto"], 2)
    for f in range(q1, q2 + 1):
        t = (f - q1) / FPS
        fio.rotation_euler = (0, -0.42 * math.exp(-0.22 * t) * math.cos(2.35 * t), 0)
        fio.keyframe_insert("rotation_euler", frame=f)
    luz(v4(-3, -6, 6), v4(0.6, 0, 1), 620, 2, (1, 0.8, 0.55))
    luz(v4(6, -3, 3), v4(1, 0, 0.5), 380, 2.5, (0.4, 0.6, 1))
    camera(cam, (q1, q2), [(0, v4(-0.6, -5.6, 2.6), v4(0.4, 0.8, 1.7), 34, 1.8), (1, v4(1.4, -7.0, 1.0), v4(1.1, 0, 0.9), 34, 1.8)])


# ---------- quem propõe e quem confere ----------
def cena_diferenca(m, cam, q, fala, fim):
    a, b = q
    palco(m, larg=120, fundo=7.5)
    # à esquerda, as máquinas; no meio, a esteira; à direita, o fiscal
    for i in range(6):
        x, z = -9.6 + 1.75 * (i % 3), 0.85 + 1.75 * (i // 3)
        caixa("maquina", (x, 2.4, z), (1.65, 1.65, 1.65), m["aco"], 0.06)
        cilindro("aro", (x, 1.56, z), 0.66, 0.08, m["preto"], "y", 32, 0.02)
        pas = vazio((x, 1.49, z))
        for k in range(6):
            p_ = caixa("pa", (0, 0, 0), (1.16, 0.02, 0.2), m["ferro"])
            p_.rotation_euler = (0.45, math.pi * k / 6, 0)
            juntar(pas, p_)
        for f, r in ((a, i), (b, i + 18 * (b - a) / FPS)):
            pas.rotation_euler = (0, r, 0)
            pas.keyframe_insert("rotation_euler", frame=f)
        caixa("led", (x + 0.62, 1.55, z + 0.7), (0.18, 0.04, 0.08), aceso("led", OURO, 10))
    caixa("placa m", (-7.85, 1.5, 3.75), (3.6, 0.1, 0.62), m["latao"], 0.03)
    texto("MINERADOR", (-7.85, 1.43, 3.75), 0.46, m["gravado"], espessura=0.01)
    caixa("esteira", (0.5, -1.6, 0.42), (26, 2.3, 0.16), m["preto"], 0.05)
    for y in (-2.8, -0.4):
        caixa("borda", (0.5, y, 0.45), (26, 0.12, 0.3), m["latao"], 0.03)
    # o pórtico do nó: um raio varre cada bloco
    caixa("coluna", (3.2, 0.35, 1.9), (1.3, 0.7, 3.8), m["fosco"], 0.08)
    caixa("viga", (3.2, -1.5, 3.95), (1.3, 3.8, 0.9), m["fosco"], 0.1)
    caixa("placa n", (3.2, -3.42, 3.95), (1.1, 0.08, 0.6), m["latao"], 0.03)
    texto("NÓ", (3.2, -3.48, 3.95), 0.46, m["gravado"], espessura=0.01)
    raio, veredito = aceso("raio", AZUL, 1.5), aceso("veredito", VERDE, 1)
    varre = caixa("raio", (3.2, -1.5, 1.8), (0.05, 2.7, 0.05), raio)
    farol = cilindro("farol", (3.2, -1.5, 4.65), 0.35, 0.5, veredito, "z", 32, 0.1)
    confere = fala[2] + s_(1.9)
    recusa = fala[3] + s_(1.6)
    tempos = [(fala[1] + s_(0.6), confere, True), (fala[2] + s_(1.6), recusa, False)]
    emi = next(n for n in veredito.node_tree.nodes if n.type == "EMISSION")
    for f, cor, fo in ((a, VERDE, 0.4), (confere - 1, VERDE, 0.4), (confere, VERDE, 18), (confere + 26, VERDE, 0.4), (recusa - 1, VERDE, 0.4), (recusa, VERMELHO, 26), (b, VERMELHO, 14)):
        emi.inputs[0].default_value, emi.inputs[1].default_value = (*cor, 1), fo
        emi.inputs[0].keyframe_insert("default_value", frame=f)
        emi.inputs[1].keyframe_insert("default_value", frame=f)
    for k, (nasce, olha, bom) in enumerate(tempos):
        g, porta, _ = cofre(m, "azulado" if bom else "aco", "0000…4b7e" if bom else "falso")
        g.scale = (0.85,) * 3
        z = 1.37
        chaves = [(a, (-6.2, -1.6, z)), (nasce, (-6.2, -1.6, z)), (olha - 26, (3.2, -1.6, z)), (olha, (3.2, -1.6, z))]
        if bom:
            mover(g, "location", chaves + [(olha + 50, (11, -1.6, z))])
        else:  # o fiscal derruba o bloco falso para fora da esteira
            aviso = aceso("moeda falsa", VERMELHO, 0)
            forca(aviso, [(a, 0), (olha - 1, 0), (olha, 8), (b, 5)])
            t = texto("RECUSADO", (0, -1.32, 0.05), 0.42, aviso, (90, -16, 0), 0.02)
            juntar(g, t)
            mover(t, "scale", [(a, NADA), (olha - 1, NADA), (olha + 2, (1.5,) * 3), (olha + 7, TUDO)])
            mover(g, "location", chaves)
            cair(g, olha + 12, (3.2, -1.9, z + 0.35), 0.87, 2.2, 0.25, (1.2, 0.2, 0.5), 9.8, (0.3, -4.2))
        aparecer(g, a, nasce - 6, 6, 0.85)
        mover(varre, "location", [(max(a, olha - 25), (3.2 - 0.95, -1.5, 0.6)), (olha - 13, (3.2, -1.5, 2.4)), (olha - 1, (3.2 + 0.95, -1.5, 0.6))])
    forca(raio, [(a, 1)] + [x for _, o, _ in tempos for x in ((o - 26, 1), (o - 24, 26), (o - 2, 26), (o, 1))])
    luz((-8, -9, 9), (-5, 0, 1), 1700, 4, (1, 0.8, 0.55))
    luz((7, -10, 8), (3, -1, 1), 1700, 4, (1, 0.86, 0.7))
    luz((0, 6, 10), (0, 0, 1), 1700, 6, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-3.4, -13.5, 3.8), (-2.4, 0, 1.9), 28, 3), (p(fala[1]), (-6.6, -9.0, 2.7), (-6.6, 0, 1.9), 30, 2), (p(confere - 8), (0.4, -9.8, 2.9), (2.6, -1.4, 2.4), 30, 2),
                    (p(recusa), (1.0, -10.8, 2.7), (2.7, -1.6, 2.2), 30, 2), (1, (0.4, -14.2, 3.4), (2.0, -2, 1.9), 30, 3)])


# ---------- pedacinhos ----------
def cena_fracao(m, cam, q, fala, fim):
    a, b = q
    rnd = random.Random(100)
    palco(m, fundo=9)
    ouro = solido("ouro da fracao", (1, 0.58, 0.12), 0.24, 1, relevo=0.02, escala=6)
    R, passo, esp = 2.1, 0.21, 0.32
    centro = Vector((0, 0.4, 2.5))
    racha = fala[1] + s_(0.7)
    inteira = vazio(centro)
    disco = cilindro("moeda inteira", (0, 0, 0), R, esp, ouro, "y", 96, 0.05)
    juntar(inteira, disco, texto("₿", (0, -esp / 2 - 0.01, -0.02), 2.9, aceso("letra", (1, 0.7, 0.25), 1.2), espessura=0.05))
    mover(inteira, "rotation_euler", [(a, (0, 0, -1.3)), (racha, (0, 0, 0))])
    mover(inteira, "scale", [(a, TUDO), (racha, TUDO), (racha + 1, NADA)], False)
    molde = caixa("satoshi", (0, -90, 0), (passo * 0.93, esp, passo * 0.93), ouro, 0.02)
    cafe, casa = Vector((-4.6, -0.6, 0)), Vector((4.7, 0.2, 0))
    junta = fala[3] - 6
    n = int(R / passo) + 1
    ladrilhos = [(i, k) for i in range(-n, n + 1) for k in range(-n, n + 1) if math.hypot(i, k) * passo <= R - 0.05]
    rnd.shuffle(ladrilhos)
    for idx, (i, k) in enumerate(ladrilhos):  # a moeda vira pedacinhos, que flutuam e depois se juntam em dois montes
        o = molde.copy()
        ligar(o)
        p0 = centro + Vector((i * passo, 0, k * passo))
        d = Vector((i, 0, k)) * passo
        p1 = centro + d * rnd.uniform(1.5, 2.3) + Vector((0, rnd.uniform(-2.6, 1.2), 0.3))
        gira = Vector((rnd.uniform(-5, 5), rnd.uniform(-5, 5), rnd.uniform(-5, 5)))
        if idx < 7:
            alvo = cafe + Vector((1.45 + 0.28 * (idx % 3), -0.7 + 0.28 * (idx // 3), 0.12))
        else:
            j = idx - 7
            cam_, lado = j // 64, j % 64
            alvo = casa + Vector((-2.9 + 0.26 * (lado % 8), -2.6 + 0.36 * (lado // 8), 0.12 + 0.22 * cam_))
        q0 = junta + rnd.randrange(16)
        mover(o, "location", [(racha, p0), (racha + 26, p1), (junta, p1 + Vector((0, 0, 0.35))), (q0 + 26, alvo + Vector((0, 0, 0.0)))])
        mover(o, "rotation_euler", [(racha, (0, 0, 0)), (racha + 26, gira * 0.5), (junta, gira), (q0 + 26, (0, 0, 0) if idx >= 7 else (0, 0, rnd.uniform(-0.6, 0.6)))])
        mover(o, "scale", [(a, NADA), (racha, NADA), (racha + 1, TUDO)], False)
    nome = aceso("nome satoshi", OURO, 3)
    t = texto("1 bitcoin = 100.000.000 satoshis", (0, -4.2, 1.25), 0.4, nome, espessura=0.02)
    mover(t, "scale", [(a, NADA), (fala[2], NADA), (fala[2] + 10, TUDO), (junta - 8, TUDO), (junta, NADA)])
    # o café
    louca = solido("louca", (0.75, 0.72, 0.66), 0.2, verniz=0.8)
    cilindro("pires", cafe + Vector((0, 0, 0.06)), 1.05, 0.1, louca, "z", 64, 0.04)
    corpo = torno("xicara", [(0.12, 0), (0.12, 0.42), (0.35, 0.6), (0.8, 0.72), (1.1, 0.75), (1.1, 0.69), (0.8, 0.65), (0.4, 0.5), (0.3, 0)], louca, 56)
    corpo.rotation_euler, corpo.location = (0, -math.pi / 2, 0), cafe
    cilindro("cafe", cafe + Vector((0, 0, 0.98)), 0.69, 0.02, solido("cafe", (0.05, 0.018, 0.006), 0.12), "z", 48)
    asa = torno("asa", [(0.055 * math.cos(w), 0.27 + 0.055 * math.sin(w)) for w in [2 * math.pi * k / 10 for k in range(11)]], louca, 40)
    asa.rotation_euler, asa.location = (0, 0, math.pi / 2), cafe + Vector((-0.85, 0, 0.68))
    # a casa
    g = vazio(casa + Vector((0.6, 1.4, 0)))
    parede = solido("parede da casinha", (0.62, 0.5, 0.36), 0.8, relevo=0.06, escala=14)
    juntar(g, caixa("paredes", (0, 0, 1.0), (3.2, 2.4, 2.0), parede, 0.03), caixa("porta", (-0.6, -1.22, 0.65), (0.6, 0.06, 1.3), m["madeira"], 0.02))
    me = bpy.data.meshes.new("telhado")
    me.from_pydata([(-1.9, -1.55, 1.95), (1.9, -1.55, 1.95), (1.9, 1.55, 1.95), (-1.9, 1.55, 1.95), (-1.9, 0, 3.2), (1.9, 0, 3.2)], [], [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)])
    juntar(g, ligar(bpy.data.objects.new("telhado", me), solido("telha da casinha", (0.42, 0.1, 0.05), 0.7, relevo=0.3, escala=9)), caixa("chamine", (1.0, 0.5, 2.9), (0.4, 0.4, 1.2), m["cera"], 0.02))
    for x in (0.35, 1.1):
        juntar(g, caixa("janela", (x, -1.22, 1.15), (0.5, 0.05, 0.6), aceso("janela", (1, 0.62, 0.22), 5), 0.01))
    luz((-6, -9, 8), (-1, 0, 1), 1500, 4, (1, 0.8, 0.55))
    luz((7, -8, 8), (3, 0, 1), 1400, 4, (1, 0.86, 0.7))
    luz((0, 7, 10), (0, 0, 2), 1300, 5, (0.4, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-2.0, -7.4, 2.4), (0, 0.4, 2.5), 34, 1.4), (p(racha), (-0.6, -7.6, 2.5), (0, 0.4, 2.5), 34, 1.6), (p(fala[2]), (0.4, -11.5, 3.1), (0, 0.8, 3.2), 32, 3), (p(junta), (0, -11.8, 3.2), (0, 0.8, 3.0), 32, 3),
                    (p(fala[3] + s_(1.7)), (-3.4, -7.6, 2.2), (-3.3, 0, 0.9), 34, 2), (1, (3.0, -10.4, 3.2), (3.4, 0, 1.3), 34, 3)])


# ---------- duas pizzas ----------
def cena_pizza(m, cam, q, fala, fim):
    a, b = q
    rnd = random.Random(2010)
    palco(m, fundo=9)
    massa = solido("massa", (0.62, 0.36, 0.14), 0.7, relevo=0.35, escala=5)
    queijo = solido("queijo", (0.9, 0.55, 0.13), 0.35, relevo=0.5, escala=4, verniz=0.4)
    molho = solido("molho", (0.45, 0.05, 0.015), 0.4, relevo=0.3, escala=6)
    salame = solido("calabresa", (0.4, 0.045, 0.025), 0.35, relevo=0.25, escala=16, verniz=0.4)
    oliva, folha = solido("azeitona", (0.03, 0.03, 0.02), 0.25), solido("manjericao", (0.04, 0.2, 0.03), 0.45)
    papelao = solido("papelao", (0.36, 0.22, 0.11), 0.85, relevo=0.08, escala=30)

    def pizza(pos, gira):
        g = vazio(pos)
        borda = torno("borda", [(0.17 * math.sin(w), 1.5 + 0.17 * math.cos(w)) for w in [2 * math.pi * k / 14 for k in range(15)]], massa, 72)
        borda.rotation_euler, borda.location = (0, -math.pi / 2, 0), (0, 0, 0.16)
        juntar(g, borda, cilindro("base", (0, 0, 0.08), 1.5, 0.1, massa, "z", 64, 0.03), cilindro("molho", (0, 0, 0.145), 1.42, 0.03, molho, "z", 64), cilindro("queijo", (0, 0, 0.17), 1.33, 0.05, queijo, "z", 64, 0.02))
        postos = []
        for _ in range(400):
            r, w = 1.12 * math.sqrt(rnd.random()), rnd.uniform(0, 6.28)
            x, y = r * math.cos(w), r * math.sin(w)
            if all(math.hypot(x - X, y - Y) > 0.44 for X, Y in postos):
                postos.append((x, y))
        for i, (x, y) in enumerate(postos):
            c = cilindro("fatia", (x, y, 0.215), 0.19, 0.045, salame, "z", 28, 0.015) if i % 4 else torno("azeitona", [(-0.03, 0.05), (-0.03, 0.1), (0.03, 0.1), (0.03, 0.05), (-0.03, 0.05)], oliva, 20)
            if not i % 4:
                c.rotation_euler, c.location = (0, -math.pi / 2, 0), (x, y, 0.23)
            juntar(g, c)
        for _ in range(7):
            f_ = bola("folha", 0.05, folha, (rnd.uniform(-0.9, 0.9), rnd.uniform(-0.9, 0.9), 0.22), 2.4)
            f_.scale, f_.rotation_euler = (1, 1, 0.3), (0, 0, rnd.uniform(0, 3))
            juntar(g, f_)
        for k in range(4):  # cortes das fatias
            c = caixa("corte", (0, 0, 0.2), (3.0, 0.025, 0.03), molho)
            c.rotation_euler = (0, 0, math.pi * k / 4)
            juntar(g, c)
        g.rotation_euler = (0, 0, gira)
        return g
    for i, (x, y, giro) in enumerate(((-1.9, 0.5, 0.2), (1.9, 0.9, -0.15))):  # as caixas abertas
        g = vazio((x, y, 0))
        g.rotation_euler = (0, 0, giro)
        juntar(g, caixa("fundo da caixa", (0, 0, 0.03), (3.5, 3.5, 0.05), papelao))
        for dx, dy, w, h in ((1.75, 0, 0.05, 3.5), (-1.75, 0, 0.05, 3.5), (0, 1.75, 3.5, 0.05), (0, -1.75, 3.5, 0.05)):
            juntar(g, caixa("lado", (dx, dy, 0.2), (w, h, 0.36), papelao))
        tampa = vazio((0, 1.76, 0.38), g)
        juntar(tampa, caixa("tampa", (0, -1.75, 0.0), (3.5, 3.5, 0.05), papelao), texto("PIZZA", (0, -1.75, -0.04), 0.9, m["cera"], (180, 0, 0), 0.004))
        abre = a + 6 + 10 * i
        mover(tampa, "rotation_euler", [(a, (0, 0, 0)), (abre, (0, 0, 0)), (abre + 26, (math.radians(-112), 0, 0))])
        pz = pizza((0, 0, 0.05), rnd.uniform(0, 1))
        pz.parent = g
    # a montanha de moedas que pagou por elas
    molde = cilindro("moeda", (0, -90, 0), 0.24, 0.05, solido("moeda da pizza", (1, 0.58, 0.12), 0.22, 1), "z", 28, 0.01)
    cai = fala[0] + s_(1.9)
    for k in range(170):
        w, r = rnd.uniform(0, 6.28), 1.5 * math.sqrt(rnd.random())
        x, y = r * math.cos(w) * 1.7, -2.6 + r * math.sin(w) * 0.55
        z = 0.03 + 0.62 * max(0, 1 - r / 1.5) * k / 170
        c = copia(molde, (x, y, z), (rnd.uniform(-0.3, 0.3), -math.pi / 2 + rnd.uniform(-0.35, 0.35), 0))
        q0 = cai + k // 3
        mover(c, "scale", [(a, NADA), (q0, NADA), (q0 + 1, TUDO)], False)
        rot = c.rotation_euler.copy()
        cair(c, q0, (x * 0.6, y, z + 4.2), z, 1.3, 0.2, (0, 0, 0), 9.8, (x * 0.42, 0))
        c.rotation_euler = rot
    preco = aceso("preco", OURO, 3)
    t = texto("10.000 bitcoins", (0, 4.6, 5.25), 0.9, preco, espessura=0.03)
    aparecer(t, a, cai + 20)
    t2 = texto("US$ 41 em maio de 2010", (0, 4.6, 4.4), 0.55, aceso("dolar", (0.6, 0.85, 1), 2), espessura=0.01)
    aparecer(t2, a, fala[1] + s_(1.2))
    luz((-5, -7, 7), (0, 0, 0), 950, 3, (1, 0.8, 0.55))
    luz((6, -5, 6), (1, 0, 0), 700, 3, (1, 0.86, 0.7))
    luz((0, 7, 8), (0, 0, 0), 800, 5, (0.45, 0.6, 1))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (-2.8, -4.4, 3.4), (-1.6, 0.4, 0.2), 34, 1.6), (p(cai), (-0.6, -6.6, 2.6), (0, -0.6, 0.6), 32, 1.8), (p(fala[1]), (0.6, -9.4, 2.4), (0, 0, 1.6), 30, 2.4), (1, (0.2, -11.0, 3.4), (0, 0.5, 1.8), 30, 3)])


# ---------- o custo ----------
def cena_energia(m, cam, q, fala, fim):
    a, b = q
    rnd = random.Random(60)
    terra = solido("campo", (0.018, 0.035, 0.02), 0.9, relevo=0.4, escala=0.6)
    caixa("campo", (10, 40, -0.25), (260, 260, 0.5), terra)
    luzes_ao_longe(Vector((0, 0, 0)), 70, (-70, 90), (95, 120), (0.5, 5), tam=0.35)
    branco = solido("torre branca", (0.7, 0.72, 0.75), 0.4)
    # cata-ventos: três pás, giro lento e verdadeiro
    for i, (x, y, h) in enumerate(((-17, 34, 17), (-9, 46, 18), (-25, 52, 18), (-1, 60, 19), (-15, 68, 19))):
        torre = torno("torre", [(0, 0), (0, 0.55), (h, 0.28), (h, 0)], branco, 24)
        torre.rotation_euler, torre.location = (0, -math.pi / 2, 0), (x, y, 0)
        caixa("nacele", (x, y - 0.2, h + 0.1), (0.8, 2.0, 0.8), branco, 0.2)
        rotor = vazio((x, y - 1.4, h + 0.1))
        juntar(rotor, bola("nariz", 0.4, branco))
        for k in range(3):
            pa = torno("pa", [(0, 0), (0.2, 0.17), (1.4, 0.34), (7.4, 0.06), (7.6, 0)], branco, 12)
            pa.scale, pa.rotation_euler = (1, 0.28, 1), (0, 2 * math.pi * k / 3, 0)
            juntar(rotor, pa)
        for f, r in ((a, i), (b, i + 1.7 * (b - a) / FPS)):
            rotor.rotation_euler = (0, r, 0)
            rotor.keyframe_insert("rotation_euler", frame=f)
        cilindro("aviso", (x, y, h + 0.65), 0.12, 0.2, aceso("aviso", VERMELHO, 14), "z", 12)
    painel = solido("painel solar", (0.01, 0.025, 0.09), 0.12, 0.5, verniz=1)
    for i in range(5):
        for j in range(3):
            g = vazio((-24 + 4.0 * i, 17 + 4.6 * j, 1.3))
            g.rotation_euler = (math.radians(32), 0, 0)
            juntar(g, caixa("quadro", (0, 0, 0), (3.6, 2.4, 0.1), m["prata"], 0.02))
            for u in range(6):
                for w in range(4):
                    juntar(g, caixa("celula", (-1.46 + 0.585 * u, -0.87 + 0.58 * w, 0.06), (0.55, 0.54, 0.02), painel))
    # a usina que queima combustível, com fumaça de verdade só na forma
    caixa("usina", (24, 42, 3.4), (13, 9, 7), m["fosco"], 0.1)
    for k in range(6):
        caixa("janela da usina", (19.4 + 1.85 * k, 37.45, 4.4), (0.9, 0.05, 0.7), aceso("janela da usina", (1, 0.5, 0.15), 5))
    fumo = solido("fumaca", (0.16, 0.15, 0.15), 1.0, relevo=0.5, escala=1.4)
    for x in (21, 27):
        ch = torno("chamine", [(0, 0), (0, 1.3), (13, 0.8), (13, 0.62), (0, 0.6)], solido("tijolo", (0.24, 0.11, 0.075), 0.8, relevo=0.2, escala=5), 32)
        ch.rotation_euler, ch.location = (0, -math.pi / 2, 0), (x, 44, 0)
        for k in range(16):
            o = bola("fumaca", 1.0, fumo)
            for f in range(a, b + 1, 6):
                u = ((f - a) / FPS / 9 + k / 16) % 1
                o.location = (x + 9 * u * u + 0.4 * math.sin(k * 2.3), 44 + 0.6 * math.sin(k * 1.7), 13 + 9.5 * u)
                o.scale = (max(0.001, (0.55 + 2.6 * u) * min(1, 9 * (1 - u))),) * 3
                o.keyframe_insert("location", frame=f)
                o.keyframe_insert("scale", frame=f)
    # os fios trazem tudo para a mesma parede: o que protege os blocos
    img = F.faixa_de_bits()
    corrente = F.luz_de_bits("energia nos fios", img, OURO, 9, 1.6, 14, q, fundo=0.05)
    postes = [(-13, 27), (-7, 19), (-3, 11)], [(17, 31), (10, 20), (4, 11)]
    for lado in postes:
        for x, y in lado:
            cilindro("poste", (x, y, 3.4), 0.13, 6.8, m["madeira"], "z", 16)
            caixa("cruzeta", (x, y, 6.3), (2.4, 0.16, 0.16), m["madeira"])
        linhas = []
        for d in (-1.0, 0, 1.0):
            pts = []
            rota = [Vector((x + d, y, 6.45)) for x, y in lado] + [Vector((d * 0.5 + (0.9 if lado[0][0] > 0 else -0.9), 4.6, 4.2))]
            for p0, p1 in zip(rota, rota[1:]):
                pts += [p0.lerp(p1, u / 10) - Vector((0, 0, 1.1 * 4 * (u / 10) * (1 - u / 10))) for u in range(10)]
            linhas.append(pts + [rota[-1]])
        fios("fios de energia", linhas, 0.035, corrente, 1, "POLY")
    caixa("base", (0, 3.4, 0.2), (8.4, 4.4, 0.4), m["fosco"], 0.05)
    for k, x in enumerate((-2.5, 0, 2.5)):
        g, _, _ = cofre(m, "azulado", ("2fa8…d07", "d07e…4b7", "4b7e…a90")[k])
        g.location = (x, 3.3, 1.42)
    escudo = aceso("escudo", OURO, 0)
    liga = fala[1]
    forca(escudo, [(a, 0.4), (liga, 0.4), (liga + 14, 10), (liga + 40, 5), (b, 5)])
    for z, y in ((2.62, 2.2), (0.42, 1.3)):
        caixa("filete", (0, y, z), (8.0, 0.06, 0.06), escudo)
    caixa("quadro de forca", (0, 4.8, 3.4), (3.6, 0.6, 1.8), m["aco"], 0.08)
    caixa("filete de cima", (0, 4.47, 4.1), (3.2, 0.05, 0.06), escudo)
    luz((-6, -7, 8), (0, 3, 1), 1300, 4, (1, 0.8, 0.55))
    luz((-40, 10, 40), (-10, 45, 5), 26000, 20, (0.45, 0.6, 1))
    luz((45, 10, 35), (22, 44, 6), 22000, 18, (1, 0.6, 0.35))
    p = lambda f: (f - a) / (b - a)
    camera(cam, q, [(0, (1.5, -5.5, 2.0), (0, 3.3, 1.6), 30, 2.4), (p(fala[1]), (0.6, -6.5, 3.6), (0, 6, 3.2), 26, 4), (p(fala[2]), (-3.0, -4.5, 7.2), (-7.5, 34, 6.5), 26, 8), (1, (3.5, -4.0, 8.2), (11, 36, 6.5), 26, 8)])
