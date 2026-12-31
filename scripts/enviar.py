"""Envia um vídeo pronto para o YouTube, sempre como PRIVADO. Quem publica ou agenda é você, no YouTube Studio.

Uma vez só, no seu PC (o passo a passo está em docs/youtube.md):
  python scripts/enviar.py --entrar client_secret_XXXX.json

Para cada vídeo:
  python scripts/enviar.py FICHA.json video.mp4 [--capa capa.jpg]            só confere, não envia nada
  python scripts/enviar.py FICHA.json video.mp4 [--capa capa.jpg] --enviar   envia como privado

A FICHA.json tem "titulo", "descricao" e "infantil" (true ou false: o vídeo é feito para crianças?). Pode ter "tags" e "categoria" (27 é Educação).
Se a internet cair, rode o mesmo comando: ele continua de onde parou. Vídeo que já subiu não sobe de novo.
A autorização fica só neste PC, fora do projeto, e só permite enviar vídeos e capas. Para desfazer: python scripts/enviar.py --sair
Só usa o Python, sem instalar nada.
"""
import argparse
import base64
import hashlib
import http.client
import http.server
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def achar_pasta():
    """O Python da Microsoft Store guarda os arquivos num canto só dele. O painel usa outro Python, então procura lá também."""
    if os.environ.get("ESTUDIO_YOUTUBE"):
        return Path(os.environ["ESTUDIO_YOUTUBE"])
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config")
    pasta = local / "estudio-youtube"
    if not (pasta / "autorizacao.json").is_file():
        for outra in local.glob("Packages/PythonSoftwareFoundation.Python.*/LocalCache/Local/estudio-youtube"):
            if (outra / "autorizacao.json").is_file():
                return outra
    return pasta


PASTA = achar_pasta()
ENTRAR = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
SAIR = "https://oauth2.googleapis.com/revoke"
ENVIO = "https://www.googleapis.com/upload/youtube/v3"
PERMISSAO = "https://www.googleapis.com/auth/youtube.upload"  # a menor que serve: não lê, não muda e não apaga vídeos
PEDACO = 8 * 1024 * 1024  # precisa ser múltiplo de 256 KB
ESPERAS = (1, 2, 4, 8, 16, 32)
CAIU = (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError)


def parar(texto):
    sys.exit(f"[youtube] {texto}")


# ---------- arquivos deste PC ----------

