"""
Traer a demanda los archivos del otro puesto (p. ej. la oficina) con SyncBiblioteca.

SyncBiblioteca (`Aplicaciones\\SyncBiblioteca`, solo en el puesto que recibe) copia cada noche la carpeta de la
oficina por VPN y deja un servicio HTTP en `origen_url` (127.0.0.1:7272): `POST /sync` lanza la copia sin
esperar y `GET /status` dice si sigue en marcha y el resultado de la última. Aquí se lanza, se espera a que
termine y se sincroniza la fuente para indexar lo copiado (sin esperar a los 10 min del bucle).

Se activa por fuente (`fuentes[i].traer_origen`, en Preferencias); el puesto que mantiene la carpeta no lo usa.
"""

import json
import threading
import time
import urllib.request
from typing import Any, Dict, Optional

from . import config, indexador

URL_DEFECTO = "http://127.0.0.1:7272"
_ESPERA_MAX = 2 * 3600  # s: una copia completa por VPN tarda minutos, nunca horas

_LOCK = threading.Lock()
# Estado de la última petición hecha desde FinderJR (lo lee /api/status en cada sondeo)
_ESTADO: Dict[str, Any] = {"fase": None, "fuente": None, "inicio": None, "fin": None, "resultado": None}


def _url(cfg: Optional[Dict[str, Any]] = None) -> str:
    cfg = cfg or config.load_config()
    return str(cfg.get("origen_url") or URL_DEFECTO).rstrip("/")


def _peticion(metodo: str, ruta: str, timeout: float = 5) -> Dict[str, Any]:
    req = urllib.request.Request(_url() + ruta, method=metodo, data=b"" if metodo == "POST" else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (solo 127.0.0.1, configurado por el usuario)
        return json.loads(r.read().decode("utf-8") or "{}")


def estado() -> Dict[str, Any]:
    with _LOCK:
        return dict(_ESTADO)


def _poner(**kw: Any) -> None:
    with _LOCK:
        _ESTADO.update(kw)


def _resumen(res: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Resultado de SyncBiblioteca → lo que muestra la interfaz."""
    if not res:
        return {"status": "error", "error": "SyncBiblioteca no ha devuelto ningún resultado."}
    if res.get("status") == "ok":
        s = res.get("sync") or {}
        return {"status": "ok", "copiados": s.get("copied", 0), "errores": s.get("errors", 0)}
    if res.get("status") == "suspended":
        return {"status": "error", "error": "SyncBiblioteca está suspendida («suspended» en su config.json)."}
    if res.get("status") == "busy":
        return {"status": "error", "error": "Ya hay otra copia en marcha (p. ej. la de las 02:00). Inténtalo en unos minutos."}
    return {"status": "error", "error": res.get("error") or "Error desconocido (ver logs de SyncBiblioteca)."}


def traer(fid: str) -> Dict[str, Any]:
    """Lanza la copia desde el otro puesto y, al terminar, la sincronización de la fuente `fid`."""
    cfg = config.load_config()
    f = config.fuente(cfg, fid)
    if not f.get("traer_origen"):
        raise ValueError("Esta fuente no tiene activado el botón «Traer de la oficina» (Preferencias).")
    with _LOCK:
        if _ESTADO["fase"]:
            return {"started": False, "origen": dict(_ESTADO)}
        _ESTADO.update(fase="copiando", fuente=fid, inicio=time.time(), fin=None, resultado=None)
    try:
        r = _peticion("POST", "/sync")
    except Exception as e:  # noqa: BLE001
        _poner(fase=None, fin=time.time())
        raise ValueError(f"No responde SyncBiblioteca en {_url(cfg)} ({e}). ¿Está en marcha su servicio?") from e
    if r.get("status") not in ("started", "already_running"):
        _poner(fase=None, fin=time.time())
        raise ValueError(f"Respuesta inesperada de SyncBiblioteca: {r}")
    threading.Thread(target=_esperar, args=(fid,), daemon=True, name="finder-origen").start()
    return {"started": True, "origen": estado()}


def _esperar(fid: str) -> None:
    inicio = time.time()
    resultado: Dict[str, Any]
    try:
        time.sleep(3)
        while True:
            st = _peticion("GET", "/status")
            if not st.get("running"):
                resultado = _resumen(st.get("last_result"))
                break
            if time.time() - inicio > _ESPERA_MAX:
                resultado = {"status": "error", "error": "La copia no ha terminado tras 2 horas."}
                break
            time.sleep(5)
    except Exception as e:  # noqa: BLE001
        resultado = {"status": "error", "error": f"Se perdió el contacto con SyncBiblioteca: {e}"}
    if resultado["status"] == "ok":
        # Indexar lo copiado (y recibir el traspaso de etiquetas, si viene) sin esperar al bucle
        _poner(fase="indexando", resultado=resultado)
        try:
            while indexador.sync(fid=fid).get("status") == "busy":
                time.sleep(2)
        except Exception as e:  # noqa: BLE001
            resultado = dict(resultado, aviso=f"Copia hecha, pero falló la sincronización: {e}")
    _poner(fase=None, fin=time.time(), resultado=resultado)
