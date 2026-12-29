"""Monta uma cena do Blender a partir de um JSON de specs/ e salva um .blend.

Uso:
  blender --background --python-exit-code 1 --python blender/build_scene.py -- --spec specs/exemplo.json --out-blend saida/cena.blend

Idempotente: parte sempre de um arquivo vazio, então rodar de novo com a mesma spec refaz a mesma cena.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy

FORMAS = ("toro", "cubo", "esfera", "cilindro", "plano", "texto")
LUZES = {"AREA", "POINT", "SUN", "SPOT"}


class SpecInvalida(ValueError):
    pass


def exigir(condicao, mensagem):
    if not condicao:
        raise SpecInvalida(mensagem)


def ler_spec(caminho):
    spec = json.loads(Path(caminho).read_text(encoding="utf-8"))
    for campo in ("nome", "fps", "resolucao", "frames", "camera", "iluminacao", "objetos"):
        exigir(campo in spec, f"falta o campo '{campo}' na spec")
    ini, fim = spec["frames"]["inicio"], spec["frames"]["fim"]
    exigir(isinstance(ini, int) and isinstance(fim, int) and 0 <= ini <= fim, "frames: use inteiros, com inicio <= fim")
    exigir(isinstance(spec["fps"], int) and spec["fps"] > 0, "fps deve ser um inteiro maior que zero")
    exigir(len(spec["resolucao"]) == 2 and all(isinstance(n, int) and n > 0 and n % 2 == 0 for n in spec["resolucao"]),
           "resolucao deve ter dois números pares (o H.264 exige), como [1280, 720]")
    nomes = [o.get("nome") for o in spec["objetos"]]
    exigir(all(nomes) and len(set(nomes)) == len(nomes), "cada objeto precisa de um nome, sem repetir")
    for o in spec["objetos"]:
        exigir(o.get("forma") in FORMAS, f"objeto '{o['nome']}': forma deve ser uma de {', '.join(FORMAS)}")
    for luz in spec["iluminacao"].get("luzes", []):
        exigir(luz.get("tipo", "AREA") in LUZES, f"luz com tipo desconhecido: {luz.get('tipo')}")
    for beat in spec.get("beats", []):
        exigir(ini <= beat["inicio"] <= beat["fim"] <= fim, f"beat '{beat.get('nome')}' fora dos frames da cena")
    return spec


def nova_colecao(nome):
    c = bpy.data.collections.new(nome)
    bpy.context.scene.collection.children.link(c)
    return c


def material(nome, dados):
    m = bpy.data.materials.new(nome)
    if m.node_tree is None:  # no Blender 6 os nós já vêm ligados e use_nodes sai
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    cor = (*dados.get("cor", [0.8, 0.8, 0.8]), 1)
    b.inputs["Base Color"].default_value = cor
    b.inputs["Metallic"].default_value = dados.get("metalico", 0)
    b.inputs["Roughness"].default_value = dados.get("aspereza", 0.5)
    if dados.get("brilho"):
        b.inputs["Emission Color"].default_value = cor
        b.inputs["Emission Strength"].default_value = dados["brilho"]
    return m


def criar_forma(d):
    forma, tam = d["forma"], d.get("tamanho", 1)
    if forma == "texto":
        curva = bpy.data.curves.new(d["nome"], "FONT")
        curva.body, curva.size, curva.extrude = d.get("texto", d["nome"]), tam, d.get("espessura", 0.05)
        curva.align_x, curva.align_y = "CENTER", "CENTER"
        obj = bpy.data.objects.new(d["nome"], curva)
        bpy.context.scene.collection.objects.link(obj)
        return obj
    if forma == "toro":
        bpy.ops.mesh.primitive_torus_add(major_radius=tam, minor_radius=tam * d.get("espessura", 0.35),
                                         major_segments=96, minor_segments=32)
    elif forma == "cubo":
        bpy.ops.mesh.primitive_cube_add(size=tam)
    elif forma == "esfera":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=tam, segments=64, ring_count=32)
    elif forma == "cilindro":
        bpy.ops.mesh.primitive_cylinder_add(radius=tam, depth=d.get("altura", 2 * tam), vertices=96)
    else:
        bpy.ops.mesh.primitive_plane_add(size=tam)
    obj = bpy.context.object
    if forma in ("toro", "esfera"):
        bpy.ops.object.shade_smooth()
    return obj


def aplicar(obj, chave):
    if "posicao" in chave:
        obj.location = chave["posicao"]
    if "rotacao" in chave:  # em graus
        obj.rotation_euler = [math.radians(g) for g in chave["rotacao"]]
    if "escala" in chave:
        obj.scale = chave["escala"]


def animar(obj, dados, ini, fim, fps):
    canais = {"posicao": "location", "rotacao": "rotation_euler", "escala": "scale"}
    for chave in dados.get("keyframes", []):
        aplicar(obj, chave)
        for nome, canal in canais.items():
            if nome in chave:
                obj.keyframe_insert(canal, frame=chave["frame"])
    f = dados.get("flutuar")
    if f:  # animação procedural: sobe e desce num movimento suave
        base = obj.location.z
        for quadro in range(ini, fim + 1, 2):
            fase = 2 * math.pi * (quadro - ini) / (f["segundos"] * fps)
            obj.location.z = base + f["altura"] * math.sin(fase)
            obj.keyframe_insert("location", index=2, frame=quadro)


def montar(spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    cena = bpy.context.scene
    cena.name = spec["nome"]
    ini, fim = spec["frames"]["inicio"], spec["frames"]["fim"]
    cena.frame_start, cena.frame_end, cena.render.fps = ini, fim, spec["fps"]
    cena.render.resolution_x, cena.render.resolution_y = spec["resolucao"]
    cena.render.resolution_percentage = 100
    cena["amostras"] = spec.get("amostras", 64)

    col_obj, col_luz, col_cam, col_txt = (nova_colecao(n) for n in ("Objetos", "Luzes", "Camera", "Legendas"))

    def guardar(obj, colecao):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        colecao.objects.link(obj)

    ilum = spec["iluminacao"]
    mundo = bpy.data.worlds.new("Mundo")
    if mundo.node_tree is None:
        mundo.use_nodes = True
    fundo = next(n for n in mundo.node_tree.nodes if n.type == "BACKGROUND")
    fundo.inputs["Color"].default_value = (*ilum.get("fundo", [0.01, 0.01, 0.02]), 1)
    fundo.inputs["Strength"].default_value = ilum.get("forca_fundo", 1)
    cena.world = mundo

    for d in spec["objetos"]:
        obj = criar_forma(d)
        obj.name = d["nome"]
        guardar(obj, col_obj)
        obj.data.materials.append(material(d["nome"], d.get("material", {})))
        aplicar(obj, d)
        animar(obj, d.get("animacao", {}), ini, fim, spec["fps"])

    cam = spec["camera"]
    alvo = bpy.data.objects.new("Alvo", None)
    alvo.location = cam.get("alvo", [0, 0, 1])
    col_cam.objects.link(alvo)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.lens = cam.get("lente", 50)
    col_cam.objects.link(camera)
    if cam.get("tipo", "orbital") == "orbital":
        camera.parent = alvo
        camera.location = (0, -cam.get("raio", 8), cam.get("altura", 2))
        inicial = math.radians(cam.get("angulo", 0))
        for quadro, voltas in ((ini, 0), (fim + 1, cam.get("voltas", 1))):  # fim + 1: o ciclo fecha sem repetir quadro
            alvo.rotation_euler = (0, 0, inicial + 2 * math.pi * voltas)
            alvo.keyframe_insert("rotation_euler", frame=quadro)
    else:
        camera.location = cam.get("posicao", [0, -8, 3])
        animar(camera, {"keyframes": cam.get("keyframes", [])}, ini, fim, spec["fps"])
    mira = camera.constraints.new("TRACK_TO")
    mira.target = alvo
    cena.camera = camera

    for i, d in enumerate(ilum.get("luzes", []), 1):
        dados = bpy.data.lights.new(f"Luz {i}", d.get("tipo", "AREA"))
        dados.energy, dados.color = d.get("energia", 500), d.get("cor", [1, 1, 1])
        if dados.type == "AREA":
            dados.size = d.get("tamanho", 3)
        luz = bpy.data.objects.new(f"Luz {i}", dados)
        luz.location = d["posicao"]
        luz.constraints.new("TRACK_TO").target = alvo
        col_luz.objects.link(luz)

    # Narrativa: cada beat vira um marcador na linha do tempo e, se tiver legenda, um texto preso à câmera.
    largura, altura = spec["resolucao"]
    for i, beat in enumerate(spec.get("beats", []), 1):
        nome = beat.get("nome", f"beat {i}")
        cena.timeline_markers.new(nome, frame=beat["inicio"])
        if not beat.get("legenda"):
            continue
        curva = bpy.data.curves.new(f"Legenda {i}", "FONT")
        curva.body, curva.align_x, curva.align_y = beat["legenda"], "CENTER", "CENTER"
        meia_largura = camera.data.sensor_width / camera.data.lens / 2 * min(1, largura / altura)
        meia_altura = meia_largura * altura / largura
        curva.size = meia_altura * 0.16
        legenda = bpy.data.objects.new(f"Legenda {i}", curva)
        curva.materials.append(material(f"Legenda {i}", {"cor": [1, 1, 1], "brilho": 1.2}))
        col_txt.objects.link(legenda)
        legenda.parent = camera
        legenda.location = (0, -meia_altura * 0.78, -1)
        bpy.context.view_layer.update()
        if legenda.dimensions.x > meia_largura * 1.8:
            curva.size *= meia_largura * 1.8 / legenda.dimensions.x
        for quadro, escondida in ((ini - 1, True), (beat["inicio"], False), (beat["fim"] + 1, True)):
            legenda.hide_render = legenda.hide_viewport = escondida
            legenda.keyframe_insert("hide_render", frame=quadro)
            legenda.keyframe_insert("hide_viewport", frame=quadro)
    cena.frame_set(ini)
    return cena


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="build_scene.py")
    p.add_argument("--spec", required=True)
    p.add_argument("--out-blend", required=True)
    a = p.parse_args(argv)
    destino = Path(a.out_blend).resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    montar(ler_spec(a.spec))
    bpy.context.preferences.filepaths.save_version = 0  # sem .blend1
    bpy.ops.wm.save_as_mainfile(filepath=str(destino))
    print(f"[estudio] cena salva em {destino}", flush=True)


if __name__ == "__main__":
    main()
