# Prompt para rediseñar la aplicación

Sale de la crítica del 28/12/2026, guardada en `.impeccable/critique/`. Para lanzarlo, en una sesión nueva:

```
/impeccable Lee docs/REDESIGN_PROMPT.md y lleva a cabo el rediseño que describe
```

Antes, haz commit de lo que tengas pendiente. Lo que está debajo de la línea es el prompt; cámbialo si no estás de acuerdo con algo.

---

## Encargo

Rediseña el frontend de la **aplicación** InsightFlow: todo lo que hay detrás del login, más el login y la elección de empresa. Es un rediseño **de estructura y de aspecto**, no un cambio de colores. No toques la página de presentación (`frontend/src/landing/`), y no reescribas el backend ni las reglas de cálculo.

**La idea que manda:** quien tiene una tienda abre InsightFlow unos minutos a la semana y sale sabiendo cómo va y qué le conviene hacer. Primero la conclusión, después la explicación y al final el método. Hoy es al revés.

**Quién la usa:** dueños de comercios y tiendas online, sus administradores, algún analista y personal que solo mira. No son técnicos. La miran en el ordenador de la tienda o la oficina, y en el móvil de pie.

## Antes de empezar, lee

1. `docs/NEXT_STEPS.md` y `docs/AGENTS.md`: cómo se trabaja aquí. Sus reglas mandan.
2. La crítica más reciente de `.impeccable/critique/`: los 51 problemas, con su sitio en el código.
3. En `docs/DECISIONS.md`: T27, T30, T51, T52, T53, D27, D89, D103, D111 y D122. En `docs/InsightFlow.md`, el apartado 7. Y `docs/I18N.md`.
4. La aplicación en marcha, con «Lindera Moda (demo)» (`docs/DEMO.md`), en ordenador, tablet y móvil, en claro y en oscuro.

No existe `PRODUCT.md`: créalo con el flujo `init` de la skill. Casi todo lo que pide está en esos documentos; pregúntame solo lo que falte.

## Qué se conserva

- **Lo que hace el producto:** ninguna función desaparece. Puede cambiar de sitio, de forma o de nivel.
- **La confianza en los datos:** revisar antes de confirmar, avisos de repetidos, revertir, procedencia, «Cuadrar», monedas nunca sumadas, «Aún no se sabe» y la parte de las ventas que cubre cada cifra.
- **Las frases en lenguaje llano,** como «Has vendido 14.822,77 EUR más: … porque hubo más pedidos». Ganan sitio, no lo pierden.
- **Las definiciones** («¿Cómo se calcula?»): siguen a un clic, pero dejan de repetirse en cada cifra.
- **La base técnica:** React, TanStack Query, React Router, Recharts y CSS propio con tokens. Una dependencia nueva se justifica antes.
- **La accesibilidad conseguida:** tablas de verdad que en estrecho se leen como fichas, `<dialog>` nativo, foco visible, texto o flecha además del color, 44 px con el dedo, movimiento reducido y una tabla de datos por gráfico.
- **El logo «Confluencia» y su azul,** el modo claro y el oscuro, y los tres idiomas.
- **Permisos por rol, vistas guardadas, exportaciones e informe para imprimir.** El informe del mes es la página mejor compuesta: úsala como referencia de densidad.

## Aspecto

Quedan abiertos la tipografía, los neutros, los colores además del azul, las formas y la densidad (sustituye en eso a T27 y T51). Elige el mundo visual con el proceso de la skill: **enséñame las direcciones en su página de decisión y espera a que elija antes de escribir código de pantallas.**

El resultado tiene que cumplir esto, sea cual sea la dirección:

- **Reconocible sin el logo.** Hoy valdría para un programa de recursos humanos. Tiene que notarse que va de vender.
- **Jerarquía real.** Hoy el 97 % del texto mide entre 13 y 15 px. Una conclusión grande por pantalla, pocas cifras secundarias y el resto en calma.
- **Menos cajas.** Agrupa con espacio, alineación y alguna línea. Nunca una caja con borde dentro de otra. Un solo margen interior y un solo ritmo de separaciones.
- **Color con trabajo:** la marca, lo que pide atención y las series. Cada tienda o canal lleva el mismo color en toda la aplicación.
- **Cifras cómodas:** `248.962 €` en resúmenes; céntimos en tablas y exportaciones. La moneda en los títulos, solo si hay más de una.
- **Que siga siendo una herramienta.** Navegación, filtros, tablas y botones estándar: el carácter va en la letra, la paleta, la densidad y un gesto propio en los gráficos.

