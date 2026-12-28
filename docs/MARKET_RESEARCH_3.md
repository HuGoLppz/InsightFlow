# Qué falta para ser más completa: tercera investigación

**Consultado:** 28 de diciembre de 2026. Continúa [`MARKET_RESEARCH.md`](MARKET_RESEARCH.md) y [`MARKET_RESEARCH_2.md`](MARKET_RESEARCH_2.md), cuyas propuestas ya están hechas. Aquí solo hay lo que InsightFlow no tiene, comprobado en el código ese día. **Nada de esto está decidido.**

## En resumen

1. **InsightFlow explica bien lo que ha pasado; falta decir qué hacer.** Qué pedir, a qué cliente llamar y qué mover de tienda es lo que venden hoy los competidores.
2. **El dato no llega solo.** Aunque un programa suba el archivo, alguien tiene que confirmar cada carga (D93).
3. **Falta comparar línea a línea.** El panel compara con el año anterior; las listas y los informes a medida, no.
4. **Hay un público sin atender: quien vende a otras empresas.** Mayoristas y distribuidores necesitan ver cada cliente con cada producto.

## Propuestas, de más a menos importante

**Hechas:** la 3 (D120), la 4 (D121), la 5 (D124), la 6 (D123) y la 7 (D122), el 28/12/2026.

El orden es una valoración propia: demanda vista, encaje con la aplicación y lo que desbloquea para las demás. **S** es pequeño, **M** mediano y **L** grande.

| # | Función | Qué es | Demanda vista | Tamaño |
|---|---|---|---|---|
| 1 | **Datos que llegan solos** | Confirmar sin intervención las cargas limpias y conectar con WooCommerce y Shopify | Alta | M + L |
| 2 | **Qué pedir y cuánto** | Propuesta de compra por proveedor, con su plazo de entrega | Alta | L |
| 3 | **Comparar en listas e informes** | Cada producto, cliente o tienda frente al año anterior, con su diferencia | Alta | M |
| 4 | **Qué ha dejado de comprar cada cliente** | Clientes que siguen comprando, pero menos o sin algún producto habitual | Media | M |
| 5 | **Tallas y colores** | Ver el modelo entero y, dentro, cada talla y color | Alta en moda | L |
| 6 | **Descuentos con motivo** | Qué cupón o promoción fue, cuánto costó y qué dejó | Media | M |
| 7 | **Objetivos por tienda y vendedor** | Hoy solo los hay para toda la empresa (D89) | Media | M |
| 8 | **Mover género entre tiendas** | A una le sobra lo que a otra se le acaba | Media | M |
| 9 | **Calendario comercial** | Semana Santa, festivos, rebajas y mismo día de la semana al comparar | Media | M |
| 10 | **Informes con logo y para la gestoría** | PDF con la marca de la empresa y envío a alguien de fuera | Media | S |
| 11 | **Avisos y resumen diario por correo** | Los avisos solo se ven dentro de la aplicación (D111) | Baja | M |
| 12 | **Beneficio después de gastos** | Restar comisiones, envíos y gastos fijos al margen | Media | L |
| 13 | **Lista de seguimiento** | Apuntar a quién se ha llamado y si volvió a comprar | Sin peticiones vistas | M |

### Por qué, una a una

