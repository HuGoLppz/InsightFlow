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