Evita lo previsible: la rejilla de tarjetas iguales, el fondo crema con letra de imprenta, el negro con neón, los degradados, el cristal y disfrazar la aplicación de libreta o de ticket.

## Estructura: de 16 secciones a 5

| Sección | Qué reúne |
|---|---|
| **Hoy** | Panel general, Avisos y objetivos |
| **Ventas** | Evolución y por qué cambian; Tiendas, marcas y pagos; Países; Horarios; Devoluciones |
| **Productos** | Modelos, productos y categorías; Existencias; los que se están parando |
| **Clientes** | Lista, a recuperar y comportamiento |
| **Informes** | Informe del mes, informes a medida e impuestos |

Aparte y con menos peso: **Datos** (importar, cargas y cuadrar, con «Datos hasta el 20/12»), **Ajustes** (con Miembros, en subpáginas) y **Ayuda**.

Las direcciones de hoy siguen funcionando, con redirecciones: las usan las vistas guardadas y los enlaces de los correos. El menú respeta los permisos y las secciones que solo salen si hay datos.

## Reglas comunes a todas las pantallas

- **Una sola barra de filtros,** de una fila y fija al desplazarse: periodo, comparación y «+ Filtro». Solo se ven los filtros puestos, como etiquetas que se quitan. En el móvil, un panel desde abajo con «Ver resultados».
- **El periodo, la comparación y los filtros van en la dirección** y se mantienen al cambiar de sección, al volver atrás y al recargar. Hoy se pierden.
- **Todo nombre de producto, cliente o pedido lleva a su ficha.**
- **`Ctrl+K` también lleva a pantallas y vistas guardadas.**
- **Carga con huecos del tamaño final,** sin saltos ni «Cargando…» sueltos.
- **Cada pantalla tiene su título en la pestaña,** y al cambiar de sección el foco va a su encabezado.
- **Estados completos:** cargando, vacío, sin resultados con esos filtros, error y sin permiso.
- **Sin jerga:** nada de RFM, K-Means, silueta, IANA ni órdenes de consola a la vista. El detalle estadístico, en «¿Cómo se calcula?».

## Pantallas clave

**Hoy**
1. Una frase que diga cómo va el mes, con su cifra en grande.
2. Un gráfico principal: el mes frente a su objetivo y al año anterior.
3. **«Qué mirar esta semana»:** de 3 a 5 asuntos con su cifra y una acción. Los datos ya existen: clientes que se pierden (259 en la demo), los que compran menos (443), productos que se paran (11), existencias que se acaban y avisos. Hoy «Avisos» enseña uno.
4. Las cifras de apoyo, y por qué han cambiado las ventas, con un gráfico en lugar de cinco tablas.
5. Tiendas y vendedores, en una lista compacta. Hoy sus doce barras tapan la primera cifra de ventas.

**Productos.** Lista a un lado y el producto elegido al otro: evolución, tallas y colores con sus existencias y con qué se compra. En el móvil, el producto es su propia página. El producto elegido va en la dirección. Con modelos en los datos, se empieza por modelos y no por cada talla.

**Clientes.** Hoy mide 18 pantallas de ordenador y 36 de móvil. Tres vistas: *Lista* (con los grupos como filtro), *A recuperar* (perdidos, los que compran menos y lo que han dejado de pedir, con la descarga de correos) y *Comportamiento* (segunda compra, cuántos vuelven, gasto y distribución).

**Ficha de cliente.** Empieza por la persona: cada cuánto compra, cuánto hace de la última vez y si es normal en ese cliente. Después sus pedidos, lo que suele llevarse y lo que ha dejado de comprar. Los filtros, plegados.

**Importar.** Zona grande para soltar el archivo, con lo que se admite y uno de muestra.
- *Si se reconoce:* qué es, cuántas ventas, qué fechas y qué importe, y un botón.
- *Si no:* «¿De qué programa viene?», y luego las columnas **del archivo** con ejemplos y lo que se ha entendido. Se pregunta solo lo que falta; hoy salen 34 filas para un archivo de 6 columnas. El separador decimal se deduce de los ejemplos.
- Los pasos siguen a la vista hasta confirmar, y al final se enlaza con lo que ha cambiado. Descartar una carga pide confirmación.

