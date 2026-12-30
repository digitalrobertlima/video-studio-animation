"""Renderiza um intervalo de quadros de um .blend em PNG.

Uso:
  blender --background --python-exit-code 1 --python blender/render_frames.py -- \
      --blend saida/cena.blend --start 1 --end 24 --engine CYCLES --out saida/frames

Quadro que já existe é pulado: dá para parar e continuar depois.

Com --fps diferente do da cena, --start e --end contam quadros do vídeo final, a partir de 1. A duração não muda:
a 12 FPS saem menos quadros, a 30 saem mais, inclusive entre dois quadros da cena.
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import bpy


def escolher_motor(cena, nome):
    # EEVEE_NEXT existiu do Blender 4.2 ao 4.5. No 5.0 o nome interno virou BLENDER_EEVEE.
    if nome == "CYCLES":
        cena.render.engine = "CYCLES"
    else:
        cena.render.engine = "BLENDER_EEVEE" if bpy.app.version >= (5, 0, 0) else "BLENDER_EEVEE_NEXT"


def configurar_cycles(cena, amostras, dispositivo, denoise):
    cena.cycles.samples = amostras
    cena.cycles.use_denoising = denoise
    if denoise:
        cena.cycles.denoiser = "OPENIMAGEDENOISE"
    cena.cycles.device = "CPU"
    if dispositivo == "CPU":
        return "CPU"
    pref = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA"):
        try:
            pref.compute_device_type = tipo
            pref.get_devices()
        except Exception:
            continue
        placas = [d for d in pref.devices if d.type == tipo]
        if placas:
            for d in pref.devices:
                d.use = d.type == tipo
            cena.cycles.device = "GPU"
            return f"{placas[0].name} ({tipo})"
    if dispositivo == "GPU":
        raise RuntimeError("nenhuma placa NVIDIA compatível encontrada; use --device AUTO ou CPU")
    return "CPU"


def respirar(freio, ultimo):
    """Antes de cada quadro: descansa, se o ritmo pedir, e espera enquanto o estudio.py mandar segurar (calor, bateria ou pausa)."""
    primeira = True
    while True:
        try:
            ordem = json.loads(Path(freio).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ordem = {}
        if primeira:
            time.sleep(min(60, ultimo * ordem.get("descanso", 0)))
            primeira = False
        elif not ordem.get("parar"):
            return
        else:
            time.sleep(1)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="render_frames.py")
    p.add_argument("--blend", required=True)
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--end", type=int, required=True)
    p.add_argument("--engine", choices=["CYCLES", "EEVEE_NEXT", "EEVEE"], default="CYCLES")
    p.add_argument("--out", required=True)
    p.add_argument("--samples", type=int, help="padrão: o valor da spec")
    p.add_argument("--device", choices=["AUTO", "GPU", "CPU"], default="AUTO")
    p.add_argument("--fps", type=int, help="padrão: o valor da spec")
    p.add_argument("--escala", type=float, default=1, help="0.5 faz metade da largura e da altura")
    p.add_argument("--freio", help="arquivo que o estudio.py usa para segurar o render entre dois quadros")
    p.add_argument("--no-denoise", action="store_true")
    a = p.parse_args(argv)
    if a.start > a.end:
        p.error("--start não pode ser maior que --end")

    bpy.ops.wm.open_mainfile(filepath=str(Path(a.blend).resolve()))
    cena = bpy.context.scene
    if a.escala != 1:  # sempre par, porque o H.264 exige
        for eixo in ("resolution_x", "resolution_y"):
            setattr(cena.render, eixo, max(2, 2 * round(getattr(cena.render, eixo) * a.escala / 2)))
    amostras = a.samples or int(cena.get("amostras", 64))
    escolher_motor(cena, a.engine)
    if a.engine == "CYCLES":
        onde = configurar_cycles(cena, amostras, a.device, not a.no_denoise)
    else:  # o EEVEE reduz ruído por conta própria, com amostras no tempo
        cena.eevee.taa_render_samples = amostras
        cena.eevee.use_raytracing = True  # sem isso, metal não reflete o chão e fica preto embaixo
        onde = "placa de vídeo"
    cena.render.image_settings.file_format = "PNG"
    cena.render.image_settings.color_mode = "RGB"
    cena.render.use_file_extension = False

    saida = Path(a.out).resolve()
    saida.mkdir(parents=True, exist_ok=True)
    print(f"[estudio] {a.engine}, {amostras} amostras, em {onde}", flush=True)
    ultimo = 0
    for quadro in range(a.start, a.end + 1):
        final = saida / f"{quadro:05d}.png"
        if final.exists():
            print(f"[estudio] quadro {quadro} já existe, pulando", flush=True)
            continue
        if a.freio:
            respirar(a.freio, ultimo)
        parcial = saida / f"parcial-{quadro:05d}.png"
        if a.fps and a.fps != cena.render.fps:
            momento = cena.frame_start + (quadro - 1) * cena.render.fps / a.fps
            cena.frame_set(math.floor(momento), subframe=momento % 1)
        else:
            cena.frame_set(quadro)
        cena.render.filepath = str(parcial)
        inicio = time.time()
        bpy.ops.render.render(write_still=True)
        os.replace(parcial, final)  # só ganha o nome final quando está inteiro
        ultimo = time.time() - inicio
        print(f"[estudio] quadro {quadro} pronto em {ultimo:.1f} s", flush=True)


if __name__ == "__main__":
    main()
