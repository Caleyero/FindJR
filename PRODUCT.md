# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Un único usuario: la persona que lleva la administración, la contabilidad y la parte fiscal de las empresas del Grupo JL Arenas. Usa la herramienta a diario y la conoce a fondo (atajos de teclado, marcado por rangos, teclas 1-9 para etiquetar). No hay más usuarios ni roles.

Situaciones de uso:

- **PC de la oficina**: puesto principal. Aquí se clasifica (etiquetas, expedientes, renombrado, duplicados).
- **PC de casa**: recibe la Biblioteca de la oficina cada noche (SyncBiblioteca, 02:00, por VPN) y las etiquetas y expedientes por traspaso. También puede traer los cambios de la oficina en el momento.
- **Móvil**, desde fuera, en `https://oraculo.noobe.org` (Cloudflare Access, «Solo yo»): consultar, ver, descargar, etiquetar y llenar expedientes. Las operaciones que modifican archivos solo se hacen en el PC.

El trabajo: encontrar enseguida el documento exacto (una factura, una escritura, un contrato, un modelo de la AEAT) para una inspección, una conciliación, una consulta de la gestoría o un expediente, y reunir, marcar y exportar conjuntos de documentos.

## Product Purpose

Buscador local de texto completo sobre la **Biblioteca** documental del grupo: unos 14.500 archivos (9,5 GB), sobre todo PDF (facturas, contratos, escrituras, modelos de la AEAT), más Word (.docx) y Excel (.xlsx). Crece cada día. La app indexa en segundo plano y busca en el texto, el nombre del archivo y la carpeta, con OCR de Windows para los escaneados.

Sirve cuando el documento buscado aparece en segundos, con lo buscado resaltado en la propia página, y se puede abrir, descargar, etiquetar o meter en un expediente sin salir de la pantalla.

## Positioning

**Búsqueda bruta y literal: todo lo que aparece en los resultados contiene literalmente lo buscado.** No clasifica, no interpreta ni adivina. Una primera versión asociaba documentos a entidades, tipos y fechas deducidas del texto, y se quitó del todo porque los filtros llevaban a documentos que no tenían nada que ver y eso hacía perder la confianza en todo lo demás. Toda la organización (etiquetas, expedientes, reglas de etiquetado por nombre de archivo) la decide y la pone el usuario; el programa nunca propone ni deduce nada.

## Operating Context

- Nombre visible: **«Oráculo»** (título, cabecera, textos, exportaciones `Oraculo_…`). Internamente (proyecto, carpeta, scripts, tareas, cabeceras, registros) se sigue llamando **FinderJR**.
- Se abre con un favorito a `http://localhost:8766/` y funciona en segundo plano siempre (arranque al iniciar sesión, o tarea programada sin sesión).
- Navegador de escritorio: Chrome/Edge (la API de acceso a archivos se usa para descargar). En el móvil, Android: un panel cada vez (Búsqueda, Resultados, Documento) y sin visor PDF incrustado.
- **Fuentes** aisladas (Personal, Profesional…), cada una con su carpeta, su índice y sus etiquetas. El color de la barra superior indica en qué fuente se está trabajando. Se cambia con Alt+1, Alt+2…
- Ecosistema: cBank (aplicación hermana con la misma arquitectura), SyncBiblioteca (copia nocturna de oficina a casa), Webserver (túnel de Cloudflare, Nginx Proxy Manager y relé) y un servidor MCP de solo lectura para Claude Desktop.
- Formatos españoles en todas partes: importes `1.224,50` y fechas `dd/mm/aaaa`.

## Capabilities and Constraints

- Búsqueda con cuatro campos (todas, alguna, frase exacta, ninguna) y «Buscar en» Todo, Nombre o Contenido. Sin distinguir mayúsculas ni acentos, por prefijo, con variantes numéricas (`1224,00` = `1.224,00`) y separadores indiferentes (`B-06976` = `B06976`). Se ordena por relevancia (BM25), por fecha de modificación o por nombre, y hay un calendario por días.
- La única fecha que se muestra y por la que se ordena es la fecha de modificación del archivo.
- Previsualización con resaltado (imagen de la página, pestaña Texto y visor PDF), anotaciones escritas en el propio PDF (solo en el PC), renombrado en disco con «Deshacer», envío a la Papelera de reciclaje (nunca se borra del todo), duplicados exactos por SHA-256 (el usuario decide qué conservar), etiquetas manuales con color y tecla, etiquetado automático de facturas por el nombre del archivo y expedientes con notas.
- Exportación: Excel/CSV, unir en un PDF, ZIP o archivos sueltos (solo los marcados).
- **Pila mínima y sin frameworks**: `ThreadingHTTPServer` de la stdlib, SQLite FTS5, PyMuPDF y JS/CSS sin librerías (`static/index.html`, `app.js`, `styles.css`). Única dependencia: PyMuPDF. No añadir Flask, React, Tailwind ni librerías de interfaz.
- Solo local (`127.0.0.1`). El acceso desde Internet pasa por un segundo listener verificado con Cloudflare Access. Desde fuera se oculta todo lo marcado como `.solo-local` (renombrar, Papelera, duplicados, Preferencias, gestionar etiquetas, abrir ubicación).
- Sin resolver: los formatos antiguos `.doc`/`.xls` (unos 200 archivos) no se leen y lo manuscrito no se reconoce con el OCR.

## Brand Commitments

- **Identidad visual propia** (diciembre 2026, decisión del usuario): Oráculo deja de copiar el aspecto de cBank y se rediseña con un sistema visual nuevo. Se conserva lo estructural: tres paneles redimensionables lado a lado (Búsqueda | Resultados | Documento), los cuatro campos de búsqueda siempre a la vista, todos los atajos de teclado y la densidad de información.
- Señales de fracaso según el usuario: mostrar menos información por pantalla (más aire, tarjetas grandes, más desplazamiento) o tener aspecto de panel SaaS genérico sin carácter propio.
- Nombre visible «Oráculo». Interfaz y textos en español de España.
- No se recuperan las funciones descartadas: listas de entidades, tipos de documento, fechas «adivinadas» a partir del texto, etiquetas sugeridas.

## Evidence on Hand

- Documentación de uso y técnica: `README.md` y `CLAUDE.md` (decisiones de diseño y su porqué).
- La Biblioteca real del usuario (datos privados; no se usan como contenido de demostración fuera de la app).
- Interfaz existente: `static/` (el aspecto anterior, heredado de cBank, sirve como evidencia, no como referencia).
- No hay testimonios, métricas públicas ni material de marketing; no es un producto que se comercialice.

## Product Principles

1. **Lo literal manda.** Cada resultado tiene que justificarse con lo que se ha buscado; nada inferido se presenta como si fuera un hecho.
2. **El usuario decide, el programa ejecuta.** Etiquetas, expedientes, reglas y borrados los decide siempre él; el programa registra y avisa, nunca actúa por su cuenta.
3. **Nada irreversible.** Papelera en lugar de borrar, «Deshacer» al renombrar, anotaciones incrementales que dejan el original intacto, confirmación con «Cancelar» como opción por defecto.
4. **Velocidad de experto.** Pensada para un único usuario intensivo: teclado primero, mucha información en poco espacio y respuesta por debajo de 0,1 s en lo habitual.
5. **Mínimo y sin dependencias.** Cada pieza nueva se justifica frente a la pila actual; no se añaden frameworks.
