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
- Caché `gemini_cache.db` (junto a las etiquetas) por huella SHA-256 del archivo + modelo + pregunta:
  repetir la pregunta no gasta cuota del nivel gratuito. «Volver a preguntar» la salta.
"""

import base64
import datetime
import json
import os
import sqlite3
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional

from . import config, duplicados
from .extraccion import SEPARADOR_PAGINA, es_pdf

MODELO_POR_DEFECTO = "gemini-2.5-flash"
PREGUNTA_POR_DEFECTO = "¿Qué es este documento?"
_URL = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
_MAX_TEXTO = 60_000           # caracteres: el nivel gratuito limita los tokens por minuto
_MAX_PDF_BYTES = 15 * 1024 * 1024  # envío en línea: la petición entera no puede pasar de 20 MB
_MAX_PREGUNTA = 500
_TIMEOUT_S = 120

_INSTRUCCIONES = (
    "Eres un asistente que ayuda a una persona a entender documentos de su archivo (facturas, contratos, "
    "escrituras, modelos de Hacienda, cartas del banco, pólizas…). Responde siempre en castellano de España, "
    "con frases breves y claras. Básate solo en el contenido del documento: si un dato no aparece, dilo; no "
    "inventes nada. Para la pregunta «¿Qué es este documento?», empieza con una frase que diga qué tipo de "
    "documento es y quién lo emite, y después una lista corta con lo esencial que aparezca: emisor, "
    "destinatario, fechas, importes, números de referencia, plazos o vencimientos y para qué sirve o qué hay "
    "que hacer con él. Formato: texto plano; puedes usar **negrita** y listas con «- ». Nada de tablas."
)

_CACHE_LOCK = threading.Lock()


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

def _cache() -> sqlite3.Connection:
    conn = sqlite3.connect(os.path.join(config.ETIQUETAS_DIR, "gemini_cache.db"), timeout=30.0)
    conn.execute("""CREATE TABLE IF NOT EXISTS respuestas (
                        hash      TEXT NOT NULL,
                        modelo    TEXT NOT NULL,
                        pregunta  TEXT NOT NULL,
                        respuesta TEXT NOT NULL,
                        fecha     TEXT,
                        PRIMARY KEY (hash, modelo, pregunta))""")
    return conn


def _clave_pregunta(p: str) -> str:
    return " ".join(p.lower().split())


def _cache_leer(h: str, mod: str, preg: str) -> Optional[Dict[str, str]]:
    with _CACHE_LOCK:
        conn = _cache()
        try:
            r = conn.execute("SELECT respuesta, fecha FROM respuestas WHERE hash = ? AND modelo = ? AND pregunta = ?",
                             (h, mod, _clave_pregunta(preg))).fetchone()
        finally:
            conn.close()
    return {"respuesta": r[0], "fecha": r[1]} if r else None


def _cache_guardar(h: str, mod: str, preg: str, respuesta: str, fecha: str) -> None:
    with _CACHE_LOCK:
        conn = _cache()
        try:
            with conn:
                conn.execute("INSERT OR REPLACE INTO respuestas (hash, modelo, pregunta, respuesta, fecha) "
                             "VALUES (?, ?, ?, ?, ?)", (h, mod, _clave_pregunta(preg), respuesta, fecha))
        finally:
            conn.close()


# ------------------------------------------------------------------------------
# Llamada a la API
# ------------------------------------------------------------------------------

def _texto_util(texto: str) -> str:
    t = (texto or "").replace(SEPARADOR_PAGINA, "\n\n--- página siguiente ---\n\n").strip()
    if len(t) > _MAX_TEXTO:
        t = t[:_MAX_TEXTO] + "\n\n[… documento recortado: solo se envía el principio …]"
    return t


def _llamar(key: str, mod: str, partes: list) -> str:
    cuerpo = {
        "system_instruction": {"parts": [{"text": _INSTRUCCIONES}]},
        "contents": [{"role": "user", "parts": partes}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
    }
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
        if e.code == 429:
            raise ErrorGemini("Se ha alcanzado el límite del nivel gratuito de Gemini (consultas por minuto o por día). "
                              "Espera un poco y vuelve a intentarlo.") from None
        if e.code in (400, 401, 403) and "API key" in msg:
            raise ErrorGemini("Google no acepta la clave de API de Gemini: revísala en Preferencias.") from None
        if e.code == 404:
            raise ErrorGemini(f"Gemini no reconoce el modelo «{mod}»: cámbialo en Preferencias.") from None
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
        c = _cache_leer(h, mod, pregunta)
        if c:
            return {"respuesta": c["respuesta"], "fecha": c["fecha"], "modelo": mod, "pregunta": pregunta,
                    "cache": True, "envio": None}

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
    fecha = datetime.datetime.now().isoformat(timespec="seconds")
    if h:
        _cache_guardar(h, mod, pregunta, respuesta, fecha)
    return {"respuesta": respuesta, "fecha": fecha, "modelo": mod, "pregunta": pregunta, "cache": False, "envio": envio}
