"""Troca a voz de um episódio pronto sem renderizar de novo.

Uso: python scripts/encaixar.py specs/episodios/01-caderno.json video.mp4 tempos.json som.m4a saida.mp4

O campo `marcas` da spec diz em que quadro cada frase começa no vídeo pronto. O tempos.json diz em
que segundo ela começa na voz nova: {"venda": 1.4, "folha": 4.9, ..., "total": 32.6}. Cada trecho é
acelerado ou freado para casar com a fala. Acima de 25% o movimento fica estranho, e o programa avisa.
"""
import json
import subprocess
import sys


def trechos(spec, tempos):
    """[(nome, começo e fim em quadros no vídeo pronto, segundos na voz nova)]"""
    fps, marcas = spec["fps"], spec["marcas"]
    if set(marcas) != set(tempos) - {"total"}:
        sys.exit(f"[encaixar] as marcas não batem: spec {sorted(marcas)}, tempos {sorted(tempos)}")
    pontos = [("abertura", 0, 0.0)] + sorted(((n, q - 1, tempos[n]) for n, q in marcas.items()), key=lambda p: p[1])
    pontos.append(("", spec["frames"]["fim"], tempos["total"]))
    saida = []
    for (nome, q0, t0), (_, q1, t1) in zip(pontos, pontos[1:]):
        if q1 <= q0:
            continue
        if round(t1 * fps) <= round(t0 * fps):
            sys.exit(f"[encaixar] tempo fora de ordem depois de '{nome}'")
        saida.append((nome, q0, q1, (round(t1 * fps) - round(t0 * fps)) / fps))
    return saida


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    spec, tempos = (json.load(open(c, encoding="utf-8")) for c in (sys.argv[1], sys.argv[3]))
    video, som, destino = sys.argv[2], sys.argv[4], sys.argv[5]
    fps, partes, nomes = spec["fps"], [], []
    for i, (nome, q0, q1, dura) in enumerate(trechos(spec, tempos)):
        fator = dura * fps / (q1 - q0)
        aviso = "  <- acima de 25%, vale renderizar este trecho de novo" if abs(fator - 1) > 0.25 else ""
        print(f"[encaixar] {nome}: {(q1 - q0) / fps:.2f} s -> {dura:.2f} s{aviso}")
        partes.append(f"[0:v]trim=start_frame={q0}:end_frame={q1},setpts=(PTS-STARTPTS)*{fator:.6f},fps={fps},"
                      f"tpad=stop_mode=clone:stop=3,trim=end_frame={round(dura * fps)},setpts=PTS-STARTPTS[v{i}]")
        nomes.append(f"[v{i}]")
    filtro = ";".join(partes) + f";{''.join(nomes)}concat=n={len(nomes)}:v=1[v]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-i", som, "-filter_complex", filtro, "-map", "[v]", "-map", "1:a",
                    "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "copy", "-t", str(tempos["total"]),
                    "-movflags", "+faststart", destino], check=True)
    print(f"[encaixar] pronto: {destino}")


main()
