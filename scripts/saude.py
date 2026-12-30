"""Mede a saúde da máquina e decide quando o render deve segurar. Só lê sensores: não muda nada no computador.

Tudo aqui pode faltar (sem placa NVIDIA, sem sensor): nesse caso devolve None e quem chama segue sem a medida.
"""
import ctypes
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

WINDOWS = os.name == "nt"
# Graus em que o render para e espera esfriar. "descanso" é a folga depois de cada quadro, em fração do tempo dele.
RITMOS = {
    "leve": {"placa": 70, "processador": 80, "descanso": 0.5},
    "normal": {"placa": 78, "processador": 88, "descanso": 0},
    "forte": {"placa": 84, "processador": 94, "descanso": 0},
}
ESFRIAR = 8  # só volta quando cair isto abaixo do limite, para não ficar ligando e desligando
BATERIA_MINIMA = 30
PAUSA_VALE = 60  # segundos: se o painel morrer, a pausa vence e o render não fica preso para sempre


def ler(arquivo, padrao):
    try:
        return json.loads(Path(arquivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def gravar(arquivo, dados):
    """Troca o arquivo de uma vez. No Windows a troca falha se alguém estiver lendo bem nessa hora, por isso insiste."""
    arquivo = Path(arquivo)
    temporario = arquivo.with_name(f"{arquivo.name}.{os.getpid()}.tmp")
    for _ in range(10):
        try:
            temporario.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            os.replace(temporario, arquivo)
            return True
        except OSError:
            time.sleep(0.05)
    return False


def _perguntar(comando):
    try:
        r = subprocess.run(comando, capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _numero(texto, minimo, maximo):
    try:
        n = float(texto.strip().replace(",", "."))
    except ValueError:
        return None
    return round(n) if minimo <= n <= maximo else None


def placa():
    if not shutil.which("nvidia-smi"):
        return None
    linhas = _perguntar(["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu,name", "--format=csv,noheader,nounits"]).splitlines()
    campos = linhas[0].split(",", 2) if linhas else []
    if len(campos) != 3:
        return None
    return {"graus": _numero(campos[0], 1, 130), "uso": _numero(campos[1], 0, 100), "nome": campos[2].strip()}


def processador():
    """Graus da zona térmica mais quente. No Windows é o sensor da placa-mãe, que nem todo notebook informa bem."""
    if WINDOWS:
        kelvin = _numero(_perguntar(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                     "(Get-CimInstance Win32_PerfFormattedData_Counters_ThermalZoneInformation | "
                                     "Measure-Object Temperature -Maximum).Maximum"]), 200, 400)
        graus = [kelvin - 273] if kelvin else []
    else:
        graus = []
        for zona in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
            try:
                graus.append(int(zona.read_text()) // 1000)
            except (OSError, ValueError):
                pass
    graus = [g for g in graus if 10 <= g <= 120]
    return max(graus) if graus else None


def energia():
    """{"tomada": bool, "bateria": 0 a 100 ou None}, ou None se não der para saber."""
    if WINDOWS:
        class Estado(ctypes.Structure):
            _fields_ = [("tomada", ctypes.c_ubyte), ("sinal", ctypes.c_ubyte), ("carga", ctypes.c_ubyte),
                        ("economia", ctypes.c_ubyte), ("resta", ctypes.c_ulong), ("cheia", ctypes.c_ulong)]
        e = Estado()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(e)) or e.tomada > 1:
            return None
        return {"tomada": e.tomada == 1, "bateria": e.carga if e.carga <= 100 else None}
    for b in Path("/sys/class/power_supply").glob("BAT*"):
        try:
            return {"tomada": (b / "status").read_text().strip() != "Discharging", "bateria": int((b / "capacity").read_text())}
        except (OSError, ValueError):
            pass
    return None


def memoria():
    """Porcentagem de memória em uso."""
    if WINDOWS:
        class Estado(ctypes.Structure):
            _fields_ = [("tamanho", ctypes.c_ulong), ("uso", ctypes.c_ulong), *((f"n{i}", ctypes.c_ulonglong) for i in range(7))]
        e = Estado()
        e.tamanho = ctypes.sizeof(e)
        return e.uso if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(e)) else None
    try:
        m = {l.split(":")[0]: int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()}
        return round(100 - 100 * m["MemAvailable"] / m["MemTotal"])
    except (OSError, ValueError, KeyError, IndexError):
        return None


def medir():
    p = placa()
    return {"placa": p, "processador": processador(), "energia": energia(), "quando": time.time()}


def ficar_acordado(sim):
    """Pede ao Windows para não dormir enquanto trabalha. Vale para a linha de execução que chamou, e acaba com ela."""
    if WINDOWS:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if sim else 0x80000000)


def ajustes(trabalho):
    a = ler(Path(trabalho) / "ajustes.json", {})
    a = a if isinstance(a, dict) else {}
    return {"ritmo": a["ritmo"] if a.get("ritmo") in RITMOS else "normal", "sem_parar": a.get("sem_parar") is True,
            "pausado": a.get("pausado") is True}


def pausa_valida(trabalho):
    try:
        return time.time() - (Path(trabalho) / "pausa").stat().st_mtime < PAUSA_VALE
    except OSError:
        return False


def motivo(medida, ritmo, antes):
    """Por que segurar o render agora: "bateria", "calor" ou None. `antes` é a resposta anterior."""
    e = medida.get("energia")
    if e and not e["tomada"] and e["bateria"] is not None and e["bateria"] <= BATERIA_MINIMA:
        return "bateria"
    folga = ESFRIAR if antes == "calor" else 0
    graus_placa = (medida.get("placa") or {}).get("graus")
    for graus, limite in ((graus_placa, RITMOS[ritmo]["placa"]), (medida.get("processador"), RITMOS[ritmo]["processador"])):
        if graus is not None and graus >= limite - folga:
            return "calor"
    return None
