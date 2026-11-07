# -*- coding: utf-8 -*-
"""
Traspaso de etiquetas y expedientes entre dos puestos con la misma Biblioteca (noviembre 2026, a petición
del usuario: etiquetó en casa y a partir de ahora clasifica solo en la oficina).

    python tools/traspaso_etiquetas.py exportar [fuente_id]        (en el puesto de origen)
    python tools/traspaso_etiquetas.py importar archivo.json       (en el de destino; lo lanza importar_etiquetas.bat)

Exportar escribe traspaso/etiquetas_<fuente>_<fecha>.json con las etiquetas **manuales**, los rechazos
(automáticas quitadas a mano), los expedientes con sus documentos y la regla de etiquetado automático.
Las automáticas no viajan: las vuelve a poner la regla en el destino.

Importar **combina**, nunca borra: etiquetas y expedientes se emparejan por nombre (sin mayúsculas) y los
documentos por su ruta relativa con «/». Elige la fuente del destino donde existen más de esas rutas,
enseña un resumen, pide confirmación y hace antes una copia de etiquetas_<fuente>.db y finder_config.json.
Los documentos no se tocan nunca. FinderJR debe estar detenido (el .bat lo detiene y lo vuelve a arrancar).
"""

import datetime as _dt
import json
import os
import shutil
import sqlite3
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

VERSION = 1


def _ahora() -> str:
    return _dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def _clave(r: str) -> str:
    return (r or "").replace("\\", "/")


# ------------------------------------------------------------------------------
# Exportar (solo lee: abre etiquetas_<fuente>.db en modo lectura, sin el índice)
# ------------------------------------------------------------------------------

