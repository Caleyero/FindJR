---
version: 1
slug: "static-index-html"
primary_target: "static/index.html"
related_targets: ["static/styles.css","static/app.js"]
---

# Oráculo · pantalla principal (static/index.html)

Modo: Operate. Usuario único y experto (administración del Grupo JL Arenas). Tarea principal: encontrar un documento concreto y comprobarlo en la previsualización con el texto resaltado, en segundos. Intocable: los tres paneles redimensionables, los cuatro campos de búsqueda siempre a la vista, todos los atajos y la densidad. Señales de fracaso: menos información por pantalla, o aspecto de panel SaaS genérico.

Restricciones de construcción: JS/CSS sin librerías; se conservan los id, las clases que usa app.js y todo el comportamiento. Las fuentes tipográficas se sirven desde static/ (sin CDN), porque la app se usa también desde el móvil a través de Cloudflare.

## Direction contract

THESIS: cada resultado es una línea de concordancia: la palabra encontrada en un eje vertical fijo, con su contexto a izquierda y derecha, para que lo literal se compruebe de un vistazo. Rechaza la lista de tarjetas con fragmento libre del buscador de escritorio típico.

OWN-WORLD: encuadernación de tela (el color de la fuente activa, oscurecido) en una L: banda superior y panel de Búsqueda; papel biblia #f4f5f2 para resultados y documento; tinta #1b1f1d; rúbrica roja #a8321f para la selección, los números de página y los estados activos; marcador amarillo #f2d64b reservado a los aciertos. Archivo semicondensada para la interfaz y Source Serif 4 para el texto de los documentos. Filetes de 1 px, radio de 2 px, sin sombras decorativas.

STORY: escribes las palabras, ves cuántos documentos las contienen y bajas por la columna leyendo siempre la palabra en el mismo sitio; la fila elegida muestra la página con los aciertos en amarillo; etiquetas, expedientes y exportación, a un clic.

FIRST VIEWPORT: a la izquierda (≈300 px), la tela con la marca, el selector de fuente, «Buscar en» y los cuatro campos, y debajo etiquetas con barras de recuento exactas, expedientes y calendario. En el centro, la cabecera de resultados con el recuento grande y las acciones, y la tabla con Fecha | Documento + línea de concordancia | Pág. A la derecha (≈40 %), el documento: título, ruta, pastillas, pestañas y la página resaltada sobre gris papel. La acción principal es el primer campo de búsqueda.

FORM: Concordancia, candidata 3 de mi lista ordenada (1 Casillas de los modelos AEAT, 2 Protocolo notarial, 3 Concordancia, 4 Archivadores AZ, 5 BOE, 6 Fichero de biblioteca, 7 Carpeta de expediente). seed:24e1b98feedfa28b. Mejoras incorporadas: solo tres valores con significado y cifras tabulares (Datamatics); barras de longitud exacta en el calendario y las etiquetas (Labanotación); una sola familia para el texto de los documentos (muestrario bitmap); retícula común con el eje de la palabra alineado (Crouwel). Interacción característica: el eje de concordancia, que se mantiene alineado en todas las filas al redimensionar columnas.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
