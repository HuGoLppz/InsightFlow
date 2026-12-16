# Formato de importación y modelo canónico

**Versión:** 1.0
**Fecha:** 16 de diciembre de 2026
**Estado:** aprobado el 16 de diciembre de 2026. Las decisiones D1–D9 están registradas en `docs/DECISIONS.md`.

Este documento fija el contrato de la Etapa 0 (ver `docs/InsightFlow.md`, secciones 6 y 11):

1. El **modelo canónico**: el formato interno común al que se convierte cualquier archivo de origen.
2. Las **reglas generales** de transformación y validación, válidas para todos los perfiles.
3. El **perfil de importación de Online Retail**: cómo se interpreta ese archivo concreto.
4. Los **ejemplos de entrada y salida** que servirán como pruebas en la Etapa 1.

Los datos que justifican cada regla están en `docs/inspection/online_retail.md`, un informe generado por `backend/scripts/inspect_online_retail.py`.

---

## 1. Modelo canónico

Cada registro representa **una línea** de un documento de venta (pedido, ticket o factura) tal como venía en el archivo de origen. La transformación no agrupa ni elimina líneas.

### 1.1. Campos

| Campo | Tipo propuesto | Nulo | Descripción |
|---|---|---|---|
| `source_row_number` | entero | No | Número de fila en el archivo de origen (la cabecera es la fila 1). Permite rastrear cada registro hasta su origen. |
| `external_line_id` | texto | Sí | Identificador de línea del sistema de origen, si existe. Online Retail no lo tiene. |
| `transaction_date` | fecha y hora con zona (`timestamptz`) | No | Momento de la operación, guardado en UTC. |
| `line_type` | texto (valores de 1.2) | No | Qué representa la línea. Determina en qué métricas entra. |
| `document_id` | texto | Sí | Pedido, ticket o factura. |
| `customer_ref` | texto | Sí | Identificador de cliente en el origen. Siempre texto, nunca número. |
| `product_ref` | texto | Sí | Código de producto o concepto en el origen. |
| `product_name` | texto | Sí | Descripción tal como venía, sin espacios sobrantes. |
| `quantity` | `NUMERIC(14,3)` | Sí | Con signo. Admite decimales para negocios que venden por peso o medida. |
| `unit_price` | `NUMERIC(18,4)` | Sí | Con signo. |
| `amount` | `NUMERIC(18,4)` | No | Importe de la línea con signo: positivo suma, negativo resta. |
| `currency` | texto ISO 4217 | No | Por ejemplo, `GBP` o `EUR`. |
| `country_code` | texto ISO 3166-1 alfa-2 | Sí | País normalizado, por ejemplo `IE`. |
| `country_label` | texto | Sí | País tal como venía en el origen, por ejemplo `EIRE`. |
| `status` | texto | Sí | Estado derivado del origen, por ejemplo `cancelled`. |
| `discount_amount` | `NUMERIC(18,4)` | Sí | Sin uso en Online Retail. |
| `tax_amount` | `NUMERIC(18,4)` | Sí | Sin uso en Online Retail. |

Respecto a `docs/InsightFlow.md` §6.4, este modelo añade `source_row_number`, `external_line_id` y `line_type` y divide `country` en `country_code` y `country_label`. Los campos `company_id` e `import_batch_id` se añadirán en la Etapa 2, al guardar en base de datos.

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
| `other` | No | «Sin clasificar», con aviso |

Motivo: `AMAZONFEE` resta 221.520 en Online Retail. Mezclarlo con las ventas haría que el indicador dependiera de cómo factura cada plataforma.

---

## 2. Reglas generales (todos los perfiles)

### 2.1. Lectura

- Se lee una sola hoja. Si el Excel tiene varias, el usuario elige cuál.
- Las columnas de identificadores (documento, cliente, producto) se leen como texto. Si Excel los guarda como número entero, `17850.0` pasa a `"17850"`. Si un valor tuviera decimales reales, sería un error.
- A todos los textos se les quitan los espacios del principio y del final. En Online Retail, 113.452 descripciones tienen espacios sobrantes.
- Un texto vacío después de quitar espacios se trata como nulo.

