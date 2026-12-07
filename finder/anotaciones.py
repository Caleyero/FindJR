# -*- coding: utf-8 -*-
"""Anotaciones de texto y formas en los PDF, dibujadas desde la previsualización (solo en el PC).

Se escriben **en el propio PDF** como anotaciones estándar (FreeText, Square, Circle, Line): se ven en
Acrobat, en el navegador y al imprimir, y no se aplanan (el contenido original queda intacto debajo).
Se guardan de forma incremental: los bytes originales del archivo no se reescriben, se añaden detrás.

Las nuestras llevan en su diccionario la clave propia `/FinderJR` con sus propiedades en JSON: así se
distinguen de las de otros programas (que no se tocan ni se muestran como editables) y se pueden volver
a editar con los mismos valores. La geometría se lee siempre de la anotación (por si se movió en Acrobat).

Texto: la letra es Archivo (la de la interfaz), incrustada una vez por documento (`fuentes/archivo-anotaciones.ttf`,
reducida al alfabeto latino, ~45 KB) y dibujada a mano en la apariencia de la anotación con las mismas medidas
que el editor (margen 2 pt, interlineado 1,16). En `/DA` sigue Helvetica: si alguien edita esa nota en Acrobat,
Acrobat la redibuja en Helvetica (decisión del usuario, diciembre 2026).

Coordenadas: el cliente trabaja en puntos sobre la página tal como se ve (con su rotación aplicada,
origen arriba a la izquierda); aquí se convierten a las de la página sin rotar, que son las de PyMuPDF.
"""

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF

CLAVE = "FinderJR"
AUTOR = "FinderJR"
TIPOS = ("texto", "rect", "elipse", "flecha", "marcador")
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_FONDO_TEXTO = (1.0, 0.976, 0.769)  # amarillo claro de nota (#fff9c4)

FUENTE_TEXTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fuentes", "archivo-anotaciones.ttf")
_FUENTE_NOMBRE = "FJRArchivo"
_CLAVE_FUENTE = "FinderJRFuente"  # en el catálogo: xref de la fuente ya incrustada en este PDF
_PADDING = 2.0  # como .anot-text en styles.css
_INTERLINEA = 1.16
_fuente: Optional[fitz.Font] = None


class AnotacionError(ValueError):
    pass


def _rgb(h: str) -> Tuple[float, float, float]:
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def _num(v: Any, lo: float, hi: float, defecto: float) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return defecto
    return defecto if x != x else max(lo, min(hi, x))


def indice_pagina(pdf: fitz.Document, primera_pag: int, rel_page: int) -> int:
    """Índice (base 0) de la página `rel_page` (base 1) de un documento que empieza en `primera_pag`."""
    return max(0, min(len(pdf) - 1, int(primera_pag) - 1 + int(rel_page) - 1))


def _props(pdf: fitz.Document, xref: int) -> Optional[Dict[str, Any]]:
    """Propiedades de una anotación nuestra; None si es de otro programa."""
    try:
        tipo, valor = pdf.xref_get_key(xref, CLAVE)
        if tipo != "string":
            return None
        p = json.loads(valor)
        return p if isinstance(p, dict) and p.get("tipo") in TIPOS else None
    except Exception:  # noqa: BLE001
        return None


def propias(page: fitz.Page) -> List[int]:
    """xref de las anotaciones de FinderJR de una página."""
    return [a.xref for a in page.annots() if _props(page.parent, a.xref) is not None]


