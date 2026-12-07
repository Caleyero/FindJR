---
name: Oráculo
description: Concordancia — buscador literal de la Biblioteca documental, encuadernado en tela del color de la fuente activa.
colors:
  fuente: "#1d4ed8"
  cloth: "#193766"
  cloth-deep: "#10264a"
  cloth-line: "#546b90"
  cloth-hover: "#36517b"
  on-cloth: "#f1f4f1"
  on-cloth-2: "#a8bed3"
  paper: "#f4f5f2"
  paper-hi: "#fafbf8"
  sheet: "#ffffff"
  desk: "#e1e4de"
  ink: "#1b1f1d"
  ink-2: "#444c47"
  ink-3: "#616964"
  ink-4: "#8b928d"
  rule: "#d3d7d1"
  rule-soft: "#e5e8e3"
  rule-strong: "#1b1f1d"
  rubric: "#a8321f"
  marker: "#f2d64b"
  checked: "#dee3e5"
  danger: "#9f1d1d"
  danger-bg: "#f8e7e5"
  ok: "#2c6a3b"
  ok-bg: "#e4f0e6"
  warn: "#8a5a0b"
  warn-bg: "#f6ecd6"
typography:
  display:
    fontFamily: "Archivo, Segoe UI, system-ui, sans-serif"
    fontSize: "28px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "-0.01em"
    fontVariation: "'wdth' 87.5"
    fontFeature: "'tnum' 1"
  title:
    fontFamily: "Archivo, Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    lineHeight: 1.3
    fontVariation: "'wdth' 87.5"
  body:
    fontFamily: "Archivo, Segoe UI, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.4
    fontVariation: "'wdth' 87.5"
    fontFeature: "'tnum' 1"
  control:
    fontFamily: "Archivo, Segoe UI, system-ui, sans-serif"
    fontSize: "12.5px"
    fontWeight: 600
    lineHeight: 1.2
    fontVariation: "'wdth' 87.5"
  label:
    fontFamily: "Archivo, Segoe UI, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    letterSpacing: "0.06em"
    fontVariation: "'wdth' 87.5"
  document:
    fontFamily: "Source Serif 4, Georgia, Times New Roman, serif"
    fontSize: "12.5px"
    fontWeight: 400
    lineHeight: 1.45
rounded:
  hairline: "1px"
  sm: "2px"
spacing:
  xs: "4px"
  sm: "6px"
  md: "10px"
  lg: "14px"
  xl: "16px"
components:
  button:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    typography: "{typography.control}"
    rounded: "{rounded.sm}"
    padding: "5px 10px"
    height: "28px"
  button-hover:
    backgroundColor: "{colors.paper}"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.control}"
    rounded: "{rounded.sm}"
    padding: "5px 10px"
    height: "28px"
  button-on-cloth:
    backgroundColor: "{colors.cloth}"
    textColor: "{colors.on-cloth}"
    rounded: "{rounded.sm}"
    height: "28px"
  button-on-cloth-hover:
    backgroundColor: "{colors.cloth-hover}"
  button-link:
    textColor: "{colors.rubric}"
    typography: "{typography.control}"
  input:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "5px 8px"
  search-field:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "7px 28px 7px 9px"
  search-field-filled:
    backgroundColor: "{colors.sheet}"
  result-row-selected:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
  result-row-checked:
    backgroundColor: "{colors.checked}"
  hit-mark:
    backgroundColor: "{colors.marker}"
    textColor: "{colors.ink}"
    rounded: "{rounded.hairline}"
  tag-chip-on:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
  exp-pill:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 6px 0 5px"
  toast:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.sm}"
    padding: "9px 14px"
---

# Design System: Oráculo

## Overview

**Creative North Star: "La Concordancia"**

Oráculo es una tabla de concordancia encuadernada. Cada resultado es una línea en la que la palabra encontrada cae siempre sobre el mismo eje vertical, con su contexto a izquierda y derecha, para que lo literal se compruebe bajando la vista por una columna y no leyendo fragmentos sueltos. Todo lo demás sirve a esa lectura: tres paneles de trabajo (Búsqueda | Resultados | Documento) a toda la altura, densidad de herramienta de experto y ningún adorno que robe una línea de información.

