# Formato de importación y modelo canónico

**Versión:** 1.3
**Fecha:** 22 de diciembre de 2026
**Estado:** aprobado. Las decisiones D1–D13 están registradas en `docs/DECISIONS.md`.

Este documento fija el contrato de la Etapa 0 (ver `docs/InsightFlow.md`, secciones 6 y 11):

1. El **modelo canónico**: el formato interno común al que se convierte cualquier archivo de origen.
2. Las **reglas generales** de transformación y validación, válidas para todos los perfiles.
3. El **perfil de importación de Online Retail**: cómo se interpreta ese archivo concreto.
4. El **perfil de ejemplo de un TPV** ficticio: un segundo origen muy distinto que demuestra que el motor es común.
5. Los **ejemplos de entrada y salida** que sirven como pruebas.

La versión 1.1 añade lo necesario para orígenes distintos de Online Retail: estados, devoluciones con importe positivo, impuestos y descuentos (D10–D13), formatos regionales, catálogo de países y perfiles guardados como JSON. La 1.2 añade dos campos opcionales: la categoría del producto y la región (D55 y D56). La 1.3 añade el coste de cada línea (D79) y su tienda, canal y vendedor (D80). La 1.4 añade cinco campos opcionales: proveedor y marca (D105), forma de pago (D106), tipo de impuesto (D101) y correo del cliente (D107).

Los datos que justifican cada regla están en `docs/inspection/online_retail.md`, un informe generado por el script de inspección de la Etapa 0, ya retirado del repositorio (se puede recuperar del commit `9ae2ef3`).

---

## 1. Modelo canónico

Cada registro representa **una línea** de un documento de venta (pedido, ticket o factura) tal como venía en el archivo de origen. La transformación no agrupa ni elimina líneas. Solo añade las de los importes del pedido entero (§2.11).

### 1.1. Campos

| Campo | Tipo propuesto | Nulo | Descripción |
|---|---|---|---|
| `source_row_number` | entero | No | Número de fila en el archivo de origen, contando las filas omitidas antes de la cabecera. Es el número que ve el usuario al abrir el archivo en una hoja de cálculo, también en un CSV: una línea en blanco cuenta como fila, y un texto entre comillas con saltos de línea es una sola (T47). |
| `external_line_id` | texto | Sí | Identificador de línea del sistema de origen, si existe. Online Retail no lo tiene. |
| `transaction_date` | fecha y hora con zona (`timestamptz`) | No | Momento de la operación, guardado en UTC. Puede venir de una columna o de dos: fecha y hora. |
| `line_type` | texto (valores de 1.2) | No | Qué representa la línea. Determina en qué métricas entra. |
| `document_id` | texto | Sí | Pedido, ticket o factura. |
| `customer_ref` | texto | Sí | Identificador de cliente en el origen. Siempre texto, nunca número. |
| `product_ref` | texto | Sí | Código de producto o concepto en el origen. |
| `product_name` | texto | Sí | Descripción tal como venía, sin espacios sobrantes. |
| `product_category` | texto | Sí | Categoría del producto en esa línea, tal como venía, sin espacios sobrantes (D55). |
| `quantity` | `NUMERIC(14,3)` | Sí | Con signo. Admite decimales para negocios que venden por peso o medida. |
| `unit_price` | `NUMERIC(18,4)` | Sí | Precio unitario tal como viene en el origen, con o sin impuestos. |
| `amount` | `NUMERIC(18,4)` | No | Importe de la línea con signo, **sin impuestos y después de descuentos** (D10, D11). Positivo suma, negativo resta. Cálculo en §1.4. |
| `currency` | texto ISO 4217 | No | Por ejemplo, `GBP` o `EUR`. |
| `country_code` | texto ISO 3166-1 alfa-2 | Sí | País normalizado, por ejemplo `IE`. |
| `country_label` | texto | Sí | País tal como venía en el origen, por ejemplo `EIRE`. |
| `region` | texto | Sí | Región, provincia o estado dentro del país, tal como venía, sin espacios sobrantes (D56). |
| `store`, `channel`, `seller` | texto | Sí | Tienda, canal de venta y vendedor, tal como venían, sin espacios sobrantes (D80). Un dato que falta no es una incidencia. |
| `supplier`, `brand` | texto | Sí | Proveedor y marca del producto, tal como venían, sin espacios sobrantes (D105). Un dato que falta no es una incidencia. |
| `payment_method` | texto | Sí | Forma de pago, tal como venía (D106). Un pedido pagado de varias formas no se divide: cada línea lleva la que diga el archivo. |
| `discount_reason` | texto | Sí | Cupón o promoción, tal como venía, sin espacios sobrantes (D123). Varios códigos en una celda cuentan como uno distinto. Que falte no es una incidencia. |
| `product_model`, `product_size`, `product_color` | texto | Sí | Modelo, talla y color, cada uno de su columna (D124). Nunca se sacan del nombre del producto. Que falten no es una incidencia. |
| `customer_name` | texto | Sí | Nombre del cliente, para enseñarlo junto a su código (D142). Es un **dato personal**: reglas en §2.4. |
| `customer_email` | texto | Sí | Correo del cliente, en minúsculas (D107). Es un **dato personal**: reglas en §2.4. |
| `status` | `completed`, `pending`, `cancelled`, `returned`, `refunded` | Sí | Estado normalizado. Cada perfil traduce a estos valores los de su origen. |
| `status_label` | texto | Sí | Estado tal como venía en el origen, por ejemplo `Devuelto`. |
| `discount_amount` | `NUMERIC(18,4)` | Sí | Descuento total de la línea, siempre positivo (D11). |
| `tax_amount` | `NUMERIC(18,4)` | Sí | Impuesto de la línea, con el mismo signo que `amount`: `amount + tax_amount` es el importe con impuestos. Nulo si no se conoce. |
| `tax_rate` | `NUMERIC(7,4)` | Sí | Tipo de impuesto, en porcentaje (`21`), tal como lo trae el archivo o lo dice el perfil (D101). **Nunca se deduce** de los importes. Nulo si no se sabe. Reglas en §1.4. |
| `cost_amount` | `NUMERIC(18,4)` | Sí | Coste total de la línea, **sin impuestos y con el signo de la línea** (D79). Nulo si no se conoce. Cálculo en §1.5. |

