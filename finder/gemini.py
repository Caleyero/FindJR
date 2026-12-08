# -*- coding: utf-8 -*-
"""
«¿Qué es este documento?»: pregunta a Gemini (Google) por un documento concreto, a petición del usuario.

- Solo se envía el documento sobre el que se pregunta, y solo cuando el usuario pulsa el botón. La respuesta
  se muestra en un diálogo: no crea etiquetas, expedientes ni datos en el índice (decisión de diseño 1).
- Nivel GRATUITO de la API de Gemini (decisión del usuario, diciembre 2026). Ojo: en ese nivel Google puede
  usar lo enviado para mejorar sus productos; la interfaz lo avisa.
- Sin dependencias: la API REST con `urllib`. Configuración en `finder_config.json` → `gemini`
  (`api_key`, `modelo`); también vale la variable de entorno `GEMINI_API_KEY`.
- Se envía el texto del índice (el extraído o el del OCR). Si el PDF no tiene texto útil, el propio PDF
  (Gemini lee PDF, también escaneados), hasta `_MAX_PDF_BYTES`.
- Historial `gemini_consultas.db` (junto a las etiquetas: trabajo del usuario, va en las copias de seguridad):
  se conservan TODAS las consultas de cada documento (por huella SHA-256 o por ruta, y por fuente). La misma
  pregunta con el mismo modelo sobre el mismo contenido reutiliza la última respuesta (no gasta cuota del nivel
  gratuito); «Volver a preguntar» hace una consulta nueva y conserva la anterior.
"""

import base64
import datetime
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from . import config, duplicados
from .extraccion import SEPARADOR_PAGINA, es_pdf

MODELO_POR_DEFECTO = "gemini-3.5-flash"  # gemini-2.5-flash ya no se da a claves nuevas (12/2026)
PREGUNTA_POR_DEFECTO = "¿Qué es este documento?"
_URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
_MAX_TEXTO = 60_000           # caracteres: el nivel gratuito limita los tokens por minuto
_MAX_PDF_BYTES = 15 * 1024 * 1024  # envío en línea: la petición entera no puede pasar de 20 MB
_MAX_PREGUNTA = 500
_TIMEOUT_S = 120

_INSTRUCCIONES = (
    "Eres un asistente que ayuda a una persona a entender documentos de su archivo (facturas, contratos, "
    "escrituras, modelos de Hacienda, cartas del banco, pólizas…). Responde siempre en castellano de España. "
    "Básate solo en el contenido del documento; no inventes nada. Sé BREVE: un resumen, no una descripción "
    "detallada. Para la pregunta «¿Qué es este documento?»: una o dos frases que digan qué es, quién lo emite y "
    "para qué sirve, y después como mucho 5 puntos cortos con lo esencial que aparezca (fechas, importes, "
    "referencias, plazos o lo que haya que hacer). En total, menos de 120 palabras. Para otras preguntas, responde "
    "directamente y en pocas líneas. Formato: texto plano; puedes usar **negrita** y listas con «- ». Nada de tablas."
)

_LOCK = threading.Lock()


class ErrorGemini(Exception):
    pass


def _cfg() -> Dict[str, Any]:
    return config.load_config().get("gemini") or {}


def api_key() -> str:
    return (str(_cfg().get("api_key") or "").strip() or os.environ.get("GEMINI_API_KEY", "").strip())


def modelo() -> str:
    return str(_cfg().get("modelo") or "").strip() or MODELO_POR_DEFECTO


def configurado() -> bool:
    return bool(api_key())


# ------------------------------------------------------------------------------
# Caché de respuestas
# ------------------------------------------------------------------------------