El material es el de un libro de consulta: una encuadernación de tela, tintada con el color de la fuente activa y oscurecida, forma una L (banda superior y panel de Búsqueda); dentro, papel biblia para los resultados y para la cabecera del documento, y la página real reposa sobre una mesa gris. La tinta es casi negra con un punto verde; la rúbrica roja marca lo seleccionado y los localizadores (la página del acierto, el orden activo, la pestaña activa); el amarillo de marcador existe solo para los aciertos. Filetes de 1 px, esquinas de 2 px y profundidad solo donde algo está físicamente encima de otra cosa.

Se rechaza expresamente el aspecto anterior copiado de cBank y cualquier lectura de panel SaaS genérico: tarjetas aireadas, más desplazamiento o menos filas por pantalla son fracasos de este sistema.

**Key Characteristics:**
- Línea de concordancia con eje fijo en la columna Documento; la página del acierto en rúbrica al final.
- Tela del color de la fuente en L; papel y mesa para el contenido.
- Tres valores con significado: rúbrica (selección y localizadores), marcador (aciertos) y tela (fuente activa).
- Archivo semicondensada con cifras tabulares para la interfaz; Source Serif 4 solo para texto de documentos.
- Barras de longitud exacta como única visualización de recuentos.
- Densidad alta: cuerpo de 13 px, filas de concordancia de una línea, cabeceras compactas.

## Colors

Una paleta de papel y tinta casi acromática, con una tela que cambia de color con la fuente y dos acentos que nunca se intercambian.

### Primary
- **Tela de encuadernación** (`cloth`): el color de la fuente activa mezclado al 42 % con un verde casi negro (`color-mix(in oklab, var(--fuente) 42%, #18201c)`); el valor del frontmatter es el resultado con la fuente azul por defecto. Cubre la banda superior, el panel de Búsqueda y la cabecera de los modales. Cualquier color de fuente elegido en Preferencias sigue dando una tela oscura legible con texto claro.
- **Tela honda / filete de tela / tela al paso** (`cloth-deep`, `cloth-line`, `cloth-hover`): derivados de la tela al 80 % con negro, al 72 % y al 86 % con blanco. Honda para el borde inferior de la banda y el fondo de los días con documentos; filete para separadores y bordes sobre la tela; al paso para el hover de controles sobre la tela.
- **Texto sobre tela** (`on-cloth`, `on-cloth-2`): blanco verdoso para texto principal; gris azulado (18 % de la fuente sobre gris) para rótulos, recuentos y ayudas.
- **Color de la fuente** (`fuente`): solo se ve puro en el cuadrado de 7 px junto al nombre de la fuente activa; en todo lo demás actúa a través de la tela.

### Secondary
- **Rúbrica** (`rubric`): fila abierta (filete interior de 1 px y fecha en rúbrica), número de página del acierto, columna de orden activa, pestaña activa del documento, enlaces de texto, cursor de escritura, anillo de foco, casillas y el campo «No contiene» cuando tiene contenido.

### Tertiary
- **Marcador** (`marker`): exclusivamente los aciertos de la búsqueda (en la fila, en la página renderizada y en el texto), el subrayado del modo «Buscar en» activo y el anillo de foco de los cuatro campos.

### Neutral
- **Papel** (`paper`): fondo de Resultados, cabecera del documento, modales y campos vacíos sobre la tela.
- **Papel claro** (`paper-hi`): hover de fila.
- **Hoja** (`sheet`): fila abierta, botones, campos con contenido, pastillas de expediente y la página del documento.
- **Mesa** (`desk`): fondo del visor sobre el que reposa la página.
- **Tinta** (`ink`, `ink-2`, `ink-3`, `ink-4`): texto principal; texto secundario y contexto de documento; metadatos, rótulos de columna y contexto izquierdo; solo desactivados e indicadores de orden inactivos.
- **Filetes** (`rule`, `rule-soft`, `rule-strong`): bordes de campos y cabecera de tabla; separación entre filas; el filete de tinta bajo la cabecera de resultados.
- **Marcado** (`checked`): velo de tela al 9 % sobre papel para filas marcadas con la casilla.
- **Estados** (`danger`/`danger-bg`, `ok`/`ok-bg`, `warn`/`warn-bg`): avisos, Papelera, duplicados y traspaso. No decoran.

### Named Rules
**The Marker Rule.** El amarillo (`marker`) significa «aquí está lo que buscaste». No se usa para marcados, selección, avisos ni énfasis. Lo marcado con la casilla es un velo de tela, nunca amarillo.

**The Rubric Rule.** La rúbrica señala dónde estás y dónde está el acierto: selección, localizador de página, orden y pestaña activos. No se usa como color de marca ni para botones de acción.