**El resto** (Tiendas, Países, Horarios, Devoluciones, Existencias, Informes, Impuestos, Cargas, Miembros, Ajustes, Ayuda, login y elegir empresa) sale del mismo sistema, sin quedarse a medias.

## Gráficos

- El tipo depende de la pregunta: línea para tendencia, barras ordenadas para comparar, barras hacia los dos lados para lo que suma y resta, cascada para el porqué.
- Todos comparten ejes, abreviaturas, colores y la marca de «periodo incompleto». Hoy un mes a medias parece una caída en algunos.
- Las barras se escalan al máximo de su columna, y las notas no tapan los datos.

## Lo que tienes que preguntarme antes de hacerlo

Cambia una regla o una decisión mía. Pregúntalo junto, con opciones y tu recomendación, y anótalo en `DECISIONS.md` antes de programarlo:

1. **El menú de 5 secciones** y la barra del móvil: Hoy, Ventas, Productos, Clientes y Más (cambia T51).
2. **El periodo inicial.** El panel abre con 30 días y las demás con 12 meses; si el periodo se mantiene, hace falta uno.
3. **«Qué mirar esta semana»:** en qué orden van los asuntos. Sin regla nueva, uno por tipo en orden fijo; ordenarlos por dinero es una regla nueva, y va en el backend.
4. **Si el mes va por delante o por detrás del objetivo:** cómo se calcula, también en el backend.
5. **El nombre de los grupos de clientes.** `InsightFlow.md` §7.5 los quiere sin nombres comerciales. Recomendado: describirlos con lo observado, como «compran a menudo y gastan más».
6. **Dos importes medios con el mismo nombre.** El panel dice 124,44 y, más abajo, 129,58, porque se calculan distinto. Recomendado: cambiar el nombre del segundo.

## Cómo trabajar

En una rama `rediseno`. Por fases, cada una utilizable y con las pruebas en verde. Al acabar cada una, enséñame capturas y espera mi visto bueno:

0. **`PRODUCT.md`, las preguntas de arriba y la dirección visual.** Sin código de pantallas.
1. **Base:** tokens, componentes, menú, barra de filtros, dirección con los filtros, títulos y estados de carga.
2. **Hoy.**
3. **Productos y Clientes,** con sus fichas.
4. **Importar y Datos.**
5. **Ventas, Informes, Ajustes** y lo demás.
6. **Repaso:** oscuro, móvil, idiomas y accesibilidad; `DESIGN.md`, y pasar otra vez `/impeccable critique`.

Reglas del proyecto que aquí pesan más:

- El frontend no calcula indicadores. Si falta un dato, se pide al backend con su prueba.
- Primero la prueba que falla. Hay 696 pruebas del frontend y 61 de punta a punta que buscan por papel y texto: actualízalas cuando cambie la pantalla, sin borrar lo que comprueban.
- Todo texto, traducido (`npm run i18n`).
- Pide permiso antes de cada commit, y no subas nada sin que lo diga.
- Al cerrar cada fase, `PROGRESS.md`. Los PDFs del manual y las capturas de la presentación, solo si te lo digo.

## Cuándo está terminado

| Qué | Hoy | Objetivo |
|---|---|---|
| Primera cifra de ventas en «Hoy» | A 1.364 px en ordenador y 2.111 en móvil | En la primera pantalla de los dos |
| Alto de los filtros en ordenador | Unos 360 px | Una fila, 64 px como mucho |
| Tabulaciones hasta la primera cifra, usando el enlace de saltar al contenido | Unas 30 | 8 como mucho |
| Largo inicial de «Clientes» | 18 pantallas | 3 como mucho |
| Secciones del menú | 16 | 5, y las 3 de apoyo |
| Periodo al cambiar de sección, volver o recargar | Se pierde | Se mantiene |
| Saltos al cargar el panel (CLS) | 0,59 en ordenador y 1,40 en móvil | Menos de 0,1 |
| Contraste | Dos fallos | Ninguno, en claro y en oscuro |
| Desplazamiento lateral de la página | 10 px en «Ajustes», a 320 px | Ninguno, de 320 a 1440 px |
| Nota de la crítica | 23 de 40 | 32 o más |

Y la prueba que decide: alguien que no conoce la aplicación abre «Hoy» y en diez segundos sabe decir cómo va el mes y qué haría primero.

**Empieza por la fase 0.** Dime qué has entendido, hazme las preguntas y prepara las direcciones visuales.
