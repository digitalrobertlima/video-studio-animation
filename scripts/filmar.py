"""Grava um filme feito com os modelos de cena: voz, sons, música, legenda e imagem. Quem chama é o estudio.py.

Não usa internet, conta nem IA de fora. A única coisa baixada, uma vez, é a voz ou o reconhecedor de fala, se a pessoa escolher.
O desenho é feito pelo Edge ou Chrome que já está no computador, com um perfil vazio e sem extensões: as abas,
as senhas e a carteira da pessoa ficam em outro lugar. O navegador só conversa com este programa, dentro do computador.
"""
import difflib
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import estudio
import roteiro
import saude

RAIZ = Path(__file__).resolve().parent.parent
TRILHA = RAIZ / "mapa" / "trilha.m4a"
PIPER = "piper-tts==1.9.3"
VOZ = "https://huggingface.co/rhasspy/piper-voices/resolve/8d2c956a41f53fda9e69322732b123196795ab29/pt/pt_BR/cadu/medium/"
ARQUIVOS = {"pt_BR-cadu-medium.onnx": "d5a662e3f606d5a49dd29ba9ce90c304ae45dd9543f8b0c773bcb0de282499de",
            "pt_BR-cadu-medium.onnx.json": "28c27ae86debf5e304176c5be533bbb3a483e456f42272eeb7dbfede48dae741"}
Falha = estudio.Falha


# ---- voz ----
def falado(t):
    """Como se lê em voz alta: R$ 800 vira 800 reais."""
    def reais(m):
        if m[2]:
            return f"{m[1]} {m[2]} de reais" if m[2] != "mil" else f"{m[1]} mil reais"
        inteiro, _, cents = m[1].replace(".", "").partition(",")
        return f"{inteiro} {'real' if inteiro == '1' else 'reais'}" + (f" e {int(cents)} centavos" if cents and int(cents) else "")
    t = re.sub(r"R\$\s?(\d[\d.]*(?:,\d+)?)(?:\s(mil|milhões|milhão|bilhões|bilhão)\b)?", lambda m: reais((m[0], m[1].rstrip("."), m[2])) + ("." if m[1].endswith(".") else ""), t)
    return re.sub(r"\s?%", " por cento", re.sub(r"(\d)\.(\d{3})(?!\d)", r"\1\2", t))


def baixar_voz(trabalho):
    """Baixa a voz uma vez e confere que é exatamente a que foi testada."""
    pasta = trabalho / "voz"
    pasta.mkdir(exist_ok=True)
    for nome, soma in ARQUIVOS.items():
        if (pasta / nome).is_file():
            continue
        novo = pasta / f"{nome}.novo"
        try:
            with urllib.request.urlopen(VOZ + nome, timeout=60) as r, open(novo, "wb") as f:
                shutil.copyfileobj(r, f)
        except OSError as erro:
            raise Falha(f"Não consegui baixar a voz do computador ({erro}). Confira a internet, ou faça o vídeo com a sua voz ou só com legenda.") from erro
        if hashlib.sha256(novo.read_bytes()).hexdigest() != soma:
            novo.unlink()
            raise Falha("A voz chegou com defeito. Tente de novo.")
        novo.replace(pasta / nome)
    return pasta