Respecto a `docs/InsightFlow.md` §6.4, este modelo añade `source_row_number`, `external_line_id`, `line_type`, `status_label`, `product_category`, `region`, `store`, `channel`, `seller`, `supplier`, `brand`, `payment_method`, `discount_reason`, `product_model`, `product_size`, `product_color`, `customer_name`, `customer_email`, `tax_rate` y `cost_amount`, y divide `country` en `country_code` y `country_label`. Los campos `company_id` e `import_batch_id` se añadirán en la Etapa 2, al guardar en base de datos.

**Decisión D7. Precisión numérica.**
- Online Retail tiene 4 precios con 3 decimales (`0.001`), así que dos decimales no bastan.
- Regla: 4 decimales en importes y precios, y redondear solo al mostrar.
- En Python se usará `Decimal`, nunca `float`, para cualquier importe que se guarde.

### 1.2. Tipos de línea (`line_type`)

Son categorías genéricas, no específicas de Online Retail. Cada perfil decide cómo asignarlas.

| Valor | Significado |
|---|---|
| `sale` | Venta de un producto o servicio. |
| `cancellation` | Anulación de una venta de producto. |
| `return` | Devolución de un producto. Online Retail no distingue devolución de cancelación. |
| `discount` | Descuento que no está incluido en el precio de otra línea. |
| `shipping` | Gastos de envío cobrados al cliente. |
| `fee` | Comisión o cargo de terceros, por ejemplo de una plataforma o un banco. |
| `financial_adjustment` | Ajuste contable o manual sin producto: incobrables, correcciones manuales. |
| `inventory_movement` | Movimiento de stock sin valor comercial: roturas, mermas, recuentos. |
| `other` | Cualquier otra línea que el perfil no sabe clasificar. Siempre genera una advertencia. |

El signo de `amount` indica si suma o resta. El tipo indica qué es. Por ejemplo, un envío anulado se guarda con `line_type = shipping` y `amount` negativo, no como `cancellation`.

### 1.3. Qué líneas entran en cada métrica

**Decisión D1. Definición de ventas netas.**

| `line_type` | Ventas netas de producto | Se muestra aparte |
|---|---|---|
| `sale` | Sí | — |
| `cancellation`, `return` | Sí (restan) | También como «Cancelaciones y devoluciones» |
| `discount` | Sí (restan) | También como «Descuentos» |
| `shipping` | No | «Envíos» |
| `fee` | No | «Comisiones», que son un coste y no un ingreso por ventas |
| `financial_adjustment` | No | «Ajustes» |
| `inventory_movement` | No | No tiene importe; solo cuenta en calidad de datos |
| `other` | No | «Otras», con aviso |

Motivo: `AMAZONFEE` resta 221.520 en Online Retail. Mezclarlo con las ventas haría que el indicador dependiera de cómo factura cada plataforma.

### 1.4. Cálculo del importe

El importe canónico se obtiene en este orden:

1. **Importe de origen:** la columna de importe o, si no hay, `quantity × unit_price`.
2. **Signo forzado:** si la regla de clasificación lo indica (`force_sign`), cantidad e importe toman ese signo. Sirve para orígenes que exportan las devoluciones en positivo y las marcan solo con un estado.
3. **Descuento (D11):** si el perfil indica que el importe de origen todavía no tiene restado el descuento, se resta. El descuento puede ser por línea o por unidad; en ese caso se multiplica por la cantidad. Si el descuento supera el importe, la fila da **error**. Se supone que el descuento está expresado con el mismo tratamiento de impuestos que el importe.
4. **Impuestos (D10):** según `tax_mode` del perfil:
   - `excluded`: el importe ya está sin impuestos. `tax_amount` viene de su columna o se calcula con el tipo impositivo, si existen.
   - `included`: se resta el impuesto de su columna o, si no hay, `amount = importe / (1 + tipo / 100)`, con el tipo de la línea o el predeterminado del perfil. Si no hay forma de calcularlo, la fila da **error**.
   - `unknown`: el importe se guarda tal como viene y el resumen lo advierte. Es el caso de Online Retail.
5. **Redondeo:** solo al calcular impuestos a partir de un tipo, a 4 decimales y redondeando la mitad hacia arriba (D7). Con impuestos incluidos, `amount + tax_amount` reproduce exactamente el importe de origen después del descuento: el impuesto se obtiene por diferencia.
6. **Tipo que se guarda (D101):** el de la columna `tax_rate` de esa línea. Si no lo trae, el predeterminado del perfil, pero solo cuando ha servido para calcular el impuesto: si el impuesto viene en su propia columna, no se sabe a qué tipo corresponde y `tax_rate` queda nulo. Con `tax_mode: "unknown"` tampoco se usa el predeterminado.

### 1.5. Cálculo del coste

