# Registro de decisiones

Cada entrada recoge una decisión que afecta a los resultados o a la arquitectura: qué se decidió, por qué y dónde está el detalle. Las decisiones no se editan después de aprobadas. Si cambian, se añade una nueva entrada que sustituye a la anterior.

Formato: **ID · fecha · estado**, seguido de la decisión y el motivo.

---

## Etapa 0: formato de importación

Detalle completo en `docs/IMPORT_FORMAT.md`. Los datos que las justifican están en `docs/inspection/online_retail.md`.

### D1 · 2026-12-16 · Aprobada: definición de ventas netas

**Decisión:** las ventas netas de producto son `sale` + `cancellation` + `return` + `discount`. Envíos (`shipping`), comisiones (`fee`) y ajustes (`financial_adjustment`) se muestran aparte y no cuentan como ventas.

**Motivo:** las comisiones son un coste, no un ingreso por ventas. En Online Retail, `AMAZONFEE` resta 221.520; incluirlo haría que el indicador dependiera de cómo factura cada plataforma.

### D2 · 2026-12-16 · Aprobada: ajustes de inventario

**Decisión:** las líneas sin prefijo, con precio 0 y sin cliente se importan como `inventory_movement`, sin efecto en importes. No se descartan.

**Motivo:** son 1.336 líneas con cantidad negativa y notas como `damaged` o `check`, más otras con cantidad positiva como `found`. No son ventas, pero muestran la calidad de los datos y descartarlas ocultaría información.

### D3 · 2026-12-16 · Aprobada: cancelaciones

**Decisión:** cada línea de un documento `C` resta en la fecha de la cancelación. No se empareja con la venta original. El número de cancelaciones sin venta previa en el archivo se muestra como información.

**Motivo:** 1.306 cancelaciones no tienen venta previa en el archivo y el origen no indica a qué venta corresponden. Restar en la fecha de cancelación es la convención contable habitual y no cambia el total del periodo completo.

### D4 · 2026-12-16 · Aprobada: duplicados

**Decisión:** las filas idénticas se importan todas, con una advertencia de «posible duplicado» en cada repetición. Importar dos veces el mismo archivo se detecta por su SHA-256. El solapamiento entre archivos distintos queda pendiente hasta que exista un caso real.

**Motivo:** el archivo no tiene identificador de línea y ninguna combinación de columnas es única. Borrar automáticamente podría eliminar ventas legítimas (`InsightFlow.md` §6.7).

### D5 · 2026-12-16 · Aprobada: códigos de producto en mayúsculas

**Decisión:** `product_ref` se pasa a mayúsculas. El resumen informa de cuántos códigos han cambiado.

**Motivo:** 112 códigos solo se diferencian en mayúsculas y minúsculas (`15056BL` / `15056bl`) y representan el mismo producto.

### D6 · 2026-12-16 · Aprobada: moneda y zona horaria de Online Retail

**Decisión:** el perfil de Online Retail usa moneda `GBP` y zona horaria `Europe/London`.

**Motivo:** el archivo no indica ninguna de las dos. La empresa es británica y los vales regalo dicen «£20.00».

### D7 · 2026-12-16 · Aprobada: precisión numérica

**Decisión:** importes y precios con 4 decimales (`NUMERIC(18,4)`) y cantidades con 3 (`NUMERIC(14,3)`). En Python se usa `Decimal` para cualquier importe que se guarde, nunca `float`. Solo se redondea al mostrar.

**Motivo:** hay precios de `0.001`, así que dos decimales no bastan. Las cantidades con decimales permiten negocios que venden por peso o medida.

### D8 · 2026-12-16 · Aprobada: códigos de clasificación dudosa

**Decisión:** `M` / `m` (`Manual`) se clasifica como `financial_adjustment`. Las muestras (`S`) y los vales regalo (`gift_0001_*`) se clasifican como `other`.

**Motivo:** `M` mezcla correcciones y cobros manuales sin producto identificable. Las muestras no tienen cliente. La venta de un vale regalo no es venta de producto, porque el ingreso se produce al canjearlo.

### D9 · 2026-12-16 · Aprobada: documentos con varias horas

**Decisión:** cada línea conserva su propia hora. Si una métrica necesita una sola fecha por documento, se usa la más temprana.

**Motivo:** 43 documentos tienen dos horas separadas por un minuto; parece que se grabaron mientras cambiaba el minuto. Elegir la primera es determinista y no inventa datos.

---

## Etapa 1: soporte para orígenes distintos de Online Retail

Detalle en `docs/IMPORT_FORMAT.md` v1.1, §1.4, §2.6 y §2.8.

### D10 · 2026-12-16 · Aprobada: impuestos en el importe

**Decisión:** el importe canónico (`amount`) es siempre **sin impuestos**. El perfil indica si el origen los incluye (`tax_mode`). Si los incluye, se resta la columna de impuesto o se aplica el tipo impositivo de la línea o del perfil. Si no se puede calcular, la fila da error. Si el perfil no sabe si los incluye (`unknown`, caso de Online Retail), el importe se guarda tal como viene y el resumen lo advierte.

**Motivo:** comparar empresas o periodos exige una única definición de importe. La base imponible es la referencia habitual en análisis de ventas y no depende de los tipos de IVA de cada producto o país.

### D11 · 2026-12-16 · Aprobada: descuentos en el importe

**Decisión:** el importe canónico es **después del descuento**: lo que realmente se cobró. El perfil indica si el descuento ya está restado, y si es por línea o por unidad. `discount_amount` guarda el descuento total de la línea, siempre en positivo. Si el descuento supera el importe, la fila da error.

**Motivo:** las ventas netas (D1) deben reflejar lo cobrado. Guardar el descuento aparte permite analizarlo sin recalcular el importe.

### D12 · 2026-12-16 · Aprobada: estados desconocidos

**Decisión:** si una fila trae un estado que el perfil no traduce, la fila da error y no se importa.

**Motivo:** un estado desconocido podría ser una anulación o una devolución; importarlo como venta sería importar en silencio un dato ambiguo (`InsightFlow.md` §6.2). Añadir el estado al perfil es un cambio pequeño y explícito.

### D13 · 2026-12-16 · Aprobada: identificador de línea repetido

**Decisión:** si el origen trae identificador de línea y dos filas lo comparten: con los mismos datos, se importa la primera y las copias se descartan con una nota; con datos distintos, todas esas filas dan error.

**Motivo:** con un identificador de línea, dos filas iguales son con certeza la misma línea exportada dos veces (`InsightFlow.md` §6.7, opción 1). Si los datos difieren, no hay forma de saber cuál es correcta.

## Decisiones técnicas

### T1 · 2026-12-16 · Catálogo de países con `pycountry`

**Decisión:** los nombres y códigos de países salen de la librería `pycountry`, que mantiene la norma ISO 3166 con traducciones a varios idiomas.

**Motivo:** escribir a mano unos 250 países en inglés y en español sería propenso a errores y habría que mantenerlo. Alternativa sencilla descartada: una tabla propia por perfil, que obliga a repetir el trabajo en cada empresa.

### T2 · 2026-12-16 · Perfiles de importación en JSON

**Decisión:** los perfiles se guardan como JSON validado con Pydantic, no como código Python.

**Motivo:** un perfil es configuración de una empresa, no lógica: debe poder crearse sin programar. En la Etapa 2 se guardará en la base de datos con el mismo formato, y en la Etapa 4 lo generará el asistente de importación.