**The Cloth Rule.** El color de la fuente nunca aparece puro en superficies grandes: siempre como tela oscurecida, para que el texto claro sea legible con cualquier color elegido y la fuente se reconozca de reojo.

## Typography

**Display Font:** Archivo variable (con Segoe UI, system-ui), a `font-stretch: 87.5%`
**Body Font:** Archivo variable, semicondensada
**Document Font:** Source Serif 4 (con Georgia, Times New Roman)

**Character:** Una grotesca semicondensada de trabajo, con cifras tabulares en todo el cuerpo, para meter más texto por línea sin perder legibilidad; una serif de libro reservada a lo que dicen los documentos, para que el contexto de la concordancia se distinga de la interfaz a simple vista.

### Hierarchy
- **Display** (700, 28 px, 1): solo el recuento de documentos de la cabecera de resultados, seguido de la frase que repite lo buscado («documentos contienen **arrendamiento** y **local**»).
- **Title** (700, 15 px, 1,15–1,3): marca, título del panel de Búsqueda, título del documento abierto y de los estados vacíos.
- **Body** (400–600, 13 px, 1,4): nombres de documento (600), filas, campos. Los cuatro campos de búsqueda suben a 13,5 px; en móvil el cuerpo pasa a 14 px.
- **Control** (600, 12–12,5 px): botones, pestañas, «Buscar en», selector de fuente, etiquetas.
- **Meta** (400–600, 11–11,5 px): carpeta, número de páginas, recuentos, ayudas.
- **Label** (600, 11 px, 0,06em, mayúsculas): rótulos de campo del panel de Búsqueda y cabeceras de columna. Siempre pegados a su campo o columna.
- **Document** (400, 12,5 px, 1,45, Source Serif 4): contexto de la línea de concordancia y fragmentos. El texto extraído de la pestaña «Texto» es lectura seguida: 13,5 px, interlineado 1,6, máx. 78ch.
- Pastillas, contadores y cabeceras pequeñas usan el paso **Meta** (11 px); no hay medio paso de 10,5 px. Los 10 px quedan solo para glifos de apoyo (indicador de orden, iniciales de los días, tecla de la etiqueta).

### Named Rules
**The Two Voices Rule.** Archivo habla la interfaz; Source Serif 4 cita los documentos. Nada de la interfaz va en serif y ningún texto extraído va en Archivo.
**The Note Rule.** Las anotaciones de texto que el usuario escribe en un PDF van en Archivo 500 de anchura normal, en el editor y en el propio PDF (incrustada desde `finder/fuentes/archivo-anotaciones.ttf`, mismas medidas: margen 2 pt, interlineado 1,16). Nunca Helvetica.

**The Line Break Rule.** Títulos (documento abierto, ventanas, estados vacíos) con `text-wrap: balance`; ayudas, avisos y notas con `text-wrap: pretty`. Los intervalos llevan semirraya: «1–200 de 852», «A–Z».

**The Tabular Rule.** Todas las cifras son tabulares (`font-variant-numeric: tabular-nums` en el cuerpo): recuentos, fechas y páginas se alinean en columna.

## Layout

Tres paneles a toda la altura bajo la banda (el lomo: 60 px, tela `cloth-deep` más oscura que el panel de Búsqueda, marca de 18 px precedida del icono propio «Concordancia» —tres renglones que acaban en un eje y la palabra encuadrada a la derecha— en trazo blanco sin fondo (en la pestaña, el mismo dibujo sobre un cuadrado tinta) y un filete doble al pie en `spine-rule`, que la separa del resto sin sombra): Búsqueda (≈290 px), Resultados (1fr) y Documento (1,2fr), separados por tiradores de 8 px que el usuario arrastra y que se guardan. Sin márgenes exteriores ni huecos entre paneles: los paneles se tocan y el cambio de material (tela, papel, mesa) los separa.

La tabla de resultados es de diseño fijo: casilla (30 px), Fecha (82 px, redimensionable), Documento (resto) con nombre y carpeta en una sola línea con elipsis y debajo la línea de concordancia, y Origen (200 px, redimensionable). El eje de la concordancia está al 34 % del ancho de la columna (`--kwic-at`) y se conserva al redimensionar.

La cabecera de resultados tiene dos filas: recuento, marcados y orden; después las acciones. Ritmo de espaciado corto: 4–6 px dentro de los controles, 10–16 px entre grupos, 14 px de margen lateral en Resultados y Documento, 16 px en el panel de Búsqueda.