**Decisión D79.** El coste es opcional. El perfil dice si su columna trae el de toda la línea o el de una unidad (`cost_basis`: `line` o `unit`), y se guarda siempre el de toda la línea. Se supone sin impuestos y en la moneda de la línea.

- **Signo:** el de la línea, venga el coste en positivo o en negativo. Una devolución devuelve también su coste, y margen = `amount − cost_amount` sale bien sumando. Una línea con importe 0 (un regalo) toma el signo de su cantidad; sin cantidad, solo es negativo el de una anulación o devolución.
- **Por unidad:** se multiplica por la cantidad. Sin cantidad, no se sabe: la línea se importa sin coste, con una **advertencia**.
- **Coste que no es un número o que no cabe:** la línea se importa sin coste, con una **advertencia**. Nunca es un error: la venta es válida.
- **Celda vacía:** la línea queda sin coste. No se avisa fila a fila; la carga dice cuántas ventas, anulaciones y devoluciones no lo traen (`lines_without_cost`).
- **Descuento en una línea propia** (`discount`) sin coste: 0, porque no lleva mercancía. Sin coste quedaría fuera del margen, que saldría más alto de lo que es.
- **Un 0 en el archivo** es un coste de 0, no un coste que falta.

Ejemplo (`backend/sample-data/examples/tienda_costes_cases.csv`, coste por unidad): 10 tazas por 100,00 € a 4,00 € cada una → coste 40,00 €, margen 60,00 €. Se devuelve una por −10,00 € → coste −4,00 €, margen −6,00 €.

---

## 2. Reglas generales (todos los perfiles)

### 2.1. Lectura

- Formatos: CSV y Excel `.xlsx`. Si el Excel tiene varias hojas, el perfil indica cuál.
- CSV: el perfil indica el separador (`csv_delimiter`, por ejemplo `;`) y la codificación (`encoding`, por ejemplo `cp1252` para programas de Windows en español). Si la codificación no corresponde, la importación se detiene con una explicación; no se leen caracteres mal interpretados.
- Un Excel no se abre si descomprimido es demasiado grande: 1 GB de hojas o 50 MB de lo demás, una parte comprimida más de 100 veces, o una hoja que dice tener más filas de las que admite Excel (T39). La importación se detiene con una explicación.
- Un valor con un carácter nulo da **error** en su fila: no se puede guardar.
- `skip_rows`: filas que se omiten antes de la cabecera, como títulos o fechas del informe.
- Si una fila de datos de un CSV tiene más campos que la cabecera, la importación se detiene y dice en qué línea. Suele ser un separador o un `skip_rows` equivocados. Antes, si era la primera fila, pandas tomaba los campos de más como índice y desplazaba los valores de columna sin avisar (entrada 59 de `PROGRESS.md`).
- Si falta una columna del perfil, la importación se detiene antes de leer ninguna fila.
- Una cabecera de Excel que es un número o una fecha se lee como texto: la columna `2024` se llama «2024».
- Se admiten los tres finales de línea de un CSV: `\n`, `\r\n` y `\r`, el de los Mac antiguos.
- Las columnas de identificadores (documento, línea, cliente, producto) se leen como texto. Si Excel los guarda como número entero, `17850.0` pasa a `"17850"`. Si un valor tuviera decimales reales, sería un error. También si pasa de 500 caracteres.
- A todos los textos se les quitan los espacios del principio y del final. En Online Retail, 113.452 descripciones tienen espacios sobrantes.
- Un texto vacío después de quitar espacios se trata como nulo. Una fila completamente vacía se descarta. Las líneas en blanco del final del archivo no se cuentan.

### 2.2. Fecha y hora

- La fecha es obligatoria. Si falta o no se puede interpretar, la fila da **error**.
- Formato: fecha nativa de Excel, texto ISO 8601 o el formato del perfil (`date_format`, por ejemplo `%d/%m/%Y`).
- Una fecha del año 1 o del 9999 da **error**: muchos programas las escriben para decir «sin fecha» (T39).
- Un número en la columna de fecha solo se acepta si el perfil lo indica: `numeric_dates = "excel_serial"` (días de Excel) o un `date_format` como `%Y%m%d`. Sin esa indicación es un **error**: un número no se adivina como fecha.
- La hora puede venir en otra columna (`transaction_time`, con `time_format` opcional). Si esa columna está vacía, la fecha se toma a las 00:00 con una **advertencia**. Si la fecha ya trae una hora y además hay columna de hora, es un **error**.
- Si el origen no indica zona horaria, se aplica la del perfil y se guarda en UTC. En una columna de hora vale la suya (`10:00+02:00`); si la fecha trae otra distinta, es un **error**.
- Si la hora cae en un cambio de horario y es ambigua o no existe, la fila da **error**. No se adivina.

### 2.3. Números e importe

- Separador decimal (`.` o `,`) y de miles (`.`, `,`, espacio o `'`) según el perfil. El separador de miles tiene que estar bien colocado: con `.` como separador, `1.5` es un **error** y no 15.
- Con `,` como separador decimal, un punto que el perfil no declara como separador de miles es un **error**: `1.234` no se lee como 1,234 (T47).
- Un separador de miles dentro de los decimales (`1.234,567.890`) o un guion bajo (`10_250`) son un **error**: no es un importe, sino otra cosa, como una referencia.
- Se aceptan el símbolo de moneda (`12,50 €`), los negativos entre paréntesis (`(3,00)`) y el signo menos al final (`5,00-`).
- El importe canónico se calcula como indica §1.4. Si no hay importe ni las dos columnas para calcularlo, la fila da **error**.
- Un número que no cabe en la base de datos da **error** en su fila: cantidades hasta 99.999.999.999,999 e importes hasta 99.999.999.999.999,9999. Suele ser una columna mal elegida, como un código de barras en la de cantidad.

