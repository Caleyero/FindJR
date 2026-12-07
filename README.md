# FinderJR — Buscador de texto completo de la Biblioteca

Aplicación web local (`http://localhost:8766`) que indexa en segundo plano la carpeta **Biblioteca**
y permite buscar en el **texto**, el **nombre de archivo** y la **carpeta** de cada documento.
Tres paneles (Búsqueda | Resultados | Documento con resaltado); cada resultado se lee como una línea de
concordancia, con la palabra encontrada siempre en el mismo eje.

Búsqueda bruta, sin clasificaciones ni interpretación del contenido: lo que aparece en los
resultados contiene literalmente lo buscado.

Indexa **PDF**, **Word (.docx)** y **Excel (.xlsx)** (`extensions` en `finder_config.json`). De los Word y
Excel se muestra el texto con lo buscado resaltado (las fechas de Excel como `dd/mm/aaaa` y los importes en
formato español, `1.224,50`, para que se encuentren igual que en un PDF); «Abrir» los abre con Word/Excel.
Los formatos antiguos `.doc`/`.xls` no se leen.

## Arranque

- **Windows (doble clic)**: `iniciar_finderjr.bat` (sin consola). Abre el navegador y, mientras haya
  una pestaña abierta, sincroniza la Biblioteca cada `sync_interval_min` minutos (10 por defecto).
- **Favorito en el navegador (recomendado)**: `menu.bat` → opción 10, o `arranque_automatico.ps1 -Accion Instalar`. Crea un acceso directo en la carpeta Inicio de Windows que arranca FinderJR en segundo plano al iniciar sesión (sin navegador y sin apagarse al cerrar la pestaña). Desde entonces basta con el favorito `http://localhost:8766/`. Tras actualizar el código: opción 13 (reiniciar). `-Accion Quitar|Iniciar|Detener|Estado` para el resto.
- **Sin iniciar sesión** (para el acceso desde Internet): `menu.bat` → opción 14 (pide permisos de administrador). Crea la tarea programada «FinderJR sin sesion», que arranca FinderJR al encender el PC aunque nadie entre en Windows (p. ej. tras reiniciar por actualizaciones) y lo vuelve a arrancar cada 10 min si no está en marcha. Al iniciar sesión, el acceso directo de Inicio lo pasa a la sesión del usuario. Opción 15 para quitarla.
- **Terminal**: `python app_finder.py` (`--no-browser`, `--no-auto-shutdown`).
- **Solo indexar**: `python -m finder.indexador` (fuente activa; `--fuente <id>` otra; `--full` desde cero).
  Detener antes la instancia en segundo plano.
- **Prueba de humo de la API**: `python tools/probar_api.py`.

## Fuentes de documentos (Personal / Profesional…)

Selector en la barra superior (o **Alt+1**, **Alt+2**…) para alternar entre fuentes. Cada fuente tiene su
propia carpeta, su índice y su catálogo de etiquetas: **los resultados nunca se mezclan**. El color de la
barra superior indica en qué fuente se está trabajando. Al cambiar se conservan las palabras buscadas y se
descartan los filtros de etiqueta y los documentos marcados.

- Se crean, renombran y quitan en **Preferencias** (carpeta, subcarpetas y carpetas excluidas de cada una).
- Todas se sincronizan en segundo plano; quitar una borra su índice y conserva sus etiquetas.
- Si otra pestaña cambia de fuente, esta se pone al día sola y nunca modifica la fuente equivocada.
- **Traer de la oficina** (solo en el puesto que recibe la carpeta con SyncBiblioteca): casilla en Preferencias de la
  fuente. Muestra un botón en la cabecera que hace la copia por VPN en ese momento, sin esperar a la de las 02:00,
  e indexa lo copiado. Necesita el servicio de SyncBiblioteca (`127.0.0.1:7272`). Funciona también desde el móvil.

## Búsqueda

| Campo | Efecto |
|---|---|
| Contiene todas estas palabras | Deben aparecer todas |
| Contiene alguna de estas palabras | Al menos una |
| Contiene esta frase exacta | Literal y en ese orden (varias frases entre comillas) |
| No contiene ninguna de estas palabras | Descarta el documento si aparece cualquiera |

