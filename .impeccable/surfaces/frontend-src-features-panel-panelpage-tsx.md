---
version: 1
slug: "frontend-src-features-panel-panelpage-tsx"
primary_target: "frontend/src/features/panel/PanelPage.tsx"
related_targets: []
---

# Hoy

Mode: Operate. Público: quien tiene una tienda, unos minutos a la semana, en ordenador o en el móvil de pie.
Trabajo: saber en diez segundos cómo va el mes y qué haría primero.
Boceto elegido: `.impeccable/mocks/decision/frio-y-calor.html`; completo, con móvil y oscuro, en `.impeccable/mocks/frio-y-calor/`.
Encargo y medidas: `docs/REDESIGN_PROMPT.md`. Decisiones: D125 a D131, T57 y T58.

## Direction contract

- **THESIS:** La variación es el color. La tabla de categorías por tienda se lee como el mapa del tiempo: cálido, más que en el otro periodo; frío, menos. Rechaza la rejilla de tarjetas iguales con una cifra cada una.
- **OWN-WORLD:** Petróleo `#12343B` en la cabecera; escala de tres cálidos (`#FBDCCD`, `#F5AC8B`, `#EF8256`), neutro `#EAEEED` y tres fríos (`#D3EAEB`, `#94CCD0`, `#58AEB5`); azul de la marca solo en lo que se pulsa. Sofia Sans, cifras de ancho fijo, esquinas de 3 y 4 px, líneas finas y ninguna caja dentro de otra.
- **STORY:** Entiende que diciembre va un 8,8 % mejor y por delante del objetivo, ve que tira el calzado y dónde aflojan los abrigos, y abre un asunto de «Qué mirar esta semana».
- **FIRST VIEWPORT:** Cabecera oscura con menú, conclusión en dos líneas a 60 px y objetivo a la derecha con la marca de lo que tocaría. Filtros en una fila fija de 62 px. Debajo, el mapa (840) y «Qué mirar esta semana» (460). En el móvil: conclusión a 36 px, objetivo, filtros y «Qué mirar», y después el mapa con una tienda cada vez.
- **FORM:** Mapa del tiempo de la televisión, sexto de la lista de la segunda tirada. seed:a449fa9e1257407e
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

## Decisiones abiertas

- Colores de las series cuando se comparan tiendas: ninguno puede confundirse con el cálido o el frío.

## Resuelto en la fase 2 (D131)

- Sin otro periodo, el mapa enseña las ventas sin colores; sin tiendas, una columna con importe y cambio; sin categorías, los productos.
- Sin objetivo, la cabecera queda solo con la frase, y el gráfico, con las dos líneas.
