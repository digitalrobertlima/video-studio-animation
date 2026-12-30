"""Liga este computador ao painel do estúdio, para ele aparecer no celular. É só uma vez.

Uso: python scripts/ajudar.py
Pergunta o endereço e o código que aparecem na janela do painel. Depois, cada render feito aqui avisa o painel sozinho.
O painel só recebe o andamento e responde se é para pausar e em que ritmo: ele não consegue mandar tarefa nem comando para cá.
"""
import ipaddress
import json
import os
import platform
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import saude

PORTA = 8765


def nome_deste():
    return (os.environ.get("RUNNER_NAME") or platform.node() or "Computador")[:40]


def pasta_padrao():
    return Path(os.environ.get("ESTUDIO_TRABALHO") or Path.home() / "estudio-video").resolve()


def arrumar_endereco(texto):
    """Só aceita um número de rede local: a chave deste computador nunca sai para a internet."""
    texto = texto.strip()
    partes = urlsplit(texto if "://" in texto else f"http://{texto}")
    try:
        ip = ipaddress.ip_address(partes.hostname or "")
        porta = partes.port or PORTA
    except ValueError:
        raise ValueError("O endereço é parecido com http://192.168.1.10:8765") from None
    if partes.scheme != "http" or not (ip.is_private or ip.is_loopback):
        raise ValueError("O endereço precisa ser da sua rede de casa.")
    return f"http://{ip}:{porta}"


def mandar(endereco, acao, dados, chave=None):
    """Conversa direto com o painel, sem proxy. Devolve a resposta e a chave nova, se houver."""
    cab = {"Content-Type": "application/json", "X-Estudio": "1", **({"Cookie": f"estudio={chave}"} if chave else {})}
    pedido = urllib.request.Request(f"{endereco}/api/{acao}", json.dumps(dados).encode(), cab)
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(pedido, timeout=4) as r:
        m = re.match(r"estudio=([\w-]+)", r.headers.get("Set-Cookie", ""))
        return json.load(r), m[1] if m else None


def avisar(trabalho, progresso, ordem, fim):
    """Conta ao painel o que este computador faz e guarda a resposta em `ordem`. Sem painel, o trabalho segue igual."""
    ligacao = saude.ler(trabalho / "central.json", None)
    if not isinstance(ligacao, dict):
        return
    espera = 0
    while True:
        acabou = fim.wait(espera)  # uma última vez depois do fim, para o painel saber que terminou
        d = progresso.dados
        try:
            r, _ = mandar(ligacao["endereco"], "estado", {
                "nome": nome_deste(), "tarefa": d.get("cena"), "estado": d.get("estado"), "feitos": d.get("feitos"), "total": d.get("total"),
                "por_quadro": d.get("por_quadro"), "segurando": d.get("segurando"), "medida": d.get("medida")}, ligacao["chave"])
            ordem.update(pausado=r.get("pausado") is True, ritmo=r.get("ritmo") if r.get("ritmo") in saude.RITMOS else None, quando=time.time())
            espera = 4
        except (OSError, ValueError, KeyError, AttributeError):
            espera = 30
        if acabou:
            return


def main():
    for fluxo in (sys.stdout, sys.stderr):
        fluxo.reconfigure(encoding="utf-8", errors="replace")
    print("Vou ligar este computador ao painel. Olhe a janela do painel, no notebook.\n")
    try:
        endereco = arrumar_endereco(input("Endereço que aparece lá: "))
        codigo = input("Código de seis números: ")
        _, chave = mandar(endereco, "entrar", {"codigo": codigo, "ajudante": nome_deste()})
    except urllib.error.HTTPError as erro:
        try:
            sys.exit(json.load(erro)["erro"])
        except (ValueError, KeyError):
            sys.exit(f"O painel recusou ({erro.code}).")
    except ValueError as erro:
        sys.exit(str(erro))
    except OSError:
        sys.exit("Não achei o painel. Confira o endereço e se os dois computadores estão na mesma rede.")
    except (EOFError, KeyboardInterrupt):
        sys.exit("\nNada mudou.")
    trabalho = pasta_padrao()
    trabalho.mkdir(parents=True, exist_ok=True)
    if not chave or not saude.gravar(trabalho / "central.json", {"endereco": endereco, "chave": chave}):
        sys.exit("Não consegui guardar a ligação neste computador.")
    try:
        (trabalho / "central.json").chmod(0o600)
        mandar(endereco, "estado", {"nome": nome_deste(), "estado": "vazio", "medida": saude.medir()}, chave)
    except OSError:
        pass
    print(f"\nPronto. {nome_deste()} já aparece no celular, na tela PCs.")


if __name__ == "__main__":
    main()