- **Buscar en**: *Todo* (nombre, carpeta y contenido), *Nombre* (solo el nombre del archivo) o *Contenido*
  (solo el texto del documento). Se aplica a los cuatro campos, también a «No contiene».
- Sin distinguir mayúsculas ni acentos; las palabras se buscan por su comienzo (`arrend` → arrendamiento).
- Cifras con o sin punto de miles (`1224,00` = `1.224,00`) y separadores indiferentes (`B-06976` = `B06976`).
- Orden: relevancia (BM25, con más peso al nombre de archivo y a la carpeta) o fecha de modificación del archivo.
- **Calendario** (fecha de modificación): cada día muestra cuántos documentos cumplen la búsqueda; clic en un
  día (o en el nombre del mes) para ver solo los de esa fecha, otro clic para quitarlo.

## OCR de los escaneados

Los PDF escaneados sin capa de texto se pasan por el **OCR de Windows** (español; no hay que instalar nada)
en segundo plano, de uno en uno: unos 20-30 minutos la primera vez (~940 documentos) y después solo los
nuevos. Mientras tanto la cabecera muestra «OCR n/total», y los aún pendientes llevan la marca **OCR** (solo
se encuentran por nombre y carpeta). Con el botón **OCR** de la previsualización se procesa uno al momento.
Lo manuscrito no se reconoce. El texto reconocido se guarda en `ocr_cache.db` (no se repite al reindexar;
conviene incluirlo en las copias de seguridad). Para desactivar el automático: `"ocr_auto": false` en
`finder_config.json`.

## Etiquetas

Etiquetas manuales con color: las pone siempre el usuario, nunca el programa.

- **Filtrar**: en el panel de Búsqueda, clic en una etiqueta muestra solo los documentos que la llevan
  (varias = todas a la vez); **Ctrl+clic** oculta los que la llevan. «Sin etiquetar» ayuda a ir clasificando.
- **Poner/quitar**: «+ Etiqueta» en la previsualización, teclas **1-9** (documento actual o los marcados)
  o el botón **Etiquetar** sobre los documentos marcados (casillas; Mayús+clic marca un rango, Esc desmarca)
  o sobre todos los resultados de la búsqueda.
- **Gestionar**: renombrar, color, tecla rápida y borrar.
- Se guardan en `etiquetas_<fuente>.db` (carpeta del programa, fuera de git), una por fuente:
  **incluirlas en las copias de seguridad**.
  Se vinculan por la ruta del archivo dentro de la Biblioteca: si se mueve o renombra, pierde sus etiquetas.
- El Excel exportado incluye la columna «Etiquetas» y «Unir resultados en 1 PDF» respeta los filtros.

## Renombrar documentos

Doble clic en el nombre (en Resultados o en la previsualización), **F2** o el botón del lápiz.
Intro guarda, Esc cancela; la extensión no se toca. El archivo se renombra **en disco** y el índice y
las etiquetas se actualizan al momento (sin releer el PDF). Tras renombrar aparece «Deshacer».
Si el archivo está abierto en otro programa, Windows no deja renombrarlo: hay que cerrarlo antes.

## Anotar los PDF (solo en el PC)

Botón **Anotar** de la barra de páginas (vista «Con Resaltado»): texto, rectángulo, elipse, flecha y
marcador, con color, grosor, tamaño de letra y fondo de nota. En modo selección se mueven y redimensionan
con el ratón; doble clic en un texto para editarlo; **Supr** quita la seleccionada, **Ctrl+Z** deshace,
**Esc** suelta la selección o sale. Se guardan con «Guardar», al cambiar de página o de documento y con
«Terminar».

Se escriben **en el propio PDF** como anotaciones estándar (se ven en Acrobat, en el navegador y al
imprimir), con guardado incremental: el contenido original queda intacto debajo. La fecha de modificación
del archivo **no cambia**. El texto de las notas se puede buscar. Solo se editan las hechas con FinderJR; las
de otros programas se ven pero no se tocan. No se puede anotar un PDF protegido ni uno abierto en otro programa.