def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(os.path.join(config.ETIQUETAS_DIR, "gemini_consultas.db"), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS consultas (
                        id        INTEGER PRIMARY KEY,
                        fuente    TEXT NOT NULL,
                        hash      TEXT,
                        ruta_rel  TEXT NOT NULL,
                        nombre    TEXT,
                        modelo    TEXT NOT NULL,
                        pregunta  TEXT NOT NULL,
                        respuesta TEXT NOT NULL,
                        envio     TEXT,
                        fecha     TEXT NOT NULL)""")
    if "puesto" not in {r[1] for r in conn.execute("PRAGMA table_info(consultas)")}:
        # Equipo donde se hizo, si llegó con el traspaso entre puestos (NULL = hecha en este)
        conn.execute("ALTER TABLE consultas ADD COLUMN puesto TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS consultas_hash ON consultas (fuente, hash)")
    conn.execute("CREATE INDEX IF NOT EXISTS consultas_ruta ON consultas (fuente, ruta_rel)")
    return conn


def _clave_pregunta(p: str) -> str:
    return " ".join(p.lower().split())


def _publica(r: sqlite3.Row) -> Dict[str, Any]:
    return {k: r[k] for k in ("id", "modelo", "pregunta", "respuesta", "envio", "fecha", "nombre", "puesto")}


def _ruta_clave(doc: Dict[str, Any]) -> str:
    return (doc.get("ruta_rel") or "").replace("\\", "/")


def consultas(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Consultas guardadas de un documento (por su contenido o por su ruta), la más reciente primero."""
    h = duplicados.huella(doc["ruta"]) if os.path.exists(doc["ruta"]) else None
    with _LOCK:
        conn = _db()
        try:
            rows = conn.execute("SELECT * FROM consultas WHERE fuente = ? AND (hash = ? OR ruta_rel = ?) "
                                "ORDER BY fecha DESC, id DESC", (config.fuente_activa_id(), h, _ruta_clave(doc))).fetchall()
        finally:
            conn.close()
    return [_publica(r) for r in rows]


def borrar(consulta_id: int) -> None:
    with _LOCK:
        conn = _db()
        try:
            with conn:
                conn.execute("DELETE FROM consultas WHERE id = ? AND fuente = ? AND puesto IS NULL",  # las recibidas se borran en su puesto
                             (consulta_id, config.fuente_activa_id()))
        finally:
            conn.close()


# ------------------------------------------------------------------------------
# Traspaso entre puestos (finder/traspaso.py): las consultas de la oficina viajan a casa
# ------------------------------------------------------------------------------

_CAMPOS_TRASPASO = ("hash", "ruta_rel", "nombre", "modelo", "pregunta", "respuesta", "envio", "fecha")


def _clave_traspaso(c: Dict[str, Any]) -> tuple:
    return (c.get("fecha"), (c.get("ruta_rel") or "").replace("\\", "/"), c.get("modelo"), c.get("pregunta"))


def exportar(fid: str) -> List[Dict[str, Any]]:
    """Consultas hechas en este puesto (no las recibidas de otro), para publicarlas."""
    with _LOCK:
        conn = _db()
        try:
            rows = conn.execute("SELECT * FROM consultas WHERE fuente = ? AND puesto IS NULL ORDER BY fecha, id", (fid,)).fetchall()
        finally:
            conn.close()
    return [{k: r[k] for k in _CAMPOS_TRASPASO} for r in rows]


def importar(fid: str, items: List[Dict[str, Any]], puesto: str) -> Dict[str, int]:
    """Espejo de las consultas publicadas por `puesto`: añade las nuevas y quita las que ya no publica
    (borradas allí). Las hechas en este puesto no se tocan."""
    puesto = puesto or "otro puesto"
    with _LOCK:
        conn = _db()
        try:
            with conn:
                tenemos = {_clave_traspaso(dict(r)): r["id"] for r in conn.execute(
                    "SELECT id, fecha, ruta_rel, modelo, pregunta FROM consultas WHERE fuente = ? AND puesto = ?", (fid, puesto))}
                llegan = set()
                nuevas = 0
                for c in items or []:
                    if not c.get("pregunta") or not c.get("respuesta") or not c.get("ruta_rel"):
                        continue
                    k = _clave_traspaso(c)
                    llegan.add(k)
                    if k in tenemos:
                        continue
                    conn.execute("INSERT INTO consultas (fuente, hash, ruta_rel, nombre, modelo, pregunta, respuesta, envio, "
                                 "fecha, puesto) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                 (fid, c.get("hash"), k[1], c.get("nombre"), c.get("modelo") or "", c["pregunta"],
                                  c["respuesta"], c.get("envio"), c.get("fecha") or "", puesto))
                    nuevas += 1
                quitar = [i for k, i in tenemos.items() if k not in llegan]
                conn.executemany("DELETE FROM consultas WHERE id = ?", [(i,) for i in quitar])
        finally:
            conn.close()
    return {"nuevas": nuevas, "quitadas": len(quitar)}