def listar(ruta: str, primera_pag: int, rel_page: int) -> Dict[str, Any]:
    with fitz.open(ruta) as pdf:
        page = pdf[indice_pagina(pdf, primera_pag, rel_page)]
        rot = page.rotation_matrix
        items, ajenas = [], 0
        for a in page.annots():
            p = _props(pdf, a.xref)
            if p is None:
                if a.type[0] not in (fitz.PDF_ANNOT_POPUP, fitz.PDF_ANNOT_LINK, fitz.PDF_ANNOT_WIDGET):
                    ajenas += 1
                continue
            it = dict(p, id=a.xref)
            if p["tipo"] == "flecha":
                v = a.vertices or []
                if len(v) >= 2:
                    p1, p2 = fitz.Point(v[0]) * rot, fitz.Point(v[-1]) * rot
                    it["puntos"] = [round(p1.x, 2), round(p1.y, 2), round(p2.x, 2), round(p2.y, 2)]
            r = a.rect * rot
            r.normalize()
            if p["tipo"] in ("rect", "elipse"):  # el rectángulo de la anotación incluye medio borde por cada lado
                m = float(p.get("grosor") or 0) / 2
                r = fitz.Rect(r.x0 + m, r.y0 + m, r.x1 - m, r.y1 - m)
            it["rect"] = [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)]
            items.append(it)
        return {"ancho": round(page.rect.width, 2), "alto": round(page.rect.height, 2),
                "items": items, "ajenas": ajenas}


def _normalizar(it: Dict[str, Any], ancho: float, alto: float) -> Dict[str, Any]:
    """Valida lo que llega del cliente y devuelve solo las propiedades que se guardan."""
    tipo = it.get("tipo")
    if tipo not in TIPOS:
        raise AnotacionError("Tipo de anotación no válido.")
    color = it.get("color") if isinstance(it.get("color"), str) and _COLOR.match(it["color"]) else "#d32f2f"
    p: Dict[str, Any] = {"tipo": tipo, "color": color.lower()}
    if tipo == "texto":
        texto = str(it.get("texto") or "").replace("\r\n", "\n").strip()
        if not texto:
            raise AnotacionError("Una anotación de texto vacía no se guarda.")
        p["texto"] = texto[:2000]
        p["tamano"] = round(_num(it.get("tamano"), 6, 48, 11), 1)
        p["fondo"] = bool(it.get("fondo"))
    else:
        p["grosor"] = round(_num(it.get("grosor"), 0.5, 8, 2), 1)
    if tipo == "flecha":
        pts = it.get("puntos")
        if not isinstance(pts, list) or len(pts) != 4:
            raise AnotacionError("Flecha sin puntos.")
        p["puntos"] = [_num(pts[0], 0, ancho, 0), _num(pts[1], 0, alto, 0),
                       _num(pts[2], 0, ancho, 0), _num(pts[3], 0, alto, 0)]
    else:
        r = it.get("rect")
        if not isinstance(r, list) or len(r) != 4:
            raise AnotacionError("Anotación sin posición.")
        x0, y0, x1, y1 = (_num(r[0], 0, ancho, 0), _num(r[1], 0, alto, 0), _num(r[2], 0, ancho, 0), _num(r[3], 0, alto, 0))
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        if x1 - x0 < 2 or y1 - y0 < 2:
            raise AnotacionError("Anotación demasiado pequeña.")
        p["rect"] = [x0, y0, x1, y1]
    return p


def _font() -> fitz.Font:
    global _fuente
    if _fuente is None:
        _fuente = fitz.Font(fontfile=FUENTE_TEXTO)
    return _fuente


def _xref_fuente(pdf: fitz.Document, page: fitz.Page) -> int:
    """xref de Archivo en este PDF: la reutiliza si ya se incrustó (aunque fuera en otra sesión)."""
    cat = pdf.pdf_catalog()
    tipo, valor = pdf.xref_get_key(cat, _CLAVE_FUENTE)
    if tipo == "xref":
        x = int(valor.split()[0])
        if 0 < x < pdf.xref_length() and pdf.xref_get_key(x, "Type")[1] == "/Font":
            return x
    x = page.insert_font(fontname=_FUENTE_NOMBRE, fontfile=FUENTE_TEXTO)
    pdf.xref_set_key(cat, _CLAVE_FUENTE, f"{x} 0 R")
    return x


