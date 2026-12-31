"""Roda, na fila do painel, as duas etapas do acabamento: ouvir a voz (legendas.py) e gravar os vídeos finais (acabar.py).

Uso: python scripts/finalizar.py ouvir|acabar PASTA_DO_ACABAMENTO SAIDA
Segue as mesmas regras do render: um trabalho por vez, só começa com o computador frio, e guarda o erro em SAIDA/erro.txt.
"""
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import ajudar
import estudio
import saude

RAIZ = Path(__file__).resolve().parent.parent
OUVIDO = "faster-whisper==1.2.1"


def pip():
    """O pip deste Python ou, se ele não tiver, o que vem guardado dentro dele. Assim não grava nada em Arquivos de Programas."""
    if subprocess.run([sys.executable, "-m", "pip", "--version"], capture_output=True).returncode == 0:
        return {}
    import ensurepip
    guardado = next((Path(ensurepip.__file__).parent / "_bundled").glob("pip-*.whl"), None)
    if not guardado:
        raise estudio.Falha("Este Python não tem o pip, e sem ele não dá para baixar o reconhecedor de fala.")
    return {"PYTHONPATH": str(guardado)}


def instalar(pasta, pacote, log):
    """Baixa um programa uma vez, numa pasta só dele. Apagar a pasta desfaz tudo."""
    pronto = pasta / "instalado.txt"
    if not pronto.is_file() or pronto.read_text(encoding="utf-8") != pacote:
        nova = pasta / "programa.novo"
        shutil.rmtree(nova, ignore_errors=True)
        nova.mkdir(parents=True)
        # Só pacotes prontos (--only-binary): nada é compilado nem executado na instalação.
        estudio.rodar([sys.executable, "-m", "pip", "install", "--no-input", "--disable-pip-version-check", "--only-binary", ":all:",
                       "--target", nova, pacote], log, {**os.environ, **pip()})
        shutil.rmtree(pasta / "programa", ignore_errors=True)
        nova.rename(pasta / "programa")
        pronto.write_text(pacote, encoding="utf-8")
    return {"PYTHONPATH": str(pasta / "programa")}


def preparar_ouvido(trabalho, log):
    pasta = trabalho / "ouvido"
    return {**instalar(pasta, OUVIDO, log), "HF_HOME": str(pasta / "modelo"), "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DISABLE_XET": "1", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1"}


def esperar_frio(freio):
    while saude.ler(freio, {"parar": True}).get("parar"):  # sem resposta do vigia ainda, também espera
        time.sleep(1)


def fazer(etapa, pasta, trabalho, log, progresso, freio):
    env = {**os.environ, "PYTHONUTF8": "1", "FFMPEG": Path(estudio.achar("ffmpeg", "FFMPEG", [], "No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")).as_posix()}
    scripts = RAIZ / "scripts"
    esperar_frio(freio)
    if etapa == "ouvir":
        if not (trabalho / "ouvido" / "instalado.txt").is_file():
            progresso.mudar(estado="baixando")
        env.update(preparar_ouvido(trabalho, log))
        progresso.mudar(estado="ouvindo")
        esperar_frio(freio)
        voz = pasta / "voz" if (pasta / "voz").is_file() else pasta / "origem.mp4"
        avisos = []

        def anotar(linha):
            if linha.startswith("[legendas] confira: "):
                avisos.append(linha.split(": ", 1)[1].strip())
        estudio.rodar([sys.executable, scripts / "legendas.py", pasta / "roteiro.json", voz, pasta / "palavras.json"], log, env, anotar)
        tem_roteiro = bool(saude.ler(pasta / "roteiro.json", {}).get("cenas"))
        saude.gravar(pasta / "avisos.json", avisos if tem_roteiro else [])  # sem roteiro, tudo seria "fora do roteiro"
        return "conferir"
    progresso.mudar(estado="acabando")
    novo = pasta / "pronto.novo"
    shutil.rmtree(novo, ignore_errors=True)
    estudio.rodar([sys.executable, scripts / "acabar.py", pasta / "acabamento.json", pasta / "origem.mp4", pasta / "palavras.json", novo], log, env)
    shutil.rmtree(pasta / "pronto", ignore_errors=True)
    novo.rename(pasta / "pronto")
    return "pronto"


def main():
    for fluxo in (sys.stdout, sys.stderr):
        if fluxo:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    etapa, pasta, saida = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
    trabalho, ficha = pasta.parent.parent, pasta / "ficha.json"
    saida.mkdir(parents=True, exist_ok=True)
    for velho in ("log.txt", "erro.txt"):
        (saida / velho).unlink(missing_ok=True)
    trava = estudio.travar(trabalho)
    freio = trabalho / "freio.json"
    freio.unlink(missing_ok=True)
    progresso, fim, ordem = estudio.Progresso(trabalho), threading.Event(), {}
    progresso.mudar(estado="esperando", acabado=pasta.name, cena=saude.ler(ficha, {}).get("nome"))
    threading.Thread(target=estudio.vigiar, args=(trabalho, freio, progresso, fim, ordem), daemon=True).start()
    aviso = threading.Thread(target=ajudar.avisar, args=(trabalho, progresso, ordem, fim), daemon=True)
    aviso.start()
    try:
        estado = fazer(etapa, pasta, trabalho, saida / "log.txt", progresso, freio)
        saude.gravar(ficha, {**saude.ler(ficha, {}), "estado": estado})
        progresso.mudar(estado="acabado")
    except Exception as erro:
        (saida / "erro.txt").write_text(str(erro), encoding="utf-8")
        progresso.mudar(estado="erro", erro=str(erro)[-3000:])
        return 1
    finally:
        fim.set()
        trava.close()
        aviso.join(timeout=6)
    return 0


if __name__ == "__main__":
    sys.exit(main())