Responsive: entre 761 y 1500 px los botones de la banda pierden la etiqueta y quedan solo los iconos; por debajo de 760 px se ve un panel cada vez con barra de navegación inferior y sin visor PDF. La cabecera de resultados usa una consulta de contenedor (560 px) para recoger etiquetas de acción. Los estados vacíos y de carga ocupan todo el ancho de la tabla.

**The Density Rule.** Ninguna mejora visual puede costar filas visibles. Si un cambio reduce la información por pantalla, se descarta.

## Elevation & Depth

Plano por defecto. La profundidad se transmite con el cambio de material (tela sobre papel, hoja sobre mesa) y con filetes de 1 px, no con sombras. Las sombras existen solo para lo que está físicamente encima: la página del documento sobre la mesa, los avisos y los modales.

### Shadow Vocabulary
- **Página sobre la mesa** (`0 1px 2px rgba(27,31,29,0.18), 0 6px 18px rgba(27,31,29,0.12)`): la imagen de la página en el visor.
- **Aviso** (`0 2px 4px rgba(16,20,18,0.16), 0 10px 28px rgba(16,20,18,0.22)`): toasts.
- **Ventana emergente** (`0 2px 4px rgba(16,20,18,0.12), 0 14px 34px rgba(16,20,18,0.2)`): el menú emergente de etiquetar y expedientar.
- **Modal** (`0 2px 6px rgba(16,20,18,0.2), 0 24px 60px rgba(16,20,18,0.3)`): diálogos, sobre un velo `rgba(16,20,18,0.55)`.

### Named Rules
**The Paper-On-Desk Rule.** Solo proyecta sombra lo que flota de verdad sobre otra superficie. Paneles, filas, botones y pastillas son planos; el estado se marca con filetes interiores (`inset 0 0 0 1px`) o subrayados interiores (`inset 0 -3px 0`).

## Shapes

Esquinas casi rectas: 2 px en botones, campos, pastillas, modales y días del calendario; 1 px en el marcador de aciertos, los cuadrados de color de etiquetas y expedientes y el indicador de fuente. Los colores de etiqueta se representan con cuadrados, nunca con círculos. Bordes de 1 px; los estados activos de pestañas y modos usan un subrayado interior de 3 px. Los recuentos se dibujan como barras de 3–4 px de grosor cuya longitud es exactamente el recuento dividido entre el mayor (`--r`), al pie del elemento.

## Components

### Buttons
Rectos, con filete de tinta y texto seminegrita: botones de oficina, no de aplicación de consumo.
- **Shape:** esquinas de 2 px, altura mínima 28 px (26 px `sm`, 22 px `xs`).
- **Default:** hoja blanca con filete de tinta; hover papel, activo filete suave.
- **Primary:** tinta sobre papel invertida (fondo tinta, texto papel). Uno por zona: «Descargar», «Buscar», «Crear».
- **Sobre la tela:** fondo transparente, filete de tela, texto claro; hover tela al paso. El primario sobre tela es papel con texto tinta.
- **Link:** texto en rúbrica, subrayado al paso. Sobre la tela pasa a `on-cloth-2`.
- **Danger:** fondo `danger`, solo en confirmaciones de Papelera.
- **Focus:** anillo de 2 px en rúbrica con 1 px de separación (en la banda, anillo claro).

### Desplegables de filtro (Etiquetas, Expediente)
- **Style:** dos botones en una fila sobre la tela, borde `cloth-line`: rótulo en mayúsculas de 11 px y, debajo, el valor del filtro («Todas», «Factura · sin TEX», «Ninguno» o el nombre del expediente) con elipsis.
- **State:** filtro activo = subrayado interior de 3 px en marcador (como «Buscar en»); abierto = papel con texto tinta y flecha girada.
- **Lista:** se abre anclada a la ventana bajo la fila, con el ancho de la fila y la sombra de ventana emergente; nunca empuja el calendario ni pasa del borde inferior. Clic fuera, Esc, desplazar o redimensionar la cierran. El expediente activo se ve aparte, en una ficha de una línea (nombre, recuento, editar, quitar) con las notas debajo (tres líneas como mucho).
- **Regla:** el panel de Búsqueda cabe sin barra de desplazamiento a 1366×768; en pantallas bajas se aprieta el aire, no se quita información.

### Chips (etiquetas)
- **Style:** fila de lista sobre la tela: cuadrado del color, nombre y recuento tabular; al pie, una barra de 3 px del color de la etiqueta con longitud exacta.
- **State:** activa = papel con texto tinta en negrita; excluida = borde discontinuo rosado y tachado. Las teclas 1-9 se muestran dentro del cuadrado.