def _lineas(texto: str, ancho: float, tam: float) -> List[str]:
    """Reparte el texto en líneas como el navegador (pre-wrap + break-word): respeta los saltos y parte por
    espacios; una palabra que no cabe se corta por letras."""
    f = _font()
    medir = lambda t: f.text_length(t, fontsize=tam)  # noqa: E731
    out: List[str] = []
    for parrafo in texto.split("\n"):
        linea = ""
        for trozo in re.findall(r"\S+\s*|\s+", parrafo):
            if medir((linea + trozo).rstrip()) <= ancho:
                linea += trozo
                continue
            if linea.strip():
                out.append(linea.rstrip())
            linea = trozo
            while len(linea.rstrip()) > 1 and medir(linea.rstrip()) > ancho:  # palabra más ancha que la caja
                n = len(linea.rstrip()) - 1
                while n > 1 and medir(linea[:n]) > ancho:
                    n -= 1
                out.append(linea[:n])
                linea = linea[n:]
        out.append(linea.rstrip())
    return out


def _texto_archivo(pdf: fitz.Document, page: fitz.Page, a: fitz.Annot, p: Dict[str, Any]) -> None:
    """Sustituye el texto en Helvetica de la apariencia por el mismo texto en Archivo."""
    ap = pdf.xref_get_key(a.xref, "AP/N")
    if ap[0] != "xref":
        return
    apx = int(ap[1].split()[0])
    cont = pdf.xref_stream(apx).decode("latin-1")
    if "BT" not in cont:
        return
    fx = _xref_fuente(pdf, page)
    f = _font()
    tam = float(p["tamano"])
    x0, y0, x1, y1 = p["rect"]  # en la página tal como se ve: el ancho y alto de la caja de texto
    borde = 0.75 if p["fondo"] else 0.0
    pad = _PADDING + borde
    ancho, alto = x1 - x0, y1 - y0
    paso = tam * _INTERLINEA
    base = pad + (paso - (f.ascender - f.descender) * tam) / 2 + f.ascender * tam  # primera línea, desde arriba
    r, g, b = _rgb(p["color"])
    ops = [f"BT /{_FUENTE_NOMBRE} {tam:g} Tf {r:.3f} {g:.3f} {b:.3f} rg"]
    for i, linea in enumerate(_lineas(p["texto"], ancho - 2 * pad, tam)):
        y = alto - base - i * paso
        if y < -tam:
            break
        glifos = "".join(f"{f.has_glyph(ord(c)) or f.has_glyph(63):04x}" for c in linea)
        ops.append(f"1 0 0 1 {pad:.2f} {y:.2f} Tm <{glifos}> Tj")
    ops.append("ET")
    nuevo = re.sub(r"BT.*ET", lambda _m: "\n".join(ops), cont, count=1, flags=re.S)
    pdf.update_stream(apx, nuevo.encode("latin-1"))
    pdf.xref_set_key(apx, "Resources/Font", f"<</{_FUENTE_NOMBRE} {fx} 0 R>>")


def _crear(pdf: fitz.Document, page: fitz.Page, p: Dict[str, Any]) -> None:
    derot = page.derotation_matrix
    color = _rgb(p["color"])
    tipo = p["tipo"]
    if tipo == "flecha":
        x0, y0, x1, y1 = p["puntos"]
        a = page.add_line_annot(fitz.Point(x0, y0) * derot, fitz.Point(x1, y1) * derot)
        a.set_line_ends(fitz.PDF_ANNOT_LE_NONE, fitz.PDF_ANNOT_LE_CLOSED_ARROW)
        a.set_colors(stroke=color, fill=color)
        a.set_border(width=p["grosor"])
    else:
        r = fitz.Rect(p["rect"]) * derot
        r.normalize()
        if tipo == "texto":
            # Sin border_color: PyMuPDF ≥ 1.25 solo lo admite en texto enriquecido; el borde toma el color del texto
            a = page.add_freetext_annot(r, p["texto"], fontsize=p["tamano"], fontname="helv", text_color=color,
                                        fill_color=_FONDO_TEXTO if p["fondo"] else None, rotate=page.rotation)
            a.set_border(width=0.75 if p["fondo"] else 0)
        elif tipo == "elipse":
            a = page.add_circle_annot(r)
            a.set_colors(stroke=color)
            a.set_border(width=p["grosor"])
        elif tipo == "rect":
            a = page.add_rect_annot(r)
            a.set_colors(stroke=color)
            a.set_border(width=p["grosor"])
        else:  # marcador: rectángulo relleno translúcido, sin borde
            a = page.add_rect_annot(r)
            a.set_colors(stroke=color, fill=color)
            a.set_border(width=0)
            a.set_opacity(0.5)
    a.set_info(title=AUTOR, content=p.get("texto", ""))
    if tipo == "texto":
        a.update(fontsize=p["tamano"], fontname="helv", text_color=color,
                 fill_color=_FONDO_TEXTO if p["fondo"] else None, rotate=page.rotation)
        _texto_archivo(pdf, page, a, p)
    elif tipo == "marcador":
        a.update(blend_mode=fitz.PDF_BM_Multiply, opacity=0.5)
    else:
        a.update()
    guardado = {k: v for k, v in p.items() if k not in ("rect", "puntos")}
    pdf.xref_set_key(a.xref, CLAVE, fitz.get_pdf_str(json.dumps(guardado, ensure_ascii=False)))