### 2.4. Identificadores ausentes

- No se inventan identificadores de cliente ni de documento (`docs/InsightFlow.md` §6.4).
- Una línea sin `customer_ref` se importa, pero no participa en los análisis por cliente, incluido el RFM.
- **Correo del cliente (D107):** un perfil solo puede leerlo si también lee el cliente. Se guarda en minúsculas si tiene la forma `nombre@dominio.ext`, sin espacios ni acentos y con 254 caracteres como mucho. Uno mal escrito da una **advertencia que no repite lo escrito**, y la línea se importa sin correo. No sale en las listas, en el buscador ni en los registros, y se borra al revertir la carga.
- **Nombre del cliente (D142):** también exige leer el cliente, y puede ser la misma columna. Se guarda como viene, sin usarlo para reconocer a nadie.

### 2.5. Moneda

- Es obligatoria. Viene del archivo o, si no, del perfil.
- No se suman importes de monedas distintas.

### 2.6. Duplicados y reimportaciones

**Decisión D4.**

- **Filas idénticas dentro del mismo archivo:** se importan todas y cada una genera una **advertencia** de «posible duplicado». No se borra nada automáticamente (`InsightFlow.md` §6.7). Motivo: en Online Retail ninguna combinación de columnas identifica una línea, ni siquiera documento + producto + cantidad + precio, así que no hay base fiable para decidir que una copia sobra.
- **Clave configurable:** el perfil puede indicar qué campos identifican una línea (`duplicate_key`, por ejemplo documento + producto). Entonces se comparan esos campos en lugar de la fila completa. El efecto es el mismo: advertencia, sin borrar nada.
- **El mismo archivo importado dos veces:** se detecta por la huella SHA-256 del contenido, sea cual sea su nombre, y la importación se detiene con un aviso que indica la carga anterior y su fecha. Se puede importar igualmente si el usuario lo confirma. Solo cuentan las cargas activas de la misma empresa: una carga revertida, o el mismo archivo en otra empresa, no es una repetición. Detalle en `DATA_MODEL.md` §4.
- **Archivos distintos que se solapan,** por ejemplo dos exportaciones mensuales que comparten días: sin identificador de línea, no hay una regla segura para quitar las repetidas. Al revisar la carga se **avisa** de cuántas de sus líneas ya están en otra confirmada, en cuál y qué días, y decide el usuario: confirmar **solo las nuevas** (D137), todas o ninguna (D69). Son la misma línea si coinciden la fecha y hora, el pedido, el producto, el cliente, la cantidad, el importe y la moneda, salvo que tengan identificadores de línea distintos.

**Decisión D13. Identificador de línea repetido.** Cuando el origen tiene identificador de línea (`external_line_id`), es la referencia para detectar duplicados (`InsightFlow.md` §6.7, opción 1):

- **Mismo identificador y mismos datos:** es la misma línea exportada dos veces. Se importa la primera y las copias se **descartan**, con una nota informativa en cada una.
- **Mismo identificador con datos distintos:** no se puede saber cuál es la buena. **Todas** esas filas dan **error**, con las cinco primeras filas en las que aparece y cuántas más hay.
- Las líneas sin identificador se comprueban como en D4.

### 2.7. Niveles de validación

| Nivel | Cuándo | Efecto |
|---|---|---|
| Error | La fila no se puede importar con seguridad: sin fecha, sin importe calculable, número o separador de miles no válido, punto que el perfil no espera (T47), zonas horarias distintas en la fecha y la hora, número demasiado grande, carácter nulo, fecha del año 1 o 9999, identificador con decimales reales, hora ambigua, estado desconocido, identificador de línea en conflicto, descuento o impuesto mayor que el importe. | La fila no se importa. Se informa de la fila y el campo afectados. |
| Advertencia | La fila se importa, pero tiene una limitación: posible duplicado, `line_type = other`, país no reconocido, venta con importe 0, falta la hora, coste que no se puede leer (D79), correo mal escrito (D107). | Se importa y se cuenta en el resumen. |
| Información | Datos agregados de la carga y filas descartadas por ser copias exactas con el mismo identificador. | Aparece en el resumen. |

El resumen de cada carga muestra filas leídas, importadas, con advertencia, con error y descartadas (vacías o copias), el recuento por `line_type` y el importe por `line_type` en cada moneda, sin sumar monedas distintas (D24, T37).

### 2.8. Estados

**Decisión D12.** Si el perfil lee una columna de estado, tiene que traducir sus valores a los estados canónicos de §1.1 (`status_values`). La comparación no distingue mayúsculas ni espacios sobrantes.

- Un estado que el perfil no conoce da **error** y la fila no se importa. Un estado desconocido podría ser una anulación; contarlo como venta sería importar en silencio algo ambiguo (`InsightFlow.md` §6.2).
- El valor original se conserva en `status_label`.
- Las reglas de clasificación pueden usar el estado como condición.

### 2.9. Países

- Primero se buscan las equivalencias propias del perfil (`country_codes`), que tienen prioridad.
- Después, el catálogo común ISO 3166-1, que reconoce códigos alfa-2 y alfa-3 y nombres en inglés y en español, sin distinguir mayúsculas, tildes ni espacios. Incluye abreviaturas frecuentes como `UK` o `EE. UU.`
- Un país sin código ISO, porque el perfil lo indica así o porque no se reconoce, genera una **advertencia**. `country_label` conserva siempre el valor original.