### 2.2. Fecha

- Es obligatoria. Si falta o no se puede interpretar, la fila da **error**.
- Si el origen no indica zona horaria, se aplica la del perfil y se guarda en UTC.
- Si la hora cae en un cambio de horario y es ambigua o no existe, la fila da **error**. No se adivina.

### 2.3. Importe

- Si el perfil tiene columna de importe, se usa esa.
- Si no la tiene, se calcula `amount = quantity × unit_price` con `Decimal`.
- Si no hay importe ni las dos columnas para calcularlo, la fila da **error**.

### 2.4. Identificadores ausentes

- No se inventan identificadores de cliente ni de documento (`docs/InsightFlow.md` §6.4).
- Una línea sin `customer_ref` se importa, pero no participa en los análisis por cliente, incluido el RFM.

### 2.5. Moneda

- Es obligatoria. Viene del archivo o, si no, del perfil.
- No se suman importes de monedas distintas.

### 2.6. Duplicados y reimportaciones

**Decisión D4.**

- **Filas idénticas dentro del mismo archivo:** se importan todas y cada una genera una **advertencia** de «posible duplicado». No se borra nada automáticamente (`InsightFlow.md` §6.7). Motivo: en Online Retail ninguna combinación de columnas identifica una línea, ni siquiera documento + producto + cantidad + precio, así que no hay base fiable para decidir que una copia sobra.
- **El mismo archivo importado dos veces:** se detecta por la huella SHA-256 del archivo y se avisa antes de confirmar la importación.
- **Archivos distintos que se solapan,** por ejemplo dos exportaciones mensuales que comparten días: queda pendiente para cuando exista un caso real. Sin identificador de línea, no hay una regla segura.

### 2.7. Niveles de validación

| Nivel | Cuándo | Efecto |
|---|---|---|
| Error | La fila no se puede importar con seguridad: sin fecha, sin importe calculable, número no válido, identificador con decimales reales, hora ambigua. | La fila no se importa. Se informa de la fila y el campo afectados. |
| Advertencia | La fila se importa, pero tiene una limitación: posible duplicado, `line_type = other`, país no reconocido, precio 0 en una venta con cliente. | Se importa y se cuenta en el resumen. |
| Información | Datos agregados: líneas sin cliente, cancelaciones sin venta previa, rango de fechas. | Solo aparece en el resumen. |

El resumen de cada carga muestra filas leídas, importadas, con advertencia, con error y descartadas, y el recuento por `line_type`.

---

## 3. Perfil: Online Retail (UCI)

### 3.1. Datos del origen

| Opción | Valor | Origen del valor |
|---|---|---|
| Formato | `.xlsx`, hoja `Online Retail` | Archivo |
| Moneda | `GBP` | **D6.** El archivo no la indica. Los vales regalo dicen «£20.00» y la empresa es británica. |
| Zona horaria | `Europe/London` | **D6.** Las fechas vienen sin zona. Las ventas van de 6:00 a 20:00, así que ninguna cae en el cambio de hora. |
| Fecha | Valor de fecha nativo de Excel | No hace falta indicar un formato de texto |
| Impuestos | Desconocido | Se documenta como «no se sabe si el precio incluye IVA» y no se usa `tax_amount`. |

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

## 4. Ejemplos de entrada y salida

Son datos **inventados** con la forma de Online Retail. Serán los casos de prueba de la Etapa 1, guardados como `backend/sample-data/examples/online_retail_cases.csv`. El cliente ficticio es `12345`. Los importes se muestran redondeados.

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

## 5. Decisiones pendientes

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

Cualquier cambio posterior de estas reglas se registrará como una nueva entrada en `docs/DECISIONS.md`.