def voz_do_computador(cenas, pasta, trabalho, log, env, progresso):
    import finalizar
    if not (trabalho / "voz" / "instalado.txt").is_file():
        progresso.mudar(estado="baixando")
    try:
        programa = finalizar.instalar(trabalho / "voz", PIPER, log)
    except Falha as erro:
        raise Falha("Não consegui instalar a voz do computador. Confira a internet, ou faça o vídeo com a sua voz ou só com legenda.\n\n" + str(erro)) from erro
    modelo = baixar_voz(trabalho)
    progresso.mudar(estado="montando")
    r = {"voz": "cadu", "entrada": 0.25, "final": 1.2, "pausa": 0.3, "respiro": 0.25, "velocidade": 1.05,
         "cenas": [{"id": f"c{i}", "fala": falado(c["fala"])} for i, c in enumerate(cenas)]}
    (pasta / "roteiro-voz.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    estudio.rodar([sys.executable, RAIZ / "scripts" / "narrar.py", pasta / "roteiro-voz.json", pasta / "narracao", "--modelo", modelo], log, {**env, **programa})
    t = json.loads((pasta / "narracao" / "tempos.json").read_text(encoding="utf-8"))
    inicios = {}
    for f in t["frases"]:
        inicios.setdefault(f["cena"], f["inicio"])
    fs = [{"inicio": inicios[x["id"]], "ate": x["fala_ate"], "fala": c["fala"]} for x, c in zip(t["cenas"], cenas)]
    return pasta / "narracao" / "voz.wav", {"frases": fs, "fim": t["cenas"][-1]["fim"]}


def letras(t):
    import unicodedata
    return "".join(x for x in unicodedata.normalize("NFD", t.lower()) if x.isalnum())


def encaixar(cenas, ouvidas, fim):
    """Descobre quando cada palavra do roteiro foi dita na gravação. O que o ouvido não entendeu fica entre as vizinhas."""
    import numpy as np
    escritas = [(i, p) for i, c in enumerate(cenas) for p in c["fala"].split()]
    a, b = [letras(p) or "-" for _, p in escritas], [letras(o["p"]) for o in ouvidas]
    onde, certas = {}, 0
    for tipo, a0, a1, b0, b1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tipo == "equal":
            certas += a1 - a0
            onde.update({a0 + k: ouvidas[b0 + k]["t"] for k in range(a1 - a0)})
        elif tipo == "replace":  # "R$ 800" e "800 reais": o trecho é o mesmo, dividido por igual
            t0, t1 = ouvidas[b0]["t"], ouvidas[b1 - 1]["ate"]
            onde.update({a0 + k: t0 + (t1 - t0) * k / (a1 - a0) for k in range(a1 - a0)})
    if certas < 0.4 * len(a):
        raise Falha("A gravação não parece ser deste texto. Grave lendo o texto do vídeo, do começo ao fim, na mesma ordem.")
    k = sorted(onde)
    quando = np.maximum.accumulate(np.interp(range(len(a)), k, [onde[x] for x in k])).round(3).tolist()
    fs, n = [], 0
    for c in cenas:
        q = len(c["fala"].split())
        fs.append({"inicio": quando[n], "palavras": quando[n:n + q], "fala": c["fala"]})
        n += q
    for f, depois in zip(fs, [*fs[1:], None]):
        ultima = max((o["ate"] for o in ouvidas if o["t"] <= (depois["inicio"] - 0.05 if depois else fim)), default=fim)
        f["ate"] = round(min(max(ultima, f["palavras"][-1] + 0.2), depois["inicio"] if depois else fim), 3)
    return fs


def minha_voz(cenas, gravacao, pasta, trabalho, log, env, progresso):
    import finalizar
    import wave
    if not gravacao.is_file():
        raise Falha("A sua gravação não está mais no computador. Envie de novo.")
    if not (trabalho / "ouvido" / "instalado.txt").is_file():
        progresso.mudar(estado="baixando")
    ouvido = finalizar.preparar_ouvido(trabalho, log)
    progresso.mudar(estado="ouvindo")
    bruta, ouvidas = pasta / "bruta.wav", pasta / "ouvidas.json"
    estudio.rodar([env["FFMPEG"], "-v", "error", "-y", "-i", gravacao, "-vn", "-ac", "1", "-ar", "48000", bruta], log)
    if not ouvidas.is_file():
        estudio.rodar([sys.executable, Path(__file__), "ouvir", bruta, ouvidas], log, {**env, **ouvido})
    ditas = json.loads(ouvidas.read_text(encoding="utf-8"))
    if not ditas:
        raise Falha("Não ouvi nenhuma palavra na gravação. Confira se o microfone gravou.")
    comeco, final = max(0, ditas[0]["t"] - 0.25), ditas[-1]["ate"] + 1.2
    ditas = [{**o, "t": round(o["t"] - comeco, 3), "ate": round(o["ate"] - comeco, 3)} for o in ditas]
    voz = pasta / "voz.wav"  # começa na primeira palavra e termina logo depois da última
    estudio.rodar([env["FFMPEG"], "-v", "error", "-y", "-i", bruta, "-af", f"atrim=start={comeco:.3f}:end={final - 0.7:.3f},asetpts=PTS-STARTPTS,apad", "-t", f"{final - comeco:.3f}", voz], log)
    with wave.open(str(voz)) as w:
        fim = round(w.getnframes() / w.getframerate(), 3)
    return voz, {"frases": encaixar(cenas, ditas, ditas[-1]["ate"]), "fim": fim}


# ---- imagem ----
def achar_navegador():
    casas = [Path(os.environ[v]) for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if os.environ.get(v)]
    lista = [c / x for x in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe") for c in casas] if estudio.WINDOWS else [
        Path("/usr/bin/google-chrome"), Path("/usr/bin/chromium"), Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    return estudio.achar("chromium", "CHROME", lista, "Instale o Microsoft Edge ou o Google Chrome.")


def fotografar(pedido, guardar, log, sons=None, esperar=lambda: None, prazo=240):
    """Abre a página do filme num navegador invisível e recebe um JPEG por quadro. Devolve o que a página reclamou, ou None."""
    segredo, estado = secrets.token_urlsafe(16), {"erro": None, "visto": time.time()}
    fim = threading.Event()

    class Pagina(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def responder(self, corpo=b"", tipo="text/plain", codigo=200):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def caminho(self):
            c = self.path.split("?")[0]
            return c.removeprefix(f"/{segredo}/") if c.startswith(f"/{segredo}/") else None

        def do_GET(self):
            c = self.caminho()
            estado["visto"] = time.time()
            if c == "mapa/pedido.json":
                return self.responder(json.dumps(pedido).encode(), "application/json")
            achado = roteiro.da_pagina(c) if c else None
            return self.responder(achado[0].read_bytes(), achado[1]) if achado else self.responder(codigo=404 if c else 403)

        def do_POST(self):
            c, tamanho = self.caminho(), int(self.headers.get("Content-Length") or 0)
            if not c or tamanho > 40_000_000:
                self.close_connection = True
                return self.responder(codigo=403)
            corpo = self.rfile.read(tamanho)
            estado["visto"] = time.time()
            m = re.fullmatch(r"mapa/quadro/(\d+)", c)
            try:
                if m:
                    guardar(int(m[1]), corpo)
                    estado["segura"] = True
                    esperar()  # a página só faz o próximo quadro depois da resposta: é aqui que o freio do calor segura
                    estado.update(segura=False, visto=time.time())
                elif c == "mapa/sons" and sons:
                    sons(json.loads(corpo))
                elif c == "mapa/fim":
                    fim.set()
                elif c == "mapa/erro":
                    estado["erro"] = estado["erro"] or corpo.decode("utf-8", "replace")[:2000]
                    fim.set()
            except Exception as erro:
                estado["erro"] = f"{type(erro).__name__}: {erro}"
                fim.set()
                return self.responder(codigo=500)
            self.responder()

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Pagina)
    servidor.daemon_threads = True
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    perfil = tempfile.mkdtemp(prefix="estudio-navegador-")
    comando = [achar_navegador(), "--headless=new", f"--user-data-dir={perfil}", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
               "--disable-background-networking", "--disable-component-update", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--mute-audio",
               "--no-proxy-server", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader", "--window-size=400,400", *os.environ.get("ESTUDIO_NAVEGADOR", "").split(),
               f"http://127.0.0.1:{servidor.server_port}/{segredo}/mapa/modelos.html?gravar=1"]
    with open(log, "a", encoding="utf-8") as saida:
        p = subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=saida, stderr=saida)
        try:
            while not fim.wait(0.5):
                if time.time() - estado["visto"] > prazo and not estado.get("segura"):
                    estado["erro"] = "O navegador parou de responder."
                    break
                if p.poll() not in (None, 0):
                    estado["erro"] = f"O navegador fechou com o código {p.returncode}."
                    break
        finally:
            if estudio.WINDOWS:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
            else:
                p.terminate()
            try:
                p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                p.kill()
            servidor.shutdown()
            servidor.server_close()
            for _ in range(5):  # no Windows, os arquivos do perfil demoram um pouco para soltar
                shutil.rmtree(perfil, ignore_errors=True)
                if not os.path.exists(perfil):
                    break
                time.sleep(0.5)
    return estado["erro"]


# ---- som ----
def misturar(voz, efeitos, fim, destino, ffmpeg, log):
    """A música fica baixa e abaixa mais enquanto há fala. Volumes aprovados no vídeo do golpe do Pix."""
    est = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    entradas = ["-stream_loop", "-1", "-i", TRILHA, "-i", efeitos, *(["-i", voz] if voz else [])]
    musica = f"[0:a]{est},atrim=0:{fim},asetpts=PTS-STARTPTS,volume={'-3' if voz else '3'}dB,afade=t=out:st={max(0, fim - 1.5):.2f}:d=1.5"
    if voz:
        filtro = (f"[2:a]{est},highpass=f=80,equalizer=f=300:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1:g=2.5,acompressor=threshold=0.1:ratio=3:attack=6:release=140:makeup=1.4,"
                  f"loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000,apad,atrim=0:{fim},asplit=2[voz][guia];{musica}[m];[m][guia]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=600[b];"
                  f"[1:a]{est},volume=0.45[fx];[voz][b][fx]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[f]")
    else:
        filtro = f"{musica}[m];[1:a]{est},volume=0.8[fx];[m][fx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[f]"
    estudio.rodar([ffmpeg, "-v", "error", "-y", *entradas, "-filter_complex", filtro, "-map", "[f]", "-t", fim, "-c:a", "aac", "-b:a", "192k", destino], log)


# ---- tudo ----
def digital(spec, dados, a, trabalho):
    h = hashlib.sha256(f"{a.fps}|{a.escala}".encode())
    for f in (spec, RAIZ / "mapa" / "modelos.js", RAIZ / "mapa" / "modelos.html", RAIZ / "mapa" / "estudio.js", *([gravacao(trabalho, dados)] if dados["voz"] == "minha" else [])):
        h.update(f.read_bytes() if f.is_file() else b"")
    return h.hexdigest()[:8]


def gravacao(trabalho, dados):
    return trabalho / "vozes" / re.sub(r"[^0-9a-f]", "", str(dados.get("gravacao")))


def produzir(a, trabalho, progresso, spec, dados):
    cenas, fps = roteiro.conferir(dados.get("cenas")), a.fps or dados["fps"]
    nome = f"{spec.stem}-previa" if a.previa else spec.stem
    progresso.mudar(cena=spec.stem, fps=fps, motor="modelos", estado="montando")
    ffmpeg = Path(estudio.achar("ffmpeg", "FFMPEG", [], "No Windows: winget install Gyan.FFmpeg, e abra um terminal novo.")).as_posix()
    achar_navegador()  # confere antes de gastar tempo com a voz
    pasta, log = trabalho / f"{nome}-{digital(spec, dados, a, trabalho)}", a.saida / "log.txt"
    frames = pasta / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONUTF8": "1", "FFMPEG": ffmpeg}
    voz, t = None, roteiro.tempos(cenas)
    if dados["voz"] == "computador":
        voz, t = voz_do_computador(cenas, pasta, trabalho, log, env, progresso)
    elif dados["voz"] == "minha":
        voz, t = minha_voz(cenas, gravacao(trabalho, dados), pasta, trabalho, log, env, progresso)
    for f in t["frases"]:
        f["corte"] = round(max(0, f["inicio"] - 0.15), 3)
    saude.gravar(pasta / "tempos.json", t)
    total, sons = max(1, round(t["fim"] * fps)), pasta / "sons.json"
    largura = round(dados["resolucao"][0] * a.escala)
    freio, trava, ultimo = trabalho / "freio.json", threading.Lock(), [time.time()]

    def faltam():
        return [q for q in range(1, total + 1) if not (frames / f"{q:05d}.jpg").is_file()]

    def guardar(n, jpeg):
        novo = frames / f"{n}.tmp"
        novo.write_bytes(jpeg)
        novo.replace(frames / f"{n:05d}.jpg")
        with trava:
            agora = time.time()
            progresso.ler_linha(f"[estudio] quadro {n} pronto em {agora - ultimo[0]:.2f} s")
            ultimo[0] = agora

    def freada():
        """Cada navegador tem a sua: descansa o que o ritmo pede e segura enquanto esquenta, pausa ou falta bateria."""
        meu = [time.time()]

        def esperar():
            ordem = saude.ler(freio, {"parar": True})
            time.sleep(min(5, (time.time() - meu[0]) * (ordem.get("descanso") or 0)))
            while ordem.get("parar"):
                time.sleep(1)
                ordem = saude.ler(freio, {"parar": True})
                ultimo[0] = time.time()
            meu[0] = time.time()
        return esperar

    def anotar_sons(lista):
        sons.write_text(json.dumps({"sons": lista}), encoding="utf-8")

    def gravar(quais, erros, com_sons):
        esperar = freada()
        esperar()
        erros.append(fotografar({"roteiro": {"formato": dados["formato"], "cenas": cenas}, "tempos": t, "largura": largura, "sub": 2 if a.previa else 4, "fps": fps, "quadros": quais, "sons": com_sons},
                                guardar, log, anotar_sons, esperar))
    seguidas, partes = 0, 0
    while (falta := faltam()) or not sons.is_file():
        progresso.mudar(estado="renderizando", pasta=pasta.name, total=total, feitos=total - len(falta), quadro=falta[0] - 1 if falta and falta[0] > 1 else None)
        antes, erros = len(progresso.todos), []
        # Quatro quadros de teste dizem se a placa de vídeo está ajudando. Se não estiver, até três navegadores dividem o trabalho no processador.
        lotes = [falta[k::partes] for k in range(partes)] if partes else [falta[:4]]
        fios = [threading.Thread(target=gravar, args=(x, erros, not k and not sons.is_file()), daemon=True) for k, x in enumerate(lotes) if x or not k]
        ultimo[0] = time.time()
        for f in fios:
            f.start()
        for f in fios:
            f.join()
        novos, erro = progresso.todos[antes:], next((e for e in erros if e), None)
        if not partes:
            partes = min(3, max(1, (os.cpu_count() or 2) - 1)) if sorted(novos[1:] or [9])[0] > 0.4 else 1
        seguidas = 0 if novos else seguidas + 1
        if erro:
            print(f"[estudio] {erro}", flush=True)
        if seguidas >= 2 and (faltam() or not sons.is_file()):
            raise Falha(f"O navegador não conseguiu desenhar o vídeo. {erro or ''}")
    progresso.mudar(estado="juntando")
    estudio.rodar([sys.executable, RAIZ / "scripts" / "sons.py", sons, t["fim"], pasta / "efeitos.wav"], log, env)
    misturar(voz, pasta / "efeitos.wav", t["fim"], pasta / "som.m4a", ffmpeg, log)
    video = a.saida / f"{nome}.mp4"
    estudio.rodar([ffmpeg, "-v", "error", "-y", "-framerate", fps, "-i", frames / "%05d.jpg", "-i", pasta / "som.m4a", "-frames:v", total, "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                   "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                   "-c:a", "copy", "-movflags", "+faststart", video], log)
    capa = min(total, round((t["frases"][0]["corte"] + (t["frases"][1]["corte"] if len(cenas) > 1 else t["fim"])) * 0.6 * fps) or 1)
    estudio.rodar([ffmpeg, "-v", "error", "-y", "-i", frames / f"{capa:05d}.jpg", pasta / "capa.png"], log)
    todos = sorted(progresso.todos)
    saude.gravar(pasta / "ficha.json", {"cena": spec.stem, "qualidade": "previa" if a.previa else "final", "fps": fps, "quadros": total,
                                        "por_quadro": todos[len(todos) // 2] if todos else saude.ler(pasta / "ficha.json", {}).get("por_quadro")})
    shutil.copyfile(video, pasta / "video.mp4")
    progresso.mudar(estado="pronto")
    print(f"[estudio] FIM: {video}", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["ouvir"]:  # roda com o reconhecedor de fala no caminho do Python
        import legendas
        Path(sys.argv[3]).write_text(json.dumps(legendas.ouvir(sys.argv[2]), ensure_ascii=False), encoding="utf-8")
    else:
        sys.exit(__doc__)