def ler(nome, padrao=None):
    try:
        return json.loads((PASTA / nome).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return padrao


def guardar(nome, dados):
    """Grava só para o dono do PC e troca de uma vez, para não deixar arquivo pela metade."""
    if RAIZ == PASTA.resolve() or RAIZ in PASTA.resolve().parents:
        parar("a pasta da autorização não pode ficar dentro do projeto, que é aberto. Mude ESTUDIO_YOUTUBE.")
    PASTA.mkdir(parents=True, exist_ok=True, mode=0o700)
    novo = PASTA / (nome + ".novo")
    novo.unlink(missing_ok=True)
    with os.fdopen(os.open(novo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(novo, PASTA / nome)


# ---------- rede ----------

class SemDesvio(urllib.request.HTTPRedirectHandler):
    """Não segue redirecionamento: a autorização nunca vai para outro endereço. O 308 aqui quer dizer "mande o resto"."""
    def redirect_request(self, *_):
        return None

    def http_error_308(self, *_):
        return None


REDE = urllib.request.build_opener(SemDesvio)


def chamar(url, dados=None, cabecalhos=None, metodo="POST"):
    """Devolve (código, cabeçalhos, corpo), também quando o servidor responde com erro."""
    pedido = urllib.request.Request(url, data=dados, headers=cabecalhos or {}, method=metodo)
    try:
        with REDE.open(pedido, timeout=120) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        with e:
            return e.code, e.headers, e.read()


def formulario(url, **campos):
    codigo, _, corpo = chamar(url, urllib.parse.urlencode(campos).encode())
    try:
        return codigo, json.loads(corpo or b"{}")
    except ValueError:
        return codigo, {}


def motivo(corpo):
    """O que o YouTube reclamou, em uma linha."""
    try:
        erro = json.loads(corpo)["error"]
        razao = (erro.get("errors") or [{}])[0].get("reason", "")
        dica = {"quotaExceeded": "O limite de hoje acabou; tente amanhã.", "uploadLimitExceeded": "O canal chegou ao limite de envios; tente amanhã.",
                "youtubeSignupRequired": "Essa conta não tem canal. Entre de novo e escolha a conta do canal.",
                "accessNotConfigured": "Falta ligar a YouTube Data API v3 no projeto do Google (docs/youtube.md)."}.get(razao, "")
        return " ".join(x for x in (erro.get("message", ""), f"({razao})" if razao else "", dica) if x)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        return "sem explicação"


# ---------- autorização ----------

def aplicativo(caminho):
    try:
        c = json.loads(Path(caminho).read_text(encoding="utf-8"))["installed"]
        return {"client_id": c["client_id"], "client_secret": c.get("client_secret", "")}
    except FileNotFoundError:
        parar(f"não achei {caminho}")
    except (ValueError, KeyError, TypeError):
        parar("esse arquivo não é de um aplicativo do tipo 'App para computador'. Veja docs/youtube.md.")


def esperar_resposta(servidor, estado, prazo=300):
    """Espera o navegador voltar com o código. Ignora qualquer visita sem o número secreto deste pedido."""
    limite = time.monotonic() + prazo
    servidor.resposta, servidor.timeout, servidor.estado = None, 1, estado
    while servidor.resposta is None:
        if time.monotonic() > limite:
            parar("passaram 5 minutos sem resposta do navegador. Rode de novo.")
        servidor.handle_request()
    return servidor.resposta


class Volta(http.server.BaseHTTPRequestHandler):
    timeout = 5

    def do_GET(self):
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
        certo = secrets.compare_digest(q.get("state", "").encode(), self.server.estado.encode()) and ("code" in q or "error" in q)
        if certo:
            self.server.resposta = q
        self.send_response(200 if certo else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("Pronto. Pode fechar esta aba e voltar ao estúdio.".encode() if certo else b"")

    def log_message(self, *_):
        pass  # o endereço tem o código da autorização: não vai para a tela


def entrar(caminho):
    app = aplicativo(caminho)
    estado, prova = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    desafio = base64.urlsafe_b64encode(hashlib.sha256(prova.encode()).digest()).rstrip(b"=").decode()
    with http.server.HTTPServer(("127.0.0.1", 0), Volta) as servidor:
        volta = f"http://127.0.0.1:{servidor.server_port}"
        endereco = ENTRAR + "?" + urllib.parse.urlencode({
            "client_id": app["client_id"], "redirect_uri": volta, "response_type": "code", "scope": PERMISSAO, "state": estado,
            "code_challenge": desafio, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"})
        print("[youtube] abrindo o navegador. Entre na conta do canal e autorize. Se não abrir, copie este endereço no navegador deste PC:\n" + endereco)
        webbrowser.open(endereco)
        resposta = esperar_resposta(servidor, estado)
    if "code" not in resposta:
        parar("a autorização foi recusada. Nada foi guardado.")
    codigo, d = formulario(TOKEN, **app, code=resposta["code"], code_verifier=prova, grant_type="authorization_code", redirect_uri=volta)
    if codigo != 200 or "refresh_token" not in d:
        parar(f"o Google não concluiu a autorização ({d.get('error', codigo)}). Rode de novo.")
    if PERMISSAO not in d.get("scope", "").split():
        parar("faltou marcar a permissão de enviar vídeos. Rode de novo e marque a caixa.")
    guardar("autorizacao.json", {**app, "refresh_token": d["refresh_token"]})
    print(f"[youtube] autorizado. Ficou guardado só neste PC, em {PASTA}. Agora você pode apagar o arquivo que baixou do Google.")


def sair():
    a = ler("autorizacao.json")
    if not a:
        parar("não há autorização neste PC.")
    codigo, d = formulario(SAIR, token=a["refresh_token"])
    if codigo != 200 and d.get("error") != "invalid_token":
        parar("o Google não confirmou. Nada mudou; tente de novo, ou tire o acesso em https://myaccount.google.com/connections")
    (PASTA / "autorizacao.json").unlink()
    print("[youtube] autorização desfeita no Google e apagada deste PC. A lista do que já foi enviado continua.")


def conta():
    """Diz se a autorização deste PC ainda vale, sem mostrar nada dela. O código de saída serve para o painel."""
    a = ler("autorizacao.json")
    if not a:
        print("[youtube] falta autorizar este PC (docs/youtube.md)")
        return 3
    try:
        codigo, d = formulario(TOKEN, **a, grant_type="refresh_token")
    except CAIU:
        codigo, d = 599, {}
    if codigo == 200:
        print("[youtube] conta ligada")
        return 0
    if d.get("error") == "invalid_grant":
        print("[youtube] a autorização venceu ou foi retirada. Rode --entrar de novo.")
        return 4
    if codigo >= 500:
        print("[youtube] o Google não respondeu. Tente daqui a pouco.")
        return 5
    print(f"[youtube] o Google recusou o acesso ({d.get('error', codigo)})")
    return 1


class Acesso:
    """O passe curto (1 hora). Fica só na memória e é trocado quando vence."""
    def __init__(self):
        self.dados = ler("autorizacao.json") or parar("falta autorizar este PC: python scripts/enviar.py --entrar ARQUIVO.json (docs/youtube.md)")
        self.renovar()

    def renovar(self):
        codigo, d = insistir(lambda: formulario(TOKEN, **self.dados, grant_type="refresh_token"), lambda r: r[0] >= 500)
        if codigo != 200:
            parar("a autorização venceu ou foi retirada. Rode --entrar de novo." if d.get("error") == "invalid_grant" else f"o Google recusou o acesso ({d.get('error', codigo)}).")
        self.passe = d["access_token"]

    def pedir(self, url, dados=None, cabecalhos=None, metodo="POST"):
        for vez in range(2):
            r = chamar(url, dados, {**(cabecalhos or {}), "Authorization": f"Bearer {self.passe}"}, metodo)
            if r[0] != 401 or vez:
                return r
            self.renovar()


def insistir(fazer, falhou):
    """Tenta de novo, esperando cada vez mais, quando a internet cai ou o servidor falha."""
    for espera in (*ESPERAS, None):
        try:
            r = fazer()
            if not falhou(r):
                return r
            erro = f"o servidor respondeu {r[0]}"
        except CAIU as e:
            erro = f"a conexão caiu ({type(e).__name__})"
        if espera is None:
            parar(f"{erro}, e não voltou. Rode o mesmo comando mais tarde: ele continua de onde parou.")
        print(f"[youtube] {erro}. Tento de novo em {espera} s.")
        time.sleep(espera)


# ---------- ficha ----------

def conferir(ficha):
    """Transforma a ficha no pedido do YouTube. Devolve (pedido, problemas)."""
    if not isinstance(ficha, dict):
        return None, ["a ficha precisa ser um objeto { }"]
    problemas = [f"não conheço o campo “{k}”" for k in ficha if k not in ("titulo", "descricao", "tags", "categoria", "infantil")]
    titulo, descricao, tags = ficha.get("titulo", ""), ficha.get("descricao", ""), ficha.get("tags", [])
    if not isinstance(titulo, str) or not titulo.strip() or len(titulo) > 100:
        problemas.append("o título precisa ter de 1 a 100 letras")
    if not isinstance(descricao, str) or len(descricao.encode()) > 5000:
        problemas.append("a descrição passa do limite (5000 bytes; letra com acento conta como dois)")
    if any(x in str(titulo) + str(descricao) for x in "<>"):
        problemas.append("o YouTube não aceita < nem > no título e na descrição")
    if not isinstance(tags, list) or not all(isinstance(t, str) and t.strip() for t in tags):
        problemas.append("as tags precisam ser uma lista de textos")
    elif sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1) > 500:
        problemas.append("as tags somam mais de 500 letras")
    if not isinstance(ficha.get("infantil"), bool):
        problemas.append("diga em “infantil” se o vídeo é feito para crianças: true ou false")
    if problemas:
        return None, problemas
    return {
        "snippet": {"title": titulo.strip(), "description": descricao, "tags": tags, "categoryId": str(ficha.get("categoria", 27)),
                    "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
        # Sempre private. Sem este campo, o YouTube publicaria o vídeo na hora.
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": ficha["infantil"]},
    }, []


def digital(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------- envio ----------

def abrir_envio(acesso, pedido, tamanho):
    codigo, cab, corpo = insistir(lambda: acesso.pedir(
        f"{ENVIO}/videos?uploadType=resumable&part=snippet,status", json.dumps(pedido).encode(),
        {"Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(tamanho)}), lambda r: r[0] >= 500)
    if codigo != 200 or not cab.get("Location"):
        parar(f"o YouTube não aceitou o envio: {motivo(corpo)}")
    return cab["Location"]


def ja_chegou(cab):
    """"bytes=0-99" quer dizer que 100 bytes já estão lá."""
    faixa = cab.get("Range")
    return int(faixa.rsplit("-", 1)[1]) + 1 if faixa else 0


def mandar(acesso, endereco, caminho, tamanho):
    """Manda o que falta, em pedaços. Devolve o vídeo criado, ou None se o endereço do envio venceu."""
    pos, melhor, falhas = None, -1, 0
    with open(caminho, "rb") as f:
        while True:
            if pos is None or pos >= tamanho:  # não sei quanto chegou: pergunto antes de mandar
                dados, faixa = b"", f"bytes */{tamanho}"
            else:
                f.seek(pos)
                dados = f.read(PEDACO)
                faixa = f"bytes {pos}-{pos + len(dados) - 1}/{tamanho}"
            try:
                codigo, cab, corpo = acesso.pedir(endereco, dados, {"Content-Range": faixa, "Content-Type": "video/mp4"}, "PUT")
            except CAIU as e:
                codigo, corpo = 599, type(e).__name__.encode()
            if codigo in (200, 201):
                return json.loads(corpo)
            if codigo in (404, 410):
                return None
            if codigo == 308:
                perguntei, pos = pos is None, ja_chegou(cab)
                if pos > melhor:  # só conta como avanço o que chegou de novo; senão, tentaria para sempre
                    melhor, falhas = pos, 0
                    print(f"[youtube] {pos * 100 // tamanho}%")
                    continue
                if perguntei:
                    continue
            elif codigo < 500:
                parar(f"o YouTube recusou o vídeo: {motivo(corpo)}")
            pos = None
            if falhas == len(ESPERAS):
                parar("a conexão não voltou. Rode o mesmo comando mais tarde: ele continua de onde parou.")
            print(f"[youtube] o envio parou. Tento de novo em {ESPERAS[falhas]} s.")
            time.sleep(ESPERAS[falhas])
            falhas += 1


def enviar(pedido, video, marca, capa):
    acesso, tamanho = Acesso(), video.stat().st_size
    # O envio pela metade só vale para o mesmo vídeo com a mesma ficha.
    chave = marca + ":" + hashlib.sha256(json.dumps(pedido, sort_keys=True).encode()).hexdigest()[:16]
    pendentes = ler("pendentes.json", {})
    pronto = mandar(acesso, pendentes[chave], video, tamanho) if chave in pendentes else None
    if pronto is None:
        endereco = abrir_envio(acesso, pedido, tamanho)
        guardar("pendentes.json", {**pendentes, chave: endereco})
        pronto = mandar(acesso, endereco, video, tamanho) or parar("o endereço do envio venceu. Rode o mesmo comando de novo.")
    guardar("enviados.json", {**ler("enviados.json", {}), marca: {"id": pronto["id"], "titulo": pedido["snippet"]["title"], "arquivo": video.name, "canal": pronto.get("snippet", {}).get("channelTitle"), "quando": time.strftime("%Y-%m-%d %H:%M")}})
    guardar("pendentes.json", {k: v for k, v in ler("pendentes.json", {}).items() if not k.startswith(marca)})
    endereco = f"https://studio.youtube.com/video/{pronto['id']}/edit"
    if pronto.get("status", {}).get("privacyStatus") != "private":
        print(f"[youtube] ATENÇÃO: o YouTube não confirmou que o vídeo está privado. Confira agora: {endereco}")
    else:
        print(f"[youtube] enviado como privado, no canal {pronto.get('snippet', {}).get('channelTitle', '(o YouTube não disse qual)')}")
    if capa:
        por_capa(acesso, pronto["id"], capa)
    print(f"[youtube] para rever, agendar ou publicar: {endereco}")


def por_capa(acesso, video, capa):
    codigo, _, corpo = insistir(lambda: acesso.pedir(
        f"{ENVIO}/thumbnails/set?videoId={urllib.parse.quote(video)}&uploadType=media", capa.read_bytes(),
        {"Content-Type": "image/png" if capa.suffix.lower() == ".png" else "image/jpeg"}), lambda r: r[0] >= 500)
    print("[youtube] capa colocada" if codigo == 200 else f"[youtube] o vídeo subiu, mas a capa não: {motivo(corpo)}. Ponha a capa no YouTube Studio.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ficha", type=Path, nargs="?")
    p.add_argument("video", type=Path, nargs="?")
    p.add_argument("--capa", type=Path)
    p.add_argument("--enviar", action="store_true")
    p.add_argument("--entrar", metavar="ARQUIVO.json")
    p.add_argument("--sair", action="store_true")
    p.add_argument("--de-novo", action="store_true", help="envia mesmo que este vídeo já tenha subido; o de antes continua no canal")
    p.add_argument("--conta", action="store_true", help="diz se este PC está autorizado")
    a = p.parse_args()
    if a.entrar:
        return entrar(a.entrar)
    if a.sair:
        return sair()
    if a.conta:
        sys.exit(conta())
    if not a.ficha or not a.video:
        p.error("faltou a ficha ou o vídeo")
    for f in filter(None, (a.ficha, a.video, a.capa)):
        if not f.is_file() or not f.stat().st_size:
            parar(f"não achei {f}, ou está vazio")
    try:
        pedido, problemas = conferir(json.loads(a.ficha.read_text(encoding="utf-8")))
    except ValueError as e:
        parar(f"a ficha não é um JSON válido: {e}")
    if a.capa and (a.capa.suffix.lower() not in (".jpg", ".jpeg", ".png") or a.capa.stat().st_size > 50 * 1024 * 1024):
        problemas.append("a capa precisa ser .jpg ou .png de até 50 MB")
    if problemas:
        parar("corrija a ficha:\n  - " + "\n  - ".join(problemas))
    if a.video.suffix.lower() != ".mp4":
        parar("o vídeo precisa ser .mp4")
    marca = digital(a.video)
    feito = ler("enviados.json", {}).get(marca)
    if feito and not a.de_novo:
        return print(f"[youtube] este vídeo já subiu em {feito['quando']}: https://studio.youtube.com/video/{feito['id']}/edit. Nada foi enviado.")
    print(f"[youtube] título: {pedido['snippet']['title']}\n[youtube] vídeo: {a.video.name}, {a.video.stat().st_size / 1e6:.1f} MB\n"
          f"[youtube] capa: {a.capa.name if a.capa else 'nenhuma'}\n[youtube] vai subir como PRIVADO. Feito para crianças: {'sim' if pedido['status']['selfDeclaredMadeForKids'] else 'não'}")
    if not a.enviar:
        return print("[youtube] tudo certo. Nada foi enviado. Para enviar, repita com --enviar")
    enviar(pedido, a.video, marca, a.capa)


if __name__ == "__main__":
    main()