def _ultima(h: str, mod: str, preg: str) -> Optional[Dict[str, Any]]:
    with _LOCK:
        conn = _db()
        try:
            rows = conn.execute("SELECT * FROM consultas WHERE fuente = ? AND hash = ? AND modelo = ? "
                                "ORDER BY fecha DESC, id DESC", (config.fuente_activa_id(), h, mod)).fetchall()
        finally:
            conn.close()
    clave = _clave_pregunta(preg)
    for r in rows:
        if _clave_pregunta(r["pregunta"]) == clave:
            return _publica(r)
    return None


def _guardar(doc: Dict[str, Any], h: Optional[str], mod: str, preg: str, respuesta: str, envio: str) -> Dict[str, Any]:
    fecha = datetime.datetime.now().isoformat(timespec="seconds")
    with _LOCK:
        conn = _db()
        try:
            with conn:
                cur = conn.execute("INSERT INTO consultas (fuente, hash, ruta_rel, nombre, modelo, pregunta, respuesta, envio, "
                                   "fecha) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                   (config.fuente_activa_id(), h, _ruta_clave(doc), doc.get("nombre"), mod, preg, respuesta,
                                    envio, fecha))
                cid = cur.lastrowid
        finally:
            conn.close()
    return {"id": cid, "modelo": mod, "pregunta": preg, "respuesta": respuesta, "envio": envio, "fecha": fecha,
            "nombre": doc.get("nombre")}


# ------------------------------------------------------------------------------
# Llamada a la API
# ------------------------------------------------------------------------------

def _texto_util(texto: str) -> str:
    t = (texto or "").replace(SEPARADOR_PAGINA, "\n\n--- página siguiente ---\n\n").strip()
    if len(t) > _MAX_TEXTO:
        t = t[:_MAX_TEXTO] + "\n\n[… documento recortado: solo se envía el principio …]"
    return t


def _llamar(key: str, mod: str, partes: list) -> str:
    """Una llamada; si Google está saturado (503), un reintento a los pocos segundos."""
    try:
        return _llamar_una(key, mod, partes)
    except _Saturado:
        time.sleep(4)
        try:
            return _llamar_una(key, mod, partes)
        except _Saturado:
            raise ErrorGemini(f"El modelo «{mod}» de Gemini está saturado ahora mismo. Vuelve a intentarlo en un rato "
                              "o prueba otro modelo en Preferencias (p. ej. gemini-3.5-flash-lite).") from None


class _Saturado(Exception):
    pass


