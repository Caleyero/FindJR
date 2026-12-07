"""Marca para volver a extraer los archivos que se quedaron cortos con los límites anteriores
(60 páginas y 400.000 caracteres). Pone mtime=0 en `archivos`, así la siguiente sincronización de
FinderJR los trata como modificados y los extrae con los límites actuales de finder_config.json y
extraccion.py. No borra nada ni toca etiquetas, expedientes ni anotaciones.

Uso (en Windows, desde la carpeta de FinderJR, con FinderJR ya reiniciado):
    python tools\\reextraer_largos.py            # muestra cuántos se marcarían, sin cambiar nada
    python tools\\reextraer_largos.py --aplicar  # los marca
"""
import os
import sqlite3
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINAS_ANTES = 60
CARACTERES_ANTES = 399000  # el tope anterior era 400.000; margen por las anotaciones

SQL_FILTRO = """
    FROM archivos a
    WHERE a.ext <> '.docx' AND a.ext <> '.docm'
      AND (a.paginas > ? OR EXISTS (SELECT 1 FROM documentos d
                                    WHERE d.archivo_id = a.id AND length(d.texto) >= ?))
"""


def main() -> None:
    aplicar = "--aplicar" in sys.argv
    for fid in ("profesional", "personal"):
        ruta = os.path.join(RAIZ, "data", f"finder_index_{fid}.db")
        if not os.path.exists(ruta):
            continue
        conn = sqlite3.connect(ruta, timeout=30)
        try:
            n, pags = conn.execute("SELECT count(*), coalesce(sum(a.paginas), 0)" + SQL_FILTRO,
                                   (PAGINAS_ANTES, CARACTERES_ANTES)).fetchone()
            print(f"{fid}: {n} archivos ({pags} páginas)")
            if aplicar and n:
                with conn:
                    conn.execute("UPDATE archivos SET mtime = 0 WHERE id IN (SELECT a.id" + SQL_FILTRO + ")",
                                 (PAGINAS_ANTES, CARACTERES_ANTES))
                print("  marcados: se volverán a extraer en la próxima sincronización")
        finally:
            conn.close()
    if not aplicar:
        print("\nNo se ha cambiado nada. Para marcarlos: python tools\\reextraer_largos.py --aplicar")


if __name__ == "__main__":
    main()