### 2.10. Perfiles

Un perfil es un archivo JSON, no código: se puede crear o modificar sin programar. Los incluidos están en `backend/app/services/imports/profiles/`. Al cargarlo se valida que sea coherente, por ejemplo:

- Tiene que indicar la fecha, el importe o la forma de calcularlo, y la moneda.
- Si lee una columna de estado, tiene que traducir sus valores.
- Si los importes incluyen impuestos, tiene que poder quitarlos.
- Si lee una columna de descuento, tiene que indicar si ya está restado.
- Si lee una columna de coste, tiene que indicar si es el de una unidad o el de toda la línea.
- La zona horaria, la moneda y la codificación tienen que ser válidas.

**Perfiles creados con el asistente** (`InsightFlow.md` §6.2). El usuario asigna las columnas y responde unas preguntas; las reglas de clasificación salen de sus respuestas, en este orden:

1. Con columna de estado: «anulado» → `cancellation` en negativo; «pendiente» → `other`, porque todavía no es una venta (D41).
2. Devoluciones, según lo elegido sin nada marcado de entrada (D38): con el importe en negativo → `return`; con un estado («devuelto» o «reembolsado») → `return` en negativo; si el archivo no tiene devoluciones, una línea en negativo → `other`, con aviso (D42).
3. Venta: importe positivo y, si hay columna de estado, «completado».

**Opciones avanzadas** (D64), plegadas en el asistente y todas opcionales:

- **Referencias que no son productos** (envíos, comisiones, descuentos, ajustes y otras), exactas o por prefijo («ENV*»). Sus reglas van después de «anulado» y «pendiente», y antes de las devoluciones: un envío de un pedido anulado es `cancellation`; el de uno devuelto, `shipping` en negativo.
- **Prefijos de pedido** que significan anulado, pendiente o devuelto (`document_status_prefixes`). Solo se miran si la línea no trae estado en su columna; vale el prefijo más largo.
- **Países escritos de otra forma** (`country_codes`): el texto y su código ISO de dos letras, o ninguno si no es un país.
- **Campos para los posibles duplicados** (`duplicate_key`); sin elegir ninguno, la fila entera (D4).

Una línea que no cumple ninguna queda como `other`, con aviso. El ejemplo es `backend/sample-data/examples/tienda_online_cases.csv`, una tienda online inventada con columnas en inglés (también categoría y región), fechas ISO y devoluciones en negativo; no tiene perfil incluido: las pruebas de punta a punta (`frontend/e2e/wizard.spec.ts`) se lo crean con el asistente.

### 2.11. Exportaciones de tiendas online (D97)

**Completar los datos del pedido (`fill_down`).** Algunas exportaciones traen una fila por artículo y los datos del pedido solo en la primera. El perfil lista los campos que las filas siguientes toman de ella: `transaction_date`, `transaction_time`, `currency`, `status`, `cancelled_at`, `customer_ref`, `country`, `region`, `store`, `channel`, `seller`, `payment_method`, `discount_reason`, `customer_name` y `customer_email`. Nunca importes ni cantidades. Solo se rellenan celdas vacías, en filas **seguidas** con el mismo `document_id`. Sin `fill_down` (lo habitual) nada cambia.

**Anulado por su fecha (`cancelled_at`).** Una columna que, si tiene algo, marca la línea como anulada, diga lo que diga su estado.

**Importes del pedido entero (`order_discount`, `order_shipping`, `order_refund`).** Cada uno da **una** línea propia por pedido, además de la del artículo:

| Columna | `line_type` | Signo | `row_part` |
|---|---|---|---|
| `order_discount` | `discount` | negativo | 1 |
| `order_shipping` | `shipping` | positivo | 2 |
| `order_refund` | `return` | negativo | 3 |

- La línea toma la fecha, la moneda, el pedido, el cliente, el país, la región, la tienda, el canal, el vendedor, la forma de pago, el correo del cliente y el estado de la primera línea importada del pedido. No tiene producto, cantidad, proveedor ni marca. Su tipo de impuesto es el que se ha usado para calcular el suyo.
- El mismo importe repetido en cada artículo cuenta una vez. Uno **distinto** en una fila posterior no se importa y da una advertencia con la cifra.
- En un pedido devuelto entero (estado `refunded`), el envío se quita del reembolso y no da línea propia: ni se cobró al final ni cuenta en las ventas netas.
- Un importe de un pedido anulado o sin pagar no se importa; la carga dice cuántos pedidos son.
- Si no se puede leer, no se le puede quitar el impuesto o no se importa ninguna fila del pedido, se avisa con la cifra.
- Impuestos: según `tax_mode`, con el tipo de la fila o el predeterminado del perfil.
- `rows_imported` cuenta filas del archivo; los recuentos por tipo de línea, líneas.

Las dos opciones exigen la columna del pedido (`document_id`).

**Plantillas.** `shopify.json`, `woocommerce.json` y `prestashop.json`, en `profiles/`. Al inspeccionar un archivo, `services/imports/templates.py` las ajusta a él (columnas opcionales, codificación, separador, decimales y formato de fecha) y pregunta lo que no se puede saber: moneda, IVA, una fecha ambigua y estados desconocidos. Se han hecho con la documentación oficial y el código abierto: **no se han probado con un archivo real**.

De los campos de la versión 1.4, cada plantilla lee los que su exportación trae según esa documentación:

| Plantilla | Marca | Forma de pago | Correo | Cupón o promoción (D123) |
|---|---|---|---|---|
| Shopify | `Vendor` | `Payment Method` | `Email` | `Discount Code` |
| WooCommerce | — | `Payment method` | — | `Coupon(s)` |
| PrestaShop | — | `Payment` (o `Pago`) | — | — |

Ninguna lee modelo, talla ni color: si el archivo los trae en columnas propias, se indican en el asistente.

`Vendor` va a la marca y no al proveedor: es como Shopify llama a quien fabrica o vende el producto, y suele ser la marca. Se puede cambiar en el asistente.

---

## 3. Perfil: Online Retail (UCI)

### 3.1. Datos del origen

| Opción | Valor | Origen del valor |
|---|---|---|
| Formato | `.xlsx`, hoja `Online Retail` | Archivo |
| Moneda | `GBP` | **D6.** El archivo no la indica. Los vales regalo dicen «£20.00» y la empresa es británica. |
| Zona horaria | `Europe/London` | **D6.** Las fechas vienen sin zona. Las ventas van de 6:00 a 20:00, así que ninguna cae en el cambio de hora. |
| Fecha | Valor de fecha nativo de Excel | No hace falta indicar un formato de texto |
| Impuestos | `tax_mode = unknown` | No se sabe si el precio incluye IVA: el importe se guarda tal como viene, `tax_amount` queda nulo y el resumen lo advierte (D10). |
| Perfil | `profiles/online_retail.json` | Todo lo de esta sección está en ese archivo. |

### 3.2. Correspondencia de columnas

| Columna de origen | Campo canónico | Transformación |
|---|---|---|
| `InvoiceNo` | `document_id` | Texto. El prefijo (`C`, `A`) se conserva en el identificador y se usa para clasificar. |
| `StockCode` | `product_ref` | Texto. Se pasa a mayúsculas (**D5**). |
| `Description` | `product_name` | Texto sin espacios sobrantes. Hay una descripción que Excel guarda como el número `20713`: se convierte a texto. |
| `Quantity` | `quantity` | Entero con signo. |
| `InvoiceDate` | `transaction_date` | De `Europe/London` a UTC. |
| `UnitPrice` | `unit_price` | `Decimal` con signo. |
| `CustomerID` | `customer_ref` | De `17850.0` a `"17850"`. Nulo en el 24,93 % de las líneas. |
| `Country` | `country_code`, `country_label` | Tabla de 3.5. |
| — | `amount` | `quantity × unit_price`. |
| — | `currency` | `GBP`, desde el perfil. |
| — | `status` | `cancelled` si el documento empieza por `C`; si no, nulo. |
| — | `external_line_id` | Nulo: el origen no lo tiene. |

### 3.3. Clasificación de líneas

Las reglas se aplican **en orden** y gana la primera que se cumple. Primero se mira el código, porque un envío anulado sigue siendo un envío.

| # | Condición | `line_type` | Líneas aprox. | Comentario |
|---|---|---|---|---|
| 1 | Documento con prefijo `A` | `financial_adjustment` | 3 | `Adjust bad debt` |
| 2 | `StockCode` en `POST`, `DOT`, `C2` | `shipping` | 2.110 | Envíos y transporte |
| 3 | `StockCode` en `AMAZONFEE`, `BANK CHARGES`, `CRUK` | `fee` | 87 | Comisiones |
| 4 | `StockCode` = `D` | `discount` | 77 | |
| 5 | `StockCode` en `M`, `m`, `B` | `financial_adjustment` | 572 | **D8**, ver 3.6. Las 3 líneas `B` ya las recoge la regla 1; `B` se incluye por si apareciera fuera de un documento `A`. |
| 6 | `StockCode` = `S` | `other` | 63 | Muestras. **D8** |
| 7 | `StockCode` empieza por `gift_0001_` | `other` | 34 | Vales regalo. **D8** |
| 8 | Documento con prefijo `C` | `cancellation` | 8.704 | Cancelaciones de producto |
| 9 | Sin prefijo, `UnitPrice = 0` y sin cliente | `inventory_movement` | 2.464 | Notas como `damaged`, `check`, `found`. **D2** |
| 10 | Sin prefijo y `Quantity > 0` | `sale` | 527.795 | Con precio 0 y cliente: advertencia, ver 3.6 |
| 11 | Cualquier otro caso | `other` | — | Con advertencia. No debería haber ninguno; si aparece, hay que revisar las reglas. |

Los códigos `DCGS…` (`DCGSSGIRL`, `DCGS0003`, …) y `PADS` se tratan como productos: tienen descripciones de catálogo. Los recuentos son los del archivo completo y están fijados en `backend/tests/services/imports/test_online_retail_dataset.py`. Ningún registro llega a la regla 11.

### 3.4. Cancelaciones

**Decisión D3.**

- Cada línea de un documento `C` se importa como `cancellation`, con cantidad e importe negativos, **en la fecha de la cancelación**.
- No se intenta emparejarla con la venta original.

Motivo:

- 1.306 cancelaciones no tienen una venta previa en el archivo. Probablemente anulan ventas anteriores a diciembre de 2010.
- Emparejar exigiría una regla que el origen no proporciona.
- Restar en la fecha de cancelación es la convención contable habitual y no cambia el total del periodo completo.

Consecuencias que el panel debe explicar:

- En meses con muchas cancelaciones de ventas anteriores, las ventas netas pueden parecer bajas.
- Los pedidos anulados por error inflan las ventas brutas aunque el neto no cambie. Por ejemplo, el documento `581483` vende 80.995 unidades y `C581484` las cancela 12 minutos después.

Se informará como **información** el número de cancelaciones sin venta previa.

