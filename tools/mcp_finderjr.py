# -*- coding: utf-8 -*-
"""Servidor MCP de FinderJR («Oráculo») para Claude Desktop.

Expone el índice de FinderJR como herramientas de Claude: buscar, leer el texto de un documento,
listar expedientes y etiquetas. **Solo lectura**: abre los SQLite en modo «ro» y nunca escribe.
Sin dependencias (solo la librería estándar) y sin importar app_finder.py (que carga PyMuPDF y
arranca hilos): la lógica de búsqueda está copiada de app_finder.parse_search/run_query.
Si se cambia allí, revisar aquí también.

Transportes (la lógica de búsqueda es la misma en los dos):
  - stdio (por defecto): JSON-RPC 2.0, un mensaje JSON por línea. Lo usa Claude Desktop de este equipo.
    Configuración en claude_desktop_config.json:
    "mcpServers": {"finderjr": {"command": "python", "args": ["C:\\\\...\\\\FinderJR\\\\tools\\\\mcp_finderjr.py"]}}
  - HTTP «streamable» (--http): endpoint /mcp para otros equipos de la red local.
    python mcp_finderjr.py --http [--port 8780] [--host 0.0.0.0]
    (también FINDERJR_MCP_PORT / FINDERJR_MCP_HOST). Responde a cada POST con application/json;
    no abre flujos SSE (GET /mcp devuelve 405, como permite la especificación). Sin autenticación:
    protegerlo con el Firewall de Windows limitado a la subred local.
"""
import datetime
import ipaddress
import json
import os
import re
import sqlite3
import sys
import threading
import unicodedata
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "finder_config.json")
DATA_DIR = os.environ.get("FINDERJR_DATA_DIR") or os.path.join(BASE_DIR, "data")
ETIQUETAS_DIR = os.environ.get("FINDERJR_ETIQUETAS_DIR") or BASE_DIR

SERVIDOR = {"name": "finderjr", "version": "1.0.0"}
PROTOCOLO_DEFECTO = "2025-06-18"
SEPARADOR_PAGINA = "\n--- [PÁGINA SIGUIENTE] ---\n"
BM25 = "bm25(documentos_fts, 8.0, 4.0, 1.0, 4.0)"
CLAVE_DOC = "replace(d.ruta_rel, char(92), '/')"
MAX_LECTURA = 60000


# ==============================================================================
# CONFIGURACIÓN Y CONEXIÓN
# ==============================================================================

def cargar_config() -> Dict[str, Any]:
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def fuentes() -> List[Dict[str, Any]]:
    return [f for f in cargar_config().get("fuentes", []) if f.get("id")]


def fuente(fid: Optional[str]) -> Dict[str, Any]:
    lista = fuentes()
    if not lista:
        raise ValueError("No hay fuentes configuradas en finder_config.json.")
    if not fid:
        activa = cargar_config().get("fuente_activa")
        fid = "profesional" if any(f["id"] == "profesional" for f in lista) else (activa or lista[0]["id"])
    for f in lista:
        if f["id"] == fid or (f.get("nombre") or "").lower() == str(fid).lower():
            return f
    raise ValueError(f"Fuente desconocida: {fid}. Disponibles: " + ", ".join(f["id"] for f in lista))


def _uri(ruta: str) -> str:
    return "file:" + urllib.request.pathname2url(ruta) + "?mode=ro"


