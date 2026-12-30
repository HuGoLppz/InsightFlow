---
name: InsightFlow
description: Un mapa del tiempo de tus ventas, cálido donde se vende más y frío donde se vende menos
colors:
  paper: "#ffffff"
  petroleum-shell: "#12343b"
  on-shell: "#ffffff"
  on-shell-soft: "#c3d4d5"
  ink: "#12343b"
  ink-soft: "#3d585e"
  ink-quiet: "#536b70"
  sunken: "#f0f4f3"
  line: "#d5dfde"
  line-strong: "#a9babb"
  line-control: "#70878b"
  press-blue: "#1d4ed8"
  press-blue-hover: "#1a45c2"
  press-blue-active: "#183da9"
  press-blue-soft: "#e9effd"
  on-press: "#ffffff"
  same: "#eaeeed"
  warm-little: "#fbdccd"
  warm-some: "#f5ac8b"
  warm-lots: "#ef8256"
  cool-little: "#d3eaeb"
  cool-some: "#94ccd0"
  cool-lots: "#58aeb5"
  good-ink: "#006c10"
  good-soft: "#e6f4e8"
  bad-ink: "#b42318"
  bad-soft: "#fdeceb"
  warn-ink: "#7d4a00"
  warn-soft: "#fff3da"
  series-main: "#2c5d67"
  series-violet: "#6656b3"
  series-ochre: "#d3a200"
  series-magenta: "#c2407f"
  series-green: "#4c8a2f"
  series-mauve: "#b08ce0"
  series-other: "#94a6a9"
typography:
  display:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "3.75rem"
    fontWeight: 750
    lineHeight: 1
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "2.5rem"
    fontWeight: 750
    lineHeight: 1.05
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 750
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  subtitle:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.25
  body:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.42
  body-small:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.42
  label:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1.42
rounded:
  sm: "3px"
  md: "4px"
  pill: "999px"
spacing:
  "1": "4px"
  "2": "8px"
  "3": "12px"
  "4": "16px"
  "5": "20px"
  "6": "24px"
  "8": "32px"
  "10": "40px"
  "12": "48px"
components:
  button-primary:
    backgroundColor: "{colors.press-blue}"
    textColor: "{colors.on-press}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.press-blue-hover}"
  button-primary-active:
    backgroundColor: "{colors.press-blue-active}"
  button-secondary:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-secondary-hover:
    backgroundColor: "{colors.sunken}"
  button-danger:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.bad-ink}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "0 12px"
    height: "40px"
  filter-button:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.body-small}"
    rounded: "{rounded.md}"
    padding: "0 12px"
    height: "38px"
  heat-cell-warm:
    backgroundColor: "{colors.warm-some}"
    textColor: "{colors.ink}"
  heat-cell-cool:
    backgroundColor: "{colors.cool-some}"
    textColor: "{colors.ink}"
  heat-cell-same:
    backgroundColor: "{colors.same}"
    textColor: "{colors.ink}"
---

# Design System: InsightFlow

Recoge el aspecto «Frío y calor» (T58 en `docs/DECISIONS.md`) tal como está en la aplicación. Los valores salen de `frontend/src/app.css`: si cambian allí, se cambian aquí. La página de presentación (`frontend/src/landing/`) usa los mismos y añade sus medidas.

## Overview

**Creative North Star: "El mapa del tiempo de tus ventas"**

En la televisión nadie explica el mapa del tiempo: el rojo es calor y el azul es frío. InsightFlow hace lo mismo con las ventas. Donde se vende más que en el otro periodo, el fondo es cálido; donde se vende menos, frío. Quien tiene una tienda mira la tabla y ve dónde está el cambio antes de leer una sola cifra.

Lo demás se aparta. El fondo es blanco, los apartados se separan con aire y una línea fina, y casi nada flota. La única masa de color es la cabecera petróleo, que lleva la conclusión de la pantalla escrita como una frase. Es una herramienta de unos minutos a la semana: primero la respuesta, después qué hacer, después el detalle y, al final, cómo se calcula.