### Pastillas (documento y filas)
- **Etiqueta:** relleno del color de la etiqueta, texto tinta, 10,5 px (11,5 px en el documento).
- **Expediente:** hoja blanca con filete y un cuadrado de 7 px del color; clic filtra.

### Inputs / Fields
- **Style:** hoja blanca, filete `rule`, 2 px, cursor en rúbrica.
- **Focus:** filete de tinta más anillo de 1 px de tinta.
- **Los cuatro campos:** papel encajado en la tela sin borde; con contenido pasan a hoja y peso 500; al enfocar, anillo de 2 px de marcador. «No contiene» lleva la rúbrica solo cuando tiene contenido: filete interior de rúbrica y texto tachado en rúbrica; vacío es igual que los otros tres.

### Navigation
- **Selector de fuente:** pestañas unidas sobre la tela; la activa es papel con el cuadrado del color de la fuente. Alt+1, Alt+2…
- **«Buscar en»:** tres pestañas a ancho igual sobre la tela; la activa con subrayado interior de 3 px de marcador.
- **Pestañas del documento:** texto gris; la activa en tinta con subrayado de 3 px de rúbrica.
- **Móvil:** barra inferior de tres destinos (Búsqueda, Resultados con recuento, Documento) y «atrás» con el historial.

### Línea de concordancia (componente insignia)
El contexto izquierdo en Source Serif 4 gris se alinea a la derecha contra un eje fijo y se desvanece por la izquierda en 18 px; el acierto, en marcador, abre el contexto derecho tras un filete vertical de rúbrica al 45 %; al final, la página o la hoja del primer acierto («p. 3», «h. 2») en Archivo 11 px, rúbrica. Una línea por fila, sin saltos. Si el acierto no está en el texto (solo en el nombre o la carpeta), el fragmento va en dos líneas como texto corrido.

### Fila de resultados
- **Default:** papel, filete suave inferior. Fecha en 12 px seminegrita con el número de páginas debajo.
- **Hover:** papel claro. **Marcada:** velo de tela. **Abierta:** hoja blanca con filete interior de rúbrica y fecha en rúbrica.

### Calendario
Retícula de 7 columnas de días de 28 px. Los días con documentos son tela honda con una barra al pie de hasta 4 px de altura proporcional al recuento; los vacíos son transparentes y apagados; hoy lleva filete; el seleccionado es papel con la barra en rúbrica.

### Cabecera de resultados
Recuento en display, frase que repite lo buscado en negrita, marcados y orden a la derecha; debajo, la fila de acciones. Filete de tinta debajo.

### Documento
Cabecera de papel con título (15 px, 700), pastillas, pestañas y acciones; la página en hoja blanca sobre la mesa con su sombra. Con un documento abierto no se muestra el subtítulo de ruta: el dato está en la información emergente del título y en la pestaña Texto, para dar altura a la página.

## Do's and Don'ts

### Do:
- **Do** mantener el eje de concordancia a la misma distancia en todas las filas (`--kwic-at`, 34 %) y el acierto siempre en marcador.
- **Do** derivar toda la tela de `--fuente` con `color-mix` en oklab (42 % sobre `#18201c`), para que cualquier fuente siga siendo tela oscura.
- **Do** representar recuentos con barras de longitud exacta (`--r` = recuento / mayor) al pie del elemento, de 3–4 px.
- **Do** usar cifras tabulares, formato español (`1.224,50`, `dd/mm/aaaa`) y Archivo al 87,5 % de anchura en toda la interfaz.
- **Do** marcar estados con filetes y subrayados interiores (rúbrica para selección, marcador para el modo de búsqueda).
- **Do** usar iconos SVG de trazo 1,8 a 15 px, en `currentColor`.

### Don't:
- **Don't** usar el amarillo de marcador para nada que no sea un acierto o el modo de búsqueda activo.
- **Don't** usar la rúbrica como color de botón ni de marca.
- **Don't** pintar superficies grandes con el color puro de la fuente.
- **Don't** poner texto de interfaz en Source Serif 4 ni texto de documentos en Archivo.
- **Don't** añadir sombras a paneles, filas, botones o pastillas; ni radios mayores de 2 px.
- **Don't** convertir resultados en tarjetas, añadir aire que quite filas ni poner rótulos de sección sobre títulos (antetítulos): el título se basta.
- **Don't** volver al aspecto de cBank ni a la estética de panel SaaS genérico.
