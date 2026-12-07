"""Repite el OCR de los escaneados de más de 60 páginas que se quedaron con 60 (su OCR estaba en caché con
el límite anterior). Usa el mismo OCR de Windows que el botón de la interfaz (ocr.ocr_documento, sin caché)
y guarda el resultado en el índice y en ocr_cache.db.

Uso (en Windows, desde la carpeta de FinderJR):
    python tools\\reocr_largos.py            # lista los archivos, sin cambiar nada
    python tools\\reocr_largos.py --aplicar  # hace el OCR (puede tardar bastante)
"""
import os
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from finder import ocr  # noqa: E402
from finder.db import get_conn  # noqa: E402
from finder.extraccion import SEPARADOR_PAGINA  # noqa: E402

PAGINAS_ANTES = 60


def candidatos(fid):
    conn = get_conn(fid)
    try:
        filas = conn.execute(
            """SELECT d.id AS doc_id, a.ruta_rel, a.paginas, d.texto FROM archivos a
               JOIN documentos d ON d.archivo_id = a.id
               WHERE a.ocr = 1 AND a.copia_de IS NULL AND a.ext = '.pdf' AND a.paginas > ?""",
            (PAGINAS_ANTES,)).fetchall()
    finally:
        conn.close()
    out = []
    for f in filas:
        en_indice = (f["texto"] or "").count(SEPARADOR_PAGINA.strip()) + 1
        if en_indice < f["paginas"]:
            out.append((f["doc_id"], f["ruta_rel"], f["paginas"], en_indice))
    return out


def main():
    aplicar = "--aplicar" in sys.argv
    for fid in ("profesional", "personal"):
        lista = candidatos(fid)
        print(f"{fid}: {len(lista)} archivos, {sum(x[2] for x in lista)} páginas")
        for doc_id, rel, pags, en_indice in lista:
            print(f"  {rel}  ({en_indice} de {pags} páginas)")
        if not aplicar:
            continue
        for n, (doc_id, rel, pags, _) in enumerate(lista, 1):
            t0 = time.time()
            print(f"[{n}/{len(lista)}] {rel} ({pags} págs.)...", flush=True)
            try:
                r = ocr.ocr_documento(doc_id, fid)
                print(f"    {r.get('status')} · {r.get('caracteres', 0)} caracteres · {time.time() - t0:.0f} s", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"    ERROR {type(e).__name__}: {e}", flush=True)
    if not aplicar:
        print("\nNo se ha cambiado nada. Para hacer el OCR: python tools\\reocr_largos.py --aplicar")


if __name__ == "__main__":
    main()