**1. Datos que llegan solos.** Metorik, Putler, Prediko y Stockagile se conectan a la tienda. Stockagile lo vende así: [«No ves tus tiendas hasta el lunes»](https://www.stockagile.com/).
- **Primero, la confirmación automática (M):** opcional por perfil, solo si la carga no trae errores, líneas repetidas ni cifras fuera de lo normal. Sirve a cualquier programa. Cambia D93, que exige que confirme una persona. Las existencias tampoco se pueden subir con clave: habría que añadirlo.
- **Después, WooCommerce:** la tienda crea una [clave de solo lectura](https://woocommerce.github.io/woocommerce-rest-api-docs/) y se pueden pedir solo los pedidos modificados desde una fecha.
- **Shopify cuesta más:** por defecto solo da los [pedidos de los últimos 60 días](https://shopify.dev/docs/api/usage/access-scopes); el resto pide permiso. Desde el 1/1/2026 [no se crean aplicaciones propias desde el panel de la tienda](https://changelog.shopify.com/posts/legacy-custom-apps-can-t-be-created-after-january-1-2026).
- **Riesgo:** una conexión que falla cuesta clientes. De 14 reseñas de una y dos estrellas de [Inventory Planner](https://apps.shopify.com/inventory-planner/reviews?ratings%5B%5D=1), 5 hablan de sincronización o de datos que no cuadran.

**2. Qué pedir y cuánto.** Un [hilo de septiembre de 2026](https://community.shopify.com/t/681984) (31 mensajes, 1.102 visitas) pregunta justo esto a tiendas que usan hojas de cálculo. Shopify retiró Stocky el 31/8/2026 y [hay quien no ve su sustituto a la altura](https://community.shopify.com/t/647012) (27 mensajes, 1.728 visitas).
- **InsightFlow ya tiene casi todo:** existencias, cobertura en días, proveedor y coste. Falta el plazo de entrega por proveedor, un colchón, las unidades por caja y lo que ya está pedido.
- **El error que más se repite en el hilo:** un producto agotado parece que se vende poco, y se vuelve a pedir de menos. Hay que apartar los días sin existencias o, si no se saben, avisar. Con fotos sueltas (D102) solo se puede estimar.
- **Límite:** termina en un Excel por proveedor. Enviar pedidos y recibir mercancía es otro producto.
- **Hueco en el mercado:** 6 de las 14 reseñas de Inventory Planner se quejan del precio o del contrato, y otra cuenta que la rechazaron por facturar menos de un millón de dólares.

**3. Comparar en listas e informes.** En un [hilo de Shopify](https://community.shopify.com/t/403533) piden un correo semanal con ventas y unidades por variante frente al año anterior. En [Business Central](https://erpsoftwareblog.com/2026/09/item-sales-comparison-report-business-central/), un informe señala los clientes y productos que caen más de un 20 %. «Por qué han cambiado las ventas» (D108) ya hace la cuenta por producto, categoría, tienda y país: faltan cliente y vendedor, y poder verla como lista completa. No pide datos nuevos.

**4. Qué ha dejado de comprar cada cliente.** «Clientes que se están perdiendo» (D76) solo ve a quien deja de comprar del todo. No ve al que sigue viniendo y ya le compra una parte a otro. [Phocas](https://www.phocassoftware.com/resources/blog/the-business-benefits-of-measuring-lost-sales) y Business Central lo ofrecen, y en el foro de Odoo se pide [un aviso cuando un buen cliente baja su ritmo](https://www.odoo.com/forum/help-1/how-to-set-an-automatic-alerte-to-report-when-a-faithful-customer-decrease-the-frequency-of-consumption-14696) (4.458 visitas) y [quién no ha comprado un producto](https://www.odoo.com/forum/help-1/odoo-12-customer-product-report-171430) (6.212). Se puede usar la regla de D76, aplicada a cada cliente con cada producto. No pide datos nuevos.

**5. Tallas y colores.** La dueña de una tienda de ropa pregunta [qué talla vende más](https://community.shopify.com/t/413366) y descarta una aplicación de 149 $ al mes. Una tienda de novias pide [ventas y existencias por talla y silueta](https://community.shopify.com/t/351174). Hoy cada talla es un producto distinto y el modelo no existe. Hacen falta tres datos opcionales: modelo, talla y color. Imprescindible para vender a moda y calzado; prescindible para lo demás.

**6. Descuentos con motivo.** En un [hilo de Square de 2026](https://community.squareup.com/t5/Feedback-Discussions/10-quot-Basic-quot-Gaps-Square-Needs-to-Close-A-Community/m-p/834282) (8.356 visitas) piden un informe con cuándo, quién, qué tipo y cuánto. InsightFlow ya sabe cuánto se descuenta (D78), pero no por qué. Falta importar el código o el nombre de la promoción.

**7. Objetivos por tienda y vendedor.** Lightspeed admite [objetivos por persona](https://x-series-support.lightspeedhq.com/hc/articles/25534151892763) y Phocas compara cada comercial con su presupuesto. Encaja con D80 y D89.

**8. Mover género entre tiendas.** Lo hacen Stockagile, [Prediko](https://apps.shopify.com/prediko) y Nextail. Con existencias por tienda se puede proponer sin comprar nada. Solo sirve con dos tiendas o más, y mejor después de la 2 y la 5.

**9. Calendario comercial.** Una [petición de Square](https://community.squareup.com/ideas/daily-reporting-features-97545) habla de tiempo, festivos y eventos locales, y una tienda los apunta en una hoja aparte. Las notas (D104) lo cubren a mano. Falta que la comparación no engañe: Semana Santa cambia de mes y un mes puede tener un sábado más. Hacerla sin el tiempo, que obliga a depender de otro servicio.

**10. Informes con logo y para la gestoría.** El mismo hilo de Square critica que los informes no se puedan enviar en PDF ni llevar logo. En InsightFlow solo reciben correos los miembros (D90, D113). Añadir a alguien de fuera exige decidir qué ve y cómo se da de baja.

**11. Avisos y resumen diario por correo.** Square envía al cierre [un resumen comparado con el mismo día del año anterior](https://squareup.com/help/gb/en/article/8579-review-daily-sales-for-your-restaurant). Las aplicaciones de Shopify que solo hacen esto tienen muy pocas reseñas. Sin la 1 no sirve: no habría datos de ayer.

**12. Beneficio después de gastos.** Es el centro de TrueProfit y BeProfit, y Metorik rehízo sus [costes y beneficio](https://metorik.com/features) en 2026. También es donde más se falla: en la segunda investigación, 4 de 9 reseñas bajas de TrueProfit eran por cálculos incorrectos. Roza la contabilidad (§4 de [`InsightFlow.md`](InsightFlow.md)).

**13. Lista de seguimiento.** Cierra el círculo de la 4: saber si llamar sirvió. Es una idea propia. Si crece, se convierte en un CRM.

## Por dónde empezar

1. **Hecho: comparar en listas (3) y qué ha dejado de comprar cada cliente (4):** sin datos nuevos ni servicios de fuera, y abren el público de mayoristas.
2. **Confirmación automática (primera parte de la 1).**
3. **Qué pedir y cuánto (2).** Es la que más acerca InsightFlow a una herramienta de uso semanal.
4. **Según a quién se quiera vender:** tallas y colores (5) para moda; conexión con WooCommerce (1) para tiendas online; objetivos (7) para cadenas.

**Antes que cualquiera de ellas, usuarios reales.** Hay 49 mejoras hechas y ninguna usada por una tienda de verdad; las plantillas de Shopify, WooCommerce y PrestaShop no se han probado con un archivo real. Enseñarla a cinco negocios dirá más que esta lista.

## Lo que no conviene añadir

- **Pedidos a proveedores, recepción con lector y almacén:** es un programa de gestión.
- **Enviar correos, WhatsApp o anuncios:** basta con preparar las listas (D107).
- **Facturación y VeriFactu:** InsightFlow no factura. Además, el plazo pasa a [octubre de 2028](https://www.autonomosyemprendedor.es/autonomos/hacienda/congreso-confirma-retraso-verifactu-autonomos-tendran-2028-adaptarse/20261223153959057483.html).
- **Un chat propio dentro de la aplicación:** ya se puede preguntar desde un asistente (D109), que aún no se ha probado con uno real.
- **Más gráficos.** Ninguna de las quejas leídas pide más.

## Límites

- **No se pudieron abrir** Reddit, Capterra, Trustpilot ni los foros de PrestaShop. La ayuda de Lightspeed tampoco: lo que se cita de ella sale del resumen del buscador.
- **De España solo hay lo que anuncian las empresas.** No se han encontrado opiniones de comercios españoles sobre informes de ventas.
- **Muchos mensajes de los hilos son de quien vende una herramienta,** sobre todo en los de reposición. Lo que funciona de cada competidor es lo que anuncia, no algo comprobado.
- **Son pocas voces y algunas antiguas:** los hilos de Odoo son de versiones viejas, y la petición de Square, de 2023.
- **Las visitas no son votos:** dicen que el tema interesa, no cuánta gente pagaría por ello.
