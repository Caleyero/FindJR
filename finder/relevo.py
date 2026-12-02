"""
Relevo de instancias: evita que una instancia antigua siga sirviendo código viejo.

Al arrancar, si el puerto ya está ocupado, se pregunta a la instancia en marcha por la huella de su código
(`/api/info` -> `version_codigo`). Si coincide con la nuestra, no hay nada que hacer (instancia única).
Si no coincide —se actualizó el código y no se reinició— o no la publica (versión anterior a este módulo),
se detiene ese proceso y la nueva instancia ocupa el puerto. Solo stdlib.
"""
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from typing import Dict, Iterable, Optional

_SIN_VENTANA = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW (pythonw sin consola)


def huella_codigo(archivos: Iterable[str]) -> str:
    """SHA-1 (12 hex) del contenido de los .py indicados: cambia en cuanto se actualiza el código."""
    h = hashlib.sha1()
    for ruta in sorted(archivos):
        try:
            with open(ruta, "rb") as f:
                h.update(os.path.basename(ruta).encode("utf-8") + b"\0" + f.read())
        except OSError:
            pass
    return h.hexdigest()[:12]


def puerto_ocupado(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.6)
        return s.connect_ex(("127.0.0.1", port)) == 0


def info_instancia(port: int) -> Dict:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=4) as r:
            return json.loads(r.read().decode("utf-8")) or {}
    except Exception:
        return {}


def _pid_escuchando(port: int) -> Optional[int]:
    """PID del proceso que escucha en 127.0.0.1:<port> (netstat de Windows)."""
    try:
        salida = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True,
                                timeout=15, creationflags=_SIN_VENTANA).stdout
    except Exception:
        return None
    for ln in salida.splitlines():
        partes = ln.split()
        if len(partes) >= 5 and partes[3].upper() == "LISTENING" and re.search(rf":{port}$", partes[1]):
            try:
                return int(partes[4])
            except ValueError:
                return None
    return None


def _linea_comandos(pid: int) -> str:
    try:
        return subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
            capture_output=True, text=True, timeout=20, creationflags=_SIN_VENTANA).stdout.strip()
    except Exception:
        return ""


def relevar(port: int, huella: str, script: str, espera_s: float = 20.0) -> bool:
    """
    Devuelve True si el puerto queda libre para esta instancia (estaba libre o se detuvo una antigua) y
    False si ya hay una instancia con el mismo código (o no se pudo detener la otra).
    `script` (p. ej. "app_cbank.py") evita detener por error otro programa que use el puerto.
    """
    if not puerto_ocupado(port):
        return True
    info = info_instancia(port)
    if info.get("version_codigo") == huella:
        return False
    if os.name != "nt":
        return False  # solo se releva en Windows (producción)
    pid = info.get("pid") or _pid_escuchando(port)
    if not pid or pid == os.getpid():
        return False
    if script.lower() not in _linea_comandos(pid).lower():
        sys.stderr.write(f"[relevo] El puerto {port} lo ocupa otro programa (PID {pid}); no se toca\n")
        return False
    sys.stderr.write(f"[relevo] Instancia con código antiguo (PID {pid}, versión "
                     f"{info.get('version_codigo') or 'desconocida'}); se detiene\n")
    try:
        os.kill(int(pid), 15)  # en Windows: TerminateProcess
    except Exception as e:  # p. ej. instancia de otra sesión (tarea sin sesión) sin permisos
        sys.stderr.write(f"[relevo] No se pudo detener el PID {pid}: {e}\n")
        return False
    limite = time.monotonic() + espera_s
    while time.monotonic() < limite:
        if not puerto_ocupado(port):
            return True
        time.sleep(0.5)
    return not puerto_ocupado(port)
