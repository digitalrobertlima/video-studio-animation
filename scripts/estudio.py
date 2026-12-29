"""Faz o caminho inteiro: spec -> .blend -> PNG em pedaços -> MP4. O workflow e o uso local chamam este mesmo arquivo.

Uso: python scripts/estudio.py --spec specs/exemplo.json --engine EEVEE_NEXT --chunk-size 24

Só usa a biblioteca padrão. Sem Python instalado, serve o que vem dentro do Blender (ver README).
Se um pedaço falhar, erro.txt guarda o traceback completo. Rode de novo e ele continua do quadro que faltou.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"


class Falha(RuntimeError):
    pass


def achar(nome, variavel, candidatos, ajuda):
    escolhido = os.environ.get(variavel)
    if escolhido:
        achado = shutil.which(escolhido)
        if achado:
            return achado
        raise Falha(f"{variavel} aponta para '{escolhido}', que não existe")
    for c in candidatos:
        if Path(c).is_file():
            return str(c)
    achado = shutil.which(nome)
    if not achado:
        raise Falha(f"não achei o {nome}. {ajuda}")
    return achado


def achar_blender():
    base = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation"
    versoes = [base / "Blender 5.2" / "blender.exe"] if WINDOWS else []
    return achar("blender", "BLENDER", versoes, "Instale o Blender 5.2 LTS ou defina a variável BLENDER.")


def achar_bash():
    # No Windows, o "bash" do PATH pode ser o do WSL, que não entende caminhos C:\. Por isso o do Git vem primeiro.
    base = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    git = [base / "Git" / "bin" / "bash.exe"] if WINDOWS else []
    if WINDOWS and not os.environ.get("ESTUDIO_BASH") and not git[0].is_file():
        raise Falha("não achei o Git para Windows, que traz o bash. Instale em https://git-scm.com/download/win")
    return achar("bash", "ESTUDIO_BASH", git, "")


def rodar(comando, log, env=None):
    """Mostra a saída ao vivo e guarda tudo no log."""
    linhas = []
    with open(log, "a", encoding="utf-8") as f:
        f.write("\n$ " + " ".join(map(str, comando)) + "\n")
        p = subprocess.Popen([str(c) for c in comando], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace", env=env, cwd=RAIZ)
        for linha in p.stdout:
            f.write(linha)
            f.flush()
            linhas.append(linha)
            print(linha, end="", flush=True)
        codigo = p.wait()
    if codigo:
        raise Falha(f"o comando terminou com código {codigo}:\n{' '.join(map(str, comando))}\n\n"
                    f"Saída completa:\n{''.join(linhas)}")


def carregar(caminho):
    spec = Path(caminho)
    spec = (spec if spec.is_absolute() else RAIZ / spec).resolve()
    if not spec.is_relative_to(RAIZ / "specs") or spec.suffix != ".json":
        raise Falha(f"a spec deve ser um .json dentro de specs/: {caminho}")
    if not spec.is_file():
        raise Falha(f"spec não encontrada: {spec}")
    return spec, json.loads(spec.read_text(encoding="utf-8"))


def impressao_digital(spec, a):
    """Muda quando a cena ou os scripts mudam, para nunca misturar quadros velhos com novos."""
    h = hashlib.sha256()
    for arquivo in (spec, RAIZ / "blender" / "build_scene.py", RAIZ / "blender" / "render_frames.py"):
        h.update(arquivo.read_bytes())
    h.update(f"{a.engine}|{a.samples}|{a.device}".encode())
    return h.hexdigest()[:8]


def produzir(a, trabalho):
    spec, dados = carregar(a.spec)
    ini, fim = dados["frames"]["inicio"], dados["frames"]["fim"]
    audio = None
    if dados.get("audio"):
        audio = (RAIZ / dados["audio"]).resolve()
        if not audio.is_relative_to(RAIZ) or not audio.is_file():
            raise Falha(f"áudio não encontrado no repositório: {dados['audio']}")
    # Confere tudo antes: ninguém quer descobrir que falta o ffmpeg depois de horas de render.
    blender, bash = achar_blender(), achar_bash()
    ffmpeg = achar("ffmpeg", "FFMPEG", [], "No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")

    pasta = trabalho / f"{spec.stem}-{impressao_digital(spec, a)}"
    frames = pasta / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    log = a.saida / "log.txt"
    base = [blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python"]
    blend = pasta / "cena.blend"
    print(f"[estudio] quadros guardados em {frames}", flush=True)
    rodar([*base, RAIZ / "blender" / "build_scene.py", "--", "--spec", spec, "--out-blend", blend], log)

    pedacos = [(q, min(q + a.chunk_size - 1, fim)) for q in range(ini, fim + 1, a.chunk_size)]
    for n, (p, u) in enumerate(pedacos, 1):
        if all((frames / f"{q:05d}.png").exists() for q in range(p, u + 1)):
            print(f"[estudio] pedaço {n} de {len(pedacos)} já estava pronto", flush=True)
            continue
        print(f"[estudio] pedaço {n} de {len(pedacos)}: quadros {p} a {u}", flush=True)
        cmd = [*base, RAIZ / "blender" / "render_frames.py", "--", "--blend", blend, "--start", p, "--end", u,
               "--engine", a.engine, "--out", frames, "--device", a.device]
        if a.samples:
            cmd += ["--samples", a.samples]
        rodar(cmd, log)
    faltam = [q for q in range(ini, fim + 1) if not (frames / f"{q:05d}.png").exists()]
    if faltam:
        raise Falha(f"faltaram quadros: {faltam}")

    video = a.saida / f"{spec.stem}.mp4"
    cmd = [bash, (RAIZ / "scripts" / "assemble_video.sh").as_posix(), frames.as_posix(), dados["fps"], ini, video.as_posix()]
    rodar(cmd + ([audio.as_posix()] if audio else []), log, {**os.environ, "FFMPEG": Path(ffmpeg).as_posix()})
    print(f"[estudio] FIM: {video}", flush=True)


def resumir(texto):
    """Escreve na página da execução no GitHub, fácil de ler pelo celular."""
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto)


def main():
    for fluxo in (sys.stdout, sys.stderr):
        fluxo.reconfigure(encoding="utf-8", errors="replace")
    # O workflow manda as escolhas por variáveis de ambiente: assim nenhum texto digitado vira comando.
    env = os.environ.get
    p = argparse.ArgumentParser()
    p.add_argument("--spec", default=env("ESTUDIO_SPEC"), required=not env("ESTUDIO_SPEC"))
    p.add_argument("--engine", choices=["CYCLES", "EEVEE_NEXT", "EEVEE"], default=env("ESTUDIO_ENGINE") or "EEVEE_NEXT")
    p.add_argument("--chunk-size", type=int, default=env("ESTUDIO_CHUNK") or 24)
    p.add_argument("--samples", type=int)
    p.add_argument("--device", choices=["AUTO", "GPU", "CPU"], default="AUTO")
    p.add_argument("--saida", type=Path, default=RAIZ / "saida", help="onde ficam o MP4, o log e o erro")
    a = p.parse_args()
    if a.chunk_size < 1:
        p.error("--chunk-size deve ser 1 ou mais")
    a.saida = a.saida.resolve()
    a.saida.mkdir(parents=True, exist_ok=True)
    for velho in ("log.txt", "erro.txt"):
        (a.saida / velho).unlink(missing_ok=True)
    # Fora do repositório: o checkout do GitHub limpa a pasta dele e apagaria os quadros já prontos.
    trabalho = Path(os.environ.get("ESTUDIO_TRABALHO") or Path.home() / "estudio-video").resolve()
    try:
        produzir(a, trabalho)
    except Exception:
        texto = traceback.format_exc()
        (a.saida / "erro.txt").write_text(texto, encoding="utf-8")
        print(texto, file=sys.stderr, flush=True)
        resumir(f"## O render falhou\n\n```text\n{texto[-6000:]}\n```\n\nO texto completo está em erro.txt, nos artifacts. "
                "Os quadros prontos ficaram guardados: rode de novo e ele continua de onde parou.\n")
        return 1
    resumir(f"## Vídeo pronto\n\nCena: {a.spec}. Motor: {a.engine}. Baixe o MP4 nos artifacts desta página.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
