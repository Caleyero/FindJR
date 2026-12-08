# -*- coding: utf-8 -*-
"""
Etiquetas y expedientes entre puestos con la misma Biblioteca (noviembre 2026, a petición del usuario).

Caso del usuario: en la oficina se clasifica y SyncBiblioteca copia cada noche la Biblioteca de la oficina
a casa (solo copia, en un sentido). Cada fuente tiene un rol (`fuentes[i].traspaso` en finder_config.json):

- «publicar» (oficina): al final de cada sincronización escribe `<carpeta>/.finderjr/etiquetas.json`
  (carpeta oculta) con las etiquetas **manuales**, los rechazos, los expedientes con sus documentos y la
  regla de etiquetado automático y las consultas a Gemini hechas allí. Solo si ha cambiado algo, para que SyncBiblioteca no lo copie a diario.
- «recibir» (casa): al sincronizar, si ese archivo ha cambiado (SHA-256), lo aplica **en espejo**: en cada
  documento que aparece en él (o aparecía en el anterior) las etiquetas manuales pasan a ser las de la
  oficina, y los expedientes de la oficina quedan con sus documentos y notas. Lo que solo existe en casa
  (documentos que la oficina nunca ha etiquetado, expedientes creados aquí) no se toca.
  Si eso pisa algo cambiado en casa desde el último traspaso, va al resumen («conflictos») que la UI
  enseña en el botón «Traspaso». Las automáticas no viajan: la regla (que también viaja) las vuelve a poner.

Mismo formato que el traspaso manual de tools/traspaso_etiquetas.py. Los documentos no se tocan nunca.
"""

import datetime as _dt
import hashlib
import json
import os
import socket
import sqlite3
from collections import defaultdict
from typing import Any, Dict, Optional, Set

from . import config, gemini
from .etiquetas import ALIAS, PALETA, clave