def conectar(fid: str) -> sqlite3.Connection:
    ruta = os.path.join(DATA_DIR, f"finder_index_{fid}.db")
    if not os.path.exists(ruta):
        raise ValueError(f"No existe el índice de la fuente «{fid}» ({ruta}).")
    conn = sqlite3.connect(_uri(ruta), uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("PRAGMA query_only = ON")  # refuerzo: además de mode=ro, ninguna escritura posible
    et = os.path.join(ETIQUETAS_DIR, f"etiquetas_{fid}.db")
    if os.path.exists(et):
        conn.execute("ATTACH DATABASE ? AS et", (_uri(et),))
    return conn


def tiene_et(conn: sqlite3.Connection) -> bool:
    return any(r[1] == "et" for r in conn.execute("PRAGMA database_list"))


def tabla_et(conn: sqlite3.Connection, nombre: str) -> bool:
    return tiene_et(conn) and conn.execute(
        "SELECT 1 FROM et.sqlite_master WHERE type='table' AND name=?", (nombre,)).fetchone() is not None


def ruta_windows(fte: Dict[str, Any], ruta_rel: str) -> str:
    base = (fte.get("biblioteca") or "").rstrip("\\/")
    return base + "\\" + (ruta_rel or "").replace("/", "\\") if base else ruta_rel


def fecha_txt(mtime: float) -> str:
    try:
        return datetime.datetime.fromtimestamp(mtime).strftime("%d/%m/%Y")
    except (OSError, OverflowError, ValueError):
        return ""


# ==============================================================================
# BÚSQUEDA (copia de app_finder.py)
# ==============================================================================

def expand_numeric_variants(token: str) -> List[str]:
    variants = [token]
    m = re.match(r"^(\d{4,})(,\d{1,2})?$", token)
    if m:
        dotted = f"{int(m.group(1)):,}".replace(",", ".") + (m.group(2) or "")
        if dotted not in variants:
            variants.append(dotted)
    elif re.match(r"^\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?$", token):
        variants.append(token.replace(".", ""))
    return variants


def _subtokens(s: str) -> List[str]:
    return re.findall(r"[0-9A-Za-zÀ-ÿ]+", s)


def _word_group(tok: str) -> Optional[str]:
    parts = []
    for v in expand_numeric_variants(tok):
        sub = _subtokens(v)
        if not sub:
            continue
        if len(sub) == 1:
            parts.append(f'"{sub[0]}"*')
        else:
            parts.append('"' + " ".join(sub) + '"*')
            parts.append(f'"{"".join(sub)}"*')
    if not parts:
        return None
    parts = list(dict.fromkeys(parts))
    return parts[0] if len(parts) == 1 else "(" + " OR ".join(parts) + ")"


def _phrases(raw: str) -> List[str]:
    raw = (raw or "").strip()
    if not raw:
        return []
    quoted = re.findall(r'"([^"]+)"', raw)
    return [q.strip() for q in quoted if q.strip()] if quoted else [raw]


COLUMNAS_DONDE = {"nombre": "nombre", "contenido": "texto"}


def _en_columnas(expr: Optional[str], donde: str) -> Optional[str]:
    col = COLUMNAS_DONDE.get(donde)
    return f"{col} : ({expr})" if expr and col else expr


def parse_search(p: Dict[str, Any]) -> Dict[str, Any]:
    donde = p.get("donde") or "todo"
    todas = str(p.get("todas") or "").split()[:10]
    alguna = str(p.get("alguna") or "").split()[:10]
    frases = _phrases(str(p.get("frase") or ""))[:4]
    excluye = str(p.get("excluye") or "").split()[:10]
    pos: List[str] = [g for g in (_word_group(t) for t in todas) if g]
    alg = [g for g in (_word_group(t) for t in alguna) if g]
    if alg:
        pos.append(alg[0] if len(alg) == 1 else "(" + " OR ".join(alg) + ")")
    for f in frases:
        sub = _subtokens(f)
        if sub:
            pos.append('"' + " ".join(sub) + '"')
    exc = [g for g in (_word_group(t) for t in excluye) if g]
    terms: List[str] = []
    for t in todas + alguna:
        for v in expand_numeric_variants(t.strip('"')):
            if len(v) >= 2 and v not in terms:
                terms.append(v)
    for f in frases:
        if f not in terms:
            terms.append(f)
    return {"match": _en_columnas(" AND ".join(pos), donde) if pos else None,
            "exclude": _en_columnas(" OR ".join(exc), donde) if exc else None,
            "terms": terms}


def rango_fecha(desde: str, hasta: str) -> Tuple[Optional[float], Optional[float]]:
    """Fechas AAAA, AAAA-MM o AAAA-MM-DD; «hasta» incluye todo ese periodo."""
    def parse(v: str, fin: bool) -> Optional[float]:
        m = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", (v or "").strip())
        if not m:
            return None
        y, mes, dia = int(m.group(1)), m.group(2), m.group(3)
        if dia:
            d = datetime.datetime(y, int(mes), int(dia))
            d = d + datetime.timedelta(days=1) if fin else d
        elif mes:
            mm = int(mes)
            d = datetime.datetime(y + mm // 12, mm % 12 + 1, 1) if fin else datetime.datetime(y, mm, 1)
        else:
            d = datetime.datetime(y + 1, 1, 1) if fin else datetime.datetime(y, 1, 1)
        return d.timestamp()
    return parse(desde, False), parse(hasta, True)


def _fold(s: str) -> str:
    return "".join(unicodedata.normalize("NFD", c)[0] for c in s).lower()


def make_snippet(text: str, terms: List[str], ancho: int = 300) -> str:
    if not text:
        return ""
    clean = re.sub(r"\s+", " ", text.replace(SEPARADOR_PAGINA.strip(), " | ")).strip()
    folded = _fold(clean)
    pos = -1
    for t in terms:
        q = folded.find(_fold(t))
        if q != -1 and (pos == -1 or q < pos):
            pos = q
    if pos == -1:
        return clean[:ancho] + ("…" if len(clean) > ancho else "")
    s, e = max(0, pos - ancho // 3), min(len(clean), pos + ancho)
    return ("…" if s else "") + clean[s:e] + ("…" if e < len(clean) else "")


def _ids_por_nombre(conn, tabla: str, nombres: List[str]) -> List[int]:
    ids = []
    for n in nombres:
        n = str(n).strip()
        if not n:
            continue
        if n.isdigit():
            ids.append(int(n))
            continue
        r = conn.execute(f"SELECT id FROM et.{tabla} WHERE nombre = ? COLLATE NOCASE", (n,)).fetchone()
        if not r:
            raise ValueError(f"No existe {'la etiqueta' if tabla == 'etiquetas' else 'el expediente'} «{n}».")
        ids.append(r[0])
    return ids


def _lista(v: Any) -> List[str]:
    if v is None or v == "":
        return []
    if isinstance(v, list):
        return [str(x) for x in v]
    return [x for x in re.split(r"\s*,\s*", str(v)) if x]


def buscar(a: Dict[str, Any]) -> Dict[str, Any]:
    fte = fuente(a.get("fuente"))
    ps = parse_search(a)
    limite = min(max(int(a.get("limite") or 20), 1), 100)
    offset = max(int(a.get("offset") or 0), 0)
    orden = a.get("orden") or ("relevancia" if ps["match"] else "fecha_desc")
    conn = conectar(fte["id"])
    try:
        clauses: List[str] = []
        sp: List[Any] = []
        et_ok = tabla_et(conn, "etiquetas")
        exp_ok = tabla_et(conn, "expedientes")
        for eid in (_ids_por_nombre(conn, "etiquetas", _lista(a.get("etiquetas"))) if et_ok else []):
            clauses.append(f"{CLAVE_DOC} IN (SELECT ruta_rel FROM et.doc_etiqueta WHERE etiqueta_id = ?)")
            sp.append(eid)
        if a.get("expediente") and exp_ok:
            xid = _ids_por_nombre(conn, "expedientes", [a["expediente"]])[0]
            clauses.append(f"{CLAVE_DOC} IN (SELECT ruta_rel FROM et.doc_expediente WHERE expediente_id = ?)")
            sp.append(xid)
        ini, fin = rango_fecha(str(a.get("desde") or ""), str(a.get("hasta") or ""))
        if ini is not None:
            clauses.append("d.mtime >= ?")
            sp.append(ini)
        if fin is not None:
            clauses.append("d.mtime < ?")
            sp.append(fin)
        if a.get("carpeta"):
            clauses.append(f"{CLAVE_DOC} LIKE ?")
            sp.append(str(a["carpeta"]).replace("\\", "/").strip("/") + "/%")
        if not ps["match"] and not clauses and not ps["exclude"]:
            raise ValueError("Indica al menos un criterio: todas, alguna, frase, etiquetas, expediente, carpeta o fechas.")
        cols = "d.id, d.nombre, d.ruta_rel, d.mtime, d.num_paginas, d.sin_texto, d.texto"
        if ps["match"] and orden == "relevancia":
            sql_from = "FROM documentos_fts f JOIN documentos d ON d.id = f.rowid WHERE documentos_fts MATCH ?"
            q: List[Any] = [ps["match"]]
            if ps["exclude"]:
                sql_from += " AND d.id NOT IN (SELECT rowid FROM documentos_fts WHERE documentos_fts MATCH ?)"
                q.append(ps["exclude"])
            for c in clauses:
                sql_from += " AND " + c
            q += sp
            order = BM25
        else:
            w = ["1=1"]
            q = []
            if ps["match"]:
                w.append("d.id IN (SELECT rowid FROM documentos_fts WHERE documentos_fts MATCH ?)")
                q.append(ps["match"])
            if ps["exclude"]:
                w.append("d.id NOT IN (SELECT rowid FROM documentos_fts WHERE documentos_fts MATCH ?)")
                q.append(ps["exclude"])
            sql_from = "FROM documentos d WHERE " + " AND ".join(w + clauses)
            q += sp
            order = {"fecha_asc": "d.mtime ASC, d.id ASC", "nombre": "d.nombre ASC"}.get(orden, "d.mtime DESC, d.id DESC")
        total = conn.execute(f"SELECT COUNT(*) {sql_from}", q).fetchone()[0]
        rows = conn.execute(f"SELECT {cols} {sql_from} ORDER BY {order} LIMIT ? OFFSET ?", q + [limite, offset]).fetchall()
        claves = [r["ruta_rel"].replace("\\", "/") for r in rows]
        et_de: Dict[str, List[str]] = {}
        ex_de: Dict[str, List[str]] = {}
        if claves and et_ok:
            ph = ",".join("?" * len(claves))
            for r in conn.execute(f"SELECT de.ruta_rel, e.nombre FROM et.doc_etiqueta de JOIN et.etiquetas e "
                                  f"ON e.id = de.etiqueta_id WHERE de.ruta_rel IN ({ph}) ORDER BY e.nombre", claves):
                et_de.setdefault(r[0], []).append(r[1])
        if claves and exp_ok:
            ph = ",".join("?" * len(claves))
            for r in conn.execute(f"SELECT dx.ruta_rel, x.nombre FROM et.doc_expediente dx JOIN et.expedientes x "
                                  f"ON x.id = dx.expediente_id WHERE dx.ruta_rel IN ({ph}) ORDER BY x.nombre", claves):
                ex_de.setdefault(r[0], []).append(r[1])
    finally:
        conn.close()
    items = []
    for r, k in zip(rows, claves):
        it = {"id": r["id"], "nombre": r["nombre"], "ruta_rel": r["ruta_rel"], "fecha_archivo": fecha_txt(r["mtime"]),
              "paginas": r["num_paginas"], "fragmento": make_snippet(r["texto"] or "", ps["terms"])}
        if r["sin_texto"]:
            it["aviso"] = "Escaneado sin texto reconocido: solo se encuentra por el nombre o la carpeta."
        if et_de.get(k):
            it["etiquetas"] = et_de[k]
        if ex_de.get(k):
            it["expedientes"] = ex_de[k]
        items.append(it)
    return {"fuente": fte["id"], "total": total, "offset": offset, "devueltos": len(items),
            "consulta_fts": ps["match"], "documentos": items}


def leer_documento(a: Dict[str, Any]) -> Dict[str, Any]:
    fte = fuente(a.get("fuente"))
    conn = conectar(fte["id"])
    try:
        if a.get("id") not in (None, ""):
            r = conn.execute("SELECT * FROM documentos WHERE id = ?", (int(a["id"]),)).fetchone()
        elif a.get("ruta_rel"):
            rr = str(a["ruta_rel"]).replace("/", "\\")
            r = conn.execute("SELECT * FROM documentos d WHERE d.ruta_rel = ? OR d.ruta_rel = ? OR "
                             f"{CLAVE_DOC} = ?", (rr, str(a["ruta_rel"]), str(a["ruta_rel"]).replace("\\", "/"))).fetchone()
        else:
            raise ValueError("Indica «id» o «ruta_rel».")
        if not r:
            raise ValueError("Documento no encontrado (el id cambia si el archivo se modifica: vuelve a buscarlo).")
        arch = conn.execute("SELECT ext, size, estado, error, ocr FROM archivos WHERE id = ?", (r["archivo_id"],)).fetchone()
    finally:
        conn.close()
    texto = r["texto"] or ""
    desde = max(int(a.get("desde") or 0), 0)
    maximo = min(max(int(a.get("max_caracteres") or 30000), 1000), MAX_LECTURA)
    trozo = texto[desde:desde + maximo]
    res = {"id": r["id"], "nombre": r["nombre"], "ruta_rel": r["ruta_rel"], "ruta_windows": ruta_windows(fte, r["ruta_rel"]),
           "fecha_archivo": fecha_txt(r["mtime"]), "paginas": r["num_paginas"], "caracteres_totales": len(texto),
           "desde": desde, "hasta": desde + len(trozo), "texto": trozo}
    if desde + len(trozo) < len(texto):
        res["continua"] = f"Hay más texto: vuelve a llamar con desde={desde + len(trozo)}."
    if r["sin_texto"]:
        res["aviso"] = "PDF escaneado sin texto reconocido (pendiente de OCR o sin resultado)."
    elif arch and arch["ocr"] == 1:
        res["aviso"] = "Texto obtenido por OCR: puede contener errores de reconocimiento."
    if r["otras_rutas"]:
        res["copias_identicas"] = [x for x in r["otras_rutas"].splitlines() if x.strip()]
    return res


def listar_expedientes(a: Dict[str, Any]) -> Dict[str, Any]:
    fte = fuente(a.get("fuente"))
    conn = conectar(fte["id"])
    try:
        if not tabla_et(conn, "expedientes"):
            return {"fuente": fte["id"], "expedientes": []}
        rows = conn.execute("SELECT x.id, x.nombre, x.notas, x.modificado_en, "
                            "(SELECT COUNT(*) FROM et.doc_expediente dx WHERE dx.expediente_id = x.id) AS documentos "
                            "FROM et.expedientes x ORDER BY x.modificado_en DESC").fetchall()
    finally:
        conn.close()
    return {"fuente": fte["id"], "expedientes": [dict(r) for r in rows]}


def listar_etiquetas(a: Dict[str, Any]) -> Dict[str, Any]:
    fte = fuente(a.get("fuente"))
    conn = conectar(fte["id"])
    try:
        if not tabla_et(conn, "etiquetas"):
            return {"fuente": fte["id"], "etiquetas": []}
        rows = conn.execute("SELECT e.id, e.nombre, (SELECT COUNT(*) FROM et.doc_etiqueta de WHERE de.etiqueta_id = e.id) "
                            "AS documentos FROM et.etiquetas e ORDER BY e.nombre").fetchall()
    finally:
        conn.close()
    return {"fuente": fte["id"], "etiquetas": [dict(r) for r in rows]}


def estado(a: Dict[str, Any]) -> Dict[str, Any]:
    res = []
    for f in fuentes():
        it = {"id": f["id"], "nombre": f.get("nombre"), "carpeta": f.get("biblioteca")}
        try:
            conn = conectar(f["id"])
            try:
                it["documentos"] = conn.execute("SELECT COUNT(*) FROM documentos").fetchone()[0]
                it["escaneados_sin_texto"] = conn.execute("SELECT COUNT(*) FROM documentos WHERE sin_texto = 1").fetchone()[0]
                ult = conn.execute("SELECT MAX(indexado_en) FROM archivos").fetchone()[0]
                it["ultima_indexacion"] = ult
            finally:
                conn.close()
        except (ValueError, sqlite3.Error) as e:
            it["error"] = str(e)
        res.append(it)
    return {"fuentes": res}


# ==============================================================================
# HERRAMIENTAS MCP
# ==============================================================================

_FUENTE = {"type": "string", "description": "Fuente: «profesional» (por defecto, documentación del Grupo) o «personal»."}

HERRAMIENTAS = [
    {"name": "buscar",
     "description": ("Busca en el índice de texto completo de FinderJR («Oráculo»): ~15.000 documentos corporativos del "
                     "Grupo JL Arenas (facturas, contratos, escrituras, modelos y notificaciones de la AEAT, juzgados…). "
                     "Búsqueda literal como en Oráculo: cada palabra se busca como prefijo, sin distinguir acentos ni "
                     "mayúsculas; las cifras se encuentran con o sin punto de miles. Devuelve id, nombre, ruta, fecha del "
                     "archivo y un fragmento. Para el texto completo, usa leer_documento con el id."),
     "inputSchema": {"type": "object", "properties": {
         "todas": {"type": "string", "description": "Palabras que deben aparecer todas (AND), separadas por espacios."},
         "alguna": {"type": "string", "description": "Palabras de las que basta una (OR)."},
         "frase": {"type": "string", "description": "Frase literal; varias, cada una entre comillas dobles."},
         "excluye": {"type": "string", "description": "Palabras que no deben aparecer."},
         "donde": {"type": "string", "enum": ["todo", "nombre", "contenido"], "description": "Buscar en todo (defecto), solo en el nombre del archivo o solo en el contenido."},
         "fuente": _FUENTE,
         "etiquetas": {"type": "array", "items": {"type": "string"}, "description": "Nombres de etiquetas que debe llevar (todas)."},
         "expediente": {"type": "string", "description": "Nombre o id de un expediente."},
         "carpeta": {"type": "string", "description": "Subcarpeta de la Biblioteca (p. ej. «2026»)."},
         "desde": {"type": "string", "description": "Fecha del archivo desde (AAAA, AAAA-MM o AAAA-MM-DD)."},
         "hasta": {"type": "string", "description": "Fecha del archivo hasta, incluida (AAAA, AAAA-MM o AAAA-MM-DD)."},
         "orden": {"type": "string", "enum": ["relevancia", "fecha_desc", "fecha_asc", "nombre"]},
         "limite": {"type": "integer", "description": "Resultados por página (1-100, defecto 20)."},
         "offset": {"type": "integer", "description": "Para paginar."}}}},
    {"name": "leer_documento",
     "description": ("Devuelve el texto completo ya extraído (o reconocido por OCR) de un documento del índice, por id o "
                     "ruta_rel, con su ruta en Windows. Textos largos por trozos: usa «desde» para continuar. "
                     "Las páginas van separadas por «--- [PÁGINA SIGUIENTE] ---»."),
     "inputSchema": {"type": "object", "properties": {
         "id": {"type": "integer"}, "ruta_rel": {"type": "string"}, "fuente": _FUENTE,
         "desde": {"type": "integer", "description": "Carácter inicial (defecto 0)."},
         "max_caracteres": {"type": "integer", "description": "Máximo de caracteres (defecto 30.000, tope 60.000)."}}}},
    {"name": "listar_expedientes",
     "description": "Lista los expedientes creados a mano en Oráculo (nombre, notas y nº de documentos).",
     "inputSchema": {"type": "object", "properties": {"fuente": _FUENTE}}},
    {"name": "listar_etiquetas",
     "description": "Lista las etiquetas de Oráculo con su nº de documentos.",
     "inputSchema": {"type": "object", "properties": {"fuente": _FUENTE}}},
    {"name": "estado",
     "description": "Fuentes disponibles, nº de documentos y fecha de la última indexación.",
     "inputSchema": {"type": "object", "properties": {}}},
]
for _h in HERRAMIENTAS:
    _h["annotations"] = {"readOnlyHint": True, "openWorldHint": False}

FUNCIONES = {"buscar": buscar, "leer_documento": leer_documento, "listar_expedientes": listar_expedientes,
             "listar_etiquetas": listar_etiquetas, "estado": estado}


def atender(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    metodo = msg.get("method")
    mid = msg.get("id")
    if mid is None:  # notificación: no se responde
        return None
    if metodo == "initialize":
        version = (msg.get("params") or {}).get("protocolVersion") or PROTOCOLO_DEFECTO
        res = {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVIDOR,
               "instructions": "Índice documental FinderJR (Oráculo) del Grupo JL Arenas, solo lectura."}
    elif metodo == "ping":
        res = {}
    elif metodo == "tools/list":
        res = {"tools": HERRAMIENTAS}
    elif metodo == "tools/call":
        p = msg.get("params") or {}
        fn = FUNCIONES.get(p.get("name"))
        if not fn:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Herramienta desconocida: {p.get('name')}"}}
        try:
            datos = fn(p.get("arguments") or {})
            res = {"content": [{"type": "text", "text": json.dumps(datos, ensure_ascii=False, indent=1)}]}
        except (ValueError, TypeError, sqlite3.Error) as e:
            res = {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Método no soportado: {metodo}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}


def main_stdio() -> None:
    entrada = sys.stdin.buffer
    salida = sys.stdout.buffer
    for linea in entrada:
        linea = linea.strip()
        if not linea:
            continue
        try:
            msg = json.loads(linea.decode("utf-8"))
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON no válido"}}
        else:
            try:
                resp = atender(msg)
            except Exception as e:  # nunca tumbar el servidor por una petición
                resp = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": str(e)}}
        if resp is not None:
            salida.write(json.dumps(resp, ensure_ascii=False).encode("utf-8") + b"\n")
            salida.flush()



# ==============================================================================
# TRANSPORTE HTTP («streamable HTTP», endpoint /mcp) PARA LA RED LOCAL
# ==============================================================================

PUERTO_DEFECTO = 8780
RUTA_MCP = "/mcp"
MAX_CUERPO = 4 * 1024 * 1024
_log_lock = threading.Lock()


def _log(texto: str) -> None:
    """Registro por stderr (con pythonw no hay stderr: se omite sin fallar)."""
    if sys.stderr is None:
        return
    with _log_lock:
        try:
            sys.stderr.write(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S ") + texto + "\n")
            sys.stderr.flush()
        except (OSError, ValueError):
            pass


def _origen_permitido(origin: Optional[str]) -> bool:
    """Defensa contra «DNS rebinding» (lo exige la especificación MCP): si una página web llama al servidor
    desde un navegador, su Origin debe ser este equipo o una IP privada de la red local."""
    if not origin or origin == "null":
        return True  # clientes MCP de escritorio y curl no envían Origin
    host = (urllib.parse.urlsplit(origin).hostname or "").lower()
    if host in ("localhost",) or host.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


class ManejadorMCP(BaseHTTPRequestHandler):
    server_version = "FinderJR-MCP/" + SERVIDOR["version"]
    protocol_version = "HTTP/1.1"

    def log_message(self, formato: str, *args: Any) -> None:  # sustituye al log de http.server
        _log(f"{self.client_address[0]} " + (formato % args))

    def _enviar(self, codigo: int, cuerpo: Optional[Any] = None, cabeceras: Optional[Dict[str, str]] = None) -> None:
        datos = b"" if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        if cuerpo is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (cabeceras or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if datos:
            self.wfile.write(datos)

    def _error(self, codigo: int, rpc: int, mensaje: str, mid: Any = None) -> None:
        self._enviar(codigo, {"jsonrpc": "2.0", "id": mid, "error": {"code": rpc, "message": mensaje}})

    def _ruta_ok(self) -> bool:
        if urllib.parse.urlsplit(self.path).path.rstrip("/") != RUTA_MCP:
            self._error(404, -32601, f"Ruta no encontrada: use {RUTA_MCP}")
            return False
        if not _origen_permitido(self.headers.get("Origin")):
            self._error(403, -32600, "Origin no permitido")
            return False
        return True

    def do_POST(self) -> None:
        if not self._ruta_ok():
            return
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = -1
        if largo <= 0 or largo > MAX_CUERPO:
            self._error(400, -32600, "Cuerpo vacío, sin Content-Length o demasiado grande")
            return
        bruto = self.rfile.read(largo)
        try:
            msg = json.loads(bruto.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._error(400, -32700, "JSON no válido")
            return
        lote = msg if isinstance(msg, list) else [msg]
        respuestas = []
        for m in lote:
            if not isinstance(m, dict):
                respuestas.append({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Petición no válida"}})
                continue
            try:
                r = atender(m)
            except Exception as e:  # nunca tumbar el servidor por una petición
                r = {"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32603, "message": str(e)}}
            if r is not None:
                respuestas.append(r)
        if not respuestas:  # solo notificaciones o respuestas del cliente
            self._enviar(202)
        else:
            self._enviar(200, respuestas if isinstance(msg, list) else respuestas[0])

    def do_GET(self) -> None:
        if not self._ruta_ok():
            return
        self._enviar(405, {"error": "Este servidor no ofrece flujo SSE; use POST " + RUTA_MCP}, {"Allow": "POST"})

    def do_DELETE(self) -> None:
        if not self._ruta_ok():
            return
        self._enviar(405, {"error": "Sin sesiones que cerrar"}, {"Allow": "POST"})


class ServidorMCP(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, TimeoutError)):
            return  # el cliente cerró la conexión: no es un error del servidor
        _log(f"{client_address[0]} error atendiendo la petición: {e!r}")


def _valor_arg(nombre: str) -> Optional[str]:
    if nombre in sys.argv:
        i = sys.argv.index(nombre)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    for a in sys.argv:
        if a.startswith(nombre + "="):
            return a.split("=", 1)[1]
    return None


def main_http() -> None:
    host = _valor_arg("--host") or os.environ.get("FINDERJR_MCP_HOST") or "0.0.0.0"
    puerto_txt = _valor_arg("--port") or os.environ.get("FINDERJR_MCP_PORT") or str(PUERTO_DEFECTO)
    try:
        puerto = int(puerto_txt)
    except ValueError:
        sys.exit(f"Puerto no válido: {puerto_txt}")
    try:
        servidor = ServidorMCP((host, puerto), ManejadorMCP)
    except OSError as e:
        sys.exit(f"No se pudo abrir {host}:{puerto} ({e}). ¿Ya hay otra instancia en marcha?")
    _log(f"FinderJR MCP (HTTP) escuchando en http://{host}:{puerto}{RUTA_MCP} (solo lectura)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


def main() -> None:
    if "--http" in sys.argv:
        main_http()
    else:
        main_stdio()


if __name__ == "__main__":
    if "--probar" in sys.argv:  # prueba rápida desde la consola: python mcp_finderjr.py --probar texto a buscar
        print(json.dumps(buscar({"todas": " ".join(a for a in sys.argv[1:] if a != "--probar") or "AEAT", "limite": 5}),
                         ensure_ascii=False, indent=1))
    else:
        main()
