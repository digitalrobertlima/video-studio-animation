"""Faz o caminho inteiro: spec -> .blend -> PNG em pedaços -> MP4. O workflow e o uso local chamam este mesmo arquivo.

Uso: python scripts/estudio.py --spec specs/exemplo.json --engine EEVEE_NEXT --chunk-size 24

Só usa a biblioteca padrão. Sem Python instalado, serve o que vem dentro do Blender (ver README).
Se um pedaço falhar, erro.txt guarda o traceback completo. Rode de novo e ele continua do quadro que faltou.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path

import ajudar
import painel
import saude

RAIZ = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"
ORIGEM = "painel" if os.environ.get("ESTUDIO_PEDIDO") else "github" if os.environ.get("GITHUB_ACTIONS") else "terminal"
AVISOS = {"calor": "[estudio] esquentou: esperando esfriar", "bateria": "[estudio] bateria baixa: ligue na tomada",
          "pausa": "[estudio] pausado no painel", None: "[estudio] voltando a renderizar"}


class Falha(RuntimeError):
    pass


class Progresso:
    """Guarda num arquivo o que a página de acompanhamento mostra. Nunca derruba o render."""

    def __init__(self, trabalho):
        self.arquivo = trabalho / "progresso.json"
        self.dados = {"estado": "montando", "inicio": time.time(), "origem": ORIGEM, "pedido": os.environ.get("ESTUDIO_PEDIDO")}
        self.tempos = []
        self.todos = []
        self.trava = threading.Lock()  # o vigia da temperatura também escreve aqui

    def mudar(self, **novos):
        with self.trava:
            self.dados.update(novos, atualizado=time.time())
            saude.gravar(self.arquivo, self.dados)

    def ler_linha(self, linha):
        m = re.match(r"\[estudio\] quadro (\d+) pronto em ([\d.]+) s", linha)
        if not m:
            return
        self.todos.append(float(m[2]))
        self.tempos = self.todos[-10:]
        media = sum(self.tempos) / len(self.tempos)
        feitos, total = self.dados["feitos"] + 1, self.dados["total"]
        self.mudar(feitos=feitos, quadro=int(m[1]), por_quadro=round(media, 1))
        print(f"[estudio] {feitos} de {total} ({feitos * 100 // total}%), faltam uns {(total - feitos) * media / 60:.0f} min", flush=True)


def travar(trabalho):
    """Um render por vez neste computador, venha do painel, do GitHub ou do terminal. O sistema solta a trava se o programa morrer."""
    arquivo = open(trabalho / "render.trava", "a+")
    avisou = False
    while True:
        try:
            if WINDOWS:
                import msvcrt
                arquivo.seek(0)
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return arquivo
        except OSError:
            if not avisou:
                print("[estudio] já tem um render neste computador; esperando a vez", flush=True)
                avisou = True
            if ORIGEM != "painel":
                (trabalho / "esperando").touch()  # o painel vê isto e tira da frente o que ele mesmo inventou de fazer
            time.sleep(3)


def vigiar(trabalho, freio, progresso, fim, ordem=None):
    """Segura o render entre dois quadros quando esquenta, quando a bateria está no fim ou quando você pausa."""
    medida, calor, antes, proxima = {}, None, "começo", 0
    while not fim.is_set():
        try:
            longe = ordem or {}  # o que o painel de outro computador pediu; a pausa vence se ele sumir
            ritmo = longe.get("ritmo") or saude.ajustes(trabalho)["ritmo"]
            pausa_de_longe = longe.get("pausado") and time.time() - longe["quando"] < saude.PAUSA_VALE
            mediu = time.time() >= proxima
            if mediu:
                medida, proxima = saude.medir(), time.time() + 10
            calor = saude.motivo(medida, ritmo, calor)
            porque = "pausa" if pausa_de_longe or saude.pausa_valida(trabalho) else calor
            saude.gravar(freio, {"parar": bool(porque), "descanso": saude.RITMOS[ritmo]["descanso"]})
            if mediu or porque != antes:
                saude.ficar_acordado(porque != "bateria")
                progresso.mudar(segurando=porque, medida=medida)
                if porque != antes and (porque or antes != "começo"):
                    print(AVISOS[porque], flush=True)
                antes = porque
        except Exception as erro:  # um sensor com defeito não pode desligar a proteção de vez
            print(f"[estudio] não consegui medir a temperatura agora ({erro})", flush=True)
            fim.wait(9)
        fim.wait(1)


def ligar_painel(trabalho):
    """Põe a página no ar, se ainda não estiver, e abre no navegador deste computador se ninguém estiver olhando."""
    if os.environ.get("ESTUDIO_PAINEL") == "0":
        return
    local = f"http://127.0.0.1:{painel.PORTA}"

    def perguntar():
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"{local}/versao", timeout=2) as r:
                return json.load(r)
        except (OSError, ValueError):
            return None

    try:
        estado = perguntar()
        if not estado:
            # A página continua no ar depois do render, para você ver o vídeo. O runner fecha no fim tudo o que tem
            # RUNNER_TRACKING_ID, por isso ela nasce sem essa variável. Desliga sozinha depois de 2 horas parada.
            env = {k: v for k, v in os.environ.items() if k != "RUNNER_TRACKING_ID"}
            solto = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
            subprocess.Popen([sys.executable, str(RAIZ / "scripts" / "painel.py"), str(trabalho)], cwd=trabalho, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **solto)
            for _ in range(20):
                time.sleep(0.5)
                estado = perguntar()
                if estado:
                    break
        if not estado:
            print("[estudio] a página de acompanhamento não abriu; o render segue normal", flush=True)
            return
        print(f"[estudio] acompanhe neste computador: {local}\n"
              f"[estudio] acompanhe no celular, na mesma rede Wi-Fi: http://{painel.endereco()}:{painel.PORTA}", flush=True)
        if WINDOWS and not estado["olhando"]:
            # Mesmo cuidado aqui: o navegador herda as variáveis, e o runner fecharia a janela no fim do trabalho.
            marca = os.environ.pop("RUNNER_TRACKING_ID", None)
            try:
                webbrowser.open(local)
            finally:
                if marca:
                    os.environ["RUNNER_TRACKING_ID"] = marca
    except Exception as erro:
        print(f"[estudio] a página de acompanhamento não abriu ({erro}); o render segue normal", flush=True)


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


def rodar(comando, log, env=None, a_cada_linha=None):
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
            if a_cada_linha:
                a_cada_linha(linha)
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


def quem_monta(dados):
    """Cena simples: o JSON inteiro vira cena. Cena especial: o campo "cena" aponta para um script em cenas/."""
    if not dados.get("cena"):
        return RAIZ / "blender" / "build_scene.py"
    script = (RAIZ / dados["cena"]).resolve()
    if not script.is_relative_to(RAIZ / "cenas") or script.suffix != ".py" or not script.is_file():
        raise Falha(f"a cena deve ser um .py dentro de cenas/: {dados['cena']}")
    return script


def impressao_digital(spec, a, monta):
    """Muda quando a cena ou os scripts mudam, para nunca misturar quadros velhos com novos."""
    h = hashlib.sha256()
    for arquivo in (spec, monta, RAIZ / "blender" / "render_frames.py"):
        h.update(arquivo.read_bytes())
    h.update(f"{a.engine}|{a.samples}|{a.device}|{a.fps}|{a.escala}".encode())
    return h.hexdigest()[:8]


def produzir(a, trabalho, progresso):
    spec, dados = carregar(a.spec)
    if dados.get("filme"):  # feito com os modelos de cena: não usa o Blender
        import filmar
        return filmar.produzir(a, trabalho, progresso, spec, dados)
    monta = quem_monta(dados)
    progresso.mudar(cena=spec.stem, fps=a.fps or dados.get("fps"), motor=a.engine, estado="montando")
    ligar_painel(trabalho)
    ini, fim, fps, nome = dados["frames"]["inicio"], dados["frames"]["fim"], dados["fps"], spec.stem
    if a.fps and a.fps != fps:  # mesma duração, com menos ou mais quadros
        ini, fim, fps, nome = 1, max(1, round((fim - ini + 1) * a.fps / fps)), a.fps, f"{nome}-{a.fps}fps"
    if a.previa:
        nome = f"{spec.stem}-previa"
    audio = None
    if dados.get("audio"):
        audio = (RAIZ / dados["audio"]).resolve()
        if not audio.is_relative_to(RAIZ) or not audio.is_file():
            raise Falha(f"áudio não encontrado no repositório: {dados['audio']}")
    # Confere tudo antes: ninguém quer descobrir que falta o ffmpeg depois de horas de render.
    blender, bash = achar_blender(), achar_bash()
    ffmpeg = achar("ffmpeg", "FFMPEG", [], "No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")

    pasta = trabalho / f"{nome}-{impressao_digital(spec, a, monta)}"
    frames = pasta / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    log = a.saida / "log.txt"
    base = [blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python"]
    blend = pasta / "cena.blend"
    print(f"[estudio] quadros guardados em {frames}", flush=True)
    rodar([*base, monta, "--", "--spec", spec, "--out-blend", blend], log)

    prontos = [q for q in range(ini, fim + 1) if (frames / f"{q:05d}.png").exists()]
    progresso.mudar(estado="renderizando", pasta=pasta.name, total=fim - ini + 1, feitos=len(prontos),
                    quadro=prontos[-1] if prontos else None)
    freio = trabalho / "freio.json"
    pedacos = [(q, min(q + a.chunk_size - 1, fim)) for q in range(ini, fim + 1, a.chunk_size)]
    for n, (p, u) in enumerate(pedacos, 1):
        if all((frames / f"{q:05d}.png").exists() for q in range(p, u + 1)):
            print(f"[estudio] pedaço {n} de {len(pedacos)} já estava pronto", flush=True)
            continue
        print(f"[estudio] pedaço {n} de {len(pedacos)}: quadros {p} a {u}", flush=True)
        cmd = [*base, RAIZ / "blender" / "render_frames.py", "--", "--blend", blend, "--start", p, "--end", u,
               "--engine", a.engine, "--out", frames, "--device", a.device, "--freio", freio]
        if a.samples:
            cmd += ["--samples", a.samples]
        if a.fps:
            cmd += ["--fps", a.fps]
        if a.escala != 1:
            cmd += ["--escala", a.escala]
        rodar(cmd, log, a_cada_linha=progresso.ler_linha)
    faltam = [q for q in range(ini, fim + 1) if not (frames / f"{q:05d}.png").exists()]
    if faltam:
        raise Falha(f"faltaram quadros: {faltam}")

    progresso.mudar(estado="juntando")
    video = a.saida / f"{nome}.mp4"
    cmd = [bash, (RAIZ / "scripts" / "assemble_video.sh").as_posix(), frames.as_posix(), fps, ini, video.as_posix()]
    rodar(cmd + ([audio.as_posix()] if audio else []), log, {**os.environ, "FFMPEG": Path(ffmpeg).as_posix()})
    meio = frames / f"{(ini + fim) // 2:05d}.png"
    shutil.copyfile(meio, pasta / "capa.png")
    tempos = sorted(progresso.todos)
    saude.gravar(pasta / "ficha.json", {"cena": spec.stem, "qualidade": "previa" if a.previa else "final", "fps": fps, "quadros": fim - ini + 1,
                                        "por_quadro": tempos[len(tempos) // 2] if tempos else saude.ler(pasta / "ficha.json", {}).get("por_quadro")})
    shutil.copyfile(video, pasta / "video.mp4")
    progresso.mudar(estado="pronto")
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
    fps = env("ESTUDIO_FPS") or ""  # o formulário manda "da cena" quando não é para mudar
    p.add_argument("--fps", type=int, default=int(fps) if fps.isdigit() else None, help="padrão: o da cena; não muda a duração")
    p.add_argument("--samples", type=int)
    p.add_argument("--previa", action="store_true", default=(env("ESTUDIO_QUALIDADE") or "").startswith("previa"),
                   help="rascunho rápido: metade do tamanho, 8 amostras e 12 FPS")
    p.add_argument("--device", choices=["AUTO", "GPU", "CPU"], default="AUTO")
    p.add_argument("--saida", type=Path, default=RAIZ / "saida", help="onde ficam o MP4, o log e o erro")
    a = p.parse_args()
    a.escala = 1
    if a.previa:
        a.escala, a.samples, a.fps = 0.5, a.samples or 8, a.fps or 12
    if a.fps is not None and not 1 <= a.fps <= 60:
        p.error("--fps deve ficar entre 1 e 60")
    if a.chunk_size < 1:
        p.error("--chunk-size deve ser 1 ou mais")
    a.saida = a.saida.resolve()
    a.saida.mkdir(parents=True, exist_ok=True)
    for velho in ("log.txt", "erro.txt"):
        (a.saida / velho).unlink(missing_ok=True)
    # Fora do repositório: o checkout do GitHub limpa a pasta dele e apagaria os quadros já prontos.
    trabalho = Path(os.environ.get("ESTUDIO_TRABALHO") or Path.home() / "estudio-video").resolve()
    trabalho.mkdir(parents=True, exist_ok=True)
    trava = travar(trabalho)  # guardada numa variável: a trava vale enquanto o arquivo estiver aberto
    progresso, fim, ordem = Progresso(trabalho), threading.Event(), {}
    threading.Thread(target=vigiar, args=(trabalho, trabalho / "freio.json", progresso, fim, ordem), daemon=True).start()
    aviso = threading.Thread(target=ajudar.avisar, args=(trabalho, progresso, ordem, fim), daemon=True)
    aviso.start()
    try:
        produzir(a, trabalho, progresso)
    except Exception:
        texto = traceback.format_exc()
        progresso.mudar(estado="erro", erro=texto[-3000:])
        (a.saida / "erro.txt").write_text(texto, encoding="utf-8")
        print(texto, file=sys.stderr, flush=True)
        resumir(f"## O render falhou\n\n```text\n{texto[-6000:]}\n```\n\nO texto completo está em erro.txt, nos artifacts. "
                "Os quadros prontos ficaram guardados: rode de novo e ele continua de onde parou.\n")
        return 1
    finally:
        fim.set()
        trava.close()
        aviso.join(timeout=6)
    resumir(f"## Vídeo pronto\n\nCena: {a.spec}. Motor: {a.engine}. Baixe o MP4 nos artifacts desta página.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
