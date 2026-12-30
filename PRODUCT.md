# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

**Manda quien tiene una tienda** (confirmado el 28/12/2026): dueños de comercios y tiendas online, sin conocimientos técnicos. Abren InsightFlow unos minutos a la semana, en el ordenador de la tienda o la oficina, o en el móvil de pie. Quieren saber cómo va el negocio y qué les conviene hacer. Cuando su necesidad choque con otra, gana la suya.

También la usan, con todo el detalle a un clic:

- administradores, que importan los archivos y gestionan perfiles y miembros;
- analistas, que exploran y exportan;
- personal que solo mira (rol «Lector»).

## Product Purpose

Una empresa importa los archivos de ventas que ya exporta su TPV, su tienda online o su programa de facturas. InsightFlow los lleva a un mismo modelo de datos y responde qué se ha vendido, por qué ha cambiado y qué clientes, productos o existencias piden atención.

**Funciona cuando** alguien que no la conoce abre la primera pantalla y en diez segundos sabe decir cómo va el mes y qué haría primero.

## Positioning

- **Cualquier archivo, los mismos criterios.** No depende de conectarse a una plataforma: un CSV o un Excel de cualquier programa pasa al mismo modelo.
- **Cifras que se pueden comprobar.** Se revisa antes de confirmar, se avisa de repetidos, se puede revertir y «Cuadrar», y cada cifra dice qué parte de las ventas cubre. Las cifras que no cuadran son la queja más común de las aplicaciones parecidas (`docs/MARKET_RESEARCH.md`).

## Operating Context

- Los datos llegan por archivos, a menudo una vez a la semana. «Hoy» es el último día con ventas, no el del calendario.
- El mes en curso se compara con su objetivo y con el año anterior.
- El informe del mes se imprime o se guarda en PDF para compartirlo.
- Hay varias empresas por persona y cuatro roles, cada uno con sus permisos.

## Capabilities and Constraints

- Panel con comparación y porqué del cambio, objetivos, avisos, previsión de 3 meses; productos, modelos, tallas y colores; existencias; clientes, segmentos, retención y clientes que se pierden; países, tiendas, vendedores, marcas y pagos; devoluciones y promociones; horarios; impuestos; informes a medida e informe mensual; exportaciones, vistas guardadas, notas y claves para asistentes de IA.
- **Los indicadores se calculan en el backend.** El frontend enseña, filtra y pide.
- **Nunca se suman monedas distintas.** Lo que no se puede saber se dice: «Aún no se sabe», y no un cero.
- Algunos apartados solo existen si los datos los traen (tiendas, costes, modelos, clientes).
- Los grupos de clientes se describen por lo observado, sin nombres comerciales (`docs/InsightFlow.md` §7.5, D128).
- React, TanStack Query, React Router, Recharts y CSS propio con tokens. Una dependencia nueva se justifica antes.
- Español, inglés y francés, con el glosario de `docs/I18N.md`.
- Fuera del alcance: facturación, contabilidad, cobros, inventario al día y campañas de marketing.

## Brand Commitments

- El nombre, InsightFlow, y el logo «Confluencia» (T52) con su azul, `#1d4ed8` en claro.
- Modo claro y modo oscuro, según el sistema.
- Frases completas en lenguaje llano que razonan con las cifras: «Has vendido 14.822,77 EUR más: … porque hubo más pedidos». Sin jerga estadística ni técnica a la vista.
- La página de presentación (`frontend/src/landing/`) es independiente: no llama a la API. Tiene el aspecto de la aplicación (D136).

## Evidence on Hand

- «Lindera Moda (demo)»: marca de ropa inventada, 30 meses de ventas y unas 108.000 filas (`docs/DEMO.md`). Es sintética y se dice.
- Online Retail, conjunto público, en la «Empresa de demostración».
- La crítica del 28/12/2026, con 51 problemas, en `.impeccable/critique/`.
- **No hay** clientes reales, testimonios, precios ni cifras de uso. No se inventan.

## Product Principles

1. **Primero la conclusión, después la explicación y al final el método.**
2. **Cada pantalla dice qué hacer, no solo qué ha pasado.**
3. **La confianza se gana enseñando los límites:** cobertura, procedencia y periodos incompletos.
4. **Se pregunta solo lo que no se puede deducir.**
5. **Lo que se elige se mantiene:** el periodo, la comparación y los filtros acompañan a la persona.

## Accessibility & Inclusion

- Contraste de 4,5:1 en textos y 3:1 en bordes de campos, en claro y en oscuro.
- El color nunca va solo: texto o flecha además.
- Tablas de verdad, que en estrecho se leen como fichas, y una tabla de datos por gráfico.
- Foco visible, `<dialog>` nativo, 44 px con el dedo, movimiento reducido.
- Sin desplazamiento lateral de 320 a 1440 px.
- Series de los gráficos comprobadas con daltonismo.