En casa (fuente que recibe de la oficina) se avisa: si el PDF cambia en la oficina, SyncBiblioteca lo
sustituye y se pierden las anotaciones hechas en casa.

## Eliminar documentos

Botón de la papelera en la previsualización o tecla **Supr**, con confirmación (Cancelar es la opción
por defecto). El archivo va a la **Papelera de reciclaje** de Windows y sale del índice. Si se restaura
desde la Papelera, la siguiente sincronización lo vuelve a indexar con sus etiquetas. En unidades de red
(sin Papelera) no se permite.

Si el documento tiene copias idénticas, el modal ofrece eliminarlas también; si no se marca, el documento
sigue en FinderJR (con sus etiquetas) en la ruta de una de sus copias.

## Duplicados

Los archivos **idénticos byte a byte** (misma huella SHA-256) se indexan una sola vez: en Resultados sale
un único documento con la marca **+N** (sus copias). También se encuentra buscando por el nombre o la
carpeta de cualquiera de sus copias. Solo se compara el contenido exacto: dos facturas distintas con el
mismo texto **no** son duplicados.

- Cuando llega un archivo idéntico a otro ya indexado, no se lee su texto: se registra como copia y
  aparece el botón **Duplicados (N)** en la barra superior. FinderJR nunca borra nada por su cuenta.
- En el panel **Duplicados** se marca en cada grupo el archivo que se quiere conservar (por defecto, el
  que tiene etiquetas o el más antiguo) y los demás van a la **Papelera de reciclaje**, grupo a grupo o
  todos a la vez. Justo antes de borrar se vuelve a comprobar que siguen siendo idénticos. Las etiquetas
  de lo eliminado pasan a lo que se conserva.

## Acceso desde Internet (móvil)

En el PC de casa FinderJR se publica en **https://oraculo.noobe.org** (sustituye a Oráculo) a través del
túnel de Cloudflare de `Aplicaciones\Webserver`, protegido con Cloudflare Access (código al correo).

- Desde fuera se puede buscar, ver, descargar, exportar y poner o quitar etiquetas. Renombrar, enviar a la
  Papelera, revisar duplicados y cambiar fuentes o preferencias solo se hace en el PC.
- En el móvil la pantalla muestra un panel cada vez: **Búsqueda**, **Resultados** y **Documento**.
- Configuración (`finder_config.json`, solo en ese PC):
  `"remoto": {"activo": true, "puerto": 8767, "cf_team": "<equipo>.cloudflareaccess.com", "cf_aud": "<AUD de la aplicación de Access>", "emails": ["<tu correo>"]}`.
  Después, reiniciar FinderJR (menú, opción 13). Debe estar en segundo plano permanente.
- Piezas fuera de FinderJR: relé `Webserver\apps\finderjr-relay.yml` (Docker) y el proxy host de
  `oraculo.noobe.org` en Nginx Proxy Manager apuntando a `http://172.18.0.1:8768`.

## Arquitectura

```
app_finder.py          Servidor HTTP + API REST (ThreadingHTTPServer, sin frameworks)
finder/config.py       finder_config.json (fuentes) y rutas Windows/WSL
finder/db.py           Índice SQLite + FTS5, uno por fuente (data/finder_index_<fuente>.db)
finder/etiquetas.py    Etiquetas manuales (etiquetas_<fuente>.db)
finder/duplicados.py   Duplicados exactos (SHA-256): copias registradas sin indexar su texto
finder/ocr.py          OCR de los escaneados (OCR de Windows) con caché por huella
finder/anotaciones.py  Anotaciones de texto y formas escritas en el propio PDF
finder/extraccion.py   Extracción de texto: PDF con PyMuPDF; docx/xlsx leyendo su XML (biblioteca estándar)
finder/indexador.py    Sincronización incremental en paralelo + proceso en segundo plano
static/                Interfaz (sistema visual en DESIGN.md; tipografías en static/fonts)
tools/probar_api.py    Prueba de humo
```

## Pendiente

- Formatos Office antiguos (.doc/.xls; ~200 archivos).