Rechaza la rejilla de tarjetas iguales con una cifra en cada una, el gris con sombras de cualquier programa de gestión y el verde y el rojo como bueno y malo.

**Key Characteristics:**
- La variación es el color; todo lo demás es tinta petróleo sobre blanco.
- La conclusión, en una frase grande sobre la cabecera.
- Azul solo en lo que se puede pulsar.
- Ninguna caja dentro de otra.
- Una sola familia de letra, con cifras del mismo ancho.

## Colors

Petróleo y blanco de base, dos escalas de tres pasos que dicen «más» y «menos», y un azul reservado para lo que se pulsa.

### Primary
- **Petróleo** (#12343b): la cabecera, con el menú y el título, y la tinta principal del texto. En oscuro la cabecera es #123038 y el fondo, #0c2126.

### Secondary
- **Azul de pulsar** (#1d4ed8): enlaces, botones principales, la opción elegida y el foco. En oscuro el texto pasa a #8ab4ff y el fondo de los botones, a #2563eb.

### Tertiary
- **Cálidos** (#fbdccd, #f5ac8b, #ef8256): más que en el otro periodo, desde un 3 %, un 15 % y un 35 % de cambio. En oscuro, #4b3027, #83462e y #b2532f.
- **Fríos** (#d3eaeb, #94ccd0, #58aeb5): menos, con los mismos saltos. En oscuro, #1a444a, #1f6169 y #23757f.
- **Igual** (#eaeeed): por debajo del 3 %. En oscuro, #1d383e.
- **Naranja sobre la cabecera** (#ef8256): la línea bajo la sección abierta y la barra del objetivo. Son los únicos usos del cálido que no hablan de un cambio.

### Neutral
- **Blanco** (#ffffff): el fondo de todo.
- **Hundido** (#f0f4f3): selectores de opciones y avisos neutros.
- **Tinta suave** (#3d585e) y **tinta callada** (#536b70): texto de apoyo y notas.
- **Líneas** (#d5dfde, #a9babb) y **borde de campo** (#70878b): el borde de un campo llega a 3:1, porque es lo único que lo delimita.

### Gráficos
- **Una serie** va en petróleo medio (#2c5d67; en oscuro, #7fb0b8), y lo que se compara con ella, en gris azulado (#94a6a9).
- **Varias**, en este orden y sin saltarse ninguna: violeta, ocre, magenta, verde y malva. Ninguna se confunde con el cálido o el frío, y se distinguen con daltonismo. Llevan siempre leyenda y tabla, porque dos no llegan a 3:1 sobre blanco.

### Named Rules
**The Weather Rule.** Cálido es más y frío es menos, nunca bueno y malo. Si suben las devoluciones, también salen cálidas. La cifra lleva siempre su signo.

**The Blue Means Press Rule.** Si es azul, se puede pulsar. Un título, un icono decorativo o una serie de un gráfico no son azules.

**The States Speak Rule.** Verde, rojo y ámbar son para estados (hecho, error, aviso), y siempre con texto o icono.

## Typography

**Display Font:** Sofia Sans Variable (con system-ui de reserva)
**Body Font:** Sofia Sans Variable
**Label/Mono Font:** la misma; no hay letra de ancho fijo.

**Character:** redonda y directa, de rótulo de tienda más que de informe. El carácter sale del peso (750 en los títulos) y del tamaño, no de una segunda familia. Está servida desde el proyecto.

### Hierarchy
- **Display** (750, 60 px, 1): solo la conclusión de «Hoy». 50 px en tableta y 36 px en el móvil.
- **Headline** (750, 40 px, 1.05): el título de cada pantalla. 30 px en el móvil.
- **Title** (750, 24 px, 1.2): cada apartado.
- **Subtitle** (700, 20 px, 1.25): una parte de un apartado, y la frase con la respuesta.
- **Body** (400, 17 px, 1.42): el texto. Como mucho, 75 caracteres por línea.
- **Body small** (400, 16 px, 1.42): tablas, campos y notas.
- **Label** (600, 15 px, 1.42): cabeceras de tabla y etiquetas. Por debajo solo están los ejes de los gráficos y la barra del móvil (13 px).

### Named Rules
**The Same Width Rule.** Todas las cifras son de ancho fijo (`tabular-nums`) y van alineadas a la derecha.

**The Cents Rule.** Las frases, los totales y los avisos van sin céntimos. Las tablas, los impuestos y las descargas los conservan. En pantalla la moneda va siempre con su símbolo (€), y un importe que baja lleva el signo menos de verdad (−), igual de ancho que el más.

## Layout

El contenido ocupa hasta 1360 px, con márgenes de 40 px en ordenador, 24 en tableta y 16 en el móvil. Los espacios son múltiplos de 4 px.

- **Tres formas de pantalla** (`useScreen`): móvil hasta 699 px, o tumbado y bajo; tableta hasta 1099; y ordenador. Cambian el menú y lo que va al lado. Dentro de cada bloque mandan las consultas de contenedor, no el ancho de la ventana.
- **El orden de una pantalla:** cabecera con el título, barra de filtros, la respuesta en una frase, la lista o el gráfico, y al final cómo se calcula.
- **La barra de filtros** es una sola fila que se queda arriba al bajar: 62 px, y 56 en el móvil. Lo que no cabe va dentro de «Filtros».
- **Lista y detalle:** en ordenador, la lista a un lado y lo elegido al otro. En tableta y móvil, lo elegido es otra página. Lo elegido va siempre en la dirección.
- **Las tablas** pasan a fichas cuando no caben, y las de muchas columnas, antes. Si aun así una se desplaza, la columna del nombre se queda fija y una sombra dice por qué lado sigue. La página nunca se desplaza de lado, de 320 a 1440 px.

### Named Rules
**The Answer First Rule.** Cada pantalla empieza por la frase que alguien diría en voz alta. Si no se puede decir en una frase, la pantalla hace demasiadas cosas.

## Elevation & Depth

Plano. Los apartados se separan con aire y una línea de 1 px, y la profundidad la dan el petróleo de la cabecera y el fondo hundido de los selectores.

### Shadow Vocabulary
- **Opción elegida** (`0 1px 2px rgb(18 52 59 / 0.14)`): la pieza levantada de un selector de opciones.
- **Lo que flota** (`0 8px 24px rgb(18 52 59 / 0.18)`): menús desplegables y buscador.
- **Ventana** (`0 20px 48px rgb(18 52 59 / 0.24)`): ventanas y hojas, sobre un velo.

### Named Rules
**The Only Floats Rule.** Solo lleva sombra lo que está encima de otra cosa. Un apartado de la página, nunca.

## Shapes

Esquinas casi rectas: 4 px en botones, campos y ventanas, y 3 px en lo pequeño. Las píldoras (999 px) son solo para etiquetas de estado y cambios («↑ +8,8 %»). Los bordes son de 1 px. Las celdas del mapa de colores van separadas por 3 px y sin borde: el color hace de caja.

## Components

### Buttons
Firmes y discretos: 40 px de alto en ordenador y 44 con el dedo, esquinas de 4 px y peso 550.
- **Primary:** azul con texto blanco; uno por pantalla o ventana.
- **Secondary:** blanco, con borde #a9babb y texto petróleo.
- **Danger:** blanco, con borde y texto rojos. Nunca relleno, salvo en la ventana que confirma.
- **Hover / Focus:** sube 1 px y oscurece; al pulsar, encoge un 2 %. El foco es un trazo azul de 2 px a 2 px de distancia, blanco sobre la cabecera. Desactivado, a media opacidad.

### Chips
- **Etiquetas de estado:** píldora de 15 px con fondo suave y texto del mismo color.
- **Cambio:** píldora con el cálido o el frío más suave, flecha, signo y cifra, y el porcentaje al lado.

### Cards / Containers
Un apartado no es una caja: tiene una línea arriba y 20 px de aire. Solo llevan borde el detalle de una lista y el panel de cifras, y nada va dentro de otra caja.

### Inputs / Fields
Borde #70878b de 1 px, esquinas de 4 px y 40 px de alto. La etiqueta va siempre encima y la ayuda, debajo. El foco cambia el borde a azul. El error dice qué ha pasado y cómo arreglarlo, junto al campo.

### Navigation
- **Ordenador:** cabecera petróleo de 68 px con las cinco secciones, y a la derecha, con menos peso, buscador, Datos, Ajustes y Ayuda. La sección abierta lleva una línea naranja. Debajo, las pantallas de esa sección.
- **Tableta:** las cinco secciones arriba y lo demás en «Más».
- **Móvil:** barra inferior de 60 px con Hoy, Ventas, Productos, Clientes y Más. La fila de pantallas se desplaza sola hasta la abierta.

### El mapa de colores
La pieza que distingue a InsightFlow. Categorías en filas y tiendas en columnas; cada celda lleva el cambio con su signo sobre el tono que le toca, y al pasar el ratón enseña los dos importes. Un selector lo pasa de porcentaje a dinero, y el color no cambia. El nombre de cada tienda y de cada categoría lleva a sus productos. Lo que antes no se vendía dice «Nuevo». Sin otro periodo, enseña las ventas sin color. En el móvil se ve una tienda cada vez. Debajo van la escala y cómo se lee.

### El mapa de la presentación
El mismo mapa, sobre la cabecera petróleo y con los doce meses del año debajo, cada uno con el color de sus ventas. Ahí los tonos son otros, iguales en claro y en oscuro: lo que no cambia se apaga (#24474f) y los extremos se encienden (#ef8256 y #7cc6cc, con la cifra en tinta). Es la única animación que no responde a quien mira: el mapa se enciende una vez, al abrir la página.

### Los botones sobre el petróleo
En la presentación, el principal es blanco con texto azul, y el secundario, solo borde (#6f898d) y texto blanco.

### El objetivo
Una barra sobre la cabecera, en cálido, con lo que se lleva del mes, y una marca vertical blanca donde tocaría ir hoy. Encima, una frase: «1.915 € por delante del objetivo».

### Lo que se confirma
Una ventana pregunta antes de borrar, de contar algo dos veces, de cambiar lo que puede hacer una persona y de salir sin guardar. Dice qué va a pasar, y el botón repite el verbo («Cambiar el rol», no «Aceptar»). Va en rojo solo si se pierde algo.

### Los errores
Dicen qué ha pasado en palabras de quien vende, que sus datos siguen ahí si es así, y qué hacer. Si lo que falla es cargar algo, llevan «Volver a intentarlo». Sin conexión, una franja lo dice arriba.

### El hueco de carga
Mientras llega algo, se ve su hueco con el tamaño que tendrá. Lo de debajo no se mueve al llegar.

## Do's and Don'ts

### Do:
- **Do** empezar cada pantalla por la respuesta en una frase, y dejar el método en «¿Cómo se calcula?».
- **Do** poner el signo y la cifra siempre que se use el cálido o el frío.
- **Do** marcar más claro un periodo incompleto en los gráficos, y decirlo.
- **Do** escalar las barras de una columna a la mayor de esa columna.
- **Do** dar 44 px a lo que se toca con el dedo y 24 px como mínimo a lo que se pulsa con el ratón.
- **Do** usar los tokens de `frontend/src/app.css`; el modo oscuro tiene sus propios pasos y no se calcula invirtiendo.

### Don't:
- **Don't** usar verde y rojo para subidas y bajadas.
- **Don't** pintar de azul nada que no se pueda pulsar.
- **Don't** meter una caja dentro de otra ni dar sombra a un apartado.
- **Don't** hablar de «API», «consola» o códigos de error sin decir qué hacer.
- **Don't** repetir «en EUR» en los títulos cuando solo hay una moneda.
- **Don't** enseñar palabras técnicas (RFM, K-Means, IANA) fuera de «¿Cómo se calcula?».
- **Don't** dejar que una pantalla se desplace de lado ni que salte al cargar.