VERSION = 1
MODOS = ("", "publicar", "recibir")
CARPETA = ".finderjr"
ARCHIVO = "etiquetas.json"
MAX_CONFLICTOS = 500

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {ALIAS}.traspaso (
    k  TEXT PRIMARY KEY,
    v  TEXT
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    with conn:
        conn.executescript(_SCHEMA)


def modo(fte: Dict[str, Any]) -> str:
    m = str(fte.get("traspaso") or "")
    return m if m in MODOS else ""


def ruta_archivo(fte: Dict[str, Any]) -> str:
    root = config.to_local_path(fte.get("biblioteca", ""))
    return os.path.join(root, CARPETA, ARCHIVO) if root else ""


def _get(conn: sqlite3.Connection, k: str) -> Optional[str]:
    r = conn.execute(f"SELECT v FROM {ALIAS}.traspaso WHERE k = ?", (k,)).fetchone()
    return r[0] if r else None


def _set(conn: sqlite3.Connection, k: str, v: str) -> None:
    conn.execute(f"INSERT INTO {ALIAS}.traspaso (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (k, v))


# ------------------------------------------------------------------------------
# Instantánea (lo que viaja)
# ------------------------------------------------------------------------------

def instantanea(conn: sqlite3.Connection, fte: Dict[str, Any]) -> Dict[str, Any]:
    """Etiquetas manuales, rechazos, expedientes y regla de una fuente (tablas en el alias «et»)."""
    datos: Dict[str, Any] = {
        "version": VERSION,
        "exportado_en": _dt.datetime.now().isoformat(timespec="seconds"),
        "origen": {"fuente_id": fte.get("id"), "nombre": fte.get("nombre"), "carpeta": fte.get("biblioteca"),
                   "puesto": socket.gethostname()},
        "etiquetas": [{"nombre": r[0], "color": r[1], "tecla": r[2]} for r in conn.execute(
            f"SELECT nombre, color, tecla FROM {ALIAS}.etiquetas ORDER BY id")],
        "doc_etiqueta": [[r[0], r[1]] for r in conn.execute(
            f"""SELECT de.ruta_rel, e.nombre FROM {ALIAS}.doc_etiqueta de JOIN {ALIAS}.etiquetas e ON e.id = de.etiqueta_id
                WHERE de.origen = 'manual' ORDER BY de.ruta_rel, e.nombre""")],
        "rechazos": [[r[0], r[1]] for r in conn.execute(
            f"""SELECT x.ruta_rel, e.nombre FROM {ALIAS}.rechazos x JOIN {ALIAS}.etiquetas e ON e.id = x.etiqueta_id
                ORDER BY x.ruta_rel, e.nombre""")],
        "expedientes": [],
        "etiquetado_auto": fte.get("etiquetado_auto"),
        # Consultas a Gemini hechas en este puesto (diciembre 2026). Clave opcional: un puesto con código
        # anterior la ignora, y un archivo sin ella no toca las recibidas en casa
        "consultas_gemini": gemini.exportar(fte.get("id") or ""),
    }
    for r in conn.execute(f"SELECT id, nombre, notas, color FROM {ALIAS}.expedientes ORDER BY id"):
        docs = [x[0] for x in conn.execute(
            f"SELECT ruta_rel FROM {ALIAS}.doc_expediente WHERE expediente_id = ? ORDER BY ruta_rel", (r[0],))]
        datos["expedientes"].append({"nombre": r[1], "notas": r[2], "color": r[3], "docs": docs})
    return datos


def _firma(datos: Dict[str, Any]) -> str:
    sin_fecha = {k: v for k, v in datos.items() if k != "exportado_en"}
    return hashlib.sha256(json.dumps(sin_fecha, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _ocultar(ruta: str) -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(ruta, 0x2)  # FILE_ATTRIBUTE_HIDDEN
        except Exception:  # noqa: BLE001
            pass


# ------------------------------------------------------------------------------
# Publicar (oficina)
# ------------------------------------------------------------------------------

def publicar(conn: sqlite3.Connection, fte: Dict[str, Any]) -> bool:
    """Escribe la instantánea en la carpeta de la fuente si ha cambiado. Devuelve si la ha escrito."""
    ruta = ruta_archivo(fte)
    if not ruta or not os.path.isdir(os.path.dirname(os.path.dirname(ruta))):
        return False
    datos = instantanea(conn, fte)
    firma = _firma(datos)
    if os.path.exists(ruta):
        try:
            with open(ruta, encoding="utf-8") as f:
                if _firma(json.load(f)) == firma:
                    return False
        except Exception:  # noqa: BLE001  (dañado o a medias: se reescribe)
            pass
    carpeta = os.path.dirname(ruta)
    if not os.path.isdir(carpeta):
        os.makedirs(carpeta, exist_ok=True)
        _ocultar(carpeta)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)
    return True


# ------------------------------------------------------------------------------
# Recibir (casa)
# ------------------------------------------------------------------------------

def _mapa(pares) -> Dict[str, Set[str]]:
    m: Dict[str, Set[str]] = defaultdict(set)
    for r, n in pares or []:
        m[clave(r)].add(n.lower())
    return m


def _por_nombre(conn: sqlite3.Connection, tabla: str) -> Dict[str, int]:
    return {r[1].lower(): r[0] for r in conn.execute(f"SELECT id, nombre FROM {ALIAS}.{tabla}")}


def espejo(conn: sqlite3.Connection, datos: Dict[str, Any], previo: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Aplica la instantánea de la oficina. `previo` es la anterior recibida (None la primera vez):
    sirve para saber qué ha cambiado en casa desde entonces (conflictos) y qué se ha quitado en la oficina."""
    res: Dict[str, Any] = {"docs": 0, "puestas": 0, "quitadas": 0, "exp_creados": [], "exp_actualizados": [],
                           "exp_eliminados": [], "conflictos": [], "conflictos_total": 0}

    def conflicto(c: Dict[str, Any]) -> None:
        res["conflictos_total"] += 1
        if len(res["conflictos"]) < MAX_CONFLICTOS:
            res["conflictos"].append(c)

    with conn:
        # Catálogo: las etiquetas que falten, con su color (la tecla 1-9 solo si está libre aquí)
        existentes = _por_nombre(conn, "etiquetas")
        teclas = {r[0] for r in conn.execute(f"SELECT tecla FROM {ALIAS}.etiquetas WHERE tecla IS NOT NULL")}
        for e in datos.get("etiquetas") or []:
            if e["nombre"].lower() in existentes:
                continue
            tecla = e.get("tecla") if e.get("tecla") and e.get("tecla") not in teclas else None
            conn.execute(f"INSERT INTO {ALIAS}.etiquetas (nombre, color, tecla) VALUES (?, ?, ?)",
                         (e["nombre"], e.get("color") if e.get("color") in PALETA else PALETA[0], tecla))
            if tecla:
                teclas.add(tecla)
        ids = _por_nombre(conn, "etiquetas")
        visible = {r[0].lower(): r[0] for r in conn.execute(f"SELECT nombre FROM {ALIAS}.etiquetas")}
        mostrar = lambda s: sorted(visible.get(n, n) for n in s)  # noqa: E731

        # Etiquetas manuales, documento a documento
        nuevo = _mapa(datos.get("doc_etiqueta"))
        anterior = _mapa(previo.get("doc_etiqueta")) if previo else None
        casa: Dict[str, Set[str]] = defaultdict(set)
        for r, n in conn.execute(f"""SELECT de.ruta_rel, e.nombre FROM {ALIAS}.doc_etiqueta de
                                     JOIN {ALIAS}.etiquetas e ON e.id = de.etiqueta_id WHERE de.origen = 'manual'"""):
            casa[r].add(n.lower())
        for d in set(nuevo) | set(anterior or {}):
            objetivo, actual = nuevo.get(d, set()), casa.get(d, set())
            if objetivo == actual:
                continue
            if anterior is not None:
                pisado = actual != anterior.get(d, set())
            else:
                pisado = bool(actual - objetivo)
            if pisado:
                conflicto({"tipo": "documento", "ruta_rel": d, "casa": mostrar(actual), "oficina": mostrar(objetivo)})
            for n in actual - objetivo:
                conn.execute(f"DELETE FROM {ALIAS}.doc_etiqueta WHERE ruta_rel = ? AND etiqueta_id = ? AND origen = 'manual'",
                             (d, ids[n]))
            for n in objetivo - actual:
                k = (d, ids[n])
                conn.execute(f"INSERT OR IGNORE INTO {ALIAS}.doc_etiqueta (ruta_rel, etiqueta_id, origen) VALUES (?, ?, 'manual')", k)
                conn.execute(f"UPDATE {ALIAS}.doc_etiqueta SET origen = 'manual' WHERE ruta_rel = ? AND etiqueta_id = ?", k)
                conn.execute(f"DELETE FROM {ALIAS}.rechazos WHERE ruta_rel = ? AND etiqueta_id = ?", k)
            res["docs"] += 1
            res["puestas"] += len(objetivo - actual)
            res["quitadas"] += len(actual - objetivo)

        # Rechazos (automáticas quitadas a mano en la oficina): mismo espejo, sin conflictos
        nuevo_r = _mapa(datos.get("rechazos"))
        anterior_r = _mapa(previo.get("rechazos")) if previo else {}
        casa_r: Dict[str, Set[str]] = defaultdict(set)
        for r, n in conn.execute(f"SELECT x.ruta_rel, e.nombre FROM {ALIAS}.rechazos x JOIN {ALIAS}.etiquetas e ON e.id = x.etiqueta_id"):
            casa_r[r].add(n.lower())
        for d in set(nuevo_r) | set(anterior_r):
            objetivo, actual = nuevo_r.get(d, set()), casa_r.get(d, set())
            for n in actual - objetivo:
                conn.execute(f"DELETE FROM {ALIAS}.rechazos WHERE ruta_rel = ? AND etiqueta_id = ?", (d, ids[n]))
            for n in objetivo - actual:
                conn.execute(f"INSERT OR IGNORE INTO {ALIAS}.rechazos (ruta_rel, etiqueta_id) VALUES (?, ?)", (d, ids[n]))
                conn.execute(f"DELETE FROM {ALIAS}.doc_etiqueta WHERE ruta_rel = ? AND etiqueta_id = ? AND origen = 'auto'", (d, ids[n]))

        # Expedientes (por nombre)
        nuevos_e = {e["nombre"].lower(): e for e in datos.get("expedientes") or []}
        anteriores_e = {e["nombre"].lower(): e for e in (previo or {}).get("expedientes") or []}
        casa_e = {}
        for r in conn.execute(f"SELECT id, nombre, notas FROM {ALIAS}.expedientes"):
            docs = {x[0] for x in conn.execute(f"SELECT ruta_rel FROM {ALIAS}.doc_expediente WHERE expediente_id = ?", (r[0],))}
            casa_e[r[1].lower()] = {"id": r[0], "nombre": r[1], "notas": r[2], "docs": docs}
        for k, e in nuevos_e.items():
            docs = {clave(x) for x in e.get("docs") or []}
            notas = e.get("notas") or ""
            color = e.get("color") if e.get("color") in PALETA else PALETA[0]
            h = casa_e.get(k)
            if h is None:
                eid = conn.execute(f"INSERT INTO {ALIAS}.expedientes (nombre, notas, color) VALUES (?, ?, ?)",
                                   (e["nombre"], notas, color)).lastrowid
                conn.executemany(f"INSERT OR IGNORE INTO {ALIAS}.doc_expediente (ruta_rel, expediente_id) VALUES (?, ?)",
                                 [(x, eid) for x in docs])
                res["exp_creados"].append(e["nombre"])
                continue
            if h["docs"] == docs and h["notas"] == notas:
                continue
            a = anteriores_e.get(k)
            if a is not None:
                pisado = h["docs"] != {clave(x) for x in a.get("docs") or []} or h["notas"] != (a.get("notas") or "")
            else:
                pisado = bool(h["docs"] - docs) or bool(h["notas"] and h["notas"] != notas)
            if pisado:
                conflicto({"tipo": "expediente", "nombre": e["nombre"], "casa": len(h["docs"]), "oficina": len(docs),
                           "quitados": sorted(h["docs"] - docs)[:20], "notas": h["notas"] != notas})
            conn.execute(f"UPDATE {ALIAS}.expedientes SET notas = ?, color = ?, modificado_en = datetime('now', 'localtime') "
                         "WHERE id = ?", (notas, color, h["id"]))
            conn.executemany(f"DELETE FROM {ALIAS}.doc_expediente WHERE ruta_rel = ? AND expediente_id = ?",
                             [(x, h["id"]) for x in h["docs"] - docs])
            conn.executemany(f"INSERT OR IGNORE INTO {ALIAS}.doc_expediente (ruta_rel, expediente_id) VALUES (?, ?)",
                             [(x, h["id"]) for x in docs - h["docs"]])
            res["exp_actualizados"].append(e["nombre"])
        for k, a in anteriores_e.items():  # eliminados (o renombrados) en la oficina
            h = casa_e.get(k)
            if k in nuevos_e or h is None:
                continue
            if h["docs"] != {clave(x) for x in a.get("docs") or []}:
                conflicto({"tipo": "expediente", "nombre": h["nombre"], "casa": len(h["docs"]), "oficina": None,
                           "quitados": sorted(h["docs"])[:20], "notas": False})
            conn.execute(f"DELETE FROM {ALIAS}.doc_expediente WHERE expediente_id = ?", (h["id"],))
            conn.execute(f"DELETE FROM {ALIAS}.expedientes WHERE id = ?", (h["id"],))
            res["exp_eliminados"].append(h["nombre"])
    return res


def recibir(conn: sqlite3.Connection, fte: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Aplica `<carpeta>/.finderjr/etiquetas.json` si ha cambiado desde la última vez. Devuelve el resumen
    (None si no había nada nuevo). La regla de etiquetado automático la guarda quien llama (config)."""
    ruta = ruta_archivo(fte)
    if not ruta or not os.path.isfile(ruta):
        return None
    with open(ruta, "rb") as f:
        crudo = f.read()
    huella = hashlib.sha256(crudo).hexdigest()
    if _get(conn, "huella") == huella:
        return None
    datos = json.loads(crudo.decode("utf-8"))
    if datos.get("version") != VERSION:
        raise ValueError(f"{ruta}: formato desconocido.")
    previo_txt = _get(conn, "previo")
    res = espejo(conn, datos, json.loads(previo_txt) if previo_txt else None)
    if "consultas_gemini" in datos:
        g = gemini.importar(fte.get("id") or "", datos["consultas_gemini"], (datos.get("origen") or {}).get("puesto") or "")
        res.update(gemini_nuevas=g["nuevas"], gemini_quitadas=g["quitadas"])
    res.update(fecha=_dt.datetime.now().isoformat(timespec="seconds"), exportado_en=datos.get("exportado_en"),
               origen=(datos.get("origen") or {}).get("nombre"), puesto=(datos.get("origen") or {}).get("puesto"),
               regla=None, visto=False)
    regla = datos.get("etiquetado_auto")
    if regla and regla != fte.get("etiquetado_auto"):
        res["regla"] = regla
    with conn:
        _set(conn, "huella", huella)
        _set(conn, "previo", json.dumps({k: datos.get(k) for k in ("doc_etiqueta", "rechazos", "expedientes")},
                                        ensure_ascii=False))
        _set(conn, "resumen", json.dumps(res, ensure_ascii=False))
    return res


def resumen(conn: sqlite3.Connection) -> Optional[Dict[str, Any]]:
    txt = _get(conn, "resumen")
    return json.loads(txt) if txt else None


def marcar_visto(conn: sqlite3.Connection) -> None:
    r = resumen(conn)
    if r and not r.get("visto"):
        r["visto"] = True
        with conn:
            _set(conn, "resumen", json.dumps(r, ensure_ascii=False))
