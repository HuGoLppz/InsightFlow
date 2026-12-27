# Qué más añadir: segunda investigación de aplicaciones parecidas

**Las 21 funciones del glosario están hechas** (27/12/2026): lo que se eligió, en [`IMPROVEMENTS.md`](IMPROVEMENTS.md), apartado F; cómo quedó, en `DECISIONS.md`, D99 a D119.

**Consultado:** 27 de diciembre de 2026. Continúa [`MARKET_RESEARCH.md`](MARKET_RESEARCH.md), de la que salieron las mejoras 25 a 36, casi todas ya hechas. Aquí solo hay lo que InsightFlow no tenía ese día.

Lo que sigue es la investigación tal como se escribió, antes de hacerlas. Para verla rápido, el [glosario](#glosario-de-más-a-menos-importante).

## En resumen

1. **Lo que más agradecen los usuarios de las aplicaciones de informes es tener el informe que ellos necesitan,** no más gráficos. InsightFlow no deja elegir columnas.
2. **Lo más pedido por las tiendas físicas** que InsightFlow no cubre es saber cuánto tiempo lleva parado el género. Necesita un dato nuevo: las existencias.
3. **Con los datos que ya se importan** se pueden hacer dos cosas muy pedidas: el paso de la primera a la segunda compra y un resumen de impuestos para la gestoría.
4. **Las reseñas malas casi nunca piden funciones.** Hablan de un soporte que no contesta, de cifras que no cuadran y de cobros inesperados.

## Glosario, de más a menos importante

El orden es una valoración propia, con tres criterios: cuánta gente lo pide, si lo tienen otras y cuánto encaja con una aplicación que trabaja con archivos de ventas. El tamaño no decide el orden: **S** es pequeño, **M** mediano y **L** grande. El número entre paréntesis es el de [`IMPROVEMENTS.md`](IMPROVEMENTS.md); las que no lo llevan son nuevas.

| # | Función | Qué es | Demanda vista | Tamaño |
|---|---|---|---|---|
| 1 | **Informes a medida** | Elegir qué columnas, filtros y agrupación lleva una tabla, guardarla y descargarla | Alta | L |
| 2 | **De la primera a la segunda compra** | Cuántos clientes repiten, cuántos días tardan y con qué producto empezaron los que vuelven | Alta | M |
| 3 | **Resumen de impuestos para la gestoría** | Ventas sin impuestos, impuestos y total, por mes, país y tipo de impuesto | Alta | M |
| 4 | **Existencias: género parado y cobertura** | Subir también las existencias y ver cuánto lleva cada producto sin venderse y para cuántos días queda | Alta | L |
| 5 | **Vistas guardadas** (31) | Guardar con un nombre una pantalla con sus filtros | Media | S |
| 6 | **Notas en los gráficos** (23) | Apuntar en una fecha lo que pasó: una campaña, una obra, una feria | Media | S |
| 7 | **Proveedor y marca** | Dos datos opcionales más por producto, para filtrar y comparar como ya se hace con la tienda | Media | M |
| 8 | **Forma de pago** | Ventas por efectivo, tarjeta u otras | Media | M |
| 9 | **Listas para el programa de correo** | Descargar un segmento con el formato que piden Mailchimp o Klaviyo | Media | S |
| 10 | **Por qué han cambiado las ventas** | Repartir una subida o bajada entre número de pedidos, importe medio, productos y tiendas | Baja | M |
| 11 | **Preguntar desde un asistente de IA** | Conectar Claude o ChatGPT, solo para leer, a las cifras que ya calcula InsightFlow | Media, y reciente | L |
| 12 | **Resumen de varias empresas** (19) | Las cifras principales de todas tus empresas en una pantalla | Media | M |
| 13 | **Avisos** (6) | Que la aplicación avise de una caída de ventas o de demasiadas devoluciones | Baja | M |
| 14 | **Previsión de ventas** (12) | Estimar los próximos meses | Baja | L |
| 15 | **Descargas programadas** | Recibir por correo un Excel elegido, cada semana o cada mes | Baja | M |
| 16 | **Semana y año de la empresa** | Que la semana o el año no empiecen en lunes ni en enero | Baja | M |
| 17 | **Comparación con otras tiendas** | Saber si tu tasa de repetición es alta o baja para tu sector | Baja | L |
| 18 | **Registro de actividad** (15) | Quién importó, revirtió o cambió algo, y cuándo | Baja | M |
| 19 | **Aplicación instalable en el móvil** | Abrir InsightFlow desde un icono, como una aplicación más | Baja | S |
| 20 | **Unir clientes o productos repetidos** (33) | Decir que dos códigos son el mismo | Sin peticiones vistas | L |
| 21 | **Otros idiomas** (24) | La aplicación en inglés u otras lenguas | Sin peticiones vistas | L |

### Por qué ese orden

**1. Informes a medida.** Es lo que más se repite en las reseñas positivas: 15 de 20 en [Report Pundit](https://apps.shopify.com/report-pundit/reviews), 11 de 20 en [Better Reports](https://apps.shopify.com/betterreports/reviews) y 5 de 10 en [Mipler](https://apps.shopify.com/advanced-reports/reviews). En WooCommerce hay una [petición abierta](https://woocommerce.com/feature-requests/woocommerce-analytics) con 6 votos. **Cuidado:** en las dos primeras, casi siempre es el soporte quien prepara el informe, y una [reseña baja](https://apps.shopify.com/betterreports/reviews?ratings%5B%5D=2) se queja de demasiadas opciones. Mejor unos pocos informes ya hechos, con columnas que se quitan y se ponen, que un constructor vacío.

**2. De la primera a la segunda compra.** La petición de analítica más votada que se ha visto en [WooCommerce](https://woocommerce.com/feature-request/better-analytics-repeat-order-rate-orders-by-country-etc/), con 31 votos, pide la tasa de repetición y el valor del cliente. [Lifetimely](https://apps.shopify.com/lifetimely-lifetime-value-and-profit-analytics) y [Segments](https://apps.shopify.com/segments) enseñan qué se compra después del primer pedido. InsightFlow ya tiene cohortes y gasto a 3, 6 y 12 meses: falta decir **cuándo** y **con qué producto** vuelven. No pide ningún dato nuevo.

**3. Resumen de impuestos para la gestoría.** Seis personas lo pidieron en la [sesión de preguntas de Square](https://community.squareup.com/t5/Event-Discussions/Square-Reporting-Q-amp-A-Get-answers-and-influence-product/m-p/630045), y vuelve a salir en [dos](https://community.shopify.com/t/feature-rquests/675852) [hilos](https://community.shopify.com/t/what-are-all-possible-report-options-in-shopify-pos/238713) de Shopify. En [otro](https://community.shopify.com/t/stuck-in-sheets-for-sales-reports-how-are-you-handling-this/673334), el dueño de una tienda rehace sus informes cada semana porque los de Shopify no son lo que quiere su gestor. InsightFlow ya guarda el impuesto de cada línea y solo lo usa para cuadrar cifras y en la descarga de todos los datos. **Por decidir:** el tipo no se guarda y habría que deducirlo o importarlo. Tiene que quedar claro que es una ayuda, no una declaración.

**4. Existencias.** El [hilo de Square](https://community.squareup.com/t5/Orders-Menu-Items-Catalog/Aging-Report/m-p/198856) que pide la antigüedad del género tiene 24 respuestas y 18.111 visitas, y tardó cinco años en resolverse. Lo ofrecen [Lightspeed](https://www.lightspeedhq.com/pos/retail/reporting/), [Stockagile](https://www.stockagile.com/) y [Holded](https://www.holded.com/es/informes). Además, Shopify ha retirado Stocky, su aplicación de inventario, y hay tiendas [buscando sustituto](https://community.shopify.com/t/stocky-replacement/621332). **Por decidir:** el §4 de [`InsightFlow.md`](InsightFlow.md) deja fuera el inventario en tiempo real. Subir una lista de existencias de vez en cuando no lo es, pero amplía el producto.

**5. Vistas guardadas.** Las tienen [Metorik](https://metorik.com/features), [Putler](https://www.putler.com/features/) y Holded. Es pequeña y sirve de base a la 1, así que conviene hacerla antes.

**6. Notas en los gráficos.** Shopify las [añadió el 1 de octubre de 2026](https://changelog.shopify.com/posts/add-your-own-notes-to-shopify-analytics), después de que [se pidieran en su foro](https://community.shopify.com/t/feature-request-add-annotations-to-reports-manually/644691). En la sesión de Square, cuatro personas querían apuntar eventos, festivos o el tiempo que hacía. [No salen al descargar los informes](https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/custom-reports/annotations) de Shopify: incluirlas en el informe mensual sería una ventaja.

**7. Proveedor y marca.** Seis personas pidieron en Square datos por proveedor o de recepción de mercancía. Funcionaría como la tienda, el canal y el vendedor (D80). Talla y color, que Stockagile sí trata, podrían venir después.

**8. Forma de pago.** Los cobros, ingresos en el banco y comisiones fueron el tema con más gente en la sesión de Square: 11 personas. InsightFlow solo podría cubrir una parte, las ventas por forma de pago. Cuadrar los ingresos del banco es contabilidad y queda fuera (§4).

**9. Listas para el programa de correo.** Es lo que más citan los usuarios de [Segments](https://apps.shopify.com/segments/reviews): 4 de 10. InsightFlow ya descarga los clientes de cada segmento, pero con su código, que muchas veces no es un correo. **Por decidir:** si se importa el correo, que es un dato personal y exige consentimiento para enviar publicidad.

**10. Por qué han cambiado las ventas.** Nadie lo pide con esas palabras, pero [RetentionX](https://apps.shopify.com/retentionx-com) y [Polar](https://www.polaranalytics.com/) lo venden como resumen hecho con IA. Aquí puede ser una cuenta exacta, sin IA, y encaja con explicar cada cifra.

**11. Preguntar desde un asistente de IA.** Ya lo ofrecen Metorik, Polar, Lifetimely, Report Pundit, Segments, Prediko y Stockagile, y 3 de 10 reseñas recientes de [Lifetimely](https://apps.shopify.com/lifetimely-lifetime-value-and-profit-analytics/reviews) lo mencionan. El riesgo es inventar cifras: [Julius](https://www.trustpilot.com/review/julius.ai), que analiza archivos con IA, tiene un 1,9 con 24 opiniones, varias por errores en los análisis. El modelo a seguir es el de [Metorik](https://help.metorik.com/chatgpt-or-claude-via-mcp-7j83g): solo lectura de serie, y los datos de cada cliente se pueden bloquear. **Por decidir:** el §4 deja fuera un chatbot. Esto no lo es, pero los datos saldrían hacia un tercero.

**12. Resumen de varias empresas.** 4 de 10 reseñas de [Metorik](https://apps.shopify.com/metorik/reviews) valoran ver varias tiendas juntas. Quien tenga varias tiendas en una misma empresa ya lo tiene resuelto (D80).

**13. Avisos.** Las aplicaciones los anuncian, pero apenas salen en las reseñas. Coincide con la primera investigación. El usuario ya aprobó hacerlos, con umbrales fijos y solo dentro de la aplicación.

**14. Previsión.** La ofrecen Putler, Lifetimely y RetentionX, y solo una de las reseñas positivas leídas habla de proyecciones, y son de caja. Está aplazada y necesita dos años de datos.

**15 a 21.** Las descargas programadas tienen 2 votos en WooCommerce y pocas menciones en reseñas; el informe mensual por correo ya cubre buena parte. La semana y el año propios salen en el resumen que hizo Square de su sesión. La comparación con otras tiendas la tienen Lifetimely y Polar, que dice usar más de 4.000 marcas: InsightFlow no tiene aún con quién comparar. De unir repetidos y de otros idiomas no se ha visto ninguna petición.

### Por dónde empezar

1. **Vistas guardadas y notas** (5 y 6): pequeñas y sin datos nuevos.
2. **Segunda compra e impuestos** (2 y 3): se apoyan en lo que ya se importa.
3. **Informes a medida** (1), sobre las vistas guardadas.
4. **Existencias** (4), solo si se decide ampliar el producto.

## Qué ofrecen las aplicaciones consultadas

Es lo que anuncia cada web, no algo comprobado. Los precios son los que se veían ese día.

| Aplicación | Desde | Lo que tiene e InsightFlow no |
|---|---|---|
| [Metorik](https://metorik.com/features) | [25 $/mes](https://metorik.com/pricing) | Segmentos guardados, descargas programadas, envío de correos, audiencias para anuncios, conexión con Claude y ChatGPT, varias tiendas en un panel |
| [Putler](https://www.putler.com/features/) | [20 $/mes](https://www.putler.com/pricing/) | Previsión a 12 meses, segmentos guardados, varios negocios juntos |
| [Lifetimely](https://apps.shopify.com/lifetimely-lifetime-value-and-profit-analytics) | Gratis; 49 $/mes | Recorrido por productos, tiempo entre pedidos, previsión, comparación con otras marcas, agente de IA |
| [RetentionX](https://apps.shopify.com/retentionx-com) | 299 $/mes | Resumen diario con IA, predicción de abandono, previsión, envío de segmentos a Klaviyo |
| [Peel](https://apps.shopify.com/peel-insights) | 199 $/mes | Resumen diario por Slack o correo, recorrido del cliente, envío a Klaviyo y Google Sheets |
| [Polar](https://www.polaranalytics.com/) | No se ve | Preguntas en lenguaje natural, avisos, género lento, previsión de demanda, comparación con otras marcas |
| [Segments](https://apps.shopify.com/segments) | 49 $/mes | Preguntas a una IA, qué se compra tras el primer pedido, envío a Klaviyo, Meta y Google |
| [Report Pundit](https://apps.shopify.com/report-pundit) | Gratis; 9 $/mes | Informes a medida, unos 150 ya hechos, columnas calculadas, envío programado, enlaces para compartir |
| [Better Reports](https://apps.shopify.com/betterreports) | 19,90 $/mes | Informes y campos a medida, envío programado a correo y Google Sheets |
| [Prediko](https://apps.shopify.com/prediko) | Según ventas | Previsión de demanda, reposición y avisos de existencias |
| [Lightspeed Retail](https://www.lightspeedhq.com/pos/retail/reporting/) | No se ve | Género parado, porcentaje vendido, propuestas de pedido, impuestos y pagos, informes guardados |
| [Square](https://squareup.com/us/en/point-of-sale/features/dashboard) | No se ve | Registro de actividad y avisos de existencias; [antigüedad del género](https://squareup.com/help/ie/en/article/8265-track-aging-inventory-with-square-for-retail) en los planes Plus y Premium |
| [Loyverse](https://loyverse.com/dashboard) | Gratis; el [inventario avanzado](https://loyverse.com/advanced-inventory), 25 €/mes por tienda | Existencias y avisos en el móvil. La versión gratuita da [31 días de informes](https://finantres.com/?p=526743) |

### Programas usados en España

| Programa | Qué anuncia |
|---|---|
| [Holded](https://www.holded.com/es/informes) | IVA e impuestos por trimestre, base de los modelos 303, 111 y 130; valor y rotación de existencias; ventas por comercial; vistas guardadas; acceso para la asesoría. Empresas, desde 17 €/mes en oferta |
| [Stockagile](https://www.stockagile.com/) | Tallas y colores, cobertura en días, porcentaje vendido por tienda, previsión de demanda, fidelización y conexión con Claude o ChatGPT |
| [Ágora](https://www.agorapos.com/) | Compras, existencias y una aplicación móvil. Su portada no detalla ningún informe |
| [Hiopos](https://www.hiopos.com/es/) | Varios establecimientos y funcionamiento sin internet. Su portada no detalla ningún informe |
| [Quaderno](https://quaderno.io/es/guias/iva-shopify/) | Totales por país y tipo de IVA para el modelo 303 y la ventanilla única europea (OSS) |

## Qué valoran los usuarios contentos

Una reseña puede contar en varios temas.

| Aplicación | Reseñas leídas | Lo que más repiten |
|---|---|---|
| [Report Pundit](https://apps.shopify.com/report-pundit/reviews) (2.096) | 20 | Ayuda para crear un informe (15), soporte rápido (9), más flexibilidad que Shopify (4) |
| [Better Reports](https://apps.shopify.com/betterreports/reviews) (1.200) | 20 | Ayuda para crear un informe (11), soporte rápido (10) |
| [Mipler](https://apps.shopify.com/advanced-reports/reviews) (672) | 10 | Informes a medida (5), soporte rápido (3) |
| [Lifetimely](https://apps.shopify.com/lifetimely-lifetime-value-and-profit-analytics/reviews) (681) | 10 | Cohortes (7), valor del cliente (5), beneficio (3), conexión con IA (3) |
| [Metorik](https://apps.shopify.com/metorik/reviews) (48) | 10 | Soporte (8), varias tiendas (4) |
| [Segments](https://apps.shopify.com/segments/reviews) (57) | 10 | Llevar segmentos a su programa de correo (4) |

## De qué se quejan

Se han leído 69 reseñas de una estrella de nueve aplicaciones; en Report Pundit y Better Reports, también las de dos, y en la segunda, la de tres. **En cerca de la mitad, el problema es el soporte.**

| Aplicación | Leídas | Quejas |
|---|---|---|
| [Triple Whale](https://apps.shopify.com/triplewhale-1/reviews?ratings%5B%5D=1) | 10 de 18 | Soporte (8), instalación o acceso (3), fallos (2) |
| [BeProfit](https://apps.shopify.com/beprofit-profit-tracker/reviews?ratings%5B%5D=1) | 10 de 13 | Soporte (6), cobros o bajas (4), datos incompletos (3) |
| [Lifetimely](https://apps.shopify.com/lifetimely-lifetime-value-and-profit-analytics/reviews?ratings%5B%5D=1) | 10 de 12 | Precio o versión gratuita (6), soporte (4), fallos o datos inexactos (4) |
| [Stocky](https://apps.shopify.com/stocky/reviews?ratings%5B%5D=1) | 10 de 59 | Funciones que faltan o se quitaron (4), fallos (4), soporte (3) |
| [TrueProfit](https://apps.shopify.com/trueprofit/reviews?ratings%5B%5D=1) | 9 de 9 | Cobros (5), cálculos incorrectos (4), soporte (4) |
| [Report Pundit](https://apps.shopify.com/report-pundit/reviews?ratings%5B%5D=1) | 9 de 9 | Soporte (5), datos incorrectos (4), informes que dejan de funcionar (3) |
| [Better Reports](https://apps.shopify.com/betterreports/reviews?ratings%5B%5D=1) | 5 de 5 | Muy repartidas: datos, errores, demasiadas opciones, falta de guía |
| [Mipler](https://apps.shopify.com/advanced-reports/reviews?ratings%5B%5D=1) | 3 de 3 | No coincide con Shopify, filtros que fallan, mal en el iPhone |
| [Polar](https://apps.shopify.com/polar-analytics/reviews?ratings%5B%5D=1) | 3 de 3 | No poder probarla sin hablar antes con ventas o por problemas de registro |

**Qué enseña para InsightFlow, sin programar nada nuevo:**
- **Contestar.** La página de ayuda ya existe (D98), pero necesita que se ponga el correo de contacto (`VITE_CONTACT_EMAIL`).
- **Que las cifras cuadren y se expliquen.** «Cuadrar con tu programa» (D91) responde a la segunda queja y merece más sitio en la presentación.
- **Dejar probar sin hablar con nadie.** La empresa de ejemplo (D92) y la prueba de 30 días (D94) lo resuelven cuando se abra el registro.
- **Si algún día se cobra:** avisar antes de cada cambio de precio y poder darse de baja con un clic.

## Lo que se pide en los foros

| Dónde | Qué se pide | Tamaño del hilo |
|---|---|---|
| [Sesión de preguntas de Square](https://community.squareup.com/t5/Event-Discussions/Square-Reporting-Q-amp-A-Get-answers-and-influence-product/m-p/630045), enero de 2023 | Cobros y comisiones (11 personas), comparaciones y tendencias (unas 9), descargar, imprimir y programar (unas 9), personal (7), proveedores (6), impuestos (6), margen (5) | 154 respuestas y 109.804 visitas |
| [Antigüedad del género en Square](https://community.squareup.com/t5/Orders-Menu-Items-Catalog/Aging-Report/m-p/198856), de 2020 a 2025 | Cuánto lleva cada artículo en la tienda | 24 respuestas y 18.111 visitas |
| [Lo mismo, como petición formal](https://community.squareup.com/t5/Reporting/Inventory-Aging-Report/idi-p/704624), de 2024 a 2025 | Entregada en 2025. Alguien avisa de que la descarga no incluye todos los artículos | 9 respuestas y 2.029 visitas |
| [Analítica de WooCommerce](https://woocommerce.com/feature-requests/woocommerce-analytics) | Informes a medida (6 votos), más métricas (5), acceso por roles (4), ver los clientes de cada canal (3), informes automáticos (2) | 16 peticiones |
| [Hojas de cálculo para los informes](https://community.shopify.com/t/stuck-in-sheets-for-sales-reports-how-are-you-handling-this/673334), agosto de 2026 | Cierre de mes para el gestor, ventas por producto ya sin devoluciones ni descuentos, cuadrar cobros con el banco | Unas 20 respuestas, varias de quien vende una herramienta |
| [Ahogado en hojas de cálculo](https://community.shopify.com/t/drowning-in-excel-spreadsheets/561340), agosto de 2025 | Existencias que no cuadran, dinero parado en género lento, cuándo reponer | Unas 16 respuestas, la mayoría promocionales |
| [El resumen financiero de Shopify](https://community.shopify.com/t/shopify-has-changed-their-finance-summary-report-no-longer-a-report/414614), 2025 | Un resumen sencillo que se imprima, para el cierre del día y para el gestor | Solo se leyó la primera página |

## Lo que no conviene añadir

- **Publicidad y su rentabilidad:** es el centro de Triple Whale, Polar y RetentionX, pero exige conectarse a cada plataforma de anuncios.
- **Coste del personal y nóminas:** siete personas lo pidieron en Square, pero es otro producto.
- **Cuadrar los ingresos del banco y las comisiones:** es contabilidad (§4).
- **Enviar las campañas de correo:** basta con preparar la lista (9).
- **Una IA que calcule sobre el archivo:** las opiniones de Julius enseñan el riesgo. Si se hace la 11, las cifras salen siempre de InsightFlow.

## Límites de esta investigación

- **Son pocas reseñas** y no representan a todos los usuarios. Las positivas son las primeras que enseña cada página. La tienda de Shopify no muestra las estrellas de cada una en el texto leído, así que las bajas se han separado con su filtro.
- **Casi todo es de Shopify, WooCommerce y Square, y en inglés.** De los programas españoles solo se ha leído lo que anuncian: no se han encontrado opiniones sobre sus informes.
- **No se pudieron abrir** Capterra, G2 ni TrustRadius, que rechazan la lectura automática; tampoco las opiniones de Google Play.
- **En los foros opina mucha gente que vende algo.** El hilo de las [notas en gráficos](https://community.shopify.com/t/anyone-else-miss-being-able-to-add-your-own-notes-to-your-shopify-charts/628710), por ejemplo, lo abrió quien hace una aplicación de notas.
- **Los recuentos son aproximados:** se han hecho leyendo y agrupando por temas. De la sesión de Square han pasado casi cuatro años y parte de lo pedido puede existir ya.
- **Lo mejor sería preguntar a cinco o seis tiendas reales** antes de hacer algo grande, como las existencias o los informes a medida.