def comprobar_editable(pdf: fitz.Document) -> None:
    if pdf.needs_pass or pdf.is_encrypted:
        raise AnotacionError("El PDF está protegido con contraseña: no se puede anotar.")
    if pdf.metadata and pdf.metadata.get("encryption") and not (pdf.permissions & fitz.PDF_PERM_ANNOTATE):
        raise AnotacionError("El PDF está protegido y no permite añadir anotaciones.")


def guardar(ruta: str, primera_pag: int, rel_page: int, items: List[Dict[str, Any]]) -> bool:
    """Deja en la página exactamente las anotaciones de FinderJR indicadas:
    - con `id` y sin `modificado`: se conserva tal cual;
    - con `id` y `modificado`, o sin `id`: se (re)crea con sus propiedades;
    - las nuestras que no aparecen: se borran. Las de otros programas no se tocan.
    Guarda de forma incremental y conserva la fecha de modificación del archivo (es la fecha del documento
    en FinderJR). Devuelve si ha cambiado algo."""
    if not isinstance(items, list) or len(items) > 500:
        raise AnotacionError("Petición no válida.")
    st = os.stat(ruta)
    tmp = None
    with fitz.open(ruta) as pdf:
        comprobar_editable(pdf)
        page = pdf[indice_pagina(pdf, primera_pag, rel_page)]
        ancho, alto = page.rect.width, page.rect.height
        nuestras = set(propias(page))
        conservar, crear = set(), []
        for it in items:
            if not isinstance(it, dict):
                raise AnotacionError("Petición no válida.")
            xid = it.get("id")
            if isinstance(xid, int) and xid in nuestras and not it.get("modificado"):
                conservar.add(xid)
            else:
                crear.append(_normalizar(it, ancho, alto))
        borrar = nuestras - conservar
        if not borrar and not crear:
            return False
        for xref in borrar:
            page.delete_annot(page.load_annot(xref))
        for p in crear:
            _crear(pdf, page, p)
        try:
            if pdf.can_save_incrementally():
                pdf.saveIncr()
            else:  # PDF reparado al abrirlo: hay que reescribirlo entero (a un temporal y después se sustituye)
                tmp = ruta + ".finderjr-tmp"
                pdf.save(tmp, garbage=1, deflate=True)
        except (PermissionError, RuntimeError) as e:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
            raise AnotacionError("No se ha podido guardar el PDF: puede que esté abierto en otro programa "
                                 f"(Acrobat, visor…) o que no haya permisos. ({e})") from None
    try:
        if tmp:
            os.replace(tmp, ruta)
        os.utime(ruta, ns=(st.st_atime_ns, st.st_mtime_ns))
    except PermissionError:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
        raise AnotacionError("No se ha podido guardar el PDF: está abierto en otro programa. Ciérralo e inténtalo de nuevo.") from None
    return True