### 3.5. Países

| `Country` en origen | `country_code` | Nota |
|---|---|---|
| `EIRE` | `IE` | Nombre irlandés de Irlanda |
| `RSA` | `ZA` | República de Sudáfrica |
| `USA` | `US` | |
| `Channel Islands` | nulo | Son dos territorios distintos (`JE`, `GG`). Advertencia. |
| `European Community` | nulo | No es un país. Advertencia. |
| `Unspecified` | nulo | Advertencia, como cualquier país sin código |
| Resto (nombres en inglés) | Código ISO correspondiente | Tabla de correspondencia en el código |

`country_label` conserva siempre el valor original. Así se puede filtrar por «Channel Islands» aunque no tenga código ISO.

### 3.6. Casos especiales

- **Decisión D2. Ajustes de inventario.** Hay 1.336 líneas con cantidad negativa, precio 0 y sin cliente, y otras con cantidad positiva y notas como `found`. Se importan como `inventory_movement` en lugar de descartarlas. No afectan a ningún importe y sirven para la vista de calidad de datos.
- **Ventas con precio 0 y cliente** (40 líneas): se importan como `sale` con importe 0 y una advertencia de «posible artículo gratuito o error de precio».
- **Decisión D5. Códigos que solo cambian en mayúsculas.** Hay 112 casos, como `15056BL` y `15056bl`. Se pasa `product_ref` a mayúsculas, con una advertencia informativa del número de códigos afectados.
- **Decisión D8. Códigos de clasificación dudosa:**
  - `M` (`Manual`): 571 líneas, 244 negativas, neto −68.674. Puede ser una corrección de precio o una venta manual. Se clasifica como `financial_adjustment`.
  - `S` (`SAMPLES`): ninguna línea tiene cliente y casi todas son negativas. Se clasifica como `other`.
  - Vales regalo: venderlos no es vender producto, porque el ingreso se produce al canjearlos. Se clasifica como `other`.
- **Decisión D9. Documentos con dos horas** (43 casos, siempre con un minuto de diferencia): cada línea conserva su propia hora. Si alguna métrica necesita una única fecha por documento, se usará la más temprana.
- **Descripciones múltiples por código:** 650 códigos tienen varias. Se guarda la de cada línea. Elegir un nombre para mostrar cada producto, como el más frecuente en mayúsculas, es una decisión de análisis y no de importación.

---

## 4. Perfil de ejemplo: TPV de tienda (ficticio)

Segundo origen para demostrar que el motor es común (`InsightFlow.md` §17). Es la exportación inventada del TPV de una tienda española, elegida para ser lo más distinta posible de Online Retail. La empresa y sus reglas de negocio son **ficticias**: ilustran las opciones del perfil, no son decisiones reales.

- Perfil: `backend/app/services/imports/profiles/tpv_tienda.json`
- Casos de prueba: `backend/sample-data/examples/tpv_tienda_cases.csv` y `backend/tests/services/imports/test_tpv_tienda_cases.py`

| Característica del archivo | Opción del perfil |
|---|---|
| CSV con `;`, codificación Windows y una fila de título antes de la cabecera | `csv_delimiter: ";"`, `encoding: "cp1252"`, `skip_rows: 1` |
| Cabeceras en español (`Ticket`, `Artículo`, `PVP`…) | `columns` |
| Fecha `14/06/2025` y hora `10:37` en columnas separadas, hora de Madrid | `date_format: "%d/%m/%Y"`, columna `transaction_time`, `timezone: "Europe/Madrid"` |
| Importes `1.234,50 €` y vales como `(3,00 €)` | `decimal_separator: ","`, `thousands_separator: "."` |
| PVP con IVA incluido y tipo por línea (21 %, 4 %…), a veces vacío | `tax_mode: "included"`, columna `tax_rate`, `default_tax_rate: "21"` |
| Descuento en euros por línea, todavía no restado | `discount_basis: "line"`, `discount_applied: false` |
| Estados `Completado`, `Pendiente`, `Anulado`, `Devuelto` | `status_values` |
| Devoluciones y anulaciones exportadas con cantidad positiva | Reglas con `statuses` y `force_sign: "negative"` |
| Países en español o con código ISO (`España`, `ES`) | Catálogo común (`use_country_catalog: true`) |
| Identificador de línea propio (`Id línea`) | Columna `external_line_id` (D13) |

Clasificación del perfil, en orden: `Anulado` → `cancellation` en negativo; `Devuelto` → `return` en negativo; código `VALE` → `discount`; `Pendiente` → `other` (un pedido sin cobrar todavía no es una venta); `Completado` con cantidad positiva → `sale`.

Ejemplo de cálculo (fila 3 del archivo): 2 unidades × 12,40 € = 24,80 € − 1,00 € de descuento = 23,80 € con IVA. Sin IVA del 21 %: 23,80 / 1,21 = **19,6694 €** (`amount`); IVA: **4,1306 €** (`tax_amount`).

---

## 5. Ejemplos de entrada y salida

Son datos **inventados** con la forma de Online Retail, guardados como `backend/sample-data/examples/online_retail_cases.csv`. Los casos del perfil del TPV están descritos en la sección 4 y en su archivo de tests. El cliente ficticio es `12345`. Los importes se muestran redondeados.