def exportar(fid: str = "") -> str:
    with open(os.path.join(RAIZ, "finder_config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    fuentes = cfg.get("fuentes") or []
    fid = fid or cfg.get("fuente_activa") or (fuentes[0]["id"] if fuentes else "")
    fte = next((x for x in fuentes if x.get("id") == fid), None)
    if not fte:
        raise SystemExit(f"No existe la fuente «{fid}». Fuentes: {', '.join(x.get('id', '') for x in fuentes)}")
    ruta_db = os.path.join(RAIZ, f"etiquetas_{fid}.db")
    if not os.path.exists(ruta_db):
        raise SystemExit(f"No existe {ruta_db}")

    origen = sqlite3.connect(ruta_db)
    try:  # copia coherente aunque FinderJR esté escribiendo
        conn = sqlite3.connect(":memory:")
        origen.backup(conn)
    finally:
        origen.close()
    conn.row_factory = sqlite3.Row
    tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    cols = [r[1] for r in conn.execute("PRAGMA table_info(doc_etiqueta)")]
    filtro = "WHERE de.origen = 'manual'" if "origen" in cols else ""

    datos = {
        "version": VERSION,
        "exportado_en": _dt.datetime.now().isoformat(timespec="seconds"),
        "origen": {"fuente_id": fid, "nombre": fte.get("nombre"), "carpeta": fte.get("biblioteca")},
        "etiquetas": [dict(r) for r in conn.execute("SELECT nombre, color, tecla FROM etiquetas ORDER BY id")],
        "doc_etiqueta": [[r[0], r[1]] for r in conn.execute(
            f"SELECT de.ruta_rel, e.nombre FROM doc_etiqueta de JOIN etiquetas e ON e.id = de.etiqueta_id {filtro}")],
        "rechazos": [[r[0], r[1]] for r in conn.execute(
            "SELECT x.ruta_rel, e.nombre FROM rechazos x JOIN etiquetas e ON e.id = x.etiqueta_id")]
        if "rechazos" in tablas else [],
        "expedientes": [],
        "etiquetado_auto": fte.get("etiquetado_auto"),
    }
    if "expedientes" in tablas:
        for r in conn.execute("SELECT id, nombre, notas, color FROM expedientes ORDER BY id"):
            docs = [x[0] for x in conn.execute(
                "SELECT ruta_rel FROM doc_expediente WHERE expediente_id = ? ORDER BY ruta_rel", (r["id"],))]
            datos["expedientes"].append({"nombre": r["nombre"], "notas": r["notas"], "color": r["color"], "docs": docs})
    conn.close()

    os.makedirs(os.path.join(RAIZ, "traspaso"), exist_ok=True)
    salida = os.path.join(RAIZ, "traspaso", f"etiquetas_{fid}_{_ahora()}.json")
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    print(f"Exportado: {salida}")
    print(f"  {len(datos['etiquetas'])} etiquetas, {len(datos['doc_etiqueta'])} asignaciones manuales, "
          f"{len(datos['rechazos'])} rechazos, {len(datos['expedientes'])} expedientes "
          f"({sum(len(e['docs']) for e in datos['expedientes'])} documentos)")
    return salida


# ------------------------------------------------------------------------------
# Importar
# ------------------------------------------------------------------------------

def _rutas(datos) -> set:
    rutas = {_clave(r) for r, _ in datos["doc_etiqueta"]} | {_clave(r) for r, _ in datos["rechazos"]}
    for e in datos["expedientes"]:
        rutas |= {_clave(r) for r in e["docs"]}
    return rutas


def _indexadas(conn) -> set:
    return {r[0] for r in conn.execute("SELECT replace(ruta_rel, char(92), '/') FROM documentos")}


def _por_nombre(conn, tabla: str) -> dict:
    return {r[1].lower(): r[0] for r in conn.execute(f"SELECT id, nombre FROM et.{tabla}")}


def importar(ruta_json: str, si: bool = False) -> None:
    from finder import autoetiquetas, config, db, etiquetas, expedientes

    with open(ruta_json, encoding="utf-8") as f:
        datos = json.load(f)
    if datos.get("version") != VERSION:
        raise SystemExit("El archivo no es una exportación de etiquetas de FinderJR (o es de otra versión).")
    rutas = _rutas(datos)
    org = datos.get("origen") or {}
    print(f"Archivo: {os.path.basename(ruta_json)} (exportado el {datos.get('exportado_en')}, "
          f"fuente «{org.get('nombre')}» de {org.get('carpeta')})")

    # Fuente de destino: la que tiene indexadas más rutas del archivo
    cfg = config.load_config()
    candidatas = []
    for fte in cfg.get("fuentes") or []:
        if not os.path.exists(config.index_db_path(fte["id"])):
            continue
        conn = db.get_conn(fte["id"])
        try:
            candidatas.append((len(rutas & _indexadas(conn)), fte))
        finally:
            conn.close()
    if not candidatas or max(c[0] for c in candidatas) == 0:
        raise SystemExit("Ninguna fuente de este puesto tiene indexado ninguno de esos documentos.\n"
                         "Comprueba que la Biblioteca es la misma y que FinderJR la ha indexado. No se ha cambiado nada.")
    encontradas, fte = max(candidatas, key=lambda c: c[0])
    fid = fte["id"]

    conn = db.get_conn(fid)
    conn.row_factory = sqlite3.Row
    et_dest = _por_nombre(conn, "etiquetas")
    exp_dest = _por_nombre(conn, "expedientes")
    nuevas_et = [e for e in datos["etiquetas"] if e["nombre"].lower() not in et_dest]
    nuevos_exp = [e for e in datos["expedientes"] if e["nombre"].lower() not in exp_dest]
    regla_nueva = datos.get("etiquetado_auto")
    regla_actual = fte.get("etiquetado_auto")

    pct = 100 * encontradas / max(1, len(rutas))
    print(f"\nDestino: fuente «{fte.get('nombre')}» ({fte.get('biblioteca')})")
    print(f"  Documentos: {encontradas:,} de {len(rutas):,} encontrados aquí ({pct:.0f} %)".replace(",", "."))
    if encontradas < len(rutas):
        print("    Los que faltan se importan igual: aparecerán si el archivo llega con la misma ruta.")
    print(f"  Etiquetas: {len(datos['etiquetas'])} ({len(nuevas_et)} nuevas aquí: "
          f"{', '.join(e['nombre'] for e in nuevas_et) or 'ninguna'})")
    print(f"  Asignaciones manuales: {len(datos['doc_etiqueta'])} · rechazos: {len(datos['rechazos'])}")
    print(f"  Expedientes: {len(datos['expedientes'])} ({len(nuevos_exp)} nuevos aquí)")
    for e in datos["expedientes"]:
        n = len(e["docs"])
        print(f"    - {e['nombre']} ({n} documento{'' if n == 1 else 's'})")
    if regla_nueva and regla_nueva.get("activo"):
        cods = ", ".join(x["codigo"] for x in regla_nueva.get("empresas") or [])
        accion = "se mantiene (es la misma)" if regla_actual == regla_nueva else (
            "sustituye a la que hay aquí" if regla_actual and regla_actual.get("activo") else "se activa aquí")
        print(f"  Etiquetado automático de facturas ({cods}): {accion}")
    print("\nNo se borra nada: lo que ya haya en este puesto se conserva. Los documentos no se tocan.")
    if pct < 50:
        print("AVISO: menos de la mitad de los documentos se encuentran aquí; puede que la Biblioteca no sea la misma.")

    if not si:
        resp = input("\n¿Importar? Escribe S y pulsa Intro: ").strip().lower()
        if resp not in ("s", "si", "sí"):
            print("Cancelado. No se ha cambiado nada.")
            return

    # Copias de seguridad
    marca = _ahora()
    copia = os.path.join(config.ETIQUETAS_DIR, f"etiquetas_{fid}.antes-traspaso-{marca}.db")
    dst = sqlite3.connect(copia)
    src = sqlite3.connect(config.etiquetas_db_path(fid))
    src.backup(dst)
    src.close()
    dst.close()
    if os.path.exists(config.CONFIG_PATH):
        shutil.copy2(config.CONFIG_PATH, config.CONFIG_PATH + f".antes-traspaso-{marca}")
    print(f"\nCopia de seguridad: {copia}")

    with conn:
        # Etiquetas (las nuevas con su color; la tecla 1-9 solo si está libre aquí)
        teclas = {r[0] for r in conn.execute("SELECT tecla FROM et.etiquetas WHERE tecla IS NOT NULL")}
        for e in nuevas_et:
            tecla = e.get("tecla") if e.get("tecla") not in teclas else None
            color = e.get("color") if e.get("color") in etiquetas.PALETA else etiquetas.PALETA[0]
            conn.execute("INSERT INTO et.etiquetas (nombre, color, tecla) VALUES (?, ?, ?)", (e["nombre"], color, tecla))
            if tecla:
                teclas.add(tecla)
        ids = _por_nombre(conn, "etiquetas")

        manual = [(_clave(r), ids[n.lower()]) for r, n in datos["doc_etiqueta"] if n.lower() in ids]
        conn.executemany("INSERT OR IGNORE INTO et.doc_etiqueta (ruta_rel, etiqueta_id, origen) VALUES (?, ?, 'manual')", manual)
        conn.executemany("UPDATE et.doc_etiqueta SET origen = 'manual' WHERE ruta_rel = ? AND etiqueta_id = ?", manual)
        conn.executemany("DELETE FROM et.rechazos WHERE ruta_rel = ? AND etiqueta_id = ?", manual)

        rech = [(_clave(r), ids[n.lower()]) for r, n in datos["rechazos"] if n.lower() in ids]
        puestas = set(manual)
        rech = [k for k in rech if k not in puestas]
        conn.executemany("INSERT OR IGNORE INTO et.rechazos (ruta_rel, etiqueta_id) VALUES (?, ?)", rech)
        conn.executemany("DELETE FROM et.doc_etiqueta WHERE ruta_rel = ? AND etiqueta_id = ? AND origen = 'auto'", rech)

        # Expedientes (si ya existe uno con el mismo nombre, se le añaden los documentos; sus notas
        # solo se rellenan si estaban vacías)
        for e in datos["expedientes"]:
            eid = exp_dest.get(e["nombre"].lower())
            if eid is None:
                color = e.get("color") if e.get("color") in etiquetas.PALETA else etiquetas.PALETA[0]
                eid = conn.execute("INSERT INTO et.expedientes (nombre, notas, color) VALUES (?, ?, ?)",
                                   (e["nombre"], e.get("notas") or "", color)).lastrowid
            elif e.get("notas"):
                conn.execute("UPDATE et.expedientes SET notas = ? WHERE id = ? AND notas = ''", (e["notas"], eid))
            conn.executemany("INSERT OR IGNORE INTO et.doc_expediente (ruta_rel, expediente_id) VALUES (?, ?)",
                             [(_clave(r), eid) for r in e["docs"]])
            conn.execute("UPDATE et.expedientes SET modificado_en = datetime('now', 'localtime') WHERE id = ?", (eid,))

    # Regla de etiquetado automático
    if regla_nueva and regla_nueva.get("activo") and regla_actual != regla_nueva:
        regla = autoetiquetas.normalizar(regla_nueva)
        cfg = config.load_config()
        for x in cfg["fuentes"]:
            if x["id"] == fid:
                x["etiquetado_auto"] = regla
        config.save_config(cfg)
        regla_actual = regla
    res = autoetiquetas.aplicar(conn, regla_actual) if regla_actual else {"puestas": 0, "quitadas": 0}

    n_et = conn.execute("SELECT COUNT(*) FROM et.doc_etiqueta WHERE origen = 'manual'").fetchone()[0]
    n_exp = conn.execute("SELECT COUNT(*) FROM et.expedientes").fetchone()[0]
    conn.close()
    print(f"Hecho. Etiquetas manuales en este puesto: {n_et}; expedientes: {n_exp}; "
          f"etiquetas automáticas puestas ahora: {res['puestas']}.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] not in ("exportar", "importar"):
        print(__doc__)
        sys.exit(2)
    try:
        if args[0] == "exportar":
            exportar(args[1] if len(args) > 1 else "")
        else:
            if len(args) < 2:
                raise SystemExit("Falta el archivo .json exportado.")
            importar(args[1], si="--si" in args)
    except SystemExit:
        raise
    except Exception as e:
        print(f"ERROR: {e}\nNo se ha completado la importación.")
        sys.exit(1)