def _llamar_una(key: str, mod: str, partes: list, pensar_poco: bool = True) -> str:
    cuerpo = {
        "system_instruction": {"parts": [{"text": _INSTRUCCIONES}]},
        "contents": [{"role": "user", "parts": partes}],
        # El razonamiento («thinking») gasta del mismo tope que la respuesta: con 2.048 se cortaba
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 8192},
    }
    if pensar_poco:
        cuerpo["generationConfig"]["thinkingConfig"] = {"thinkingLevel": "low"}
    req = urllib.request.Request(_URL.format(modelo=urllib.parse.quote(mod, safe="-._")),
                                 data=json.dumps(cuerpo).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_S) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            msg = (json.loads(e.read().decode("utf-8")).get("error") or {}).get("message") or ""
        except Exception:  # noqa: BLE001
            msg = ""
        if e.code == 400 and pensar_poco and "thinking" in msg.lower():  # modelo sin «thinkingLevel»
            return _llamar_una(key, mod, partes, pensar_poco=False)
        if e.code == 429:
            raise ErrorGemini("Se ha alcanzado el límite del nivel gratuito de Gemini (consultas por minuto o por día). "
                              "Espera un poco y vuelve a intentarlo.") from None
        if e.code in (400, 401, 403) and "API key" in msg:
            raise ErrorGemini("Google no acepta la clave de API de Gemini: revísala en Preferencias.") from None
        if e.code == 503:
            raise _Saturado() from None
        if e.code == 404:
            raise ErrorGemini(f"Gemini no admite el modelo «{mod}»: cámbialo en Preferencias (p. ej. "
                              f"{MODELO_POR_DEFECTO})." + (f" Google dice: {msg}" if msg else "")) from None
        raise ErrorGemini(f"Gemini ha respondido con el error {e.code}" + (f": {msg}" if msg else ".")) from None
    except urllib.error.URLError as e:
        raise ErrorGemini(f"No se ha podido conectar con Gemini ({e.reason}). ¿Hay conexión a Internet?") from None
    except TimeoutError:
        raise ErrorGemini("Gemini ha tardado demasiado en responder. Vuelve a intentarlo.") from None

    bloqueo = (data.get("promptFeedback") or {}).get("blockReason")
    if bloqueo:
        raise ErrorGemini(f"Gemini se ha negado a analizar el documento ({bloqueo}).")
    cands = data.get("candidates") or []
    if not cands:
        raise ErrorGemini("Gemini no ha devuelto ninguna respuesta.")
    texto = "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts") or [] if not p.get("thought"))
    texto = texto.strip()
    if not texto:
        raise ErrorGemini(f"Gemini no ha devuelto texto (motivo: {cands[0].get('finishReason') or 'desconocido'}).")
    if cands[0].get("finishReason") == "MAX_TOKENS":
        texto += "\n\n[… respuesta cortada por su longitud …]"
    return texto


def preguntar(doc: Dict[str, Any], pregunta: str = "", repetir: bool = False) -> Dict[str, Any]:
    """Pregunta a Gemini por un documento (`doc` = `get_doc`). Devuelve la respuesta y de dónde sale."""
    key = api_key()
    if not key:
        raise ErrorGemini("Falta la clave de API de Gemini: ponla en Preferencias.")
    pregunta = " ".join((pregunta or "").split())[:_MAX_PREGUNTA] or PREGUNTA_POR_DEFECTO
    mod = modelo()
    ruta = doc["ruta"]
    if not os.path.exists(ruta):
        raise ErrorGemini("No se encuentra el archivo en la carpeta.")

    h = duplicados.huella(ruta)
    if h and not repetir:
        c = _ultima(h, mod, pregunta)
        if c:
            return dict(c, cache=True)

    texto = _texto_util(doc.get("texto") or "")
    sin_texto = es_pdf(doc["nombre"]) and bool(doc.get("necesita_ocr")) and doc.get("ocr") != 1
    cabecera = f"Nombre del archivo: {doc['nombre']}\nCarpeta: {os.path.dirname(doc.get('ruta_rel') or '') or '(raíz)'}\n"
    if sin_texto or not texto:
        if not es_pdf(doc["nombre"]):
            raise ErrorGemini("El documento no tiene texto que enviar.")
        size = os.path.getsize(ruta)
        if size > _MAX_PDF_BYTES:
            raise ErrorGemini(f"Es un escaneado de {size / 1048576:.0f} MB sin texto reconocido: Gemini solo admite "
                              f"{_MAX_PDF_BYTES // 1048576} MB. Prueba antes con el botón «OCR».")
        with open(ruta, "rb") as f:
            datos = base64.b64encode(f.read()).decode("ascii")
        partes = [{"inline_data": {"mime_type": "application/pdf", "data": datos}},
                  {"text": f"{cabecera}\nPregunta: {pregunta}"}]
        envio = "pdf"
    else:
        partes = [{"text": f"{cabecera}\nContenido del documento:\n<<<\n{texto}\n>>>\n\nPregunta: {pregunta}"}]
        envio = "texto"

    respuesta = _llamar(key, mod, partes)
    return dict(_guardar(doc, h, mod, pregunta, respuesta, envio), cache=False)