| # | InvoiceNo | StockCode | Description | Quantity | UnitPrice | CustomerID | Country | Resultado esperado |
|---|---|---|---|---|---|---|---|---|
| 1 | `536365` | `85123A` | `WHITE HANGING HEART ` | 6 | 2.55 | 12345.0 | United Kingdom | `sale`, `amount` 15.30, `customer_ref` `"12345"`, `product_name` sin espacio final, `country_code` `GB` |
| 2 | `C536379` | `85123A` | `WHITE HANGING HEART` | -2 | 2.55 | 12345.0 | United Kingdom | `cancellation`, `amount` −5.10, `status` `cancelled` |
| 3 | `536370` | `POST` | `POSTAGE` | 3 | 18.00 | 12345.0 | France | `shipping`, `amount` 54.00, `country_code` `FR` |
| 4 | `C536380` | `POST` | `POSTAGE` | -1 | 18.00 | 12345.0 | France | `shipping`, `amount` −18.00, `status` `cancelled` |
| 5 | `536400` | `D` | `Discount` | -1 | 27.50 | 12345.0 | United Kingdom | `discount`, `amount` −27.50 |
| 6 | `536410` | `22139` | *(vacío)* | -12 | 0 | *(vacío)* | United Kingdom | `inventory_movement`, `amount` 0, `customer_ref` nulo |
| 7 | `536420` | `22139` | `damaged` | -5 | 0 | *(vacío)* | United Kingdom | `inventory_movement`, `product_name` `damaged` |
| 8 | `A563186` | `B` | `Adjust bad debt` | 1 | -11062.06 | *(vacío)* | United Kingdom | `financial_adjustment`, `amount` −11062.06 |
| 9 | `536430` | `15056bl` | `EDWARDIAN PARASOL BLACK` | 1 | 5.95 | 12345.0 | EIRE | `sale`, `product_ref` `15056BL`, `country_code` `IE`, `country_label` `EIRE` |
| 10 | `536440` | `PADS` | `PADS TO MATCH ALL CUSHIONS` | 1 | 0.001 | 12345.0 | United Kingdom | `sale`, `amount` 0.0010, sin pérdida de precisión |
| 11 | `536450` | `22139` | `RETROSPOT TEA SET` | 1 | 0 | 12345.0 | United Kingdom | `sale`, `amount` 0, advertencia de precio 0 |
| 12 | `536460` | `22139` | `RETROSPOT TEA SET` | 1 | 4.95 | 12345.0 | Channel Islands | `sale`, `country_code` nulo, `country_label` `Channel Islands`, advertencia |
| 13 | `536460` | `22139` | `RETROSPOT TEA SET` | 1 | 4.95 | 12345.0 | Channel Islands | Igual que la 12. Se importa con la advertencia de posible duplicado. |
| 14 | `536470` | `22139` | `RETROSPOT TEA SET` | 1 | 4.95 | 12345.5 | United Kingdom | **Error**: identificador de cliente con decimales |
| 15 | `536480` | `22139` | `RETROSPOT TEA SET` | *(vacío)* | 4.95 | 12345.0 | United Kingdom | **Error**: no se puede calcular el importe |
| 16 | `536490` | `22139` | `RETROSPOT TEA SET` | 2 | 4.95 | 12345.0 | United Kingdom | Fecha vacía: **error** en el campo `transaction_date` |

Además de las columnas de la tabla, cada fila de ejemplo tendrá una `InvoiceDate` válida, salvo la 16. La fila 1 tendrá `2010-12-01 08:26` en Londres, que en UTC es `2010-12-01T08:26:00Z` porque es horario de invierno. La fila 7 tendrá una fecha de verano, para comprobar que la conversión resta una hora.

---

## 6. Decisiones

| ID | Decisión | Regla | Estado |
|---|---|---|---|
| D1 | Qué entra en las ventas netas | Productos, cancelaciones y descuentos; envíos, comisiones y ajustes aparte (§1.3) | Aprobada (2026-12-16) |
| D2 | Ajustes de inventario | Importarlos como `inventory_movement` (§3.6) | Aprobada (2026-12-16) |
| D3 | Cancelaciones | Restar en su fecha, sin emparejar (§3.4) | Aprobada (2026-12-16) |
| D4 | Duplicados exactos | Conservarlos con advertencia; detectar archivos repetidos por SHA-256 (§2.6) | Aprobada (2026-12-16) |
| D5 | `StockCode` en mayúsculas | Sí, con advertencia informativa (§3.6) | Aprobada (2026-12-16) |
| D6 | Moneda y zona horaria de Online Retail | `GBP` y `Europe/London` (§3.1) | Aprobada (2026-12-16) |
| D7 | Precisión numérica | 4 decimales en importes y precios; `Decimal` en Python (§1.1) | Aprobada (2026-12-16) |
| D8 | Clasificación de `M`, `S` y vales regalo | `financial_adjustment`, `other`, `other` (§3.6) | Aprobada (2026-12-16) |
| D9 | Fecha del documento con varias horas | Cada línea conserva la suya; la del documento es la más temprana (§3.6) | Aprobada (2026-12-16) |
| D10 | Impuestos en `amount` | Siempre sin impuestos; si no se pueden quitar, error; si el perfil no sabe si los incluye, se guarda tal cual con aviso (§1.4) | Aprobada (2026-12-16) |
| D11 | Descuentos en `amount` | Después del descuento; `discount_amount` guarda el total de la línea en positivo (§1.4) | Aprobada (2026-12-16) |
| D12 | Estado desconocido | Error: la fila no se importa (§2.8) | Aprobada (2026-12-16) |
| D13 | Identificador de línea repetido | Copia exacta: se descarta; datos distintos: error en todas (§2.6) | Aprobada (2026-12-16) |

Cualquier cambio posterior de estas reglas se registrará como una nueva entrada en `docs/DECISIONS.md`.
