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

**Decisión:** las filas idénticas se importan todas, con una advertencia de «posible duplicado» en cada repetición. Importar dos veces el mismo archivo se detecta por su SHA-256. El solapamiento entre archivos distintos quedó pendiente; lo resuelve D69.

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

## Etapa 2: persistencia y multiempresa

Resuelven tres cuestiones de `InsightFlow.md` §16 que bloqueaban la Etapa 2.

### D14 · 2026-12-16 · Aprobada: autenticación en el prototipo

**Decisión:** el prototipo no tiene login; se trabaja con un usuario de desarrollo. Pero las tablas `users` y `company_memberships` existen desde el principio, y toda consulta de datos de una empresa pasa por una función que comprueba que el usuario tiene acceso a ella. El login real se añade en la Etapa 6.

**Motivo:** `InsightFlow.md` §5 exige que el aislamiento entre empresas esté en el diseño, no que haya login desde el primer día. Con la comprobación de acceso ya en su sitio, añadir el login después no obliga a reescribir consultas.

### D15 · 2026-12-16 · Aprobada: archivos originales

**Decisión:** cada archivo importado se guarda en una carpeta local fuera de Git, organizada por empresa y carga (`storage/{empresa}/{carga}/`), junto con su huella SHA-256. Se conserva mientras exista la carga; se borra al revertirla o eliminarla.

**Motivo:** permite reprocesar una carga si cambia el perfil y rastrear cualquier resultado hasta su archivo de origen (`InsightFlow.md` §12). Una carpeta local basta para el prototipo; un almacenamiento externo se decidirá al desplegar. *Ampliada el 17/12/2026 (T22):* además de la carpeta local, un bucket compatible con S3, con la misma organización.

### D16 · 2026-12-16 · Aprobada: límites de importación

**Decisión:** como máximo 50 MB y 1.000.000 de filas por archivo.

**Motivo:** Online Retail (23 MB y 541.909 filas) cabe con margen. Un límite explícito evita que un archivo enorme bloquee el servidor. Se revisará si un caso real lo necesita.

### D17 · 2026-12-16 · Aprobada: archivos con filas erróneas

**Decisión:** si un archivo tiene filas con error, se guardan las filas válidas como una carga y las erróneas no. El resumen de la carga dice cuántas filas se leyeron, cuántas se importaron y cuántas tenían errores, y las incidencias se guardarán con la carga (tarea 2.4). Si el archivo no tiene ninguna fila válida, no se crea ninguna carga.

**Motivo:** rechazar un archivo entero por una sola fila errónea obligaría a corregir el archivo de origen antes de poder ver nada, y las filas válidas son correctas por sí mismas. El usuario nunca pierde de vista lo que falta: las filas erróneas constan en la carga. Una carga sin líneas no aportaría nada que revertir ni analizar. La confirmación previa al guardado (`InsightFlow.md` §6.6) llegará con la API, en la Etapa 3.

### D18 · 2026-12-16 · Aprobada: qué se conserva al revertir una carga

**Decisión:** revertir una carga borra sus líneas de venta y su archivo original (D15). La carga se conserva, marcada como revertida y con la fecha, junto con su resumen y sus incidencias. Revertir una carga ya revertida no hace nada, y no se puede revertir una carga de otra empresa.

**Motivo:** `InsightFlow.md` §6.7 pide un historial de importaciones consultable y poder revertir una carga sin afectar a otras. Sin las líneas, la carga deja de contar en los análisis. Con el resumen y las incidencias, el historial sigue explicando qué se importó, qué falló y cuándo se deshizo.

### D19 · 2026-12-16 · Aprobada: permisos por rol

**Decisión:**

| Rol | Consultar | Importar y revertir | Gestionar perfiles |
|---|---|---|---|
| `owner` | Sí | Sí | Sí |
| `admin` | Sí | Sí | Sí |
| `analyst` | Sí | No, por ahora | No |
| `reader` | Sí | No | No |

**Motivo:** sigue los tipos de usuario de `InsightFlow.md` §5. §5 deja abierto que el analista pueda importar («podrá configurarse»). Hasta que haya un caso que lo pida, no importa: concederlo después es cambiar una línea (`ROLE_PERMISSIONS`) o hacerlo configurable por empresa.

**Ampliación (16/12/2026, tarea 3.6):** permiso `manage_company` para cambiar el nombre y la zona horaria de la empresa, solo `owner` y `admin`. Hacía falta para que la zona de D24 fuera editable, y §5 atribuye la gestión de la empresa a esos dos roles.

**Ampliación (20/12/2026):** permiso `manage_members` para ver y gestionar los miembros, solo `owner` (D45).

**Ampliación (20/12/2026, D48):** revertir una carga pasa a ser un permiso aparte, `revert`, de `owner` y `admin`. El analista puede recibir `import` si su empresa lo permite (D47).

## Etapa 3: API de importación y consulta

### D20 · 2026-12-16 · Aprobada: importar en dos pasos, revisar y confirmar

**Decisión:** una importación por la API se procesa y se guarda como carga **pendiente de confirmar**, que no cuenta en ningún análisis. El usuario ve el resumen y las incidencias, y la confirma o la descarta. Solo las cargas confirmadas cuentan en los indicadores.

**Motivo:** `InsightFlow.md` §6.6 pide detectar los problemas «antes de confirmar una carga». Guardar la carga pendiente evita leer el archivo dos veces (una para previsualizar y otra para guardar): con Online Retail serían 26 s más. Alternativa descartada: importar directamente y revertir si el informe no convence, porque los datos dudosos contarían en los indicadores mientras tanto.

### D21 · 2026-12-16 · Aprobada: usuario de desarrollo fijo

**Decisión:** hasta que haya login (Etapa 6, D14), la API actúa siempre como un usuario de desarrollo indicado en `.env`, que crea un script junto con una empresa de prueba. Todos los endpoints obtienen el usuario de una única función; con login, esa función leerá la sesión y los endpoints no cambiarán.

**Motivo:** es lo más sencillo que mantiene el diseño de D14. Alternativa descartada: elegir el usuario con una cabecera de la petición, porque cualquiera podría hacerse pasar por otro.

### D22 · 2026-12-16 · Tomada por el asistente, revisable: creación de empresas

**Decisión:**
- Cualquier usuario puede crear una empresa y queda como su propietario (`owner`).
- El nombre se guarda sin espacios al principio ni al final, y tiene que tener entre 1 y 200 caracteres.
- Dos empresas pueden llamarse igual: se distinguen por su identificador.

**Motivo:** `InsightFlow.md` §5 describe al propietario como quien crea la empresa, pero no limita quién puede crearla. No afecta a ningún resultado de los análisis, así que no se bloqueó la tarea para preguntarlo. Prohibir nombres repetidos obligaría a decidir en qué ámbito (¿por usuario?, ¿global?) y revelaría qué nombres usan otros clientes.

### D23 · 2026-12-16 · Aprobada: reglas del ciclo de vida de una carga

**Decisión:** con la cola de T9 y la revisión de D20, una carga pasa por `queued` → `processing` → `pending_review` → `confirmed` (→ `reverted`), y puede acabar `failed` o `discarded`.
1. **Solo las cargas confirmadas cuentan en los análisis.**
2. **Descartar** una carga borra sus líneas y su archivo, pero la conserva en el historial con su resumen, sus incidencias y, si falló, su motivo (igual que D18 al revertir).
3. **El aviso de archivo repetido (D4)** cuenta las cargas en cola, en proceso, pendientes de revisar y confirmadas. Las fallidas, descartadas y revertidas no.
4. **Si el procesamiento se interrumpe,** la carga se reintenta una vez. Si se interrumpe por segunda vez, queda fallida. Se considera interrumpida si lleva más de 15 minutos procesándose: Online Retail, el archivo más grande probado, tarda unos 42 segundos. *Cambiado el 17/12/2026 (T17):* ahora se considera interrumpida cuando lleva 2 minutos sin latido, tarde lo que tarde el archivo.
5. **Las cargas pendientes de revisar no caducan,** por ahora.

Se pueden descartar las cargas en cola, pendientes de revisar o fallidas. Una confirmada no se descarta: se revierte. Una sin confirmar no se revierte: se descarta.

**Motivo:** propuestas por el asistente y aprobadas por el usuario el 16/12/2026. La regla 2 se amplió al implementarla: conservar el motivo de un fallo al descartar la carga, porque es parte del historial.

### D24 · 2026-12-16 · Aprobada: definiciones de los indicadores del panel general

**Decisión** (`InsightFlow.md` §7.1). Cifras de Online Retail completo entre paréntesis:
1. **Ventas netas:** según D1, ventas + anulaciones + devoluciones + descuentos (9.787.012,66).
2. **Pedidos:** documentos distintos con al menos una línea de venta (19.776, de 25.900 documentos). **No disponible** si alguna venta del periodo no tiene número de documento.
3. **Unidades vendidas:** netas, vendidas menos anuladas y devueltas (5.318.951; las brutas serían 5.590.981). **No disponible** si alguna de esas líneas no tiene cantidad.
4. **Importe medio por pedido:** ventas netas entre pedidos (494,89). No disponible si los pedidos no lo están o son 0.
5. **Evolución:** ventas netas por día, semana (de lunes a domingo) o mes, en la **zona horaria de la empresa**: Europe/Madrid por defecto, editable. Los periodos sin ventas aparecen con 0.
6. **Comparación:** el periodo inmediatamente anterior de la misma duración, solo si los datos confirmados de la empresa empiezan antes de ese periodo o en su primer día (cambiada por D75). Si no, se indica por qué falta.
7. **Monedas:** nunca se suman importes de monedas distintas; los indicadores van por moneda.

Además, cada indicador devuelve su definición (§7.1) y, si no está disponible, el motivo en lugar de un valor.

**Motivo:** propuestas por el asistente y aprobadas por el usuario el 16/12/2026. Siguen §7.1: «no se mostrarán métricas como si fueran fiables cuando falten los campos necesarios».

## Etapa E: escalabilidad

### D25 · 2026-12-16 · Aprobada: cuotas de importación por empresa

**Decisión:**
- Cada empresa tiene como mucho **2 importaciones procesándose a la vez**. Los trabajadores libres atienden a otras empresas, por turnos.
- Cada empresa puede tener como mucho **10 importaciones sin terminar de procesar** (en cola o procesándose). La siguiente subida responde 429 con un mensaje que lo explica; las cargas pendientes de revisar no cuentan.

**Motivo:** que una empresa grande no deje a las demás esperando (`InsightFlow.md` §5). Valores propuestos por el asistente y aprobados por el usuario el 16/12/2026; están en la configuración y se pueden cambiar (`IMPORT_MAX_PROCESSING_PER_COMPANY` e `IMPORT_MAX_UNFINISHED_PER_COMPANY` en `.env`). Implementada en la tarea E6 (T18).

## Etapa 4: dashboard con React

### D26 · 2026-12-17 · Aprobada: variación frente al periodo anterior

**Decisión:** la API devuelve, por moneda, la variación en % de los cuatro indicadores del panel (ventas netas, pedidos, unidades e importe medio) frente al periodo anterior de D24.
- **Fórmula:** (actual − anterior) / anterior × 100.
- **No disponible, con su motivo,** si:
  - el valor anterior es 0 o negativo;
  - el indicador no está disponible en alguno de los dos periodos;
  - la moneda no tiene datos en el periodo anterior.
- **Sin comparación** (D24, regla 6), no hay variaciones.
- **Redondeo:** la API la da sin redondear; se redondea a un decimal solo al mostrarla (como D7).

**Motivo:** propuesta por el asistente y aprobada por el usuario el 17/12/2026. Con un valor anterior negativo (más devoluciones que ventas), el porcentaje cambiaría de signo y engañaría. Calcularla en la API mantiene la regla de que las cifras oficiales salen del backend (`InsightFlow.md` §12).

### D27 · 2026-12-17 · Aprobada: periodo del panel general

**Decisión:**
- **Al abrir el panel:** los 30 días que terminan en el último día con ventas confirmadas de la empresa, frente a los 30 anteriores.
  - Ese día y el primero salen de un endpoint nuevo, en la zona horaria de la empresa.
  - Cuentan las líneas de ventas netas (D1) de cargas confirmadas.
- **Atajos,** contados también hasta el último día con ventas:
  - últimos 30 días;
  - últimos 3 meses y últimos 12 meses: desde el día siguiente al mismo día de 3 o 12 meses antes;
  - todo: del primer al último día con ventas.
- **Periodo a medida:** dos campos de fecha.
- **Sin ventas confirmadas,** el panel no pide indicadores: invita a importar.

**Motivo:** propuesta por el asistente y aprobada por el usuario el 17/12/2026. Los datos pueden ser antiguos (Online Retail termina en diciembre de 2011): un periodo contado desde hoy saldría vacío. Treinta días siempre es un periodo completo; el mes natural de la última venta podría tener solo unos días.

## Etapa 5: RFM y Machine Learning

### D28 · 2026-12-17 · Aprobada: cálculo RFM

**Decisión:**
- **Periodo:** de `date_from` a `date_to`, días en la zona horaria de la empresa, como los indicadores. Solo cuentan las líneas de cargas confirmadas (D23).
- **Por moneda (D24):** cada moneda tiene su RFM y sus quintiles. Un cliente que compra en dos monedas aparece en las dos.
- **Cliente:** el identificador del archivo (`customer_ref`). Las líneas sin cliente no entran; se informa de cuántas son y de sus ventas netas.
- **Las tres medidas de cada cliente,** con las mismas reglas que el panel:
  - **Recencia:** días desde el día de su última línea de venta (`sale`) en el periodo hasta `date_to`. 0 si compró el último día.
  - **Frecuencia:** documentos distintos con al menos una línea de venta, como «Pedidos».
  - **Valor:** sus ventas netas según D1 (ventas, anulaciones, devoluciones y descuentos).
- **Entran** los clientes con al menos una venta en el periodo y valor mayor que 0. Se cuentan aparte, con su motivo:
  - los que no tienen ninguna venta (solo anulaciones, devoluciones o descuentos);
  - los que tienen valor 0 o negativo.
- **Sin frecuencia fiable no hay RFM:** si alguna venta de un cliente identificado no tiene número de documento, el RFM de esa moneda no está disponible y se da el motivo (como «Pedidos» en el panel).
- **Puntuación de 1 a 5 por quintiles, con los empates juntos:** puntuación = 1 + ⌊5 × p / n⌋, donde:
  - n es el número de clientes que entran;
  - p es el número de clientes con un valor estrictamente peor (más días de recencia, menos pedidos o menos valor).

  Así, dos clientes con el mismo valor tienen la misma puntuación, el peor grupo siempre tiene 1 y algún grupo puede quedar más grande o vacío. Ejemplo: si el 35 % de los clientes tiene 1 pedido, todos ellos tienen F = 1, y los de 2 pedidos empiezan en F = 2.

**Motivo:** el usuario eligió cada punto el 17/12/2026. Con las mismas reglas que el panel, las cifras del RFM cuadran con las de los indicadores. Excluir a los clientes sin venta o con valor no positivo evita puntuar como cliente a quien solo devolvió. Contarlos aparte deja ver qué parte de las ventas queda fuera; en Online Retail son 43 clientes, y 1,5 M GBP de ventas netas no tienen cliente. Los empates juntos hacen la puntuación determinista: en Online Retail, 1.506 de 4.363 clientes tienen un solo pedido.

### D29 · 2026-12-17 · Aprobada: cobertura de los identificadores de cliente

**Decisión:**
- **Qué se comprueba:** la cobertura, es decir, qué parte de las ventas netas (D1) del periodo tiene cliente identificado. Se calcula por moneda, con las mismas líneas que el RFM (D28), sobre todas las cargas confirmadas del periodo. Se informa también de qué parte de las líneas tiene cliente, sin consecuencias.
- **Fórmula:** ventas netas con cliente / ventas netas del periodo × 100. Los umbrales se aplican sobre el valor exacto; el porcentaje se muestra con un decimal.
- **Consecuencias:**
  - **por debajo del 50 %:** el RFM de esa moneda no está disponible y se dice por qué;
  - **del 50 % al 80 %, sin llegar al 80 %:** el RFM se calcula con un aviso de cobertura baja;
  - **desde el 80 %:** sin aviso;
  - **ventas netas del periodo 0 o negativas:** la cobertura no se puede medir y el RFM no está disponible.
- **Dónde:** en el resumen del RFM, no en el informe de cada carga.
- **Sin comprobar por ahora:** variantes de un mismo identificador, identificadores genéricos y clientes en varios países.

**Motivo:** el usuario eligió el 17/12/2026 comprobar solo la cobertura, en el RFM y con el umbral del 50 %. `InsightFlow.md` §7.5 pide que el RFM no esté disponible sin identificadores fiables: con menos de la mitad de las ventas identificadas, las puntuaciones describirían a una minoría de la empresa. Comprobarlo en el RFM, y no en cada carga, cubre el periodo entero aunque venga de varias cargas. En Online Retail, en los 12 meses que terminan en la última venta, alrededor del 85 % de las ventas netas tiene cliente.

### D30 · 2026-12-17 · Aprobada: preparación de variables y elección de grupos de K-Means

**Decisión:**
- **Clientes:** los que entran en el RFM (D28 y D29) de un periodo y una moneda. Si el RFM no está disponible, no hay segmentación.
- **Variables:** las tres medidas del RFM, no sus puntuaciones:
  - log(1 + recencia en días);
  - log(frecuencia);
  - log(valor).
  
  El logaritmo es posible porque la frecuencia es al menos 1 y el valor es positivo. Después, cada variable se estandariza con media 0 y desviación típica 1 entre los clientes del periodo, para que las tres pesen lo mismo.
- **Número de grupos:** se evalúan de 2 a 8. Para cada uno se calculan:
  - la inercia, para el método del codo;
  - la silueta media;
  - la estabilidad: el índice de Rand ajustado entre los grupos que salen con semillas distintas.

  El número lo elige el usuario a la vista de esos resultados, y se registra como otra decisión.
- **Reproducibilidad:** semillas fijas y documentadas. Los grupos se numeran por su valor mediano, de menor a mayor, para que el mismo cálculo dé siempre los mismos números.
- **Forma:** de momento, un experimento. Hay un módulo con tests y un script que escribe los resultados en `docs/SEGMENTATION.md`; no hay API ni pantalla.

**Motivo:** el usuario lo eligió el 17/12/2026. Las tres medidas están muy sesgadas: en Online Retail el valor va de céntimos a 278.571 GBP y la mayoría de los clientes tiene 1 o 2 pedidos. Sin logaritmo, unos pocos clientes extremos decidirían los grupos. `InsightFlow.md` §7.5 pide preparar las variables, tratar las escalas, elegir el número de grupos de forma razonada y evaluar los resultados.

### D31 · 2026-12-17 · Aprobada: 4 grupos de K-Means

**Decisión:** la segmentación usa 4 grupos, con la preparación de D30.

**Motivo:** el usuario aceptó la recomendación a la vista de `docs/SEGMENTATION.md` (Online Retail, 12 meses):
- **Estabilidad:** 0,998 con 4 grupos, casi la misma que con 3 (0,995). Con 5 y con 8 grupos el resultado cambia según la semilla.
- **Silueta:** 0,334 con 4 grupos y 0,340 con 3. La de 2 grupos es mejor, 0,431, pero 2 grupos solo separan a los clientes de una compra del resto.
- **Codo:** el de la inercia está entre 3 y 4 grupos.
- **Lo que separan 4 grupos y no 3:** los clientes que compraron hace mucho una sola vez, de los que han comprado hace poco y pocas veces.

Las siluetas son moderadas: los grupos parten un continuo de clientes y no son grupos naturales bien separados. Hay que decirlo así al mostrarlos.

### D32 · 2026-12-17 · Aprobada: pantalla «Clientes» y segmentación al pedirla

**Decisión:**
- **Una pantalla, «Clientes»,** con su enlace en la barra lateral y el mismo selector de periodo que el panel. Abre con los 12 meses que terminan en la última venta (D28). En cada moneda, de arriba abajo:
  1. la cobertura de los identificadores (D29) y sus avisos;
  2. los segmentos (D31), comparados con todos los clientes, con sus limitaciones;
  3. el reparto de las puntuaciones R, F y M (D28);
  4. la lista de clientes por páginas, con sus medidas, sus puntuaciones y su segmento, filtrable por segmento.
- **La segmentación se calcula al pedirla,** con el periodo elegido, y no se guarda. Con Online Retail tarda alrededor de 1 s. Si con más datos se vuelve lenta, se guardará.
- **Sin segmentación con menos de 5 clientes:** con 4 grupos hacen falta al menos 5 (D30). El RFM se sigue mostrando. Desde el 23/12/2026, tampoco si menos de 4 clientes tienen recencia, pedidos o ventas netas distintos: no salen 4 grupos, y antes daba un error.
- **Las limitaciones las escribe el backend** a partir de los datos, igual para la pantalla y para `docs/SEGMENTATION.md`.

**Motivo:** el usuario eligió el 17/12/2026 una sola pantalla con los segmentos primero y el cálculo al pedirla. Calcular al pedirla hace que los segmentos coincidan siempre con el RFM que se ve, sea cual sea el periodo, y no necesita tablas ni trabajos nuevos.

## Etapa 6: endurecimiento y demostración

### D33 · 2026-12-17 · Aprobada: login con usuario y contraseña

**Decisión:**
- **Cuentas:** las crea un script de `backend/`, que también da acceso a una empresa con un rol. No hay registro abierto ni invitaciones, de momento.
- **Sesión:** se cierra tras 8 horas sin usar la aplicación y, en cualquier caso, a los 7 días de iniciarla.
- **Intentos fallidos:** tras 5 fallos seguidos, la cuenta no admite intentos durante 15 minutos. El mensaje de error es el mismo si el email no existe, si la contraseña es incorrecta o si la cuenta está en espera, para no revelar qué cuentas existen.
- **Contraseña:** al menos 12 caracteres desde el 22/12/2026 (D58). Al principio, sin requisitos salvo no estar vacía.
- **Cambiar la contraseña:** desde la barra lateral, pidiendo la actual. Al cambiarla se cierran las demás sesiones del usuario. Desde el 22/12/2026 también hay «He olvidado mi contraseña» (D60); antes solo la restablecía el script.
- **Cerrar sesión:** cierra solo la sesión de este navegador.
- **Sin modo sin login:** sustituye a D21. También en local hay que entrar. El script de desarrollo crea el usuario de desarrollo con la contraseña que se pone en `.env`.

**Motivo:** el usuario lo eligió el 17/12/2026, al empezar la Etapa 6. Crear las cuentas por script evita que, en una demo pública, cualquiera pueda abrirse una cuenta y subir archivos. Quitar el modo sin login evita un camino para saltarse el login que habría que vigilar en cada despliegue.

**Riesgo aceptado entonces, y resuelto con D58:** sin requisitos, una contraseña podía ser muy corta.

## Análisis de productos y geográfico (InsightFlow.md §7.2 y §7.3)

### D34 · 2026-12-17 · Aprobada: ventas netas de cada producto, sin descuentos

**Decisión:**
- **Ventas netas de un producto:** ventas + anulaciones + devoluciones de ese código de producto. Los descuentos (`discount`) no se reparten entre productos: no son de ninguno. Con Online Retail van con el código «D».
- **Unidades de un producto:** las de D24, ventas menos anuladas y devueltas. No disponibles si alguna de esas líneas no tiene cantidad.
- **Lo que queda fuera se dice:** por moneda, el total de descuentos del periodo y las ventas sin código de producto. Así se explica por qué la suma de los productos no coincide con las ventas netas del panel (D1).
- **Alcance del primer corte:**
  - la lista de productos, ordenada por ventas netas o por unidades, por páginas;
  - la evolución de un producto por día, semana o mes;
  - ver la lista de un solo país.

  Siempre por moneda (D24), solo con cargas confirmadas y para un periodo en la zona horaria de la empresa, como el panel.

**Motivo:** el usuario eligió la opción recomendada el 17/12/2026. Repartir un descuento entre los productos de su documento sería inventar una regla. Ponerlo como un «producto» más mezclaría conceptos en la lista.

### D35 · 2026-12-17 · Aprobada: nombre de un producto, la descripción más frecuente

**Decisión:** cada producto se muestra con la descripción que más líneas tiene en lo que se consulta: el periodo, la moneda y, si lo hay, el país. Si empatan, la de la línea más reciente; si aún empatan, la primera por orden alfabético, para que el resultado no cambie entre peticiones. Se indica cuántas descripciones distintas tiene.

**Motivo:** el usuario eligió la opción recomendada el 17/12/2026. En Online Retail, 650 códigos tienen varias descripciones; las raras son erratas o notas como «damaged» (`IMPORT_FORMAT.md`, «Descripciones múltiples por código»). Elegir el nombre es una decisión de análisis, no de importación: se guardan todas.

### D36 · 2026-12-17 · Aprobada: países, por código ISO y si no por el texto original

**Decisión:**
- **Agrupación:** por `country_code` (ISO 3166-1) cuando la línea lo tiene, así que `EIRE` e `Ireland` van juntos como `IE`. Sin código, cada texto original (`country_label`) es su propio grupo, marcado «sin código ISO». Las líneas sin país, en «Sin país».
- **Ventas netas de un país:** las de D1, con descuentos. Un descuento es de un documento, y el documento tiene país. Así la suma de los países coincide con las ventas netas del panel.
- **Por país:** ventas netas, su porcentaje del total de la moneda, pedidos (como «Pedidos» del panel) y clientes identificados con alguna venta.
- **Alcance:** la lista de países de un periodo y la evolución de uno, por moneda.

**Motivo:** el usuario eligió la opción recomendada el 17/12/2026. Online Retail trae «Unspecified», «European Community» y «Channel Islands», sin código ISO. Juntarlos en un «Otros» escondería que son cosas distintas. Contar los descuentos en el país es aplicar D1 tal cual: a diferencia de un producto, un país sí tiene descuentos propios.

### D37 · 2026-12-17 · Aprobada: clientes nuevos y recurrentes

**Decisión:**
- **Quién entra:** los clientes identificados (`customer_ref`) con al menos una venta (`sale`) en el periodo. Por moneda (D24) y solo con cargas confirmadas (D23).
- **Nuevo o recurrente:**
  - **nuevo:** su primera venta en esa moneda, en toda la historia confirmada, cae en el periodo;
  - **recurrente:** ya tenía una venta antes de que empezara el periodo.

  Las fechas son días en la zona horaria de la empresa.
- **Resumen del periodo, para cada grupo:**
  - cuántos clientes y qué porcentaje son;
  - sus ventas netas del periodo (D1, todas sus líneas: también devoluciones y descuentos);
  - su peso sobre las ventas netas de los dos grupos juntos, para que los dos pesos sumen 100 %. Sin peso si esa suma es 0 o negativa.
- **Evolución:** por día, semana o mes. En cada punto, de los clientes con alguna venta en ese día, semana o mes:
  - es **nuevo** quien hizo su primera venta en él;
  - es **recurrente** quien ya había comprado antes de que empezara.

  Las semanas y los meses que el periodo corta por un extremo se cuentan desde su inicio de calendario, como en el panel.
- **Historia anterior:**
  - siempre se dice desde qué día hay ventas confirmadas en esa moneda;
  - si antes del periodo hay menos de 90 días de historia, además se avisa de que muchos recurrentes pueden contar como nuevos.
- **Dónde:** una sección de «Clientes», encima del RFM y con su mismo periodo.
- **Cobertura:** no se bloquea por la cobertura de los identificadores (D29); la sección va en el mismo bloque de la moneda, debajo de la cobertura, que se ve antes.

**Motivo:** el usuario eligió las opciones recomendadas el 17/12/2026. «Primera compra en el periodo» es la definición habitual y no depende de lo largo que sea el periodo; tener más de un pedido ya lo mide la frecuencia del RFM. Nadie sabe qué compró un cliente antes de la primera fecha con datos: en Online Retail los datos empiezan el 01/12/2010, así que, en los primeros meses, casi todos parecen nuevos. Por eso se avisa. Las dos últimas reglas de la evolución (semanas y meses cortados) y la de la cobertura no se preguntaron: son de presentación, se eligieron para que coincidan con el panel y con el RFM, y se pueden cambiar.

## Asistente de importación (InsightFlow.md §6.2)

El usuario eligió las opciones recomendadas el 18/12/2026, antes de empezar el bloque. D38 y D40 se aplican en las tareas 3 y 5 del asistente; D39, desde la tarea 1.

### D38 · 2026-12-18 · Aprobada: el usuario elige explícitamente qué es una devolución

**Decisión:** un perfil creado con el asistente no tiene ninguna regla de clasificación marcada de entrada. El usuario elige cómo indica el origen las devoluciones, sin opción preseleccionada:
- van en negativo (cantidad o importe);
- se marcan con un estado;
- el archivo no tiene devoluciones.

El asistente convierte esa elección en las reglas de clasificación del perfil (`classification_rules`).

**Motivo:** sin reglas, todas las líneas se importan como `other` y no cuentan como ventas (D1). Una opción marcada de entrada se aplicaría aunque el usuario no la mirara, y `InsightFlow.md` §6.5 pide que estas decisiones sean explícitas. Alternativas descartadas: dar por hecho que lo negativo es devolución, y clasificar solo por la columna de estado, que deja fuera los archivos sin ella.

**Completada (18/12/2026, tarea 5):** un pedido «pendiente» no cuenta como venta (D41), y una línea negativa en un archivo «sin devoluciones» es `other` con aviso (D42).

### D39 · 2026-12-18 · Aprobada: columnas sugeridas por su nombre

**Decisión:** al asignar columnas, el asistente propone para cada campo interno la columna cuyo nombre lo indica. El nombre se compara sin mayúsculas, acentos, espacios ni signos con una lista de nombres habituales en español y en inglés (`app/services/imports/suggestions.py`). Cada sugerencia se muestra como tal y el usuario la revisa en la vista previa.

Ante la duda no se sugiere nada:
- si dos columnas encajan con el mismo campo, no se propone ninguna;
- los nombres que pueden ser dos campos no están en la lista. Por ejemplo, «IVA» puede ser el tipo o la cuota, y «Subtotal», el importe antes o después de los descuentos.

**Motivo:** ahorra trabajo en los casos claros sin importar nada en silencio (`InsightFlow.md` §6.2). Con los dos orígenes del proyecto, las sugerencias coinciden exactamente con sus perfiles. Alternativa descartada: que todo empiece vacío, más lento y sin ganar seguridad, porque las sugerencias se revisan igual.

### D40 · 2026-12-18 · Aprobada: un perfil que ya no encaja se corrige

**Decisión:** si las columnas de un perfil guardado ya no están en el archivo (el programa de origen cambió), el asistente ofrece corregir ese mismo perfil: se edita su asignación y se guarda.

**Motivo:** las cargas anteriores no cambian, porque cada una guarda su propia copia del perfil (`profile_snapshot`). Guardar la corrección como perfil nuevo iría acumulando perfiles casi iguales del mismo origen.

### D41 · 2026-12-18 · Aprobada: un pedido pendiente no cuenta como venta

**Decisión:** en un perfil creado con el asistente, si el archivo tiene columna de estado, las líneas con estado «pendiente» se importan como `other`, con su advertencia. La regla va antes que la de venta.

**Motivo:** un pedido pendiente aún no está cobrado ni entregado; contarlo inflaría las ventas con pedidos que pueden no llegar a hacerse. Es el mismo criterio que la plantilla del TPV de ejemplo.

### D42 · 2026-12-18 · Aprobada: una línea negativa en un archivo «sin devoluciones» es `other`, con aviso

**Decisión:** si el usuario ha dicho que el archivo no tiene devoluciones (D38) y aparece una línea con importe negativo, se importa como `other` con una advertencia que lo explica. No es un error: la fila se importa y la carga se puede confirmar.

**Motivo:** la línea no es una venta, y no se adivina si es una devolución, un ajuste o un error del origen. Como advertencia queda a la vista en la revisión sin bloquear el resto del archivo; si aparecen muchas, el usuario sabe que debe corregir el perfil.

**Cómo quedan las reglas de un perfil nuevo** (`frontend/src/features/imports/newProfile.ts`; el motor aplica la primera que encaja):
1. con columna de estado: «anulado» → `cancellation`, con el signo en negativo; «pendiente» → `other` (D41);
2. según D38: devoluciones en negativo → importe negativo es `return`; por estado → «devuelto» o «reembolsado» es `return`, con el signo en negativo; sin devoluciones → importe negativo es `other` (D42);
3. venta: importe positivo y, con columna de estado, «completado».

Lo que no encaja en ninguna se importa como `other` con una advertencia, como hasta ahora.

### D43 · 2026-12-19 · Aprobada: una cobertura de clientes por encima del 100 % se deja, con una nota

**Decisión:** la fórmula de D29 no cambia. Cuando las ventas netas sin cliente son negativas (más anulaciones, devoluciones o descuentos que ventas sin cliente), la cobertura pasa del 100 %: lo vendido a clientes identificados supera las ventas netas del periodo. Se muestra tal cual y, debajo, una nota que lo explica. La nota la da la API (`coverage_note`), como el aviso de cobertura baja.

**Motivo:** el usuario eligió el 19/12/2026 dejarla con una nota. Con el archivo del TPV sale el 102,6 %: la única línea sin cliente es una anulación de −30,74 EUR. La cifra es correcta según D29 y describe bien los datos; lo que confundía era que no se explicara.

**Alternativa descartada:** calcular la cobertura sobre las ventas sin restar anulaciones. Cambiaría D29 y dejaría de usar la definición de ventas netas (D1) del resto de la aplicación.

## Gestión de miembros (`InsightFlow.md` §5)

### D44 · 2026-12-20 · Aprobada: las personas nuevas entran con un enlace de invitación

**Decisión:**
- El propietario invita con un email y un rol. La aplicación genera un enlace de un solo uso que caduca a los 7 días y se lo enseña una sola vez; el propietario lo entrega por su cuenta. La aplicación no envía correos.
- Quien abre el enlace sin cuenta pone su nombre y elige su contraseña. Quien ya tiene cuenta con ese email entra con su contraseña para aceptar. Al invitar, la aplicación no dice si el email tiene cuenta, y nadie entra en una empresa sin aceptarlo.
- **Límite conocido:** sin correo, la aplicación no puede comprobar que quien abre el enlace es el dueño del email. Quien tenga el enlace puede aceptarlo y, al intentar crear la cuenta, sabe si el email ya tiene una, como en cualquier registro. Por eso el enlace es de un solo uso, caduca y se puede revocar.
- El enlace va en el cuerpo de las peticiones de la API, nunca en su ruta, para que no quede en los registros.
- **En el navegador** (tarea 4), el token va detrás de «#»: `/invitacion#token`. Esa parte de la dirección no se envía a ningún servidor, tampoco al que sirve el frontend, ni viaja en la cabecera `Referer`. La página para aceptar es la única de la aplicación que no pide sesión.
- Del enlace solo se guarda el SHA-256, como de las sesiones (T33). El propietario ve las invitaciones pendientes y puede revocarlas.
- Sigue sin haber registro abierto (D33): una cuenta nueva solo nace de una invitación o del script `users.py`.

**Motivo:** el usuario eligió la opción recomendada el 20/12/2026. Es la única de las tres en la que el propietario añade a alguien nuevo sin conocer nunca su contraseña.

**Alternativas descartadas:** una contraseña temporal que el propietario ve y entrega (la conoce hasta que se cambia), y añadir solo cuentas que ya existen (las nuevas seguirían dependiendo del script).

### D45 · 2026-12-20 · Aprobada: solo el propietario gestiona los miembros

**Decisión:** solo `owner` ve la lista de miembros, invita, cambia roles y quita a alguien (permiso `manage_members`, ampliación de D19). `admin` sigue importando, gestionando perfiles y cambiando los datos de la empresa, pero no las personas. Cualquier miembro puede salir de la empresa por su cuenta.

**Motivo:** el usuario eligió la opción recomendada el 20/12/2026. Es lo que dice `InsightFlow.md` §5: el propietario «administra el espacio de trabajo, sus miembros y la configuración».

**Alternativa descartada:** que el administrador también gestione miembros, sin tocar a los propietarios.

### D46 · 2026-12-20 · Aprobada: varios propietarios, nunca ninguno

**Decisión:**
- Una empresa puede tener varios propietarios. El propietario puede nombrar a otros.
- No se puede quitar ni cambiar el rol del último propietario, y él no puede salir de la empresa: la API responde 409 y explica que antes hay que hacer propietario a otra persona.
- Quitar a alguien de una empresa no borra su cuenta. Pierde el acceso en su siguiente petición, porque cada petición comprueba la pertenencia (D14).
- Los cambios de miembros de una empresa van de uno en uno: cada uno bloquea antes la fila de la empresa. Si no, dos propietarios que se quitan el rol el uno al otro a la vez verían cada uno que queda otro, y la empresa se quedaría sin ninguno.

**Motivo:** el usuario eligió la opción recomendada el 20/12/2026. Una empresa sin propietario no tendría a nadie que pudiera gestionar sus miembros.

**Alternativa descartada:** exactamente un propietario, con traspaso explícito de la propiedad.

## Los analistas pueden importar (`InsightFlow.md` §5)

§5 dice del analista que «la posibilidad de importar datos podrá configurarse». D19 lo dejó para cuando hiciera falta.

### D47 · 2026-12-20 · Aprobada: que los analistas importen es un ajuste de cada empresa

**Decisión:** la empresa tiene un ajuste, «Los analistas pueden importar» (`companies.analysts_can_import`), que vale para todos sus analistas a la vez. Una empresa nueva, y las que ya existían, empiezan con el ajuste desactivado: nada cambia hasta que el propietario lo activa.

**Motivo:** el usuario eligió la opción recomendada el 20/12/2026. Así el rol sigue diciendo por sí solo qué puede hacer cada persona en la empresa, y el ajuste se revisa de un vistazo.

**Alternativa descartada:** marcarlo en cada analista por separado.

### D48 · 2026-12-20 · Aprobada: el analista importa con los perfiles que ya hay

**Decisión:**
- Con el ajuste activado, el analista sube un archivo, revisa la carga y la confirma o la descarta, con los perfiles que ya tiene la empresa.
- No revierte cargas confirmadas ni crea o corrige perfiles. Eso cambia datos que ya cuentan en los análisis, o cómo se leen los archivos, y sigue en manos del propietario y del administrador.
- Para ello, el permiso `import` de D19 se separa en dos: `import` (importar, confirmar y descartar) y `revert` (revertir una carga confirmada). Con el ajuste, el analista recibe solo `import`.

**Motivo:** el usuario eligió la opción recomendada el 20/12/2026.

**Alternativas descartadas:** darle lo mismo que al administrador (también revertir y gestionar perfiles), e importar y revertir sin perfiles.

### D49 · 2026-12-20 · Aprobada: solo el propietario cambia el ajuste

**Decisión:** solo `owner` activa o desactiva que los analistas importen (`PATCH /companies/{id}` con `analysts_can_import`; usa el permiso `manage_members`). El administrador sigue cambiando el nombre y la zona horaria, pero no esto. Si una petición pide las dos cosas y no puede hacerlas todas, no cambia nada. En la aplicación, el ajuste está en «Miembros».

**Motivo:** el usuario eligió la opción recomendada el 20/12/2026. Es una decisión sobre lo que pueden hacer las personas de la empresa, como gestionar los miembros (D45).

**Alternativa descartada:** que también lo cambie el administrador, en una pantalla nueva de ajustes de la empresa.

## Distribución y orden de los clientes (InsightFlow.md §7.4)

### D50 · 2026-12-21 · Aprobada: distribución del valor por décimas partes

**Decisión:**
- **Clientes:** los que entran en el RFM (D28 y D29), con el mismo periodo y por moneda. Si el RFM no está disponible, la distribución tampoco, con el mismo motivo.
- **Reparto:** ordenados de más a menos ventas netas y partidos en 10 grupos con el mismo número de clientes. Si no es múltiplo de 10, los primeros grupos tienen uno más.
- **De cada grupo:** cuántos clientes tiene, su rango de ventas netas, cuánto suman, su % de las ventas netas de estos clientes y el % acumulado desde el primer grupo.
- **Empates:** se ordenan por identificador, así que dos clientes con el mismo importe pueden caer en grupos vecinos. A diferencia de las puntuaciones (D28), aquí los grupos tienen que ser iguales para poder comparar su parte.
- **Con menos de 10 clientes no hay décimas partes:** se dice el motivo. La distribución de la actividad sí se muestra.

**Motivo:** el usuario eligió la opción recomendada el 21/12/2026. Muestra cuánto dependen las ventas de unos pocos clientes y sirve para cualquier empresa o moneda. El mínimo de 10 clientes, los empates y el reparto del resto los concretó el asistente al implementarlo.

**Alternativa descartada:** tramos fijos de importe (0–100, 100–250…), que encajan mal según la empresa y la moneda.

### D51 · 2026-12-21 · Aprobada: distribución de la actividad por pedidos y última compra

**Decisión:** los mismos clientes de D50, repartidos en tramos fijos:
- **por pedidos** (la frecuencia de D28): 1, 2, 3, 4–5, 6–10, 11–20 y más de 20;
- **por días desde la última compra** (la recencia de D28): 0–30, 31–60, 61–90, 91–180, 181–365 y más de 365.

De cada tramo: clientes, su % de los clientes, sus ventas netas y su % de las ventas netas de estos clientes. Los tramos sin clientes se muestran a 0.

**Motivo:** el usuario eligió la opción recomendada el 21/12/2026. Pedidos y días significan lo mismo en cualquier empresa, así que los tramos fijos sirven y se leen mejor que los quintiles.

### D52 · 2026-12-21 · Aprobada: la lista de clientes abre por ventas netas

**Decisión:** la lista de «Clientes» se ordena por ventas netas (de más a menos, por defecto), pedidos (de más a menos), última compra (la más reciente primero) o identificador. Los empates van por identificador.

**Motivo:** el usuario eligió la opción recomendada el 21/12/2026: responde a «clientes con mayor importe acumulado» (§7.4). Antes solo salían por identificador (D32).

## Ajustes de la empresa (InsightFlow.md §5)

### D53 · 2026-12-21 · Tomada por el asistente, revisable: pantalla «Ajustes»

**Decisión:** el nombre y la zona horaria se cambian en una pantalla propia, «Ajustes», que solo ven quienes tienen el permiso `manage_company` (propietario y administrador, D19). «Los analistas pueden importar» sigue en «Miembros» (D49). Cambiar la zona no pide confirmación, porque se puede volver atrás sin perder nada: la pantalla explica su efecto.

**Motivo:** el usuario pidió la pantalla el 21/12/2026. No cambia ninguna regla: el permiso y el efecto de la zona (D24) ya estaban decididos y en la API. No se puso en «Miembros» porque el administrador no gestiona miembros (D45).

### D54 · 2026-12-21 · Elegida por el usuario: comparar de 2 a 5 productos

**Decisión:** en la lista de «Productos» se marcan de 2 a 5 productos. Sus ventas netas salen como líneas en un mismo gráfico, con una tabla de unidades, ventas netas y peso de cada uno en las ventas de todos los productos. Con las categorías (D55) se hace igual. Cada moneda se compara por separado.

**Motivo:** con más de 5 líneas el gráfico cuesta de leer. Alternativas descartadas: comparar siempre los 5 primeros, que no deja elegir, y comparar solo 2.

### D55 · 2026-12-21 · Elegida por el usuario: la categoría es la de cada línea

**Decisión:** el modelo canónico gana `product_category`, opcional. Cada venta cuenta en la categoría con la que vino en su línea, aunque el mismo producto traiga otra en otras líneas. Las líneas de producto sin categoría van a «Sin categoría». Como en los productos (D34), los descuentos quedan fuera.

**Textos (también para D56):** dos textos que solo cambian en mayúsculas o en espacios sobrantes son el mismo grupo, que se muestra con su forma más frecuente. Las tildes sí distinguen. En la base de datos se guarda siempre el texto del origen.

**Motivo:** no se inventa nada y, si un producto cambia de categoría, el pasado se queda como estaba. Alternativas descartadas: la categoría más frecuente del producto, que mueve ventas y cambia según el periodo; y agrupar el texto tal como viene, que parte un grupo en dos por una mayúscula.

### D56 · 2026-12-21 · Elegida por el usuario: la región va dentro de su país

**Decisión:** el modelo canónico gana `region`, opcional: provincia, comunidad, estado… Se agrupa por país y región: «Córdoba» de España y «Córdoba» de Argentina son distintas. Las líneas sin región van a «Sin región» de su país. Como en los países (D36), entran todas las líneas de las ventas netas, así que la suma coincide con la del panel.

**Motivo:** agrupar solo por el nombre mezclaría lugares distintos.

### D57 · 2026-12-21 · Tomada por el asistente, revisable: cambiar las columnas de un perfil que encaja

**Decisión:** quien gestiona perfiles puede abrir también uno que encaja («Cambiar sus columnas»), con el mismo editor de D40.

**Motivo:** D40 solo permitía corregir los que no encajan. Sin esto, un perfil ya creado no podría leer nunca la categoría o la región (D55 y D56) y habría que crear otro casi igual. Como en D40, las cargas anteriores no cambian: para que la traigan, hay que revertirlas y volver a importar el archivo.

## Cuentas, correo, borrados y copias (InsightFlow.md §13)

El usuario eligió las opciones recomendadas de D58, D59, D61, D63, D64 y D65 el 22/12/2026. D60 y D62 las tomó el asistente y se pueden revisar.

### D58 · 2026-12-22 · Aprobada: contraseñas de al menos 12 caracteres

**Decisión:** toda contraseña nueva tiene al menos 12 caracteres, sin exigir mayúsculas, números ni símbolos. Vale al crear la cuenta con una invitación, al cambiarla, al restablecerla y en los scripts. Las que ya existen siguen sirviendo hasta que se cambien. Sustituye el «sin requisitos» de D33.

**Motivo:** aquí la contraseña es la única protección, sin segundo factor, y la longitud protege más que los símbolos obligatorios. Alternativas: 8, justa sin segundo factor; 15, que casi obliga a usar un gestor.

### D59 · 2026-12-22 · Aprobada: la invitación se envía por correo, y el enlace se sigue viendo

**Decisión:** al invitar se envía el correo con el enlace y, además, se enseña una vez en pantalla, como en D44. La pantalla dice si el correo ha salido, si ha fallado o si la instalación no envía correos; en los dos últimos casos lo entrega el propietario.

**Cómo se envía** (elegido por el asistente, revisable): por cualquier servidor SMTP (`SMTP_*` y `MAIL_FROM` en `.env`). Con `MAIL_DIR`, cada correo se escribe en un archivo, para desarrollo y pruebas. Los enlaces usan `APP_URL`, nunca la cabecera `Host` de la petición, que puede falsear quien la envía.

**Motivo:** un correo puede no llegar, y así la invitación no se pierde. Alternativa descartada: solo el correo, que demuestra que el email es de quien acepta, pero deja la invitación bloqueada si no llega.

### D60 · 2026-12-22 · Tomada por el asistente, revisable: enlace para elegir otra contraseña

**Decisión:** «He olvidado mi contraseña» envía un enlace de un solo uso que caduca en 1 hora. La respuesta es la misma exista o no la cuenta, y el correo se prepara después de responder, para que tampoco lo revele el tiempo. Entre dos peticiones para la misma cuenta pasan 2 minutos. Al usarlo se cierran todas las sesiones de la cuenta. Solo se guarda el SHA-256 del enlace, y el token va tras «#». Sin correo configurado, la API responde 503 y la pantalla lo dice.

**Motivo:** son las precauciones habituales, y las mismas que ya tienen las invitaciones (D44).

### D61 · 2026-12-22 · Aprobada: borrar una empresa, con 7 días para recuperarla

**Decisión:** la borra un propietario, con su contraseña y escribiendo el nombre exacto. Se cierra para todos al momento. Durante 7 días, cualquier propietario puede recuperarla desde «Elige una empresa»; después, el trabajador borra ventas, archivos, perfiles, invitaciones y miembros, y no se puede recuperar desde la aplicación. Las cuentas de sus miembros no se tocan.

**Alternativas:** 30 días de margen, que conserva más tiempo los datos de clientes; o borrarla al momento, sin arreglo si fue un error.

### D62 · 2026-12-22 · Tomada por el asistente, revisable: borrar la propia cuenta

**Decisión:** cada persona borra su cuenta con su contraseña, al momento y sin margen. Si es la única propietaria de una empresa, antes tiene que nombrar a otra o borrar la empresa (D46); una empresa que ya se está borrando no la retiene. Las cargas que hizo se quedan en la empresa, sin su nombre.

**Consecuencia:** si el único propietario de una empresa que se está borrando borra también su cuenta, nadie puede ya recuperarla.

### D63 · 2026-12-22 · Aprobada: borrar o archivar perfiles de importación

**Decisión:** en «Ajustes», un perfil que ninguna carga usó se borra; uno usado se archiva. Archivado, no se ofrece al importar, las cargas que lo usaron lo conservan y se puede recuperar. Su nombre sigue ocupado. Lo hacen el propietario y los administradores.

**Alternativas descartadas:** solo archivar, que acumula los creados por error; borrar siempre, que rompe el vínculo de las cargas con su perfil.

### D64 · 2026-12-22 · Aprobada: qué manda en las reglas avanzadas del asistente

**Decisión:** si el pedido está pendiente o anulado, manda el estado. En los demás casos manda la referencia: un envío devuelto sigue siendo envío, en negativo, y no resta de las ventas de productos. Después van las devoluciones y las ventas. El usuario indica referencias o prefijos («ENV*») de envíos, comisiones, descuentos, ajustes y otras; prefijos de pedido que significan anulado, pendiente o devuelto; países escritos de otra forma; y qué campos comparar para avisar de posibles duplicados.

**Detalles del asistente, revisables:**
- El negativo solo se fuerza en los envíos devueltos por su estado. Comisiones, descuentos y ajustes conservan el signo del archivo, porque no se puede saber cuál es el correcto.
- Si la línea trae estado en su columna, vale ese y no el del prefijo.
- Entre dos prefijos que encajan, vale el más largo.

**Alternativas descartadas:** que mande siempre la referencia, que contaría envíos de pedidos anulados; o siempre el estado, que restaría un envío devuelto de las ventas de productos.

### D65 · 2026-12-22 · Aprobada: 7 copias de seguridad diarias y 4 semanales

**Decisión:** se conserva la última copia de cada uno de los 7 últimos días y de cada una de las 4 últimas semanas, contando la actual. Incluyen la base de datos y los archivos originales. Lo que se borra en la aplicación sigue en las copias hasta que caducan, como mucho unas 4 semanas.

**Cómo** (elegido por el asistente, revisable): `backend/scripts/backup.py`. Cuenta el tiempo y no el número de copias, para que lo borrado caduque aunque un día falte la copia. Los originales se guardan una sola vez para todas, porque no cambian nunca. Restaurar solo escribe en una base de datos vacía. No se ejecuta solo: hay que programarlo.

**Alternativas:** solo 7 diarias, sin arreglo para un problema descubierto tarde; añadir 12 mensuales, que conserva un año los datos borrados.

### D66 · 2026-12-22 · Tomada por el asistente, revisable: la cuenta compartida de una demo solo consulta

**Decisión:** `SHARED_ACCOUNT_EMAIL` indica la cuenta cuya contraseña se publica con la demo. Con ella se puede consultar y cerrar la sesión, y nada más, aunque su rol permita otra cosa: ni cambiar la contraseña, ni borrar la cuenta, ni salir de la empresa, ni crear otra, ni importar. La API responde 403 y la pantalla no enseña esos botones. Además, los fallos de contraseña no la hacen esperar (D33) y no se le envían enlaces para restablecerla (D60). El límite por dirección IP (T40) sigue valiendo.

**Motivo:** con una contraseña pública, cualquiera podría dejar fuera a los demás: cambiándola, borrando la cuenta o fallando 5 veces cada 15 minutos. Tampoco conviene que un visitante suba archivos que verán los siguientes. El freno está en `get_current_user`, por donde pasa todo lo que pide sesión: cubre también los endpoints futuros.

**Alternativas descartadas:** dejar que los visitantes importen y restaurar los datos cada noche; y una columna en `users`, que pide una migración para algo que solo usa la demo.

**Al publicarla:** la cuenta debe ser, además, lectora (`reader`). Con otro rol, la pantalla enseñaría botones que responden 403.

### D67 · 2026-12-22 · Elegida por el usuario: filtro por país y región en el panel, «Clientes» y «Productos»

**Decisión:** las tres pantallas tienen un selector de país y, si el país elegido tiene regiones, otro de región (`InsightFlow.md` §7.3). Todo se recalcula solo con las ventas de ese lugar:
- **Clientes:** el RFM, los segmentos, la distribución y la lista usan las compras hechas allí. Quien compra en dos países puede tener segmentos distintos según el filtro. La pantalla lo dice.
- **Nuevos y recurrentes:** es nuevo quien compra por primera vez en ese lugar, aunque ya fuera cliente en otro. El aviso de poca historia mira la historia de toda la empresa.

**Motivo:** así las cifras coinciden con las de «Países». Alternativas descartadas: contar todas las compras de los clientes de ese lugar, que no cuadra con «Países», y filtrar solo por país.

**Detalles del asistente, revisables:** el lugar va en la dirección (`?pais=ES&region=label:madrid`). «De dónde salen los datos», en el panel, no se filtra.

### D68 · 2026-12-22 · Elegida por el usuario: cada resultado de un análisis se guarda

**Decisión:** la primera consulta de un análisis se calcula y se guarda; las siguientes iguales (misma pantalla, periodo, moneda, lugar y orden) usan lo guardado. Se descarta al confirmar o revertir una carga y al cambiar la zona horaria. Vale para cualquier periodo y filtro.

**Alternativas descartadas:** guardar solo los segmentos, lo más lento; y calcular al confirmar, que solo sirve para el periodo con el que se abre cada pantalla.

**Cómo** (elegido por el asistente, revisable): tabla `analysis_results`, con la seguridad por empresa de las demás. Cada resultado lleva una huella de las cargas confirmadas, la zona horaria y el código que lo calcula: si algo cambia, no se usa, aunque se olvidara borrarlo. Como mucho 500 por empresa. No entran en las copias de seguridad. El panel sin filtro no se guarda: ya usa totales precalculados.

### D69 · 2026-12-22 · Elegida por el usuario: avisar de las líneas que ya están en otra carga

*Cambiada por D137: ahora se pueden quitar.*

**Decisión:** al revisar una carga, se avisa de cuántas de sus líneas ya están en otra confirmada, en cuál y qué días. No se omite ni se borra ninguna: el usuario confirma o descarta. Completa D4.

**Cuándo es la misma línea:** coinciden la fecha y hora, el pedido, el producto, el cliente, la cantidad, el importe y la moneda; un dato que falta en las dos también coincide. Con identificadores de línea distintos, son líneas distintas.

**Motivo:** sin identificador de línea no hay una regla segura (dos ventas idénticas pueden ser reales). Alternativas descartadas: un botón para omitirlas, que podría perder ventas, e impedir confirmar.

**Detalles del asistente, revisables:** se comprueba al abrir la revisión y no al procesar, porque entre medias se puede confirmar o revertir otra carga. Mientras se comprueba no se puede confirmar; si la comprobación falla, se dice y se puede confirmar. Con 541.909 líneas repetidas, 2,6 s.

### D70 · 2026-12-22 · Elegida por el usuario: cambiar las opciones avanzadas de un perfil ya creado

**Decisión:** «Corregir el perfil» y «Cambiar sus columnas» incluyen las opciones avanzadas de D64. Si las reglas del perfil son las que escribe el asistente, se edita todo. Si no (las plantillas de Online Retail y del TPV, o un perfil escrito a mano), se cambian prefijos, países y duplicados, y las referencias se ven pero no se tocan. Amplía D40.

**Motivo:** rehacer las reglas de un perfil ajeno cambiaría cómo se clasifican sus próximas cargas. Las ya hechas no cambian nunca: guardan su copia.

**Detalles del asistente, revisables:** un perfil es «del asistente» si, al rehacer sus reglas con lo que se lee de él, salen exactamente iguales. Solo se guarda lo que se cambia. Si se añade un prefijo a un perfil ajeno y sus reglas no miran ese estado, la pantalla avisa de que no cambiaría nada.

### D71 · 2026-12-22 · Elegida por el usuario: copia diaria a las 14:00 y correo preparado

**Decisión:**
- **Copias:** una tarea del Programador de tareas de Windows las hace cada día a las 14:00; si el equipo está apagado, al encenderlo. `backend/scripts/schedule_backup.ps1` la crea, la cambia o la quita, y cada resultado queda en `backups/registro.log`.
- **Correo:** no se configura ningún proveedor todavía. `backend/scripts/send_test_mail.py` envía un correo de prueba y dice qué revisar si falla.

La guía de las dos cosas es `MAIL_AND_BACKUPS.md`.

**Límites conocidos:** el equipo solo tiene un disco, así que la copia no protege si falla. La tarea necesita Docker en marcha y la sesión del usuario iniciada, para no guardar su contraseña de Windows.

### D72 · 2026-12-22 · Elegida por el usuario: los lectores no exportan

**Decisión:** las tablas de productos, categorías, países, regiones y clientes se descargan en Excel o CSV. Pueden hacerlo el propietario, los administradores y los analistas; los lectores solo ven los datos en pantalla. Es un permiso nuevo, `export`, y amplía D19.

**Motivo:** la tabla de clientes lleva sus identificadores, y un archivo descargado ya no se controla. Alternativas descartadas: que exporten todos, o solo el propietario y los administradores.

**Detalles del asistente, revisables:**
- El archivo lleva todas las filas del filtro puesto, en el orden de la pantalla, con los importes sin redondear. Uno por moneda.
- El CSV va con «;», coma decimal y BOM, para que Excel en español lo abra bien. Aun así, Excel quita los ceros de delante de un código («00123») al abrir un CSV; en el de Excel se conservan.
- El de Excel tiene una segunda hoja, «Información», con la empresa, el periodo, el lugar y cómo se calcula cada cifra. El CSV solo lleva la tabla, para poder leerlo con otros programas; el periodo y el lugar van en su nombre.
- Un texto que empieza por `=`, `+`, `-` o `@` se guarda como texto, para que Excel no lo ejecute como fórmula. En el CSV lleva delante un apóstrofo.

### D73 · 2026-12-22 · Elegida por el usuario: la ficha de cliente se abre con toda su historia

**Decisión:** al pulsar un cliente de la lista se abre su ficha con toda su historia, y se puede acotar a un periodo. El segmento es el del periodo elegido en «Clientes», y la ficha dice cuál es.

**Motivo:** así se ve al cliente completo. Alternativa descartada: abrirla con el periodo de «Clientes», que no enseñaría lo anterior.

**Detalles del asistente, revisables:**
- Las cifras siguen las reglas que ya había: ventas netas (D1), pedidos y unidades (D24), última compra (D28) y productos sin descuentos (D34). Con el mismo periodo coinciden con la fila del cliente en la lista.
- El filtro por lugar de «Clientes» se mantiene en la ficha, y se aplica también al segmento (D67).
- La tabla de documentos incluye las anulaciones, las devoluciones y los descuentos, para que sume las ventas netas. Solo se llaman pedidos los que tienen alguna venta. Las líneas sin número de documento van juntas, en la última fila.
- Una moneda a la vez (D24).

### D74 · 2026-12-22 · Elegida por el usuario: comparar con el mismo periodo del año anterior

**Decisión:** el panel se abre comparando con el periodo anterior (D24, D26), y se puede cambiar a «Mismo periodo del año anterior». La elección va en la dirección de la página (`comparar=anual`).
- **Fechas:** las mismas, un año antes; el 29 de febrero pasa al 28.
- **Sin comparación:** como en D24, si los datos no cubren entero el otro periodo no hay comparación, y se dice por qué.

**Motivo:** quita el efecto de la temporada, pero con menos de un año de historia no se puede calcular; por eso no es la que se abre.

**Detalles del asistente, revisables:** la variación se calcula como en D26, y sus motivos nombran el periodo elegido. Se comparan fechas, no días de la semana: un mismo mes puede tener un sábado más o menos. En un año bisiesto, del 1 al 28 de febrero se compara con las mismas fechas, sin añadir el 29.

### D75 · 2026-12-22 · Aprobada: también hay comparación si los datos empiezan el primer día del otro periodo

**Decisión:** cambia la regla 6 de D24, que pedía que los datos empezaran antes. Ahora basta con que empiecen en el primer día del periodo con el que se compara, en la zona horaria de la empresa y a cualquier hora. Vale para el periodo anterior y para el mismo del año anterior (D74).

**Motivo:** la primera venta de un día nunca es a medianoche, así que un archivo que empieza ese día casi siempre lo trae entero. Además, el motivo que se mostraba se contradecía: «los datos empiezan el 01/12/2010 y no cubren entero» un periodo que empezaba el 01/12/2010.

**Riesgo aceptado:** si el archivo empezara a media jornada, ese primer día contaría incompleto. No se puede saber con los datos.

### D76 · 2026-12-22 · Elegida por el usuario: qué clientes se están perdiendo

**Decisión:** en cada moneda, entra en la lista quien:
- ha comprado en **3 días distintos o más**. Varios pedidos del mismo día son una sola compra;
- lleva sin comprar **más del doble de su intervalo habitual**, la mediana de los días entre sus compras;
- lleva sin comprar **al menos 30 días y menos de 12 meses**. Después ya no se está perdiendo: está perdido.

La lista va de más a menos gasto: sus ventas netas (D1) de los **12 meses que terminan el día de su última compra**. Los días sin comprar se cuentan hasta el último día con ventas de la empresa, no hasta hoy.

**Motivo:** una regla que se puede explicar con los números de cada cliente, sin aprendizaje automático, y que se adapta a su ritmo. Medido con Online Retail (4.335 clientes): contando días de compra salen 219; contando cada pedido saldrían 288, 69 más, algunos con un ritmo de «cada 0 días». El gasto hasta su última compra no baja por el tiempo que lleva sin venir. Sin el límite de 12 meses, la lista acumularía a todos los antiguos clientes.

**Detalles del asistente, revisables:**
- Mira toda la historia, no el periodo elegido en «Clientes». El filtro por lugar sí cuenta (D67): solo mira las compras hechas en él.
- Una devolución posterior a la última compra no resta del gasto, porque queda fuera de esos 12 meses.
- No depende de que se pueda calcular el RFM (D29), ni hace falta el número de documento.

### D77 · 2026-12-22 · Elegida por el usuario: retención por cohortes

**Decisión** (las respuestas a la mejora 8 de `IMPROVEMENTS.md`):
- Los clientes se agrupan por el **mes de su primera compra** en esa moneda, en toda la historia confirmada: el mismo «nuevo» de D37. Por eso el tamaño de cada grupo es el número de clientes nuevos de ese mes.
- De cada grupo se enseña qué porcentaje tiene alguna venta en cada uno de los meses siguientes.
- Los grupos de **menos de 10 clientes** no llevan porcentajes: un solo cliente los cambiaría demasiado.
- El mes que aún no ha terminado se marca, y se avisa de que al principio de la historia muchos «nuevos» ya eran clientes.

**Motivo:** es lo habitual en comercio y, con un año de datos, salen unas 12 filas.

**Detalles del asistente, revisables:**
- Cada mes se mira por separado: quien no compra en marzo y sí en abril cuenta en abril.
- Un mes está sin terminar si el último día con ventas de la empresa no es el último del mes.
- El aviso del principio marca los grupos que empiezan con menos de 90 días de historia, el mismo límite de D37.
- Se enseñan los 24 últimos grupos y los 12 meses siguientes a cada uno, para que la tabla quepa. Los meses sin clientes nuevos salen con 0.
- No depende del periodo elegido en «Clientes». El filtro por lugar sí cuenta (D67): el grupo es el mes de la primera compra en ese lugar.

### D78 · 2026-12-22 · Elegida por el usuario: devoluciones, anulaciones y descuentos

**Decisión:**
- La **tasa de devolución** es el importe devuelto o anulado entre el importe vendido en lo mismo que se mira (periodo, producto, categoría, mes). No se empareja con su venta (D3), así que puede pasar del 100 %.
- Devoluciones y anulaciones se enseñan **por separado**: significan cosas distintas.
- Los productos con **menos de 10 ventas** salen en la lista con sus importes, pero **sin tasa**. La mejora decía no enseñarlos; al medirlo, el usuario eligió enseñarlos.
- Hay dos descuentos, que no se suman. Los de **línea propia** (`discount`) restan de las ventas netas. Los que la venta **ya lleva restados en el precio** (`discount_amount`, D11) se enseñan aparte, y solo los de las ventas: los de líneas devueltas o anuladas no cuentan, porque esa venta no se llegó a cobrar.

**Motivo:** en Online Retail, el producto con más importe anulado (168.469,60 GBP, el 35 % del total) tiene una venta y una anulación. Sin los productos de menos de 10 ventas quedarían fuera 74 productos con 170.248,09 GBP.

**Detalles del asistente, revisables:**
- «10 ventas» son 10 líneas de venta. El mismo mínimo se aplica a las categorías, a cada punto de la evolución y al total.
- La lista de productos lleva los que tienen algo devuelto, anulado o descontado en el precio. Se abre por importe devuelto y anulado; también se puede ordenar por tasa o por descuento en el precio.
- Como en los productos (D34), los descuentos de línea propia no son de ningún producto ni categoría: solo salen en el total y por periodo.
- Si ninguna venta trae el descuento en el precio, se dice que no hay dato, no que sea 0.
- El descuento en el precio se enseña tal como se guardó (D11): si los precios del archivo incluyen impuestos, los lleva, aunque las ventas se cuenten sin ellos (D10). Se dice en pantalla. Por eso no se da como porcentaje de lo vendido.

### D86 · 2026-12-27 · Aprobada: más periodos y comparación con otras fechas

**Decisión:**
- **Atajos nuevos:** «Este mes», «Mes pasado» y «Este año». Como los demás (D27), se cuentan respecto al último día con ventas de la empresa, no respecto a hoy.
- **«Comparar con» gana «Otras fechas»** en el panel. La elección y las fechas van en la dirección de la página.
- **Si los dos periodos no duran lo mismo,** la variación se calcula con los totales tal cual y se avisa: «31 días frente a 28».
- **Sin comparación** (D26): si los datos no cubren entero el otro periodo, no hay comparación y se dice por qué.

**Motivo:** pedida por el usuario entre las mejoras de uso diario: comparar dos meses o dos campañas concretas.

**Detalles del asistente, revisables:**
- La API usa `compare=custom&compare_from=…&compare_to=…`; la página, `comparar=fechas&comparar_desde=…&comparar_hasta=…`, como `comparar=anual` (D74).
- Unas fechas libres pueden ser posteriores a las del periodo: entonces los datos también tienen que llegar hasta su último día. Los periodos pueden solaparse.
- El aviso de distinta duración sale siempre que no coincidan los días, también con el año anterior (un febrero bisiesto).
- «Otras fechas» empieza con las que ya se estaban comparando.
- En el móvil, los siete atajos van en dos filas.

### D87 · 2026-12-27 · Aprobada: buscador de clientes, productos y pedidos

**Decisión:**
- `GET …/search?q=…`: hasta 5 clientes, 5 productos (por código o nombre) y 5 pedidos de ventas confirmadas. Mínimo 2 caracteres, sin distinguir mayúsculas; primero lo que empieza por el texto. Los comodines de LIKE son texto normal.
- **Siempre a mano:** un campo en la barra lateral; en móvil y tablet, un botón que abre una ventana. Atajo Ctrl+K. Se maneja con el teclado (patrón «combobox»).
- El cliente abre su ficha; el producto, «Productos» con él elegido; el pedido, una página nueva con fecha, cliente, líneas, totales por moneda y la carga de la que viene.
- **Un número de pedido puede repetirse en varias cargas:** se dice y cada carga se enseña por separado, sin sumarlas.

**Motivo:** pedido por el usuario entre las mejoras de uso diario.

**Detalles del asistente, revisables:**
- Un pedido es un número de documento con alguna línea de venta. Su página enseña todas las líneas de esa carga con ese número.
- Los totales son las ventas netas (D1) y, aparte, «Envíos y otros conceptos».
- Los clientes y productos se buscan entre las líneas que cuentan en sus análisis; no se distinguen acentos.
- Un producto abre «Productos» con todo el periodo, para que salga aunque lleve meses sin venderse.
- Para no recorrer las líneas, una tabla nueva (`search_entries`) que mantiene la base de datos; ninguna extensión de PostgreSQL.
### D79 · 2026-12-27 · Aprobada por el usuario: el coste de cada línea y cuándo se enseña el margen

**Decisión:**
- El modelo canónico gana `cost_amount`, opcional: el coste **total de la línea, sin impuestos**. El perfil dice si la columna trae el de una unidad o el de toda la línea; no se adivina por su nombre.
- Se guarda **con el signo de la línea**: una devolución o una anulación devuelve también su coste. Así, **margen = ventas netas − coste** sale bien sumando.
- El margen solo se enseña si **al menos el 50 % de las ventas netas** del periodo y moneda trae coste, y siempre con ese porcentaje al lado (su cobertura). Se calcula solo con las líneas que lo traen: ni se reparte ni se estima el de las demás.
- Las líneas ya importadas quedan sin coste. Para tenerlo hay que revertir la carga y volver a importar el archivo con un perfil que lo lea.

**Motivo:** muchos archivos traen el coste solo en una parte de los productos. Un margen calculado con pocas ventas engaña, y uno calculado contando como 0 el coste que falta sale siempre demasiado alto.

**Detalles del asistente, revisables:**
- Manda el signo de la línea, no el del archivo: si el coste de una devolución ya viene en negativo no se le da la vuelta, y si un programa exporta todos los costes en negativo se leen igual. Es lo mismo que se hace con el descuento y el impuesto (D10, D11).
- Un coste que no es un número, que no cabe o que es por unidad en una línea sin cantidad se avisa, y la línea se importa sin coste: la venta es válida. Los vacíos se cuentan para toda la carga, no fila a fila.
- Los descuentos de línea propia (`discount`) de un archivo que trae costes cuestan 0, porque no llevan mercancía. Si quedaran sin coste, un vale no bajaría nunca el margen.
- Un 0 en el archivo es un coste de 0. Si un programa escribe 0 cuando no sabe el coste, el margen de esos productos sale del 100 %.
- Los totales precalculados (`sales_buckets`) guardan las ventas netas con coste, su coste y cuántas líneas son, para que el panel no recorra las líneas.
- Cobertura = ventas netas con coste / ventas netas × 100, recortada entre 0 y 100 (una devolución sin coste puede pasarse) y redondeada hacia abajo a un decimal. Con ventas netas 0 o negativas no hay margen.
- El margen en % es sobre las ventas netas **con coste**, no sobre todas.
- Sale en el panel (tarjeta y tabla de la evolución, no como línea del gráfico), productos, categorías, tiendas, canales, vendedores y en sus exportaciones. No en países ni en la ficha de cliente.
- En el panel no hay variación en % del margen: se enseñan las cifras del otro periodo con su cobertura, que puede ser distinta.


### D80 · 2026-12-27 · Aprobada por el usuario: tienda, canal y vendedor

**Decisión:**
- El modelo canónico gana `store`, `channel` y `seller`, opcionales. Se guardan como venían y se agrupan sin distinguir mayúsculas ni espacios sobrantes, como las categorías y las regiones (D55).
- Las ventas sin ese dato van aparte, en «Sin tienda», «Sin canal» o «Sin vendedor». **Nunca se reparten** entre las demás.
- Los tres filtran cualquier análisis y sus exportaciones, igual que el país y la región (D67). Son independientes entre sí y del país: se pueden combinar todos.

**Motivo:** repartir lo que no se sabe cambiaría las cifras de cada tienda. Aparte, la suma sigue siendo la del panel y se ve cuánto falta por identificar.

**Detalles del asistente, revisables:**
- La lista de cada uno cuenta todas las líneas de las ventas netas (D1), como la de países: también los descuentos. Por eso la suma coincide con la del panel.
- Un pedido con líneas de dos vendedores cuenta en los dos. Los pedidos de la lista pueden sumar más que los del panel.
- Dos tiendas con el mismo nombre en países distintos son la misma. Quien necesite separarlas puede filtrar también por país.
- «Nuevo» con uno de estos filtros es quien compra por primera vez en esa tienda, canal o vendedor, como con el país (D67).
- El asistente sugiere las columnas por sus nombres habituales. «Origen» y «Almacén» no se sugieren: pueden ser otra cosa.
- El filtro ofrece los valores de toda la historia de la empresa, no solo los del periodo. Qué cargas traen cada dato se sabe por la copia de su perfil: sin ninguna, no se recorre ni una línea.
- El vendedor suele ser una persona: su nombre es un dato personal, como el identificador de un cliente. Se borra al revertir la carga.
### D94 · 2026-12-27 · Elegida por el usuario: registro abierto, con 30 días de prueba

**Decisión:** la instalación puede dejar que cualquiera se cree una cuenta desde la web. Cambia D33, que solo permitía las del script y, desde D44, las de una invitación. Viene apagado: se enciende con `SIGNUP_ENABLED=true` en `.env`, y sin correo configurado (D59) la aplicación no arranca.
- **Crear la cuenta:** con nombre, correo y contraseña (D58). Se confirma con un enlace que llega al correo, sirve una vez y caduca a los 3 días. Entonces se borran los datos de quien no la confirmó.
- **La prueba** dura 30 días desde que se confirma. Después, la empresa queda en solo consulta: se ve y se descarga, según el papel de cada uno, pero no se importa, ni se confirma, ni se crean perfiles ni empresas.
- **La fecha está en la cuenta y la hereda cada empresa que crea.** Crear otra no empieza de cero, y vale también para sus invitados. Quien está en prueba no tiene límites en una empresa que no lo está.
- **No caducan** las cuentas y empresas de siempre, ni las que crea un script.
- **Ampliarla:** `scripts/users.py ampliar <correo> <días>`, o `--sin-limite` para quitarla.
- **La respuesta es la misma** tenga o no cuenta ese correo. Si la tiene, se le dice solo a él, en un mensaje.

**Motivo:** el 17/12/2026 se dejó sin registro para que nadie subiera archivos a una demo pública. Con un plazo, un correo confirmado y apagado por defecto, se puede probar la aplicación sin pedir permiso y sin quitar esa protección a quien no lo encienda.

**Detalles del asistente, revisables:**
- **Al confirmar se vuelve a pedir la contraseña.** Cualquiera puede poner el correo de otra persona y una contraseña suya. Si bastara con el enlace, esa persona estrenaría una cuenta de la que otro sabe la contraseña.
- **El mensaje no lleva el nombre que se escribió:** sería una forma de enviar anuncios desde nuestra dirección.
- **Al acabar, el propietario conserva dos cosas más:** quitar el acceso a alguien y borrar la empresa. Protegen sus datos. Invitar, no.
- **Una cuenta creada con una invitación a una empresa en prueba acaba el mismo día que ella.** Si no, bastaría con invitarse a uno mismo con otro correo.
- **Límites:** 10 cuentas por hora desde una dirección (`SIGNUP_MAX_PER_IP`), un mensaje cada 2 minutos al mismo correo, y 20 invitaciones al día por persona en las empresas en prueba.
- **Ampliar** suma los días a los que quedan o, si ya había acabado, los cuenta desde hoy. Cambia también las empresas en prueba de las que esa cuenta es propietaria.

**Límites conocidos:** otro correo, o borrar la cuenta y crearla otra vez, dan otros 30 días. No hay tope de empresas ni de espacio por cuenta. Los recuentos por dirección y de invitaciones están en la memoria de cada proceso, como en T40.

**Antes de encenderlo** hacen falta unas condiciones de uso y una política de privacidad, HTTPS con `COOKIE_SECURE=true`, y `APP_URL` y el correo reales. El formulario aún no enlaza a esos textos, porque no existen.

### D95 · 2026-12-27 · Elegida por el usuario: verificación en dos pasos, opcional para cada usuario

**Decisión:** quien quiera la activa desde el menú de su sesión, junto a «Cambiar contraseña». Desde entonces, al entrar escribe además un código de una aplicación del móvil, como Google Authenticator. Activarla y desactivarla pide la contraseña.
- **Códigos de recuperación:** 10, de un solo uso. Se enseñan una vez, al activarla, y solo se guarda su hash.
- **Un código usado no vale otra vez,** ni ninguno anterior a él.
- **La sesión no se abre hasta el segundo paso,** tampoco al aceptar una invitación. Restablecer la contraseña por correo no lo salta.
- **Quien pierda el móvil y los códigos** pide que se la quiten con `scripts/users.py quitar-dos-pasos`.
- **La cuenta compartida** de una demo (D66) no puede activarla.

**Motivo:** una contraseña robada o repetida en otra web ya no basta para ver las ventas de una empresa. Obligar a todos dejaría fuera a quien no quiere instalar nada.

**Detalles del asistente, revisables:**
- Tras 5 códigos equivocados hay que esperar 15 minutos, como con la contraseña (D33), pero con su propio recuento. Con uno común, quien ya tiene la contraseña tendría 5 códigos nuevos cada vez que la acertara, o cada vez que la restableciera por correo. Los fallos cuentan también para el límite por dirección (T40).
- Entre la contraseña y el código pueden pasar 5 minutos. Después hay que volver a escribir la contraseña.
- Al activarla se cierran las demás sesiones: se abrieron sin el segundo paso.
- Para tener otros 10 códigos, se desactiva y se vuelve a activar.
- Mientras una cuenta espera por fallos de contraseña, el mensaje es el de siempre. Que pida el código sí dice que la contraseña es correcta: no se puede evitar.

**Límite:** protege de quien tiene la contraseña, no de quien engaña a la persona para que escriba el código en una web falsa.

### D82 · 2026-12-27 · Aprobada: productos que sostienen el negocio

**Decisión:** por moneda y periodo, los productos van de más a menos ventas netas (D34) y se suman. Grupo A, hasta el 80 % de las ventas; B, hasta el 95 %; C, el resto. El producto que cruza un corte entra en el grupo de arriba. Los de ventas netas 0 o negativas no entran en el reparto y se dicen aparte.

**Motivo:** saber de qué pocos productos depende la mayor parte de las ventas.

**Detalles del asistente, revisables:**
- Con ventas iguales decide el código del producto, así que dos iguales pueden quedar a cada lado de un corte.
- La parte del catálogo se calcula sobre todos los productos del periodo, también los que no entran en el reparto. La parte de las ventas, sobre las de los que entran.
- El filtro por lugar cuenta: cada lugar tiene sus propios grupos.
- El archivo que se descarga de la lista sigue llevando todos los productos, sin su grupo.

### D83 · 2026-12-27 · Aprobada: productos que se están parando

**Decisión:** la misma regla que los clientes que se pierden (D76), por moneda: vendido en 3 días distintos o más, lleva sin venderse más del doble de su intervalo habitual (mediana de los días entre ventas), al menos 30 días y menos de 12 meses, contando hasta el último día con ventas de la empresa. Van de más a menos ventas netas (D34) en los 12 meses anteriores a su última venta.

**Motivo:** ver a tiempo lo que se deja de vender, con una regla que ya se conoce.

**Detalles del asistente, revisables:**
- Mira toda la historia, no el periodo elegido. El filtro por lugar cuenta.
- El archivo no trae existencias: la pantalla avisa de que puede que se agotara o se dejara de vender a propósito.
- Las anulaciones y devoluciones no son ventas para contar días, pero restan de las ventas netas.
- Entran todos los códigos de producto, también los que no son artículos (portes, ajustes manuales), como en la lista.

### D84 · 2026-12-27 · Elegida por el usuario: productos que se compran juntos

**Decisión:** para un producto, los que coinciden con él en 20 pedidos o más, ordenados por *lift* (cuántas veces más van juntos de lo esperable). No se dice que uno cause el otro.

**Motivo:** con pocas coincidencias, las parejas salen por casualidad; el *lift* evita que salgan solo los más vendidos.

**Detalles del asistente, revisables:**
- Cuentan las ventas con número de pedido, de la moneda, el periodo y el lugar elegidos; no las anulaciones ni las devoluciones. Si faltan números de pedido, se dice cuántas líneas quedan fuera.
- El total de pedidos del *lift* son los que llevan algún producto. Cada producto cuenta una vez por pedido.
- Salen como mucho 10, y solo las que van juntas más de lo esperable (*lift* mayor que 1): un producto que está en casi todos los pedidos coincide con todos, y no dice nada.
- Se calcula al pedirlo, sin tablas nuevas: con Online Retail (541.909 líneas) tarda entre 0,8 y 1,0 s con todo el periodo.
- La pantalla «Tiendas y vendedores» no tiene filtro propio. Su evolución es la del panel limitada al valor elegido, y cada fila enlaza con el panel, «Productos» y «Clientes».

### D89 · 2026-12-27 · Elegida por el usuario: objetivos de ventas por mes y moneda

**Decisión:** el propietario y los administradores fijan, en «Ajustes», un objetivo de ventas netas (D1) por mes y moneda para toda la empresa. El panel enseña el mes en curso: cuánto se lleva, qué parte es del objetivo y cuánto falta. El mes en curso es el del último día con ventas, no el de hoy. Sin objetivo para ese mes no sale nada. No hay previsión: está aplazada.

**Motivo:** los datos llegan por archivos, así que el mes de hoy puede no tener ni una venta. Un 0 % sería engañoso.

**Detalles del asistente, revisables:**
- Un mes en blanco borra su objetivo. Un objetivo de 0 no se admite.
- La tarjeta del panel no sigue las fechas ni los filtros: es siempre el mes entero y toda la empresa, y lo dice.
- El porcentaje se da con un decimal. Al pasar el objetivo se dice por cuánto.
- Sus monedas son las de las ventas confirmadas; una empresa sin ventas puede fijarlos en euros.

### D90 · 2026-12-27 · Elegida por el usuario: informe mensual para imprimir, y por correo a los miembros

**Decisión:** «Informe» resume un mes en una o dos hojas A4 que el navegador imprime o guarda como PDF, sin bibliotecas nuevas: cifras del mes y su variación frente al mes anterior, doce meses de evolución, mejores productos, países, clientes nuevos y recurrentes, segmentos sin identificadores y el objetivo (D89). Al imprimir va siempre en claro.

**Por correo:** cada miembro se apunta o se borra, para él y para cada empresa, semanal o mensual. Solo miembros: quien sale de la empresa deja de recibirlo. Lleva las cifras principales, un enlace al informe y otro para dejar de recibirlo sin entrar, que pide confirmar. Sin correo configurado (D59) no se ofrece, y la cuenta compartida (D66) no puede apuntarse.

**Motivo:** el informe se comparte y el resumen en papel es lo que la gente echa en falta. Que solo lo reciban miembros evita que las cifras sigan saliendo a quien ya no está.

**Detalles del asistente, revisables:**
- **Se abre con el último mes completo con datos.** Si no hay ninguno, con el último, y avisa de que está incompleto.
- **El semanal** es la última semana completa, de lunes a domingo, en la zona de la empresa, frente a la anterior. **El mensual**, el último mes completo, frente al anterior.
- **Cuándo sale:** desde las 8 de la mañana, cuando los datos llegan hasta el final del periodo; si no, 3 días después de acabar la semana (7 el mes) con lo que haya, diciéndolo. Sin ventas en el periodo, nada. Los datos que lleguen después de acabar el periodo siguiente ya no lo mandan.
- **Una vez por periodo:** se reserva en la base de datos antes de enviar; si el correo falla, se reintenta. Si el trabajador se corta justo entre las dos cosas, ese correo se pierde: mejor que repetirlo.
- Quien se apunta recibe el último periodo si tiene datos, sin esperar al siguiente.
- El trabajador lo mira cada 10 minutos, cuando no está importando.
- Una empresa con la prueba terminada no tiene datos nuevos, así que deja de enviarse sola.
- Las barras del informe son un dibujo propio, no Recharts: este mide la ventana y en papel no salía igual de fiable.
- Los segmentos usan los doce meses que acaban en el mes: en uno solo casi todos compran una vez.

### D98 · 2026-12-27 · Tomada por el asistente, revisable: ayuda y contacto

**Decisión:** «Ayuda» reúne 19 dudas frecuentes en cinco temas (importar ventas, entender las cifras, clientes y productos, cuenta y equipo, privacidad y tus datos), con un filtro por texto y, al final, el contacto. Está en `/ayuda`, pública, para quien no ha entrado, y dentro de cada empresa, en `/empresas/:id/ayuda`, en el grupo «Empresa» y para todos los roles. Sale también en el pie de la presentación y en la pantalla de entrada.
- **Contacto:** con `VITE_CONTACT_EMAIL` (el mismo correo que la presentación, T53), un enlace `mailto:` con el asunto «Ayuda con InsightFlow» y nada más: ni la empresa ni el usuario van en el correo. Sin esa variable, la página pide escribir a quien dio el acceso.
- **Textos:** cada respuesta sale de una decisión aprobada o de lo que hace el código. Una duda sin ninguna de las dos cosas no entra. Está en `frontend/src/features/help/content.ts`, con el número de la decisión en un comentario encima de cada duda y nunca en el texto que lee el usuario.

**Motivo:** las mismas preguntas llegan una y otra vez sobre qué admite cada importación, por qué una cifra no cuadra o quién puede hacer qué. Una página que las responde, sin escribir a nadie, ahorra ese tiempo, y dejar el texto en un archivo permite cambiarlo sin tocar la pantalla.

**Detalles del asistente, revisables:**
- El filtro ignora mayúsculas y tildes, en la pregunta y en la respuesta. La «ñ» cuenta como «n», porque al quitar la tilde queda así.
- En el móvil, «Ayuda» va en «Más», no en la barra: la barra es para lo que se usa a diario.
- Las respuestas nombran los botones y secciones tal como aparecen en la aplicación («Revertir la carga», «Miembros»). Si cambia una etiqueta, cambia también la respuesta.
- El correo de contacto se lee del `.env` al construir el frontend: cambiarlo exige volver a construirlo, como en la presentación.

### D81 · 2026-12-27 · Aprobada: días y horas de venta

**Decisión:**
- «Horarios» enseña las ventas netas (D1) y los pedidos (D24) por día de la semana y hora, en la zona horaria de la empresa, con la **media por día de calendario**: el total de los lunes entre todos los lunes del periodo, vendieran o no.
- **Archivos sin hora (regla aprobada):** solo se enseñan los días de la semana y se explica por qué.
- Si conviven cargas con hora y sin ella, las horas salen solo de las que la tienen y se dice qué parte de las ventas netas es.

**Motivo:** es lo que se usa para decidir horarios de apertura y turnos.

**Tomadas por el asistente, revisables:**
- **Qué es «sin hora»:** una línea guardada justo a las 00:00 en la zona horaria del perfil de su carga, que es como queda una fecha sin hora (`IMPORT_FORMAT.md` §2.2). No se guarda nada nuevo en la base de datos. Una venta real a las 00:00:00 en punto se trataría como sin hora. Sin filtro de lugar se lee de los tramos de 15 minutos: un tramo de medianoche con alguna línea a las 00:00 en punto queda entero sin hora.
- Los días de calendario solo cuentan entre el primer y el último día con ventas: fuera de ahí no se sabe si se vendió.
- Un pedido cuenta una vez, en el momento de su primera venta. Si alguna venta no tiene documento, no se dan pedidos.
- Con los cambios de hora, cada venta cuenta una vez en la hora del reloj de la tienda; la media de la hora que no existe un domingo al año se divide igual entre todos los domingos.
- «Cuándo se vende más y menos»: hasta 3 franjas por lado, por su media, entre las que tienen algún pedido o ventas positivas (las que no tienen nada se ven en la tabla). Una franja con más devoluciones que ventas puede salir en negativo.
- La tabla pone las horas en filas y los días en columnas, para que quepan en un móvil, y recorta las horas sin actividad de los extremos. Va en una sección nueva, «Horarios», dentro de «Análisis»; en el móvil, en «Más».

### D85 · 2026-12-27 · Aprobada: cuánto gasta un cliente con el tiempo

**Decisión:**
- En «Clientes», por mes de primera compra y por moneda, el **gasto medio acumulado** de un cliente a los 3, 6 y 12 meses, contando a todos los del grupo, también a los que no volvieron.
- **«A los N meses»** es el mes natural de la primera compra y los N − 1 siguientes: los mismos meses que cuenta la retención (D77).
- Solo grupos de **10 clientes o más** y con los **meses completos**. Lo que aún no se puede saber se dice, no se estima.
- Arriba, una cifra con todos los grupos que se pueden medir, ponderada por clientes.
- El aviso del principio de la historia de D77 vale también aquí.

**Motivo:** dice cuánto se puede esperar de un cliente nuevo.

**Tomadas por el asistente, revisables:**
- El gasto son ventas netas (D1): las devoluciones restan.
- El mes N está completo si los datos llegan, como poco, a su último día.
- La cifra de arriba usa todos los grupos medibles, aunque la tabla enseñe solo los 24 últimos, e incluye los del principio de la historia, con su aviso. Se destaca la de 6 meses y, si aún no existe, la de 3.
- El filtro por lugar cuenta, como en D77: el grupo es el mes de la primera compra en ese lugar y solo suma lo comprado allí. El periodo no cuenta.

### D93 · 2026-12-27 · Elegida por el usuario: importación automática con una clave

*Cambiada por D138: un perfil puede confirmar solas sus cargas.*

**Decisión:** el propietario y los administradores crean en «Ajustes» claves para que otro programa suba archivos. Cada clave es de la empresa y de un perfil, y solo sirve para `POST /companies/{id}/imports`: la carga queda pendiente de revisar y nadie se salta la confirmación.

**Motivo:** que el archivo llegue sin subirlo a mano, sin dar a un programa la contraseña de una persona.

**Detalles del asistente, revisables:**
- La clave viaja en `Authorization: Bearer …`, se enseña una vez y solo se guarda su SHA-256. No caduca; se revoca.
- **Vale mientras quien la creó sea propietario o administrador de la empresa.** Si se le quita el acceso, cambia de rol o borra su cuenta, deja de funcionar (401) y en «Ajustes» sale «Sin efecto»: esa persona vio la clave y no debe conservar una puerta abierta. La carga queda a su nombre y con el de la clave.
- Clave revocada, de otra empresa, inexistente o sin efecto: 401 con el mismo mensaje. Con la prueba terminada (D94): 403, diciendo por qué.
- Con la clave no se puede usar otro perfil ni volver a importar un archivo repetido (403): eso lo decide una persona.
- La cuenta compartida (D66) no puede crear claves, ni sirven las suyas.
- Al borrar un perfil sin cargas se borran sus claves. Con un perfil archivado, la subida se rechaza.
- La clave no tiene límite propio de peticiones: valen el tamaño, la cola por empresa (D25) y el archivo repetido (D4).
- El script de ejemplo y cómo programarlo, en [`AUTOMATIC_IMPORT.md`](AUTOMATIC_IMPORT.md).

### D91 · 2026-12-27 · Aprobada: cuadrar con el programa de la tienda

**Decisión:** se escribe el total que da ese programa para un periodo y moneda, y qué incluye. La diferencia con las ventas netas se reparte por motivos conocidos, cada uno con su importe si se puede calcular exactamente. Lo que queda sin explicar se enseña tal cual, con pistas, y no se reparte. No se guarda nada.

**Motivo:** que quien no sabe de contabilidad entienda por qué dos cifras no coinciden. Ninguna aplicación parecida lo anuncia.

**Detalles del asistente, revisables:**
- Cinco respuestas sobre el total: con impuestos, con envíos, con las devoluciones y anulaciones restadas, con los descuentos restados y con otros cargos (comisiones, ajustes y líneas sin clasificar). Salen marcadas «con impuestos», «devoluciones restadas» y «descuentos restados».
- **Total que debería dar el programa** = ventas netas + motivos. **Sin explicar** = total escrito − ese total. «Cuadra» si es menor de medio céntimo.
- Devoluciones: se suman las devoluciones y anulaciones que InsightFlow resta. Un envío en negativo tampoco está restado en ese total.
- Descuentos: las líneas de descuento y lo ya restado dentro de cada línea. Si el descuento se anotó con otros impuestos que los del total, esa línea se cuenta aparte y sin importe.
- Impuestos: los de las líneas que el programa cuenta. Las que no los traen se cuentan, sin importe.
- **No se restan,** porque no son seguros: las filas posibles repetidas (D4 y D69), las cargas pendientes, las filas con error (solo cuántas, de cargas con ventas del periodo) y los archivos aún leyéndose.
- Se acepta el filtro por lugar en la API; la pantalla no lo ofrece. No se usan los resultados guardados (D68): no se guarda ni lo escrito.
- Pantalla propia, `/empresas/{id}/cuadrar`, con el enlace en «De dónde salen estos datos» del panel. La ve cualquier miembro.

### D96 · 2026-12-27 · Aprobada: llevarse todos los datos

**Decisión:** el propietario descarga un ZIP con las ventas normalizadas de las cargas confirmadas (CSV), los perfiles (JSON), los archivos originales y un LEEME en español. Los miembros no van.

**Motivo:** que los datos sean de la empresa, también si deja de usar InsightFlow o la va a borrar.

**Detalles del asistente, revisables:**
- **El ZIP se hace mientras se descarga** y no se guarda en el servidor, así que no hay que decidir cuánto dura una descarga preparada. Con 500.000 líneas: 7 MB, unos 26 s y 4 MB de memoria, medido en el equipo de desarrollo.
- **Permiso propio** (`download_all`), solo del propietario y también con la prueba acabada (D94). La cuenta compartida (D66), no.
- **A la vez,** una descarga por empresa y dos en cada proceso de la API; la siguiente recibe 429.
- **ventas.csv** como los demás CSV (D72): «;», coma decimal y a prueba de fórmulas. Las fechas, en la zona de la empresa.
- **Originales** de todas las cargas que aún conservan el suyo, también sin confirmar. `cargas.csv` dice cuál es cada uno.
- No pide la contraseña: es el mismo dato que ya se ve y se exporta en pantalla.
- Se ofrece en «Ajustes», junto a «Borrar la empresa», y en la ventana que confirma el borrado.
### D97 · 2026-12-27 · Elegida por el usuario: plantillas para Shopify, WooCommerce y PrestaShop

**Decisión:** hay plantillas para las tres. Al importar, «¿De qué programa viene?» dice cómo sacar el archivo, qué no habrá y propone la que encaja por sus columnas. El perfil gana `fill_down` y los importes del pedido entero, cada uno en una línea propia (IMPORT_FORMAT §2.11). Se avisa de que no se han probado con un archivo real.

**Motivo:** son las tiendas más habituales y su exportación no se puede leer asignando columnas sin más: sin completar los datos del pedido fallan las filas, y sin los descuentos, envíos y reembolsos las ventas netas salen mal.

**Detalles del asistente, revisables:**
- **Anulado y sin pagar:** en estas plantillas van a «Otras» (no cuentan ni restan). La venta solo aparece una vez en el archivo: restarla, como hace el asistente con una anulación, quitaría dinero que nunca se sumó. Sin pagar incluye `authorized` y `partially_paid`.
- **Reembolsos:** el de Shopify es una devolución en la fecha del pedido, porque el archivo no dice cuándo se hizo. En un pedido devuelto entero (`refunded`) se le quita antes el envío, que no cuenta en las ventas netas. En uno parcial resta entero, aunque incluya envío o impuestos: el archivo no los separa. En PrestaShop, un pedido «Reembolsado» no cuenta. En WooCommerce, la fila negativa es una devolución.
- **Cliente:** en Shopify, la columna `Email` si está; sin ella no hay clientes, no se usa el nombre. En WooCommerce y PrestaShop solo hay nombre: dos personas que se llamen igual son una, y se dice.
- **`Vendor` de Shopify** es la marca: no se usa. `Employee` es el vendedor, `Location` la tienda y `Source` el canal.
- **Impuestos:** Shopify, sin determinar (se guarda como viene); WooCommerce, `Net Sales` sin impuestos; PrestaShop, total con impuestos, que se quitan con el tipo que indique el usuario (uno para todo, envío incluido).
- **Países:** la exportación de pedidos de WooCommerce no trae columna de país, así que no hay análisis por país.
- **Modelo:** `sales_lines.row_part` distingue las líneas de una misma fila del archivo.

### D92 · 2026-12-27 · Aprobada: empresa de ejemplo y primeros pasos

**Decisión:**
1. **Empresa marcada como ejemplo** (`companies.is_example`), creada con `POST /companies/example` por cualquiera que pueda crear empresas (D94), que queda como propietario. Se llama «Tienda de ejemplo» y hay como mucho una por propietario: si ya tiene una, se devuelve esa.
2. **Ventas inventadas y siempre iguales.** Un generador con semilla fija escribe un CSV que pasa por la importación de siempre (perfil, carga y confirmación): 14 meses hasta ayer, unas 6.000 líneas en EUR, dos tiendas y la venta online, 4 países, 32 productos y unos 430 clientes con código, sin nombres ni correos.
3. **No se mezcla con datos reales.** En ella nadie puede importar, gestionar perfiles ni crear claves de subida: «Es una empresa de ejemplo: crea la tuya para importar tus ventas».
4. **Se borra al momento**, con una confirmación sencilla, sin contraseña ni margen (`DELETE /companies/{id}/example`). Solo su propietario, y ese camino rechaza cualquier empresa que no sea de ejemplo. No se borra sola.
5. **Se ve que es de ejemplo:** etiqueta «Ejemplo» junto a su nombre y un aviso en el panel.
6. **Se ofrece** en «Elige una empresa» y en el panel vacío de una empresa real.
7. **Primeros pasos** en el panel vacío: crear la empresa, importar y confirmar. El estado sale de sus cargas; no se guarda nada.

**Motivo:** quien acaba de entrar sin su archivo a mano puede ver la aplicación llena, y quien va a importar ve lo que le falta.

**Detalles del asistente, revisables:**
- En la de ejemplo tampoco se revierten cargas: revertir la suya la dejaría vacía sin forma de volver a llenarla.
- Se crea dentro de la petición, sin el trabajador: tarda algo más de un segundo. La carga nace «procesando», para que ningún trabajador la tome.
- Si la importación falla, se borra la empresa a medias. Una sin carga confirmada después de 5 minutos se da por abandonada y se vuelve a crear.
- Límite: 10 peticiones de creación por persona y hora.
- La zona horaria es Europe/Madrid.
- Una empresa de ejemplo cuenta, como las demás, para no dejar borrar la cuenta de su único propietario: hay que borrarla antes.

### D103 · 2026-12-27 · Elegida por el usuario: vistas guardadas

**Decisión:** se guarda con un nombre una pantalla con sus filtros. Cada vista es de quien la crea, que puede compartirla con la empresa; las demás personas ven las compartidas. Cada uno cambia y borra las suyas, y el propietario y los administradores pueden quitar una compartida.

**Motivo:** no tener que poner los mismos filtros cada vez.

**Detalles del asistente, revisables:**
- Se guarda la pantalla (Panel, Productos, Países, Tiendas y vendedores, Devoluciones, Clientes u Horarios) y sus filtros, nunca una dirección: la API solo admite los filtros que conoce cada pantalla y con la forma esperada, así que una vista compartida no puede llevar a otro sitio.
- Un atajo de periodo («Últimos 30 días») se guarda por su nombre y sigue contando desde el último día con ventas. Unas fechas elegidas se guardan como fechas.
- La agrupación del gráfico, el segmento o el grupo A, B o C elegidos en la pantalla no se guardan: no van en los filtros.
- «Informe» y las páginas de un cliente o de un pedido no se guardan: la primera es un solo mes y las otras no son un filtro (además, la del cliente llevaría su código).
- Nombre de hasta 60 caracteres y 50 vistas por persona y empresa.
- Los lectores también guardan las suyas. La cuenta compartida (D66) y una empresa con la prueba terminada (D94) solo las abren.
- Al salir de la empresa se borran las vistas de esa persona, también las compartidas; se avisa al marcar «Compartir».

### D104 · 2026-12-27 · Elegida por el usuario: notas en los gráficos

**Decisión:** un texto de hasta 150 caracteres en un día o un periodo. Las ven todos los miembros; las escriben el propietario, los administradores y los analistas. Cada uno cambia las suyas, y el propietario y los administradores, todas. Se marcan en los gráficos de evolución y debajo hay una lista con su fecha. Salen en el informe mensual, en pantalla e impreso. No cambian ninguna cifra.

**Motivo:** meses después nadie recuerda por qué bajaron las ventas una semana.

**Detalles del asistente, revisables:**
- Las notas son de la empresa: se ven en todos sus gráficos de evolución (panel, producto, cliente, país, región, tienda, categorías, comparación, devoluciones y clientes nuevos), no en uno solo, y con cualquier filtro y moneda.
- En el gráfico, cada nota marca sus columnas con una franja y un número, que es el de la lista. Las que caen en las mismas columnas comparten número. Al pasar el ratón o tocar una columna se leen hasta tres; con teclado o lector de pantalla se leen en la lista, que se pliega si son más de cinco.
- El informe mensual las enseña en «Notas del mes», no sobre sus barras.
- Si quien la escribió borra su cuenta, la nota se queda sin nombre; si solo sale de la empresa, lo conserva.
- Hasta 1000 por empresa. No se pueden escribir con la prueba terminada (D94) ni con la cuenta compartida (D66).

### D116 · 2026-12-27 · Elegida por el usuario: registro de actividad

**Decisión:** se apunta quién importó, confirmó, revirtió, cambió un perfil, un rol o un ajuste, y cuándo. Lo ven el propietario y los administradores, en «Ajustes», y se conserva 12 meses.

**Motivo:** con varias personas en una empresa, saber quién cambió algo.

**Detalles del asistente, revisables:**
- El apunte va en la misma transacción que la acción. La aplicación solo puede añadir y leer (la base de datos le quita cambiar y borrar); el trabajador borra lo de más de 12 meses.
- Se apuntan también los objetivos, las claves de subida, las invitaciones, las altas y bajas de personas, el informe por correo, las vistas compartidas (D103) y las notas (D104). No se apuntan las vistas sin compartir ni las acciones de la cuenta de cada persona (entrar, contraseña, verificación en dos pasos), que no son de una empresa. Tampoco las descargas, ni lo que se hace con los scripts del servidor.
- Se guarda el nombre del archivo, del perfil, de la clave o de la persona del equipo, y en las invitaciones su correo. Nunca contraseñas, tokens, datos de clientes ni el texto de las notas.
- Si se borra la cuenta, sale «Usuario eliminado». El registro se borra con la empresa (D61).
- Con la prueba terminada (D94) se sigue pudiendo leer.
- `tests/api/test_activity_routes.py` falla si una ruta que escribe no deja apunte ni dice por qué.
### D100 · 2026-12-27 · Aprobada: de la primera a la segunda compra

**Decisión:**
- En «Clientes», por moneda, con los clientes cuya primera compra (D37) cae en el periodo elegido.
- **Segunda compra:** la primera venta en un día distinto, en la zona horaria de la empresa.
- **Porcentaje que vuelve a 30, 60, 90 y 365 días:** cada plazo, solo con quienes ya han tenido ese tiempo hasta el último día con datos, y se dice cuántos son. Con menos de 10 no hay porcentaje.
- Días hasta la segunda compra (mediana y tramos), solo de quienes han vuelto.
- Por producto de la primera compra, qué parte vuelve a 90 días frente a la media, con 10 clientes o más; y qué compran en la segunda. Con el aviso de que ir juntos no es ser la causa.

**Motivo:** dice cuántos se quedan y con qué productos empiezan los que vuelven.

**Detalles del asistente, revisables:**
- «A los 30 días» incluye el día 30.
- La mediana, los tramos (1–30, 31–60, 61–90, 91–180, 181–365 y más) y la tabla de la segunda compra piden también 10 clientes que hayan vuelto.
- Los productos de un día son todos los que se compran en él; un cliente cuenta una vez por producto. Se enseñan los 20 con más clientes en la primera compra y los 10 más comprados en la segunda.
- El filtro por lugar cuenta como en D37: primera y segunda compra, en ese lugar.
- Mismo aviso de historia corta que D37.
- Con 540.000 líneas sintéticas tarda 0,9 s; con un millón, 1,2 s.

### D108 · 2026-12-27 · Aprobada: por qué han cambiado las ventas

**Decisión:**
- En el «Panel», con la comparación elegida (D24, D74 y D86) y por moneda.
- **Ventas netas = pedidos × importe medio.** El cambio se reparte de forma simétrica: Δpedidos × media de los importes medios + Δimporte medio × media de pedidos. Suma exactamente la diferencia; el redondeo se ajusta al céntimo.
- Lo que no está en ningún pedido es un **tercer motivo** a la vista.
- Sin pedidos en uno de los periodos, o con ventas sin número de documento, no se reparte y se dice por qué.
- Después, los 5 productos, categorías, tiendas y países que más suman y que más restan, y «el resto».
- Una frase arriba lo dice en lenguaje llano.

**Motivo:** la variación dice cuánto, no por qué.

**Detalles del asistente, revisables:**
- **Qué es un pedido:** un documento con alguna venta en el periodo (D24); sus devoluciones y descuentos son suyos. Las devoluciones, anulaciones y descuentos de documentos sin ventas, o sin número, son el tercer motivo. Por eso el importe medio del reparto puede no ser el de la tarjeta del panel, que divide todas las ventas netas entre los pedidos.
- Al céntimo: se redondean el efecto de los pedidos y el de lo suelto; el del importe medio es lo que falta.
- En productos, los descuentos y las líneas sin código van en «El resto» (D34). En categorías, tiendas y países, «sin ese dato» es un grupo más. Una lista sin ningún dato no sale.
- Avisa de que los periodos no duran lo mismo con el aviso que ya tiene el panel (D86).
- Con 540.000 líneas sintéticas, un año contra otro tarda 0,9 s; con un millón, 1,9 s. Los últimos 30 días, 0,2 s. La respuesta se guarda (D68).
### D105 · 2026-12-27 · Aprobada por el usuario: ventas por proveedor y por marca

**Decisión:**
- El modelo canónico gana `supplier` y `brand`, opcionales. Se comparan y filtran igual que la tienda, el canal y el vendedor (D80), en la misma pantalla y con el mismo filtro.
- Las ventas sin ese dato van aparte, en «Sin proveedor» o «Sin marca». **Nunca se reparten.**

**Motivo:** saber qué se vende de cada proveedor ayuda a negociar y a decidir qué reponer. Repartir lo que no se sabe cambiaría las cifras de cada uno.

**Detalles del asistente, revisables:**
- La sección pasa de «Tiendas y vendedores» a «Tiendas, marcas y pagos». Sale si alguna venta trae cualquiera de esos datos.
- No se precalculan: la comparación lee las líneas, como ya hacía con la tienda. Así los totales precalculados no crecen con cada dato nuevo. Los tiempos están en D106.
- Los descuentos y reembolsos del pedido entero (D97) no son de ningún producto: van en «Sin proveedor» y «Sin marca».
- Una sola migración (`c1f5a7d29e60`) añade también las columnas de D101, D106 y D107.
- La columna `Vendor` de Shopify se lee como marca. Con nombres genéricos, «Vendor» no se sugiere: puede ser el proveedor, la marca o el vendedor.
- Si una consulta a la base de datos falla, el registro ya no incluye los valores (`hide_parameters`): entre ellos podría ir un nombre o un correo.
- La empresa de ejemplo trae proveedor, marca, forma de pago e IVA. Sus ventas y clientes no cambian.

### D106 · 2026-12-27 · Aprobada por el usuario: ventas por forma de pago

**Decisión:**
- El modelo canónico gana `payment_method`, opcional. Se compara y filtra igual que la tienda, el proveedor o la marca (D80 y D105). Lo que no lo trae va en «Sin forma de pago».
- Un pedido pagado de varias formas **no se divide**: cada línea lleva la que diga el archivo.

**Motivo:** dividir un pedido entre dos formas de pago exigiría saber cuánto se pagó con cada una, y casi ningún archivo lo dice.

**Detalles del asistente, revisables:**
- Describe el pedido, así que se puede completar hacia abajo (D97): si solo la trae la primera fila, las siguientes la toman de ella.
- Son ventas netas (D1), no el dinero cobrado: van sin impuestos y sin envíos. No sirve para cuadrar la caja o el banco.
- «Pago» y «Vendor» no se sugieren al crear un perfil: «Pago» puede ser un importe o un estado.
- **Tiempos, con un millón de líneas inventadas en dos años** (40 proveedores, 300 marcas, 4 formas de pago): comparar un mes tarda 0,2 s; los dos años, entre 1,8 y 2,4 s; los valores de los seis filtros, 2,7 s; el panel de una marca, 0,3 s. Es la primera vez: después se usa la respuesta guardada. No compensa precalcularlo, y los totales del panel siguen con el mismo número de filas.

### D101 · 2026-12-27 · Elegida por el usuario: resumen de impuestos para la gestoría

**Decisión:**
- La sección «Impuestos» suma, por mes o trimestre, país y tipo: la base (ventas netas sin impuestos, D1), el impuesto y el total. Las devoluciones, anulaciones y descuentos restan.
- **El tipo se guarda desde ahora** (`tax_rate`), si lo trae el archivo o lo dice el perfil. **Nunca se deduce** de los importes. Si no se sabe, «Sin tipo»: también en todo lo importado antes.
- Las ventas de las que no se sabe el impuesto van aparte y a la vista, en «Sin impuesto indicado». No son un 0 %.
- La base más lo que no trae impuesto suman las ventas netas del panel, y la pantalla lo enseña.
- Se descarga en Excel o CSV y se imprime.
- Es una ayuda para la gestoría, no una declaración, y lo dice en la pantalla, en papel y en el Excel.

**Motivo:** dividir el impuesto entre la base da un tipo que parece bueno y puede no serlo: con redondeos, o con dos tipos en la misma línea, saldría uno que no existe. Un hueco a la vista se puede corregir; un tipo inventado, no se ve.

**Detalles del asistente, revisables:**
- El tipo del perfil solo se guarda si ha servido para calcular el impuesto. Si el impuesto viene en su propia columna, no se sabe a qué tipo corresponde.
- Una línea que dice su tipo pero de la que no se sabe el impuesto va en «Sin impuesto indicado»: su importe puede llevar el impuesto dentro.
- **Los envíos van aparte,** en una frase con su importe y su impuesto, porque no son ventas netas (D1). La gestoría los necesita, así que no se esconden. Las comisiones y los ajustes tampoco entran, y el texto lo dice.
- Son años y trimestres naturales, aunque la empresa tenga un año fiscal propio.
- Se abre con el año entero de la última venta, por meses. Admite los mismos filtros que los demás análisis.
- En la descarga, las ventas sin impuesto indicado tienen su propia columna, para que nadie las sume a la base.
- Se guardan hasta 4 decimales del tipo: existen tipos como 5,5 % o 8,875 %.
- La ven todos los papeles; la descargan los que pueden exportar (D72).

### D107 · 2026-12-27 · Elegida por el usuario: listas de correos para Mailchimp y Klaviyo

**Decisión:**
- La importación puede leer una columna con el correo del cliente (`customer_email`). Es un **dato personal nuevo** y opcional.
- De cada segmento, y de los clientes que se están perdiendo (D76), se descarga un CSV que Mailchimp o Klaviyo saben importar. Lo sube la persona: no hay conexión con esos servicios.
- Solo lo descargan el propietario y los administradores.
- La pantalla dice cuántos clientes no tienen correo y recuerda que hace falta su consentimiento para enviarles publicidad.

**Motivo:** una lista de clientes que se pierden sirve de poco si no se les puede escribir. El correo se trata con más cuidado que los demás datos porque identifica a una persona fuera de la aplicación.

**Detalles del asistente, revisables:**
- **Dónde está el correo:** en las líneas de venta, en la prueba de un perfil (quien la hace ya tiene el archivo) y en la descarga de todos los datos del propietario (D96). **Dónde no:** en listas, fichas, buscador, incidencias, registros ni respuestas guardadas. Se borra con la carga y con la empresa.
- **Si el archivo usa el correo como identificador del cliente,** como la plantilla de Shopify, se ve como cualquier identificador. Eso no cambia.
- **Permiso propio,** `export_contacts`. Como las demás descargas, sigue al acabar la prueba (D94).
- **Un correo por cliente:** el de su venta más reciente que lo traiga, en cualquier fecha, moneda o lugar. Si dos clientes comparten uno, sale una vez.
- **El archivo lleva solo el correo:** `Email Address` para Mailchimp y `Email` para Klaviyo, con comas y en UTF-8. Ni nombres, ni gasto, ni identificadores: a otro servicio va lo mínimo. Las columnas salen de la ayuda oficial de cada uno; **no se ha probado con cuentas reales**.
- **Un correo mal escrito** da una advertencia que no lo repite, y no se guarda. No se admiten acentos ni los que empiezan por un signo: casi no existen, y una hoja de cálculo podría leerlos como una fórmula.
- **InsightFlow no guarda quién ha dado su consentimiento** ni quién se ha dado de baja: esa lista la lleva el servicio de correo.
- La cuenta de correos solo se pide al abrir el apartado.

### D110 · 2026-12-27 · Elegida por el usuario: resumen de varias empresas

**Decisión:** quien pertenece a dos o más empresas ve en «Elige una empresa» las cifras de todas ellas, sin sumar unas con otras.

**Motivo:** gestorías, consultores y dueños de varios negocios.

**Detalles del asistente, revisables:**
- De cada una: las ventas netas y los pedidos de su último mes completo (como en los avisos, D111), la variación de las ventas frente al mes anterior (D26 y D75), la última venta, la última carga y los avisos sin leer. Cada moneda aparte (D24). Las cifras son las del panel.
- No depende del rol: la ve cualquier miembro.
- Cada empresa se consulta con su propio acceso y dentro de su contexto de PostgreSQL (seguridad a nivel de fila).

### D111 · 2026-12-27 · Elegida por el usuario: avisos

**Decisión** (la del 22/12/2026)**:** solo dentro de la aplicación y con umbrales fijos: ventas netas un 20 % o más por debajo del mes anterior, devoluciones al doble o más de lo habitual o 35 días sin datos.

**Motivo:** enterarse de lo que merece atención sin recorrer las pantallas.

**Detalles del asistente, revisables:**
- «Lo habitual» es la media de las devoluciones de los 6 meses completos anteriores, con 3 como mínimo. Son los importes de las líneas de devolución; las anulaciones no cuentan (D78).
- Un mes está completo si los datos empiezan el día 1 o antes y hay ventas en su último día o después. Con menos de 3 meses completos no hay avisos.
- Se avisa del último mes completo, cada moneda aparte. Sin ventas el mes anterior, no hay aviso de caída.
- Los 35 días se cuentan desde el último día con ventas, no desde la última carga: al importar ventas antiguas sale el aviso. La empresa de ejemplo no lo recibe.
- El trabajador los mira cuando cambian las cargas confirmadas (cada 15 segundos comprueba si han cambiado) y una vez al día. Sin trabajador no hay avisos nuevos.
- La misma situación (tipo, moneda y mes, o último día con ventas) no avisa dos veces. Si deja de darse, por ejemplo al revertir la carga, el aviso se retira; si vuelve, es el mismo y sigue leído. Revertir no crea avisos de meses anteriores.
- Los ve cualquier miembro. Leído es de cada persona y se apunta al abrir «Avisos». No se apunta en el registro de actividad. La cuenta compartida (D66) no marca nada.
- No llevan datos de clientes. Se borran con la empresa (D61).

### D114 · 2026-12-27 · Elegida por el usuario: semana y año de la empresa

**Decisión:** en «Ajustes», el propietario y los administradores eligen en qué día empieza la semana (lunes si no se cambia) y en qué mes empieza el año (enero si no se cambia).

**Motivo:** hay negocios cuya semana o cuyo año no coinciden con el calendario.

**Detalles del asistente, revisables:**
- La semana afecta a los gráficos por semana (también «Devoluciones», productos, categorías, países, tiendas, clientes nuevos y márgenes), al orden de los días en «Horarios» y al informe semanal por correo. Los totales precalculados son de tramos de 15 minutos, así que no hace falta rehacer nada.
- El año afecta al atajo «Este año» (y a lo que se compare con él) y a los objetivos, que van por años de la empresa: se llaman por el año natural en que empiezan y, si no es enero, «2026-27». Los objetivos ya guardados siguen en sus meses.
- No hay atajos de semana en el panel, así que no cambia ninguno. Los análisis por meses no cambian, ni ningún dato.
- El rótulo de una semana dice del día que empieza al que acaba.
- Cambiar la semana borra los resultados guardados (D68). Los dos cambios quedan en el registro de actividad.
- El día que se cambia la semana, el siguiente informe semanal puede repetir algunos días del anterior.

### D102 · 2026-12-27 · Elegida por el usuario: existencias

**Decisión:**
- Las existencias se suben en un archivo aparte (CSV o Excel) con producto, cantidad y, si los hay, coste por unidad, nombre y tienda. No se mezclan con las ventas. Cambia el §4 de `InsightFlow.md`.
- Se pregunta la fecha de la foto (hoy, si no se dice). Cada foto confirmada sustituye a la anterior como actual; se conservan las 12 últimas y se puede borrar una. Importan los mismos que importan ventas (D19), con los mismos límites, vista previa y errores por fila, y se recuerdan las columnas.
- El producto se une por el mismo código que en las ventas. Repetido en el archivo, se suman las cantidades. Una cantidad negativa se admite, se marca y no cuenta en el valor. Sin coste en el archivo, el último coste unitario conocido de sus ventas (D79), y se dice; sin ninguno, sin valor.
- **Parado:** hay existencias y ninguna venta en los 90 días anteriores a la foto. **Cobertura:** cantidad ÷ (unidades netas de esos 90 días ÷ 90). **Porcentaje vendido:** vendidas ÷ (vendidas + existencias). Con menos de 90 días de ventas se usan los que haya; con menos de 30, no se da. Si las ventas no llegan hasta la foto, se avisa.
- Aparte, los productos vendidos en esos 90 días que no están en la foto. Pantalla «Existencias», existencias en la ficha del producto, en la empresa de ejemplo (D92), en la descarga de todos los datos (D96) y en el registro de actividad (D116).

**Motivo:** saber cuánto dinero hay parado y qué se va a acabar sin llevar un inventario al día, que queda fuera del alcance.

**Detalles del asistente, revisables:**
- Los 90 días son los anteriores a la fecha de la foto, sin contar ese día. La actual es la última que se ha subido, aunque su fecha sea más antigua.
- La historia de ventas se cuenta desde la primera venta de la empresa. Con menos de 30 días tampoco se marca nada como parado.
- Unas ventas netas de 0 o menos en los 90 días cuentan como sin ventas. Si alguna línea no trae cantidad, ese producto no tiene cobertura ni porcentaje.
- Borrar una foto pide el permiso de revertir cargas (propietario y administradores); subirla, el de importar.
- La moneda del coste del archivo se elige al subirlo (por defecto, la de más líneas de venta). El coste de las ventas va en su propia moneda y no se suma con otra (D24).
- Si las filas repetidas traen costes distintos, se toma su media ponderada por cantidad.
- La tienda se agrupa como en las ventas (D80) y el filtro limita también las ventas a esa tienda. Los demás filtros de lugar no se aplican a las existencias.
- La categoría y, si el archivo no lo trae, el nombre salen de las ventas: los más frecuentes.
- No se guarda el archivo subido: solo su nombre y lo leído.
- En la empresa de ejemplo no se puede subir ninguna foto, como tampoco ventas.
### D112 · 2026-12-27 · Elegida por el usuario: previsión de ventas

**Decisión:** se estiman las ventas netas de los 3 meses siguientes, solo con 24 meses completos o más, a partir del mismo mes del año anterior y siempre con su margen de error.

**Motivo:** anticipar los próximos meses sin presentar una estimación como si fuera un dato.

**Detalles del asistente, revisables:**
- Estimación = mismo mes del año anterior × (últimos 12 meses completos ÷ los 12 anteriores). La corrección se limita a entre −50 % y +50 %. Si los 12 anteriores suman cero o menos, no se corrige. Un mes que el año anterior fue negativo se estima en 0.
- Los 3 meses son los que siguen al último completo, aunque los datos sean antiguos. Un mes está completo como en los avisos (D111); el último día se mira en toda la empresa, así que una moneda que se deja de usar cuenta meses a cero. Cada moneda aparte (D24).
- Margen: la cuenta se repite parándose en cada mes desde el 12 (con menos de 15 meses, sin corregir), a 1, 2 y 3 meses. El margen es el error, en porcentaje de lo estimado, que no superan 8 de cada 10 de esas pruebas; los tres horizontes juntos. Si casi todo lo estimado es 0, va en importe. Por abajo no pasa de 0.
- «Error habitual» es la mediana de esos errores.
- Va en el panel, al final, con borde discontinuo y rótulo «Estimación». Respeta el filtro de lugar, no el periodo elegido. No se suma a ventas ni a objetivos, no se exporta y no sale en «Informe».
- No se añade un modelo más complejo. Holt-Winters acertó más con datos sintéticos, pero no parte del mismo mes del año anterior y no hay datos reales con los que confirmarlo (`FORECASTING.md`).

### D115 · 2026-12-27 · Elegida por el usuario: comparación con otras tiendas

**Decisión:** apagada de serie; la activa el propietario en «Ajustes» eligiendo sector. Compara el importe medio, la repetición a 90 días, la tasa de devolución y el crecimiento frente al año anterior, nunca las ventas totales. Solo entre empresas que participan, anónima y con 10 o más en el sector y la moneda, sin contar las de ejemplo ni las de demostración.

**Motivo:** saber si una cifra propia es alta o baja sin que nadie vea datos de nadie.

**Detalles del asistente, revisables:**
- Sectores: alimentación y bebidas; moda y calzado; hogar y decoración; salud y belleza; electrónica e informática; deporte y ocio; libros, juguetes y regalos; bares y restaurantes.
- El trabajador calcula a partir del día 8 el mes anterior. Cada mes se calcula una vez y no se rehace: entrar o salir cuenta desde el siguiente. Si el trabajador no estuvo en marcha, solo se calcula el último mes.
- Cuentan las empresas con los datos de ese mes completos (empiezan el día 1 o antes y llegan al último). No cuentan las de ejemplo, «Empresa de demostración», las que tienen la cuenta compartida (D66) ni las pendientes de borrar.
- **Una sola empresa por propietario y sector** (la más antigua): así nadie junta un grupo con sus propias empresas para deducir las de otros. No impide que alguien cree varias cuentas.
- Cada cifra necesita sus 10 empresas. Se guardan los cuartiles redondeados a enteros (unidades de la moneda o puntos de porcentaje), sin el número de empresas.
- Cifras: las del panel y «Devoluciones» (D78, con 10 ventas). Repetición: la de D100 para los clientes cuya primera compra cae en los 90 días que acaban 90 días antes del fin del mes (10 clientes como mínimo), y solo si hay datos desde al menos 90 días antes de ese grupo.
- «Demostración» se reconoce por el nombre de la empresa o por la cuenta compartida: no hay una marca en la base de datos.
- La ve cualquier miembro si la empresa participa, en «Ajustes». Activarla y dejarla quedan en el registro de actividad.

### D117 · 2026-12-27 · Elegida por el usuario: instalable en el móvil

**Decisión:** se instala como icono en el móvil. Sin conexión no enseña cifras, para no dejarlas guardadas en el teléfono.

**Motivo:** abrirla como una aplicación más sin arriesgar los datos si se pierde el aparato.

**Detalles del asistente, revisables:**
- Manifiesto con el logo «Confluencia» en blanco sobre azul (192, 512 y uno adaptable). El color de la barra sigue al modo claro u oscuro; la pantalla de arranque usa el fondo claro, porque el manifiesto solo admite uno.
- Service worker escrito a mano (`public/sw.js`), sin dependencias. Guarda «Sin conexión», su icono y los archivos compilados de `/assets/`. Nunca `/api` ni páginas: las páginas van siempre a la red.
- El build escribe en `sw.js` una versión calculada de lo publicado: cada publicación instala el nuevo, que borra todo lo anterior. Solo se registra en la versión compilada.
- La API responde con `Cache-Control: no-store`, así que el navegador tampoco guarda sus respuestas. Al cerrar sesión se vacían los datos en memoria, como antes.
- Al publicar, el servidor debe entregar `sw.js` sin caché larga y con la raíz como ámbito.
### D118 · 2026-12-27 · Elegida por el usuario: unir clientes o productos repetidos

**Decisión:**
- Se dice que un código de cliente, o de producto, es el mismo que otro, el principal. Desde ese momento cuentan como uno en todos los análisis, fichas, búsquedas, filtros, listas y descargas.
- **Las líneas importadas no se tocan nunca,** y separar los códigos deja todo exactamente como estaba.
- La aplicación sugiere parecidos y decide una persona; también se puede unir a mano. **Nada se une solo.** Lo descartado no vuelve a salir.
- Lo hacen el propietario y los administradores, en «Ajustes». Queda en el registro de actividad (D116), sin códigos de cliente.

**Motivo:** el mismo cliente con dos códigos parece dos clientes que compran poco, y un producto con dos códigos, dos que venden la mitad.

**Cómo** (elegido por el asistente, revisable): la equivalencia se guarda en `merged_codes` y se aplica al leer las ventas, en un único punto (`DATA_MODEL.md` §4). **No hace falta recalcular nada en segundo plano:** los totales precalculados (T14) no llevan clientes ni productos, y los resultados guardados (D68) se descartan al unir o separar. Se descartó recalcular solo lo afectado: habría un rato con cifras a medias.

**Detalles del asistente, revisables:**
- **Sin cadenas ni ciclos:** si A está unido a B y B se une a C, los dos cuentan como C. Si después se separa B, A se va con él: es lo que había antes de unir B con C. Para unir a otro un código que ya está unido, primero se separa.
- **El nombre de un producto unido** es el más frecuente entre todos sus códigos, como en D35, y no por fuerza el del principal. Su categoría, igual.
- **El correo de un cliente unido** (D107) es uno: el de su venta más reciente que lo traiga.
- La unión no depende de las cargas: vale para lo que se importe después con el código original, y sigue ahí si se revierten sus ventas. Por eso el código de un cliente unido se conserva hasta que se separa o se borra la empresa.
- Solo se unen códigos con alguna venta confirmada. Hasta 10.000 de cada tipo por empresa.
- El aviso de líneas repetidas (D69) sigue mirando los códigos originales: compara archivos, no clientes.
- En la descarga de todos los datos (D96), «Cliente» y «Código de producto» son los originales, y otras dos columnas llevan los principales.
- La ficha de un cliente y la evolución de un producto dicen qué códigos reúnen. Lo ven todos los papeles. Un enlace con el código de uno unido abre el principal.
- En la empresa de ejemplo se puede probar. Con la prueba terminada (D94), no se une ni se separa; lo unido sigue unido.
- El registro sí dice los códigos de producto.
- **Qué se sugiere, en productos:** el mismo nombre salvo mayúsculas, tildes, espacios y signos; las mismas palabras en otro orden; o una sola palabra, de cuatro letras o más, con una letra distinta, de más, de menos o cambiada de sitio. Un número distinto no es una errata: «Vela 10» y «Vela 12» no se sugieren.
- **En clientes:** el mismo código salvo mayúsculas, espacios y ceros a la izquierda; o el mismo correo, sin enseñarlo. Si lo comparten más de 5 clientes, no se sugiere: será el de la tienda.
- **Límites:** 30 sugerencias a la vez, los 20.000 productos con más líneas de venta y 3 segundos por búsqueda. Si algo queda sin mirar, la pantalla lo dice. No se comparan todos con todos: se agrupan por una clave que comparten los parecidos.
- Se propone de principal el que tiene más líneas de venta, y se puede elegir el otro.
- **Tiempos** (489.973 líneas; 500 clientes y 500 productos unidos; 32 consultas, sin resultados guardados): 21,5 s en total antes del cambio y 18,8 s después; la diferencia a favor es ruido de la máquina. Repetidas alternando el código de antes y el de ahora, casi todas quedan dentro del 20 %. Las que más suben son «se compran juntos» (de 14 a 20 % con el mismo resultado; de 0,7 a 1,1 s cuando, al unir, encuentra compañeros que antes no había) y algunas de menos de 0,3 s, que varían unas decenas de milésimas.
- **Ese tiempo depende de las estadísticas de la tabla de uniones.** Sin `n_distinct` y el `ANALYZE` al unir y al separar, los análisis de productos tardaban entre 3 y 7 veces más.

### D119 · 2026-12-27 · Elegida por el usuario: español, inglés y francés

**Decisión** (mejora 24):
- La aplicación, las descargas y los correos están en español, inglés y francés. **Cada persona elige el suyo**, y se guarda en su cuenta. La primera vez, el de su navegador; si no es ninguno de los tres, español.
- **Ninguna cifra cambia con el idioma**, ni sus decimales: solo cómo se escribe.
- En español no cambia ningún texto ni ninguna descarga.

**Motivo:** poder ofrecerla fuera de España, y a empresas con personas que no leen español.

**Cómo** (elegido por el asistente, revisable): sin bibliotecas. El texto español es la clave, y las traducciones van en JSON, por carpetas. Un comprobador, dentro de los tests, no deja que falte ninguna. Guía y glosario: `I18N.md`.

**Detalles del asistente, revisables:**
- **Se elige** en el menú de la persona, al entrar y en la presentación. Con sesión manda el de la cuenta, en cualquier navegador. Si se acaba de elegir antes de entrar, ese pasa a ser el de la cuenta. La cuenta compartida de la demo (D66) no guarda ninguno: cada visitante, el suyo.
- **Los correos van en el idioma de quien los recibe.** Si aún no ha elegido, en el del navegador que lo pide; una invitación, en el de quien invita; y el informe, en español.
- **Lo que se guarda:** las incidencias de una carga y el motivo de una fallida se guardan en español y, además, como texto y datos, para decirlos en el idioma de quien las lee. Las anteriores se siguen leyendo en español. Los resultados guardados (D68) lo están una vez por idioma, porque llevan definiciones y motivos ya escritos.
- **El CSV en inglés** va separado por «,» y con punto decimal; en francés, igual que en español. Las fechas del CSV no cambian.
- **El inglés es el británico:** escribe el día antes que el mes, como las otras dos, y no hay dos formatos de fecha que confundir. El francés trata de *vous*.
- Un programa que use la API sin decir idioma (`Accept-Language`) recibe español, como hasta ahora.
- No se traducen los nombres y datos de cada empresa, los de la empresa de ejemplo, los registros ni los mensajes para quien administra el servidor.
- La página «Sin conexión» lleva dentro los tres idiomas. Hay un manifiesto por idioma; una aplicación ya instalada conserva la descripción con la que se instaló.
### D99 · 2026-12-28 · Elegida por el usuario: informes a medida

**Decisión:** «Informes» deja agrupar las ventas por una o dos cosas y elegir las cifras, partiendo siempre de un informe ya hecho. Cada informe es de quien lo crea, que puede compartirlo con la empresa. Se descarga en Excel o CSV y se imprime.

**Motivo:** ver una combinación que ninguna pantalla trae, sin un constructor vacío ni las demasiadas opciones que se critican en otras aplicaciones.

**Detalles del asistente, revisables:**
- **Lista cerrada** de agrupaciones (día, semana, mes, trimestre, año, producto, categoría, marca, proveedor, país, región, tienda, canal, vendedor, forma de pago y cliente) y de cifras. De la petición solo llegan sus claves. Trimestre y año son los naturales, como en impuestos (D101).
- **Ocho informes ya hechos:** ventas por mes, productos y su margen, mejores clientes, ventas por tienda y mes, por proveedor, impuestos por mes, productos que hace tiempo que no se venden y ventas por país. «Hace tiempo que no se venden» ordena por la última venta; no usa la regla de «parado» de las existencias (D102).
- **El total se calcula aparte,** con las mismas líneas sin agrupar, y coincide con el del panel. Los descuentos en su propia línea van en su fila «Descuentos» al agrupar por producto o categoría (D34).
- **No se ofrecen** dos agrupaciones de tiempo, el importe medio ni los descuentos por producto o categoría, los clientes por cliente ni los productos por producto. El margen y el coste, solo si las ventas traen coste (D79).
- Los filtros son los de las demás pantallas: país, región, tienda, canal, vendedor, proveedor, marca y forma de pago.
- Hasta 10 columnas, 10.000 filas por moneda (la pantalla las enseña de 50 en 50 y al imprimir, hasta 1.000) y 20 segundos de consulta.
- **Velocidad:** solo se lee lo que piden las columnas elegidas; el total de lo que se suma sale de las filas; pedidos, clientes y productos distintos se cuentan aparte, quitando antes los repetidos, para que PostgreSQL lo reparta entre hasta 4 procesos. No usan los totales diarios precalculados: no hizo falta.
- Medido el 28/12/2026 en el equipo de desarrollo (16 núcleos), con 560.000 líneas, dos años enteros y códigos unidos; las cifras son las mismas antes y después:

| Informe | Antes | Después |
| --- | --- | --- |
| Ventas por mes | 5,9 s | 0,4 s |
| Productos y su margen | 4,1 s | 0,6 s |
| Mejores clientes | 4,4 s | 0,9 s |
| Ventas por tienda y mes | 6,3 s | 0,7 a 1,4 s |
| Por proveedor | 5,2 s | 0,4 s |
| Impuestos por mes | 5,7 s | 0,2 s |
| Productos que hace tiempo que no se venden | 4,3 s | 0,4 s |
| Ventas por país | 3,7 s | 0,7 s |
| Por día, categoría, tienda, región o marca y país | 3,2 a 5,1 s | 0,4 a 1,1 s |
| Producto y mes (91.000 filas) | 6,0 s | 2,0 s |
| Cliente con 8 columnas (20.000 filas) | 3,2 s | 1,9 a 2,4 s |
| Producto y tienda con pedidos y clientes (30.000 filas) | 5,2 s | 2,3 a 3,7 s |

- **Los dos últimos pueden pasar de 2 s:** miles de filas y varias cuentas de distintos a la vez.
- El gráfico, solo si se agrupa únicamente por tiempo: la primera cifra, con hasta 1.000 periodos.
- **Se guardan como las vistas (D103),** con la pantalla «report»: mismas reglas para compartir, cambiar y borrar; hasta 50 informes por persona y empresa, aparte de las 50 vistas. Duplicar es «Guardar como nuevo».
- Ver un informe lo puede cualquiera; descargarlo, quien puede exportar (D72). Imprimir, cualquiera, como en «Informe».
- La sección se llama «Informes a medida» en el menú, para no confundirla con «Informe» (D90).

### D113 · 2026-12-28 · Elegida por el usuario: descargas programadas

**Decisión:** cada miembro puede recibir por correo, cada semana o cada mes, el Excel de un informe a medida suyo o compartido. Solo miembros: dejan de enviarse a quien sale de la empresa.

**Motivo:** tener las cifras sin entrar a descargarlas.

**Detalles del asistente, revisables:**
- Mismas reglas de envío que el informe por correo (D90): semana o mes completos en la zona de la empresa, desde las 8, esperando a los datos (3 o 7 días), una vez por periodo y reintentando si el correo falla. Sin ninguna venta en la semana o el mes, no se manda.
- El periodo del informe se cuenta hasta el último día de la semana o el mes que se envía: «Últimos 12 meses» son los 12 que acaban ahí y «Mes pasado», el mes que se envía o, en los semanales, el último completo. Unas fechas elegidas no cambian.
- Solo a la dirección de la propia persona. Deja de enviarse al salir de la empresa, al borrar el informe, al dejar de compartirlo o al perder el permiso de exportar (D72). Quien pasa a lector y vuelve a analista lo recibe otra vez.
- Hasta 10 por persona y empresa. La cuenta compartida (D66) no puede; con la prueba terminada no se programan nuevas, pero las que hay siguen, como la descarga (D94).
- El adjunto llega hasta 5 MB; si pesa más, el correo lleva solo el enlace a la pantalla.
- Si el informe agrupa por cliente, se avisa al programarlo: el archivo lleva sus identificadores.
- Cada correo trae un enlace para dejar de recibirlo sin entrar, que pide confirmar. Queda en el registro de actividad.
- Un informe que no se puede calcular (ya no hay costes, o tarda demasiado) no se vuelve a intentar hasta el periodo siguiente.
### D109 · 2026-12-27 · Elegida por el usuario: preguntar desde un asistente de IA

**Decisión:**
- Un asistente como Claude o ChatGPT puede consultar las cifras de una empresa por MCP. **Solo lectura, apagado de serie,** con una clave que crea el propietario en «Ajustes».
- **Cifras agrupadas.** Los clientes, solo si se activa un segundo interruptor al crear la clave. Nunca el correo de un cliente ni el nombre de un archivo.
- **Las cifras las calcula InsightFlow:** cada herramienta pide lo mismo que una pantalla, y añade el periodo, la moneda, la definición de cada cifra y los avisos (hasta qué día hay datos, meses sin terminar).

**Motivo:** hacer preguntas con palabras, sin que el asistente invente las cifras y sin que InsightFlow envíe nada por su cuenta.

**Detalles del asistente, revisables:**
- **La clave** se parece a las de subida (D93): se enseña una vez, se guarda solo su SHA-256, se ve su último uso y se revoca. Está en otra tabla y ninguna vale en el sitio de la otra. Va en `Authorization`, nunca en la dirección.
- **Vale mientras quien la creó sea propietario.** Si deja de serlo, si se borra su cuenta o si la empresa se cierra, deja de valer. La cuenta compartida de desarrollo (D66) no puede usarlas.
- El interruptor de los clientes no se cambia después: se revoca la clave y se crea otra. Así una clave que ya está en un asistente no gana permisos sin que se vea.
- Con la prueba terminada (D94), las claves siguen leyendo, como las pantallas, y se pueden revocar; no se crean más.
- **Un código de cliente que es un correo,** como en Shopify, sale cambiado por `cliente-…`: es siempre el mismo con esa clave, sirve para pedir su ficha y no permite sacar el correo. Los correos escritos en cualquier otro campo salen como «[correo oculto]». Filtrar por un vendedor cuyo nombre es un correo no es posible desde un asistente.
- Los números de pedido van con los clientes: con el interruptor apagado no salen.
- Los nombres de los vendedores sí salen con una clave normal, y la pantalla lo dice.
- **Límites:** 60 peticiones por minuto y clave (en la memoria de cada proceso), 100 filas por lista diciendo cuántas faltan, y 400 puntos por evolución.
- Los nombres vienen de archivos y podrían llevar instrucciones escondidas. Las descripciones avisan de que son datos. No es una garantía, pero la clave no puede cambiar nada.
- Crear y revocar una clave queda en el registro de actividad (D116), y si incluye a los clientes. Las preguntas no se apuntan una a una.
- **No están** los pronósticos, los impuestos, la conciliación ni la comparación con otras tiendas.
- **ChatGPT en la web no se puede conectar todavía:** su documentación (27/12/2026) solo admite OAuth o ninguna clave. Su aplicación de ordenador y Codex, sí. Los pasos, en `AI_ASSISTANT.md`.

### D120 · 2026-12-28 · Elegida por el usuario: comparar cada fila con otro periodo

**Decisión** (propuesta 3 de `MARKET_RESEARCH_3.md`):
- **Dónde:** en las listas de productos, categorías, clientes, países, regiones y tiendas (y canales, vendedores, proveedores, marcas y pagos), y en los informes a medida. También en sus descargas y en los correos programados.
- **Qué se ve:** en cada fila, la cifra del otro periodo y la diferencia. En las listas, de las ventas netas; en los informes, de todas las columnas menos la última venta.
- **Lo que se vendió en el otro periodo y nada en este sale con 0.** Así las diferencias de las filas suman la del total.

**Motivo:** el panel decía cuánto habían cambiado las ventas, pero las listas no decían de quién. Esconder lo que ya no se vende escondería las peores caídas.

**Detalles del asistente, revisables:**
- **Sin elegirlo no se compara:** las listas y los informes de siempre no cambian. Se elige entre el periodo anterior, el mismo del año anterior y otras fechas, con las reglas del panel (D26, D74, D75 y D86): si los datos no cubren entero el otro periodo, no hay comparación y se dice por qué.
- **La variación en %** solo sale si la cifra anterior es mayor que 0. La de un porcentaje se da en puntos.
- **Se puede ordenar por la diferencia,** para ver primero lo que más cae.
- **Clientes:** la lista solo lleva a los que entran en el RFM (D28). Al comparar se añaden los que compraron en el otro periodo y ahora no entran, sin puntuaciones ni segmento y con sus ventas netas de ahora, que son 0 o negativas. Con un segmento elegido no se añade a nadie.
- **Informes por fechas:** con el año anterior, cada día, mes, trimestre o año va con el suyo; en los demás casos, y siempre por semanas, el primero con el primero, el segundo con el segundo… Cada fila dice con cuál se compara. Lo que sobre del otro periodo sale en su propia fila.
- Cada producto o texto se llama como en el periodo elegido; si solo está en el otro, como en ese.
- Ni la ficha de un cliente, ni las devoluciones, ni las respuestas del asistente comparan fila a fila.

### D121 · 2026-12-28 · Elegida por el usuario: qué deja de comprar cada cliente

**Decisión** (propuesta 4 de `MARKET_RESEARCH_3.md`). Dos listas en «Clientes», y la segunda también en la ficha de cada uno:
- **Compran menos:** los clientes cuyas ventas netas de los **últimos 3 meses** son al menos un **30 % menores** que las de los mismos 3 meses del año anterior. Hacen falta 15 meses de datos.
- **Productos que han dejado de pedir:** un cliente y un producto, con la regla de D76. Lo compró en **3 días distintos o más** y lleva sin comprarlo **más del doble de su intervalo habitual**, al menos **30 días y menos de 12 meses**.

**Motivo:** D76 solo ve a quien se va del todo. Quien sigue comprando pero cada vez menos, o deja un producto, no salía en ninguna parte. Comparar con el año anterior quita el efecto de la temporada.

**Detalles del asistente, revisables:**
- **Las dos son de clientes que siguen comprando.** Quien cumple D76 está en su lista y no se repite en estas.
- «Compran menos» pide alguna venta en los últimos 3 meses y unas ventas netas mayores que 0 en los del año anterior. Los 3 meses acaban el último día con ventas de la empresa. Va primero quien más dinero ha dejado de gastar.
- Un producto solo cuenta como dejado si el cliente ha vuelto a comprar otra cosa después.
- Los productos van sin descuentos (D34), y por sus ventas netas de los 12 meses hasta la última vez que los pidió.
- No se sabe por qué lo dejó: puede que se agotara o que ya no se venda. El filtro por lugar cuenta (D67); el periodo, no.

### D122 · 2026-12-28 · Elegida por el usuario: objetivos por tienda y vendedor

**Decisión** (propuesta 7 de `MARKET_RESEARCH_3.md`; amplía D89): además del de toda la empresa, se puede fijar un objetivo de cada mes y moneda a cada tienda y a cada vendedor.
- **Son independientes.** Cada uno se fija por separado y se pueden poner solo a algunos. «Ajustes» dice cuánto suman en el año los de las tiendas y los de los vendedores frente al de la empresa, y no cambia ninguno.

**Motivo:** calcular el de la empresa como la suma obligaría a poner objetivo a todas las tiendas.

**Detalles del asistente, revisables:**
- Lo demás, como en D89: ventas netas, el mes del último día con ventas de la empresa, en blanco no hay objetivo, y solo lo cambian el propietario y los administradores.
- Una tienda o un vendedor es su texto en el archivo, sin distinguir mayúsculas ni espacios (D80). «Sin tienda» y «Sin vendedor» no pueden tener objetivo.
- Si se revierten sus cargas, el objetivo se conserva y se puede cambiar o borrar.
- El panel los enseña debajo del de la empresa, primero los que van más lejos de llegar. El informe del mes y el correo siguen llevando solo el de la empresa.

### D123 · 2026-12-28 · Elegida por el usuario: descuentos con motivo

**Decisión** (propuesta 6 de `MARKET_RESEARCH_3.md`): el perfil puede leer el cupón o la promoción de cada línea (`discount_reason`). «Devoluciones» gana la vista «Promociones»: en cuántos pedidos se usó cada una, cuánto se descontó y qué vendieron.
- **Lo que dejó es el pedido entero:** las ventas netas de todos los pedidos en los que se usó. Un pedido con dos promociones cuenta en las dos, así que las filas no se suman, y la pantalla lo dice.

**Motivo:** un cupón se aplica al pedido. Contando solo sus líneas, el que viene en su propia línea saldría sin ventas.

**Detalles del asistente, revisables:**
- Los descuentos en su propia línea y los que ya van restados en el precio salen en columnas distintas y no se suman (D78).
- El motivo se guarda como venía y se agrupa sin distinguir mayúsculas ni espacios (D55). Los descuentos sin motivo van en «Sin motivo».
- **Varios códigos en una misma celda cuentan como una promoción propia** («VERANO10, ENVIO»): el archivo no dice cuánto descontó cada uno.
- Un código sin descuento, como uno de envío gratis, también cuenta como usado.
- Un pedido son sus líneas del periodo con el mismo número. Una devolución solo resta si lleva ese número. De las líneas sin número de pedido se cuenta solo la línea, y entonces no se da el número de pedidos.
- No dice cuánto se habría vendido sin la promoción: no se puede saber.
- El motivo se puede completar hacia abajo dentro del pedido (D97).

### D124 · 2026-12-28 · Elegida por el usuario: modelos, tallas y colores

**Decisión** (propuesta 5 de `MARKET_RESEARCH_3.md`): el perfil puede leer tres datos opcionales más: el modelo (`product_model`), la talla (`product_size`) y el color (`product_color`).
- **Solo de columnas:** nunca se deducen del nombre del producto. Sin modelo no se agrupa.
- **Vista aparte:** en «Productos», «Ver por» gana «Modelos». Al abrir uno salen sus tallas y colores, con ventas y existencias. La lista de productos no cambia, ni sus grupos A, B y C.

**Motivo:** «Camiseta - M / Rojo» no siempre se parte por el mismo sitio, y un nombre con guion acabaría en un modelo que no existe.

**Detalles del asistente, revisables:**
- Los tres se agrupan sin distinguir mayúsculas ni espacios (D55), con «Sin modelo», «Sin talla» y «Sin color». Las cifras son las de los productos: sin descuentos (D34).
- Las existencias son las de la última foto (D102), por código. Un código es del modelo, la talla y el color con los que se ha vendido.
- Una talla con existencias y sin ventas en el periodo también sale, con 0. Una que no se ha vendido nunca no sale: el archivo de existencias no dice de qué modelo es.
- Si un mismo código se vende en varias tallas o colores, sus existencias no se pueden repartir: salen solo en el total del modelo. Si se vende en varios modelos, no salen.

### D125 · 2026-12-28 · Elegida por el usuario: el periodo al entrar es el mes en curso

**Decisión** (cambia D27): todas las secciones se abren con el mes del último día con ventas, del día 1 a ese día, frente a los mismos días del año anterior. El periodo, la comparación y los filtros se mantienen al cambiar de sección.

**Motivo:** si el periodo se mantiene, hace falta uno solo. Este cuadra con el objetivo del mes (D89); con «Últimos 30 días», la primera pantalla tendría dos cifras de ventas distintas. En los primeros días del mes hay pocos datos: los demás atajos siguen a mano.

**Detalle del asistente, revisable:** sin ventas en esos días del año anterior, se compara con los mismos días del mes anterior, y se dice.

### D126 · 2026-12-28 · Elegida por el usuario: orden de «Qué mirar esta semana»

**Decisión:** un asunto por tipo, siempre en este orden: avisos (D111), existencias que se acaban (D102), clientes que se pierden (D76), clientes que compran menos (D121) y productos que se paran (D83). Un tipo sin nada que contar no sale.

**Motivo:** ordenar por dinero obligaría a comparar importes que no son lo mismo: ventas pasadas, coste de existencias y ventas perdidas.

### D127 · 2026-12-28 · Elegida por el usuario: si el mes va por delante o por detrás del objetivo

**Decisión** (amplía D89): lo que tocaría llevar es el objetivo por la parte del mes que el año anterior se había vendido hasta ese mismo día. Lo calcula el backend. Si ese mes del año anterior no está completo en los datos, se reparte por días, y la pantalla lo dice.

**Motivo:** hay meses con campaña. En la demostración, a 20 de diciembre el año anterior se llevaba el 67,5 % del mes: tocarían 247.048 de 366.200 EUR y se llevan 248.962, así que va 1.914 por delante. Repartido por días saldrían 12.704.

**Límite:** la campaña que cambia de fecha de un año a otro, como Semana Santa, desplaza la comparación.

### D128 · 2026-12-28 · Elegida por el usuario: los grupos de clientes se describen por lo observado

**Decisión:** en lugar de «Segmento 1», cada grupo lleva una frase con lo que lo distingue, como «Compran a menudo y gastan más». La frase la da una regla del backend a partir de las medianas de cada grupo. No cambia cómo se forman.

**Motivo:** `InsightFlow.md` §7.5 no quiere nombres comerciales, y un número no dice nada a quien tiene una tienda.

### D129 · 2026-12-28 · Elegida por el usuario: dos importes medios, dos nombres

**Decisión:** el de «Por qué han cambiado las ventas» pasa a llamarse «Importe medio antes de devoluciones». El del panel sigue como «Importe medio por pedido». No cambia ningún cálculo.

**Motivo:** con el mismo nombre, la misma página decía 124,44 y 129,58.

### D130 · 2026-12-28 · Propuesta del asistente, revisable: con qué se compara si no se elige nada

**Decisión** (completa D125; cambia D74 y D120):

- **De entrada se compara con los mismos días del año anterior.** Si los datos no llegan tan atrás, un periodo que empieza el día 1 y cabe en un mes se compara con los mismos días del mes anterior, y cualquier otro, con el periodo anterior.
- **Las listas de productos, clientes, países y tiendas también comparan de entrada.** Antes había que pedirlo (D120). Los informes a medida siguen sin comparar si no se elige.
- **«Nada» es una opción más.** Lo elegido va siempre en la dirección: `comparar=anterior`, `anual`, `fechas` o `nada`.
- **Las vistas guardadas de antes se abren como se guardaron.** Las nuevas guardan `comparar=auto` si no se eligió comparación.
- **Un producto abierto desde el buscador** enseña toda su historia, y ese periodo no pasa a las demás pantallas.

**Motivo:** si los filtros pasan de una pantalla a otra, todas tienen que entender lo mismo por «sin elegir».

**No cambia ningún cálculo:** la API ya comparaba así cuando se le pedía.

### D131 · 2026-12-29 · Propuesta del asistente, revisable: qué enseña «Hoy»

Completa D125 a D127 y T58. El backend decide qué sale y con qué color; la pantalla solo lo dibuja.

**La frase de arriba** da las ventas del periodo y su cambio, y nombra las dos categorías que más suman y las dos que más restan (D108). Sin categorías, los productos. Con varias monedas da sus importes, sin sumarlos ni compararlos (D24).

**La tabla de colores**
- Filas: las 8 categorías que más venden entre los dos periodos, para que también salga lo que se ha dejado de vender. Si ninguna venta trae categoría, los productos.
- Columnas: todas las tiendas juntas y las 5 que más venden. Con una sola tienda, solo el total.
- Color: tres tonos, desde un 3 %, un 15 % y un 35 % de cambio, sobre la cifra redondeada que se ve. Dice cuánto cambia, no si es bueno.
- Lo que antes no se vendía es «Nuevo», sin color. Sin otro periodo, la tabla enseña las ventas, sin colores.
- Las cifras son las de las categorías: sin descuentos, que no son de ningún producto.

**El mes, día a día**
- Son las ventas sumadas desde el primer día. Si el periodo empieza el día 1 y cabe en un mes, se dibuja el mes entero.
- El objetivo solo sale en un mes y sin filtros: es de toda la empresa.
- Con más de 366 días no sale, y queda la evolución por meses.

**«Qué mirar esta semana»** (D126)
- De los avisos, el más reciente y cuántos hay. Con un filtro de lugar no salen, porque son de toda la empresa.
- Existencias: los productos que se acaban en menos de 14 días, lo mismo que marca «Existencias».
- Los recuentos son los de la moneda en la que más se vende.
- No depende del periodo elegido.

**El objetivo** (D127) sigue a la vista con filtros o con otro periodo, y entonces dice que es el del mes y el de toda la empresa. Si el año anterior no permite repartirlo (la parte vendida no queda entre 0 y 1, por ejemplo con más devoluciones que ventas), se reparte por días. Un mes acabado ya no va por delante ni por detrás: dice cuánto faltó o cuánto se pasó.

**Importes:** en los titulares y resúmenes, sin céntimos y con símbolo (248.962 €); en las tablas, con céntimos.

### D132 · 2026-12-29 · Propuesta del asistente, revisable: «Productos», «Clientes» y sus fichas

Completa D128, del usuario. Ningún cálculo anterior cambia.

**«Productos»**
- Cuatro vistas: modelos, productos, categorías y los que se paran. Con modelos en los datos se empieza por ellos; si no, por productos.
- En el ordenador, la lista queda a un lado y lo elegido al otro. En la tableta y el móvil, lo elegido es su propia página.
- Lo elegido va en la dirección, así que se puede enlazar y guardar en una vista. Las listas enseñan 25 filas de entrada.
- Un producto es del modelo que traen más líneas suyas; a igualdad, el primero por orden alfabético.
- «Modelos que se compran juntos» usa la regla de D105, contando cada modelo como un producto.
- Un enlace desde «Clientes» o «Existencias» abre el producto con toda su historia, como el buscador (D87): lo que se ha dejado de pedir puede no tener ventas en el periodo puesto.

**«Clientes»**
- Tres vistas: *Lista*, con los grupos como filtro; *A recuperar*, con los que se pierden, los que compran menos y lo que han dejado de pedir; y *Comportamiento*. La vista y el grupo van en la dirección, y se guardan en una vista (cambia D103, que no guardaba el segmento).
- Las puntuaciones, la silueta y K-Means quedan en «¿Cómo se calculan los grupos?», plegado. Las puntuaciones de cada cliente están en su ficha, plegadas, y en la descarga. La lista ya no se ordena por ellas.

**Cómo se llama cada grupo (D128)**
- Se comparan las medianas del grupo con las de todos los clientes. Cuenta como distinto lo que es al menos vez y media, o menos de dos tercios; en la última compra, además, con 7 días o más de diferencia.
- Se dice, por este orden: cuántas veces compran, cuánto gastan y cuánto hace que vinieron. Sin nada distinto, «Compran como la mayoría».
- Si dos grupos salieran con el mismo nombre, llevan además lo que gasta cada uno.
- En la descarga, la columna «Segmento» se llama «Grupo».

**La ficha de un cliente** empieza por cada cuánto compra y cuánto lleva sin hacerlo, con toda su historia. Usa la regla de D76:
- *Es normal* hasta el doble de su intervalo habitual, y siempre con menos de 30 días.
- *Se está perdiendo* a partir de ahí, y *se ha perdido* si hace 12 meses o más.
- Con compras en uno o dos días no se dice si es normal: aún no se sabe.
- Los filtros están plegados, salvo que se llegue con un país, una región o una tienda.

**Las notas de los gráficos** (D104) se leen en su marca. La lista de debajo está plegada en todas las pantallas.

### D133 · 2026-12-29 · Propuesta del asistente, revisable: importar un archivo

Completa D36 a D42 y D97. Nada cambia en cómo se importa una línea.

**Un archivo que se reconoce**
- Antes de importarlo se enseña qué trae: ventas netas de cada moneda (nunca sumadas, D24), primer y último día, y cuántas ventas y pedidos. Son las cifras que tendría en los análisis.
- Se leen como mucho las primeras 20.000 filas, unos 2 segundos. Si el archivo tiene más, se dice; al importarlo se leen todas.
- Si no se puede calcular, se puede importar igual.

**Un archivo que no se reconoce**
- Primero, «¿De qué programa viene?». Las tiendas en línea salen siempre. Los ejemplos con datos inventados, solo si el archivo es suyo.
- Si el programa elegido no encaja, se dice qué columnas le faltan y cómo sacar el archivo correcto.
- Un perfil de la empresa al que le falten hasta 3 columnas se enseña desplegado: lo más probable es que el archivo haya cambiado.

**Qué es cada columna**
- Sale una fila por columna del archivo, con ejemplos. Antes salía una por cada dato posible.
- Los decimales se deducen de los valores: «10,50» solo puede llevar coma. «1.234» no lo aclara, y entonces se pregunta. Si unas columnas usan coma y otras punto, también.
- El formato de las fechas se deduce si solo uno las lee todas. Con «03/04/2025» se pregunta si va primero el día o el mes. Una fecha imposible, como «2025-02-30», no cuenta para deducirlo: dará su error al importar.
- Lo deducido se dice con un ejemplo y se puede cambiar en «Cómo se lee el archivo». No contradice D97: nada dudoso se da por bueno.
- La moneda, los impuestos, los estados y las devoluciones se siguen preguntando, sin nada marcado en las devoluciones (D38).

**La página de una carga**
- Los pasos siguen a la vista hasta confirmar o descartar. Descartar pide confirmación.
- Una carga en cola suele empezar en segundos. A partir de 3 minutos se dice que tarda más de lo normal y a quién avisar.
- Al confirmar, enlaza con «Hoy», «Productos» y «Clientes» en los días de esas ventas.

**El archivo de muestra** lleva ventas inventadas, con las cabeceras, los decimales y las fechas del idioma de quien lo descarga.

### D134 · 2026-12-29 · Propuesta del asistente, revisable: «Ventas», «Informes», «Ajustes» y la entrada

**«Ventas»**
- La tienda, el país o la región elegida va en la dirección y se guarda en las vistas, como en «Productos» (D132). En el ordenador se ve al lado de la lista; en el resto, en su propia página.
- «Cuándo se vende menos» solo mira el horario habitual de cada día de la semana: de la primera a la última hora con ventas en al menos la mitad de esos días del periodo. Una venta suelta de madrugada no es una hora floja. «Cuándo se vende más» y la tabla no cambian.

**Periodos incompletos**
- En «Devoluciones», el informe del mes y los informes a medida, una columna con datos de solo una parte de sus días sale más clara, y se dice.

**Listas cortas de entrada**
- «Existencias» enseña 8 productos que se acaban y 8 parados; las listas largas, de 25 en 25. En «Impuestos», cada mes sale plegado, con su total, y en el papel siempre entero.

**«Ajustes»**
- Se reparte en seis páginas: Empresa, Objetivos, Archivos, Conexiones, Miembros, y Copia y borrado. Los permisos no cambian: cada persona ve las suyas. El registro de actividad pasa a «Miembros».
- Los enlaces antiguos a un apartado, como `/ajustes#targets-title`, llevan a su página.
- Al crear una empresa se propone la zona horaria del dispositivo, en vez de Europe/Madrid siempre. Si el dispositivo dice «UTC» o nada, se propone Europe/Madrid (D24).

**Importes**
- Los avisos, los totales de los objetivos y las frases que abren «Horarios», «Devoluciones», «Existencias» y el informe del mes van sin céntimos y con el símbolo de la moneda. Lo demás los conserva: listas, tablas, impuestos y descargas. (Los totales que abren las listas, desde D135, también van sin céntimos.)

### D135 · 2026-12-30 · Propuesta del asistente, revisable: el repaso final del rediseño

**Importes**
- Los totales que abren las listas van sin céntimos. En toda la aplicación, el símbolo de la moneda («€») en vez de su código, y el signo menos de verdad («−»). Con una sola moneda no se repite «en EUR» en cada apartado. Las tablas y las descargas conservan los céntimos.

**«Hoy»**
- «Qué mirar esta semana» empieza por lo que falta para fiarse de las cifras: las cargas sin confirmar y, si han pasado 8 días o más sin ventas importadas, cuántos faltan. Después, los asuntos en el orden de D126.
- La tabla de colores se puede ver en % o en dinero. El color no cambia: sale siempre del porcentaje (D131).
- Sin objetivo para el mes, se ofrece ponerlo a quien puede, salvo en un mes ya pasado.
- El gráfico diario solo lleva el nombre de los años si el periodo cae entero en uno. Si no, «Ahora» y «Un año antes».

**Lo que se confirma**
- Cambiar el papel de una persona pide confirmación y explica qué podrá hacer.
- Una carga con líneas que ya están en otra no propone confirmarla: «Confirmar de todos modos» es secundario y pregunta antes. Sigue sin omitir ninguna línea (D69).
- Al salir con cambios sin guardar en los objetivos o en un perfil nuevo, se avisa. El botón «Atrás» del navegador no está cubierto.

**Importar y cuadrar**
- Antes de leer el archivo se comprueban la extensión y los 50 MB, y si se sueltan varios se dice que van de uno en uno.
- «Cuadrar con tu programa» propone el último mes entero con ventas.

**Filtros y buscador**
- Si una pantalla no admite el filtro de lugar que está puesto, lo dice.
- «A recuperar» y «Se paran» no dependen del periodo: en lugar del botón, dicen hasta qué día llega la historia.
- El buscador encuentra las pantallas por otros nombres («IVA», «stock»), y las tiendas, vendedores y marcas, que abren «Hoy» solo con sus ventas.

**Clientes, productos y horarios**
- Con menos de 90 días de periodo se avisa de que es poco para distinguir los grupos de clientes, con un enlace a los últimos 12 meses. La regla de los grupos no cambia.
- Los grupos A, B y C de los productos se llaman «Altas», «Medias» y «Bajas» por sus ventas.
- «Horarios» dice por separado el mejor día y la mejor hora, porque no tienen por qué coincidir.

### D136 · 2026-12-30 · Pedido por el usuario: la página de presentación, con el aspecto de la aplicación

El usuario pidió que la presentación (T53) tuviera el mismo estilo que la aplicación (T58). Deja de tener colores y letra propios: usa los de `app.css`, y `landing-theme.css` e Inter desaparecen. Lo que dice, sus direcciones y sus botones siguen igual, salvo lo de abajo.

**Detalles del asistente, revisables**
- **La portada enseña el mapa de colores,** no una captura: categorías por tiendas, con los doce meses del año para elegir y un botón para verlos seguidos.
- **Cada mes se compara con el anterior,** y no con el del año pasado, para que se vean las temporadas. En la aplicación se elige con qué comparar.
- **Los datos son de «Lindera Moda»,** la marca inventada de `DEMO.md`, y no de Online Retail, que no trae tiendas ni categorías. La página lo dice junto al mapa y en el pie. Ya no hace falta citar Online Retail ahí; en el README, sí.
- **Las cifras no están escritas a mano:** `npm run demo:presentacion` carga la marca en la base de datos de pruebas y guarda lo que contesta la API, con las pantallas.
- **Sobre el petróleo, el mapa usa tonos propios** en los dos modos: lo que no cambia se apaga, y destaca lo que más cambia.
- **El orden:** primero lo que contesta y después cómo se importa. Se añade la pregunta «¿Cómo va el mes?».

## Decisiones técnicas

### T1 · 2026-12-16 · Catálogo de países con `pycountry`

**Decisión:** los nombres y códigos de países salen de la librería `pycountry`, que mantiene la norma ISO 3166 con traducciones a varios idiomas.

**Motivo:** escribir a mano unos 250 países en inglés y en español sería propenso a errores y habría que mantenerlo. Alternativa sencilla descartada: una tabla propia por perfil, que obliga a repetir el trabajo en cada empresa.

### T2 · 2026-12-16 · Perfiles de importación en JSON

**Decisión:** los perfiles se guardan como JSON validado con Pydantic, no como código Python.

**Motivo:** un perfil es configuración de una empresa, no lógica: debe poder crearse sin programar. En la Etapa 2 se guardará en la base de datos con el mismo formato, y en la Etapa 4 lo generará el asistente de importación.

### T3 · 2026-12-16 · PostgreSQL 18 en Docker, con base de datos de tests aparte

**Decisión:** PostgreSQL 18 se levanta con Docker Compose (`docker-compose.yml` en la raíz), escuchando solo en `127.0.0.1`. Al crear el volumen se crean dos bases de datos: la de trabajo y otra para los tests, que se borra y se recrea. La configuración rechaza que ambas tengan el mismo nombre. Los tests usan PostgreSQL real, no SQLite.

**Motivo:** `NUMERIC`, `timestamptz` y `JSONB` se comportan distinto en SQLite, y son justo los tipos de los que dependen los resultados (D7, IMPORT_FORMAT.md §2.2). Una base de datos de tests aparte impide que una prueba borre datos de trabajo.

### T4 · 2026-12-16 · SQLAlchemy 2, psycopg 3 y pydantic-settings

**Decisión:** acceso a datos con SQLAlchemy 2 (el ORM que propone `InsightFlow.md`) y el controlador psycopg 3. La configuración se lee del entorno o de `.env` con pydantic-settings; la contraseña es un `SecretStr`, que no aparece al imprimir la configuración. Cada sesión de base de datos trabaja en UTC.

**Motivo:** psycopg 3 es el controlador mantenido para PostgreSQL y ya tiene versión compilada para Python 3.14. pydantic-settings reutiliza la validación de Pydantic que ya usan los perfiles.

### T5 · 2026-12-16 · Esquema: identificadores, valores cerrados y aislamiento en la base de datos

**Decisión:**
- Identificadores UUID v7 generados por PostgreSQL en empresas, usuarios, perfiles y cargas. Las líneas de venta usan un entero autoincremental.
- Los valores cerrados (`line_type`, `status`, `role`) se guardan como `varchar` con una restricción `CHECK` generada desde los enums de Python, no como tipos `ENUM` de PostgreSQL.
- Claves foráneas compuestas con `company_id`: una línea no puede ser de otra empresa que su carga, ni una carga usar el perfil de otra empresa.
- Migraciones con Alembic; los tests construyen su base de datos aplicando las migraciones y comprueban que coinciden con los modelos.

**Motivo:**
- UUID v7: se ordena por fecha de creación (índices compactos) y no revela cuántos registros hay. En las líneas, un entero ocupa la mitad y nunca se exponen una a una.
- `CHECK` en lugar de `ENUM`: ampliar un `ENUM` nativo es incómodo en las migraciones, y así los enums de Python son la única fuente de los valores.
- Claves compuestas: el aislamiento entre empresas (`InsightFlow.md` §5) queda garantizado también en la base de datos, no solo en el código.

Detalle en `docs/DATA_MODEL.md`.

### T6 · 2026-12-16 · `COPY` para insertar las líneas de una carga

**Decisión:** las líneas de una carga se insertan con `COPY ... FROM STDIN` de PostgreSQL, a través de psycopg, en la misma transacción que la carga. No se usa el `INSERT` del ORM.

**Motivo:** con Online Retail (541.909 líneas), la inserción baja de unos 49 s con `INSERT` a unos 12 s con `COPY`. Las restricciones de la tabla se comprueban igual y el rollback deshace también estas filas. El test que compara cada línea guardada con la canónica protege la conversión de tipos.

### T7 · 2026-12-16 · Bloqueo por empresa y archivo al importar

**Decisión:** antes de comprobar si un archivo ya se importó (D4), `save_import` toma un bloqueo de PostgreSQL (`pg_advisory_xact_lock`) cuya clave se deriva de la empresa y de la huella del archivo. Se libera solo al terminar la transacción.

**Motivo:** sin él, dos peticiones simultáneas con el mismo archivo (un doble clic) comprobarían a la vez que el archivo es nuevo y lo guardarían dos veces. Una restricción única no sirve, porque D4 permite repetir un archivo si el usuario lo confirma. El bloqueo solo hace esperar a quien importa el mismo archivo en la misma empresa.

### T8 · 2026-12-16 · El servicio recibe un `CompanyAccess`, no un `company_id`

**Decisión:** las operaciones sobre los datos de una empresa reciben un objeto `CompanyAccess` (empresa, usuario y rol), que devuelve `require_access` después de comprobar que el usuario es miembro. Cada operación comprueba además el permiso de su rol.

**Motivo:** D14 exige que todo acceso pase por la comprobación. Si las funciones recibieran un `company_id`, nada impediría olvidarla en un endpoint nuevo. Con el `CompanyAccess`, la comprobación forma parte de la firma de la función. Alternativa más sencilla descartada: comprobar permisos solo en la API, que depende de no olvidarlo nunca.

### T9 · 2026-12-16 · Importaciones en segundo plano: cola en PostgreSQL y proceso trabajador

**Decisión:** la API no procesa los archivos. Al subir uno, guarda el archivo y crea la carga en estado «en cola», en la misma transacción. Un proceso trabajador independiente (`worker`) toma las cargas en cola con `SELECT … FOR UPDATE SKIP LOCKED`, las procesa y deja el resultado. El navegador consulta el estado de la carga. Elegida por el asistente a petición del usuario, con el criterio de que sea sencillo escalar la aplicación en el futuro.

**Motivo:**
- **Escalar es arrancar más procesos.** La API y los trabajadores escalan por separado: más usuarios, más instancias de la API; más importaciones a la vez, más trabajadores. `SKIP LOCKED` hace que varios trabajadores no tomen nunca la misma carga.
- **Sin infraestructura nueva.** La cola es la tabla `import_batches`, que ya existe; PostgreSQL ya está.
- **Una sola fuente de verdad.** El estado de la carga y su trabajo pendiente son la misma fila. Se crean en la misma transacción, así que no puede haber trabajos sin carga ni cargas sin trabajo.
- **Nada se pierde al reiniciar.** Las cargas en cola siguen en la base de datos; una carga que quedó a medias por una caída se detecta y se reintenta o se marca como fallida.

**Alternativas descartadas:**
- Tarea en segundo plano dentro del proceso de la API: es la más sencilla hoy, pero ata las importaciones a la API (no escalan por separado) y se pierden si el servidor se reinicia.
- Cola con Redis (RQ o Celery): añade un servicio y una segunda fuente de verdad, y no aporta nada que este volumen de trabajos necesite. Si algún día hiciera falta, el trabajador se puede adaptar sin cambiar la API.

**Límite conocido:** con trabajadores en varias máquinas, el archivo original tiene que estar en un almacenamiento compartido (por ejemplo, de objetos tipo S3) en lugar de la carpeta local de D15. Hoy no es necesario.

### T10 · 2026-12-16 · Forma de la API

**Decisión:**
- **FastAPI con endpoints síncronos** (`def`, no `async def`) y la misma sesión síncrona de SQLAlchemy que el servicio. FastAPI los ejecuta en un grupo de hilos.
- **Una sesión de base de datos por petición**, como dependencia (`get_session`). Los tests la sustituyen por la sesión del test, que se deshace al terminar.
- **El acceso a la empresa es una dependencia** (`get_company_access`): toda ruta con `{company_id}` pasa por `require_access` antes de ejecutarse.
- **Una empresa ajena responde 404**, igual que una inexistente y con el mismo cuerpo. Un 403 confirmaría que la empresa existe. El 403 se reserva para cuando el usuario sí es miembro pero su rol no permite la operación (D19).
- **Cliente HTTP de los tests: `httpx2`.** Starlette marca `httpx` como obsoleto para su `TestClient`.

**Motivo:** el servicio y los tests ya son síncronos; pasar a `async` exigiría otro controlador de PostgreSQL y reescribir el servicio sin ganar nada a este volumen, porque el trabajo pesado (importar) lo hace el trabajador de T9, no la API.

### T11 · 2026-12-16 · Errores del servicio traducidos a HTTP en un solo sitio

**Decisión:** el servicio lanza errores de tres familias y `app/main.py` los traduce a la respuesta HTTP, siempre con el formato `{"detail": "mensaje"}`:

| Error del servicio | Respuesta |
|---|---|
| `AccessDenied` (el rol no permite la operación, D19) | 403 |
| `NotFound` (por ejemplo, `ProfileNotFound` o `BatchNotFound`) | 404 |
| `Conflict` (por ejemplo, `ProfileNameTaken`) | 409 |

Los perfiles se reciben como el propio `ImportProfile` del importador: la API los valida con las mismas reglas que se aplicarán al importar, y un perfil incoherente responde 422 con el motivo.

**Motivo:** los endpoints quedan en una línea y no repiten `try/except`. Un error nuevo del servicio solo tiene que heredar de la familia adecuada. El nombre repetido se detecta por la restricción única de la base de datos, no consultando antes, para que dos peticiones simultáneas no puedan crear el mismo nombre.

### T12 · 2026-12-16 · Endpoints de importación

**Decisión:**
- **Subir responde 202** con la carga `queued`: la API solo guarda el archivo; lo procesa el trabajador (T9).
- **El perfil tiene que ser de la empresa** (`profile_id`). Las plantillas incluidas se copian antes a la empresa (`POST /companies/{id}/profiles`). Así toda carga hecha por la API apunta a un perfil guardado.
- **Formatos:** solo `.csv` y `.xlsx`; cualquier otro responde 422 sin guardar nada.
- **Nombre del archivo:** se guarda solo el nombre, sin ruta (`PureWindowsPath(...).name`), y nunca se usa para escribir en disco (D15).
- **Tamaño (D16):** la API copia la subida por bloques y responde 413 en cuanto supera 50 MB.
- **Errores:**
  - archivo ya importado: 409 con `previous_batch_id`, para que la interfaz pueda enlazar la carga anterior y ofrecer importarlo igualmente (`allow_duplicate_file`);
  - otros rechazos (`ImportRejected`): 422;
  - estado que no permite la operación (`BatchNotReady`): 409.
- **Incidencias paginadas** con `limit` (hasta 1000) y `offset`, y un `total`: Online Retail tiene 6.668. El historial de cargas se pagina igual, hasta 200.
- **El resumen guarda el nombre que subió el usuario,** no el de la copia interna que lee el trabajador.

**Límite conocido:** Starlette recibe el cuerpo completo de la petición antes de que el endpoint lo vea, así que la API no impide que alguien envíe un archivo enorme; solo se niega a guardarlo. El límite real de tamaño de la petición se pondrá en el servidor web o proxy cuando se despliegue (Etapa 6).

### T13 · 2026-12-17 · Registros estructurados sin dependencias nuevas

**Decisión:** registros con la librería estándar de Python (`logging`) y un formateador JSON propio, en lugar de una librería como structlog. El contexto va en `extra` y el identificador de petición se añade con una `ContextVar`. El middleware de peticiones es ASGI puro, sin `BaseHTTPMiddleware`, que copia el cuerpo de las respuestas.

**Motivo:** cubre lo necesario (JSON, contexto, identificador de petición) sin otra dependencia. Si hicieran falta métricas (Prometheus) o trazas (OpenTelemetry), se añadirían en la Etapa 6 junto al despliegue.

### T14 · 2026-12-17 · Totales precalculados con disparadores, en tramos de 15 minutos UTC

**Decisión:**
- Los indicadores leen totales por carga, moneda y tramo de 15 minutos UTC (`sales_buckets`), y los documentos con venta por tramo (`sales_documents`).
- Los mantienen disparadores de PostgreSQL por sentencia (con tablas de transición), no el código Python.
- Las líneas pasan a ser inmutables.

**Alternativas descartadas:**
- **Totales por día local:** obligarían a recalcularlo todo al cambiar la zona horaria de la empresa.
- **Totales por hora UTC:** fallan en zonas con desfase de media hora (India) o de 45 minutos (Nepal).
- **Recuento aproximado de pedidos** (HyperLogLog): no daría las cifras exactas aprobadas en D24.
- **Actualizarlos desde Python:** sería fácil olvidarlo en un camino nuevo de escritura.
- **Vistas materializadas:** se recalculan enteras y, mientras tanto, quedarían desfasadas.

**Por qué solo cargas, no estados:** los totales no cambian al confirmar, revertir o descartar, porque los indicadores filtran por el estado de la carga igual que antes.

### T15 · 2026-12-17 · Importar por bloques y escribir en transacciones cortas

**Decisión:**
- El importador recorre el archivo fila a fila y entrega bloques de 10.000 líneas.
- Excel se lee con openpyxl en modo de solo lectura, imitando a `pandas.read_excel` en lugar de usarlo.
- La cola escribe cada bloque en su propia transacción. Lo que antes garantizaba una sola transacción (todo o nada) lo garantiza ahora el estado de la carga: no cuenta hasta `pending_review` y confirmar, y si algo falla se borra lo escrito.

**Motivo:** `pandas.read_excel` no puede leer por partes, así que obligaba a tener el archivo entero en memoria. Una transacción de un minuto con cientos de miles de filas carga la base de datos y retrasa la limpieza de filas muertas.

**Lo que no cambia:** `save_import`, la importación directa para scripts y tests, sigue en una sola transacción con todo en memoria. No la usa la API.

### T16 · 2026-12-17 · Revertir y descartar en dos tiempos

**Decisión:**
- La petición solo cambia el estado.
- El trabajador borra las líneas en bloques de 50.000 y después el archivo, y lo marca con `purged_at`.
- Las importaciones tienen prioridad sobre el borrado.

**Motivo:** borrar cientos de miles de filas en la petición la alarga y bloquea la tabla con una transacción larga. Como solo cuentan las cargas confirmadas, el resultado visible para el usuario es inmediato aunque el borrado termine después.

**Alternativa descartada:** particiones de `sales_lines`, por carga o por empresa (motivo en `PROGRESS.md`, entrada 21).

### T17 · 2026-12-17 · Una carga se da por abandonada por falta de latido

**Decisión:**
- El trabajador renueva `heartbeat_at` cada 30 segundos desde un hilo aparte, con su propia conexión.
- Una carga en proceso se retoma cuando lleva 2 minutos sin latido.
- Sustituye al criterio de D23 regla 4 (15 minutos desde que empezó).

**Motivo:** con archivos más grandes, un límite fijo de duración retomaría cargas que siguen avanzando. El latido distingue «lento» de «caído». 2 minutos son cuatro latidos perdidos: margen para una pausa de la base de datos sin tardar mucho en recuperar una carga de verdad abandonada.

### T18 · 2026-12-17 · Turnos entre empresas con bloqueos consultivos

**Decisión:**
- **Orden de la cola:** la siguiente carga es la primera en cola de la empresa con menos cargas procesándose; a igualdad, la más antigua.
- **Al tomar una carga,** el trabajador intenta el bloqueo consultivo de esa empresa (`pg_try_advisory_xact_lock`), vuelve a contar y, si la empresa ya está en el límite o la tiene bloqueada otro trabajador, pasa a la siguiente.
- **Al subir,** un bloqueo consultivo de la empresa, con espera, protege el recuento de la cuota.

**Motivo:**
- No hace falta guardar a quién le tocó la última vez: el turno se deduce de lo que hay procesándose.
- Sin el bloqueo, dos trabajadores que cuentan a la vez podrían ver 1 carga en marcha y tomar una cada uno, con lo que la empresa tendría 3.
- Los bloqueos consultivos se liberan solos al terminar la transacción y no tocan ninguna fila.

### T19 · 2026-12-17 · Paginación por cursor en vez de `offset`

**Decisión:** el historial de cargas y las incidencias se paginan con un cursor opaco (`next_cursor`). Cada página empieza después del último elemento de la anterior, con un índice que incluye el desempate por `id`. Se elimina `offset` de la API.

**Motivo:**
- El coste no crece con la profundidad de la página.
- Las páginas no se desplazan si llegan cargas nuevas.

**Contrapartida:** no se puede saltar directamente a la página N. Para el historial y las incidencias basta con «siguiente»; las incidencias siguen dando el `total`.

### T20 · 2026-12-17 · Límite de tamaño en un middleware y concurrencia por configuración

**Decisión:**
- Un middleware ASGI corta cualquier petición que supere 50 MB + 1 MB, por la cabecera o contando lo recibido.
- Los hilos por proceso se configuran con `API_THREADS`; para escalar, más procesos (`--workers`) o más servidores detrás de un balanceador.

**Motivo:**
- El tamaño se comprobaba después de que FastAPI hubiera recibido y guardado todo el formulario.
- En producción conviene, además, el límite del proxy inverso (por ejemplo, `client_max_body_size` en nginx); el middleware protege también cuando no lo hay.

### T21 · 2026-12-17 · Pool configurable y modo PgBouncer

**Decisión:**
- El tamaño del pool se configura por proceso.
- Para muchos procesos, PgBouncer en modo transacción, con `DB_PGBOUNCER=true`: sin sentencias preparadas en el servidor y sin parámetros de arranque.
- La zona horaria UTC la fija también la base de datos.

**Motivo:**
- PostgreSQL admite 100 conexiones. Cada conexión cuesta memoria en el servidor aunque esté ociosa.
- El modo transacción reparte pocas conexiones reales entre muchos clientes.
- El modo PgBouncer no hace falta con PgBouncer 1.26, que gestiona las sentencias preparadas. Sí hace falta con versiones anteriores, con otros intermediarios o con `max_prepared_statements = 0`; se comprobó provocando el fallo.

### T22 · 2026-12-17 · Almacenamiento de archivos intercambiable: disco o S3

**Decisión:**
- Los archivos originales se guardan a través de una interfaz con dos implementaciones, la carpeta local (por defecto) y un bucket compatible con S3 (`STORAGE_BACKEND=s3`).
- Las claves son `{empresa}/{carga}/original.ext`, igual que las carpetas.
- En local se usa SeaweedFS, porque MinIO ya no publica imágenes de su edición comunitaria.

**Motivo:** con varios servidores, todos tienen que ver los mismos archivos. S3 es el estándar que ofrecen todos los proveedores, y probarlo con un servidor real en local evita sorpresas al desplegar.

### T23 · 2026-12-17 · Seguridad a nivel de fila como segunda barrera entre empresas

**Decisión:**
- Las peticiones de la API para una empresa trabajan con el rol `insightflow_app` y `app.company_id`, por transacción.
- Las 8 tablas con datos de una empresa tienen RLS: ese rol solo ve y escribe filas de esa empresa.
- El trabajador y los scripts usan el rol propietario, que no está sujeto a las políticas.

**Motivo:** un filtro olvidado en una consulta nueva ya no expone datos de otra empresa. La base de datos lo impide aunque el código falle.

**Contrapartidas:**
- El trabajador sigue confiando en el código, porque necesita ver todas las empresas.
- Una tabla nueva con datos de empresa necesita su política; un test lo exige.

### T24 · 2026-12-17 · Recomendada por el asistente, revisable: herramientas del frontend

**Decisión** (decisiones 1, 2, 5, 6, 7 y 8 de `NEXT_STEPS.md` §4, tal como se recomendaron; el usuario pidió empezar sin cambiarlas):
- **React con Vite y TypeScript,** en `frontend/`.
- **TanStack Query** para pedir datos a la API: guarda las respuestas, consulta el estado de una carga cada 1,5 s mientras se procesa y pagina las incidencias.
- **Cliente propio sobre `fetch`,** una función por endpoint, sin biblioteca. Recibe `fetch` como parámetro para que los tests lo sustituyan.
- **Vitest y Testing Library** para los tests; buscan los elementos por su papel y su texto, como los ve el usuario.
- **Formatos de España** con `Intl`: `1.234,56`, `dd/mm/aaaa`, siempre con el código de la moneda y la hora en la zona de la empresa. Los importes se formatean desde el texto exacto que da la API, sin pasar por coma flotante (D7).
- **Sin diseño todavía:** HTML semántico sin estilos. Las decisiones 3 (estilos) y 4 (aspecto) quedaron abiertas, por petición del usuario; se cerraron después en T27.

**Motivo:** TypeScript detecta al compilar los usos de la API que no coinciden con su contrato (T25). TanStack Query evita escribir a mano la caché, los reintentos y la consulta periódica. El cliente propio son unas 100 líneas fáciles de leer; `openapi-fetch` complicaba los tests con subidas de archivos.

### T25 · 2026-12-17 · Tipos del frontend generados desde el esquema OpenAPI

**Decisión:**
- `backend/scripts/export_openapi.py` guarda el esquema de la API en `frontend/src/api/openapi.json`, sin arrancar nada.
- `npm run api:types` genera con él `src/api/schema.d.ts` (`openapi-typescript`).
- `tests/api/test_openapi_contract.py` falla si la copia no coincide con la API.

**Motivo:** si un endpoint cambia, el compilador señala qué parte del frontend se rompe, y el test impide olvidar la regeneración.

**Contrapartidas:**
- `openapi-typescript` necesita TypeScript 5 y el proyecto usa el 7, así que se ejecuta con `npx` en una versión fijada, fuera de las dependencias.
- El resumen de una carga es un objeto sin forma fija en la API; su tipo (`ImportSummary`) se escribe a mano en `src/api/types.ts`.

### T26 · 2026-12-17 · Proxy de Vite en desarrollo en vez de CORS

**Decisión:** en desarrollo, el navegador solo habla con Vite. Las rutas `/api/...` se reenvían a la API en el puerto 8000 sin el prefijo. La dirección base se puede cambiar con `VITE_API_URL`.

**Motivo:** la API no necesita CORS mientras frontend y API se sirvan desde el mismo origen. Abrir CORS es una decisión de despliegue, y se tomará al desplegar.

### T27 · 2026-12-17 · Elegida por el usuario: sistema visual del frontend

**Decisión** (decisiones 3 y 4 de `NEXT_STEPS.md` §4; el usuario eligió cada punto el 17/12/2026):
- **Aspecto sobrio y claro:** fondo gris muy claro, superficies blancas, un solo color de acento azul (`#1d4ed8`). Sin violeta.
- **CSS propio sin dependencias:**
  - `src/app.css` guarda los tokens (colores, tipografía, espacios, radios) y las piezas compartidas: botones, campos, tarjetas, tablas, avisos y etiquetas;
  - cada pantalla tiene su hoja junto a su componente (`Layout.css`, `Panel.css`, `Import.css`, `CompanyPicker.css`).
- **Tipografía Inter,** servida desde el propio proyecto (`@fontsource-variable/inter`), sin Google Fonts. Cifras grandes con dígitos proporcionales; columnas de tablas con dígitos de ancho fijo.
- **Barra lateral** con la empresa (nombre, rol, zona horaria y «Cambiar de empresa») y las secciones. Por debajo de 900 px pasa a una barra arriba.
- **Accesibilidad:**
  - textos con contraste de al menos 4,5:1;
  - foco del teclado siempre visible;
  - los estados y las variaciones llevan texto o flecha además del color;
  - objetivos de 44 px en pantallas táctiles;
  - sin movimiento si el usuario lo pide (`prefers-reduced-motion`).
- **Tarjetas de indicadores:** nombre, cifra, variación con flecha y la cifra anterior, y «¿Cómo se calcula?» con la definición de la API. La rejilla pasa de 4 a 2 y a 1 columna según el ancho de su bloque (consultas de contenedor).

**Motivo:** es una herramienta de trabajo con cifras: el color se reserva para lo que cambia (la sección activa, si un indicador sube o baja). El CSS propio es lo que pide `InsightFlow.md` §8 y se explica sin conocer ninguna biblioteca.

### T28 · 2026-12-17 · Elegida por el usuario: direcciones con React Router

**Decisión:** cada pantalla tiene su dirección:
- `/`: elegir o crear una empresa. Si hay una empresa recordada, lleva a ella.
- `/empresas/:id`: panel general.
- `/empresas/:id/importar`: asistente de importación.

La dirección de una empresa que no es del usuario muestra un aviso y un enlace a la lista; si era la recordada, se olvida. La empresa recordada sigue siendo solo una comodidad: la API comprueba el acceso en cada petición.

**Motivo:** las direcciones se pueden guardar o compartir y el botón «atrás» del navegador funciona. React Router es la opción habitual y se usa en su modo declarativo (`BrowserRouter`, `Routes`), sin cargadores de datos: los datos siguen en TanStack Query.

### T29 · 2026-12-17 · Elegida por el usuario: historial de cargas, revertir y permisos en la interfaz

**Decisión** (tarea 4.3):
- **Sección «Cargas»** en la barra lateral (`/empresas/:id/cargas`): todas las cargas, la más reciente primero, por páginas. Cada carga tiene su página (`…/cargas/:carga`) con su estado, su resumen, sus incidencias y las acciones que permite D23. El asistente, al subir un archivo, lleva a esa página.
- **Revertir** una carga confirmada se pide en una ventana de confirmación. Explica que sus líneas dejan de contar al momento, que después se borran con su archivo y que no se puede deshacer.
- **Lo que el rol no permite no se muestra:**
  - un lector o un analista no ve «Importar» ni los botones de confirmar, descartar o revertir;
  - la tabla está en `src/permissions.ts` y repite la de D19 (`ROLE_PERMISSIONS` en `app/services/access.py`).

  La API sigue decidiendo: si las dos tablas no coinciden, la API responde con el error de permisos y la interfaz lo muestra.
- **Al confirmar o revertir,** el panel vuelve a pedir sus datos.

**Cambio (20/12/2026, D47 y D48):** la tabla ya no se repite. La API devuelve con cada empresa lo que el usuario puede hacer en ella (`permissions`), según su rol y el ajuste de la empresa; `src/permissions.ts` solo lo consulta. Un analista al que la empresa deja importar ve «Importar», confirmar y descartar, pero no «Revertir» ni crear o corregir perfiles.

**Motivo:** el usuario eligió cada punto el 17/12/2026. Revertir afecta a todas las cifras de la empresa: merece una confirmación que no se pase por alto. Ocultar botones que fallarían siempre evita errores inútiles.

### T30 · 2026-12-17 · Elegida por el usuario: gráfico de evolución con Recharts

**Decisión** (tarea 4.5):
- **Recharts** dibuja la evolución de las ventas netas debajo de las tarjetas de cada moneda, con el periodo del panel. Un gráfico por moneda (D24).
- **Columnas,** una por día, semana (de lunes a domingo) o mes.
- **Granularidad automática según el periodo:** hasta 31 días, por día; hasta 183, por semana; más largo, por mes. Un selector «Día / Semana / Mes» la cambia, y al elegir otro periodo se vuelve a la automática.
- **Periodos incompletos:** la primera y la última columna pueden cubrir solo parte de su semana o su mes. Se dibujan más claras y lo dicen en la nota del gráfico y en su tooltip.
- **Accesibilidad:**
  - el gráfico tiene una tabla con los mismos datos («Ver los datos en una tabla»);
  - el tooltip y la tabla usan los formatos de España;
  - los colores salen de los tokens de `app.css` mediante clases, no escritos en el código.

**Motivo:** el usuario eligió cada punto el 17/12/2026. Cada periodo es una suma cerrada, y una columna negativa (más devoluciones que ventas) se lee sin confusión bajo el cero. La granularidad automática evita un gráfico de dos columnas con «Últimos 30 días».

### T31 · 2026-12-17 · Elegida por el usuario: procedencia de los datos en el panel

**Decisión** (tarea 4.6): debajo de las cifras, el bloque «De dónde salen estos datos» lista las cargas confirmadas con datos en el periodo, es decir, aquellas cuyas fechas de primera y última línea (en la zona de la empresa) se solapan con él. De cada una muestra:
- el archivo, con enlace a su página;
- cuándo se confirmó y de qué fechas tiene datos;
- las filas importadas;
- sus avisos del resumen que no sean cero: líneas sin cliente, posibles duplicados y anulaciones sin venta previa.

Si hay cargas pendientes de revisar, recuerda que no cuentan y enlaza a «Cargas». Los motivos de un indicador no disponible siguen en su tarjeta.

**Motivo:** el usuario lo eligió el 17/12/2026. `InsightFlow.md` §11 pide mostrar la calidad y la procedencia de los datos. Junto a las cifras se ve de qué archivos salen y con qué avisos, sin cambiar de pantalla. Solo se muestra lo que ya calcula el importador: no se recalcula nada.

### T32 · 2026-12-17 · scikit-learn para K-Means

**Decisión:** el backend usa scikit-learn (1.10, fijada en `requirements.txt`) para K-Means, el escalado, la silueta y el índice de Rand ajustado. numpy ya llegaba con pandas; scikit-learn añade scipy, joblib y threadpoolctl.

**Motivo:** el usuario la eligió frente a escribir K-Means con numpy. Son implementaciones probadas y conocidas, y el código propio se queda en preparar las variables y evaluar los resultados.

### T33 · 2026-12-17 · Contraseñas con Argon2 y sesiones guardadas en la base de datos

**Decisión:**
- **Contraseñas:** se cifran con Argon2id (librería `argon2-cffi`, con sus parámetros por defecto). Si cambian esos parámetros, el hash se rehace en el siguiente login correcto.
- **Sesión:** al entrar se genera un token aleatorio de 256 bits. Va en la cookie `insightflow_session` (`HttpOnly`, `SameSite=Lax`, `Path=/`, y `Secure` si `COOKIE_SECURE=true`, obligatorio con HTTPS). En la tabla `user_sessions` solo se guarda su SHA-256, con la última actividad y la caducidad, así que quien lea la base de datos no puede usar las sesiones.
- **Última actividad:** se actualiza como mucho una vez por minuto, para no escribir en cada petición.
- **Intentos fallidos:** se cuentan en la propia fila del usuario. Con un email que no existe se calcula igualmente un hash, para que el tiempo de respuesta no revele si la cuenta existe.
- **Sin sesión válida:** cualquier endpoint de datos responde 401.
- **Peticiones desde otras webs:** con `SameSite=Lax`, el navegador no envía la cookie en un POST que viene de otra web. El frontend llama a la API desde el mismo origen (T26).

**Motivo:** Argon2id es lo que recomienda OWASP para contraseñas. Guardar las sesiones en la base de datos, y no en un token firmado que se valida solo, permite cerrarlas de verdad: al salir, al cambiar la contraseña o al caducar. Es una dependencia nueva, justificada en `PROGRESS.md`.

### T34 · 2026-12-17 · Elegida por el usuario: pruebas de punta a punta con Playwright

**Decisión** (el usuario eligió las opciones recomendadas):
- **Herramienta:** Playwright (`@playwright/test`), que maneja un navegador real. Por defecto usa el Chrome instalado en el equipo (`channel: 'chrome'`), sin descargar ningún navegador; `E2E_BROWSER_CHANNEL` lo cambia (`msedge`, o vacío para el Chromium de Playwright).
- **Contra qué corren:** la API y el trabajador de verdad (`uvicorn app.main:app` y `python -m app.worker`, sin sustituir nada) sobre la base de datos de tests, `insightflow_test`. Nunca sobre la de trabajo.
- **Cómo se arrancan:** desde la propia prueba. Playwright lanza `backend/scripts/e2e_backend.py`, que:
  - reconstruye la base de datos de tests con las migraciones;
  - crea los datos de `frontend/e2e/seed.json`;
  - arranca la API (puerto 8001) y el trabajador.

  También lanza un Vite aparte (puerto 5174) que reenvía `/api` a esa API. Los procesos de desarrollo (8000 y 5173) pueden seguir abiertos.
- **Base de datos:** la opción `USE_TEST_DATABASE=true` hace que la aplicación trabaje sobre `POSTGRES_TEST_DB`. La pone el script; nunca va en `.env`. Así las dos bases de datos siguen teniendo nombres distintos, como exige `Settings`.
- **Datos:** dos usuarios inventados, cada uno propietario de su empresa y sin acceso a la del otro. Los lee el backend para crearlos y Playwright para entrar, de un único archivo.
- **Recorridos:**
  - entrar, una contraseña equivocada y cerrar la sesión;
  - importar el archivo ficticio del TPV, revisarlo y confirmarlo;
  - ver sus cifras en el panel y en «Clientes»;
  - revertirlo;
  - el aislamiento entre empresas: en la lista, por la dirección y en la API.
- **Cifras esperadas:** se calculan a mano desde el archivo y las definiciones (D1), no se copian de lo que responde la API.

**Motivo:** los tests de la API sustituyen la sesión y el almacenamiento, y los del frontend, la API. Ninguno prueba la aplicación montada. La primera ejecución lo demostró: subir un archivo fallaba con la API arrancada (entrada 45). Playwright espera solo a que los elementos aparezcan y busca por papel y nombre, como los tests del frontend.

**Límite:** pytest y las pruebas de punta a punta comparten `insightflow_test` y la reconstruyen al empezar: no se ejecutan a la vez.

### T35 · 2026-12-17 · Datos de demostración y capturas sobre la base de datos de tests

**Decisión** (el usuario dejó elegir la mejor opción para el resto de la Etapa 6):
- **Datos:** Online Retail, público (UCI, CC BY 4.0, citado en el README), en una empresa de demostración. No se usa el TPV ficticio: es demasiado pequeño para el RFM y los segmentos.
- **Dónde:** en `insightflow_test`, con el lanzador de las pruebas de punta a punta (`scripts/e2e_backend.py --seed ../frontend/demo/seed.json`). La base de datos de trabajo no interviene.
- **Capturas:** generadas por un recorrido de Playwright que está en Git (`npm run demo:capturas`) y guardadas en `docs/screenshots/`, para regenerarlas cuando cambie la interfaz.

**Motivo:**
- Reutiliza lo que ya funciona: el lanzador, el candado y Playwright.
- Las capturas son reproducibles y no dependen del estado de ninguna base de datos personal.
- Online Retail es el único conjunto de datos del proyecto que se puede mostrar y que tiene clientes suficientes.

**Alternativas descartadas:**
- **Capturas hechas a mano:** se quedan viejas sin avisar.
- **Una base de datos de demostración aparte:** otro servicio, otra configuración, y nada que no dé ya la de tests.

### T36 · 2026-12-18 · Elegida por el usuario: el asistente reenvía el archivo para inspeccionarlo

**Decisión:** `POST /companies/{id}/imports/inspect` recibe el archivo, lo lee en una carpeta temporal y lo borra al responder. No guarda nada ni crea una carga; para importarlo, el archivo se sube después como siempre. Mismo límite de tamaño y mismo permiso que importar (`import`).
- **Qué devuelve:** cómo se ha leído, las columnas, 20 filas de muestra, los valores distintos de las columnas que tienen como mucho 20, qué perfiles de la empresa encajan y las sugerencias de D39.
- **Qué se detecta si el usuario no lo indica:**
  - la codificación: la primera de UTF-8 y cp1252 con la que se lee todo el archivo;
  - el separador: de `,`, `;`, tabulador y `|`, el que divide más líneas en el mismo número de campos;
  - las filas de título: la cabecera es la primera fila con más de la mitad de celdas llenas que la fila más llena;
  - la hoja: la primera del Excel.
- **Perfiles:** cada uno se comprueba con sus propias opciones de lectura, no con las de la inspección.
- **Alcance:** solo se recorren las primeras 10.000 filas. Es una vista previa: la validación de todo el archivo la sigue haciendo la importación.

**Motivo:** el usuario eligió la opción recomendada el 18/12/2026. No cambia la base de datos ni el ciclo de vida de las cargas, que tiene muchos tests. A cambio, el archivo viaja varias veces: al inspeccionarlo, cada vez que se cambian las opciones de lectura, y al subirlo.

**Alternativa descartada:** guardarlo una sola vez como carga en un estado «borrador». Hace falta una migración, limpiar los borradores abandonados y cambiar el ciclo de vida de las cargas. Se puede reconsiderar si los reenvíos se vuelven lentos con archivos grandes.

### T37 · 2026-12-19 · Los importes del resumen de una carga, por moneda

**Decisión:** el resumen guarda `amount_by_currency` (moneda → tipo de línea → importe) en lugar de `amount_by_line_type`, que sumaba todas las monedas y contradecía D24. La revisión de una carga muestra una columna de importe por moneda («Importe en EUR», «Importe en GBP»); con una sola moneda, «Importe» como antes. Un tipo sin líneas en una moneda muestra «—», no un cero.
- **Cargas ya guardadas:** la migración `c526ddfa23c4` convierte su resumen. Con una moneda, sus importes eran de esa moneda y se guardan bajo ella. Con varias, la suma mezclaba monedas y no se puede separar: se queda vacío, y la pantalla dice que la carga es anterior al cambio.

**Motivo:** el usuario pidió corregirlo el 19/12/2026 (pendiente de la entrada 36). Con una migración, el código solo conoce un formato del resumen.

**Alternativas descartadas:**
- **Recalcular los importes de las cargas antiguas desde sus líneas:** las cargas descartadas y revertidas ya no tienen líneas (tarea E4), así que solo serviría para una parte.
- **Leer los dos formatos en la API:** el formato antiguo se quedaría en el código para siempre.

### T38 · 2026-12-22 · El resumen de cada carga tiene un esquema fijo en OpenAPI

**Decisión:** la API publica el resumen como `BatchSummaryOut`, con todos sus campos, y el frontend toma el tipo de ahí en lugar de escribirlo a mano. Un test exige que el esquema tenga exactamente los campos del resumen que produce el importador.

**Motivo:** pendiente de la entrada 36. Si el resumen cambia, ahora fallan la comprobación de tipos o un test, y no la pantalla. En la base de datos sigue siendo el mismo JSON: no hizo falta ninguna migración.

### T39 · 2026-12-22 · Lo que no se puede guardar es un error de su fila, y un Excel se mide antes de abrirlo

**Decisión:**
- **Celdas imposibles:** un número que no cabe en su columna, un carácter nulo, un identificador de más de 500 caracteres y una fecha del año 1 o del 9999 son errores de su fila (D17). Antes hacían fallar la carga entera con «error inesperado».
- **Excel:** antes de abrirlo se suman los tamaños que declara el ZIP. Se rechaza con más de 1 GB de hojas o 50 MB de lo demás (textos compartidos y estilos, que se cargan enteros en memoria), o con una parte de más de 10 MB comprimida más de 100 veces. Al leerlo, se para tras 1.048.576 filas.

**Motivo:** el límite de D16 mira el archivo comprimido. Uno de 175 KB hecho a propósito ocupaba la API 28 s y unos 300 MB, y otro con un número de fila falso no terminaba nunca. Online Retail (541.909 filas) tiene 176 MB de hoja, comprimida 8 veces, y 0,3 MB de lo demás: cabe con margen.

**Límite conocido:** un archivo preparado puede quedarse justo por debajo y seguir costando segundos y memoria, y `/inspect` y `/preview` lo leen en el proceso de la API. Solo puede enviarlo alguien con permiso para importar.

### T40 · 2026-12-22 · Límite de intentos de login por dirección IP, y el intento se cuenta antes de comprobarlo

**Decisión:**
- **Por cuenta (D33):** el intento se apunta con un solo `UPDATE` antes de mirar la contraseña, y un login correcto lo borra. Antes se contaba después, leyendo y escribiendo: con 10 intentos a la vez, solo quedaban 2.
- **Por dirección:** 30 fallos cada 15 minutos (`LOGIN_MAX_FAILURES_PER_IP`), sea cual sea la cuenta. Después, 429 con el tiempo de espera, también al aceptar una invitación. En IPv6 cuenta la red /64. Un login correcto no gasta intentos.

**Motivo:** la espera de D33 protege una cuenta, pero no frena a quien prueba una contraseña en muchas. 30 deja sitio a una oficina que comparte dirección.

**Límites conocidos:** el recuento por dirección está en la memoria de cada proceso: con N procesos, el límite real es hasta N veces mayor. Detrás de un proxy hay que decirle a uvicorn de cuál fiarse (`--forwarded-allow-ips`), o todos los usuarios parecerán el mismo. **Alternativa descartada:** guardarlo en PostgreSQL, que pide otra tabla y guardar direcciones IP.

### T41 · 2026-12-22 · El archivo original se borra antes de dar la carga por borrada

**Decisión:** el trabajador borra el archivo y después marca `purged_at`. Si no puede, la carga sigue pendiente (`pending_purge` en `/health`) y se reintenta a los 5 minutos; mientras, pasa a las demás. Cambia el orden de la tarea E4.

**Motivo:** al marcarla antes, un fallo del disco o de S3 dejaba el archivo del cliente guardado para siempre, aunque la aplicación dijera que se había borrado. La espera está en la memoria del trabajador: al reiniciarlo, lo intenta otra vez.

### T42 · 2026-12-22 · El trabajador espera a PostgreSQL en vez de pararse

**Decisión:** si la base de datos no responde o corta la conexión, el trabajador lo registra, espera (2, 4, 8… hasta 30 s) y vuelve a probar. Una carga a medias se queda «procesando» y se retoma sola a los 2 minutos sin latido (regla 4 de D20), en vez de quedar fallida. Cualquier otro error inesperado sigue parándolo.

**Motivo:** un reinicio de PostgreSQL detenía las importaciones hasta que alguien arrancara el trabajador otra vez, y podía dar por fallido un archivo correcto. **Límite:** el corte gasta uno de los dos intentos de la carga; con dos cortes seguidos queda fallida y hay que volver a importarla.

### T43 · 2026-12-22 · `ANALYZE sales_lines` al terminar de guardar una carga

**Decisión:** se ejecuta antes de dejar la carga pendiente de revisar, y también en la importación directa.

**Motivo:** PostgreSQL actualiza sus estadísticas hasta un minuto después. Mientras tanto, con Online Retail recién guardado, la evolución de clientes nuevos y recurrentes no terminaba en 25 s; con las estadísticas al día tarda 0,3 s. `ANALYZE` tardó 0,25 s, y apenas crece con la tabla porque mira una muestra. **Alternativa descartada:** reescribir la consulta, que arreglaría solo esa.

### T44 · 2026-12-22 · Integración continua con GitHub Actions

**Decisión:** `.github/workflows/pruebas.yml` ejecuta, con cada subida a `master` y en cada pull request, tres trabajos en paralelo: backend (`pytest`, con PostgreSQL y S3 de `docker-compose.yml`), frontend (lint, build, tests y que los tipos de la API estén al día) y punta a punta. No usa ningún secreto: las contraseñas son las de ejemplo de `.env.example`. Las acciones van fijadas por commit y solo pueden leer el repositorio.

**Lo que no cubre:** la aceptación con Online Retail, porque el archivo no está en Git: se pasa en local si se toca la importación o los indicadores. Tampoco impide subir a `master` con pruebas en rojo: avisa después.

**Motivo:** el repositorio ya está en GitHub, es público y no tiene coste. De paso, las pruebas corren en Linux, donde se desplegará, y no solo en Windows.

### T45 · 2026-12-22 · El archivo se guarda fuera de la transacción

**Decisión:** `enqueue_import` comprueba la cuota y el archivo repetido, cierra la transacción, guarda el archivo y, en otra transacción, repite las comprobaciones y crea la carga. Si algo falla después de guardarlo, borra la copia. El id de la carga lo genera ahora la API (UUID v7), porque el archivo se guarda antes que la fila.

**Motivo:** subir un archivo grande a S3 puede tardar. Mientras tanto, la petición ocupaba una conexión a PostgreSQL y bloqueaba las demás subidas de la empresa. **Límite:** si la API se corta entre guardar el archivo y crear la carga, queda una copia sin carga; ya podía pasar antes.

### T46 · 2026-12-22 · Límites de lo que se acepta: periodos, perfiles y cookie

- **Periodos:** los análisis admiten los años 0002 a 9998, como la importación (T39); fuera de ahí, 422. Si el periodo es tan largo que el anterior caería antes del año 2, no hay comparación y se dice por qué.
- **Perfiles:** no se admiten codificaciones que no son de texto (base64, rot13…) ni, como separador, la comilla doble, un salto de línea o el carácter nulo. Un perfil ya guardado con algo así no se usa: el asistente lo enseña como que no encaja, e importar con él responde 409.
- **Cookie:** la API avisa en el registro, al arrancar, si `COOKIE_SECURE` está desactivado. También en local, donde es lo normal: no puede saber si está publicada.

### T47 · 2026-12-23 · Lectura de archivos: puntos, filas en blanco y archivos dañados

- **Un punto con coma decimal:** si el perfil no lo declara como separador de miles, la fila da error y el mensaje dice qué cambiar. Antes, «1.234» se importaba como 1,234 y «1.000» unidades como 1, sin avisar. El caso contrario («1,234» con punto decimal) ya daba error.
- **Número de fila en un CSV:** el que enseña una hoja de cálculo. pandas se salta las líneas en blanco sin decirlo, y los avisos señalaban una fila anterior. Ahora cuentan como filas vacías, menos las del final. Un texto entre comillas con saltos de línea sigue siendo una sola fila: en un editor de texto, el número es otro. **Excepción:** si las líneas acaban en `\r\r\n`, un defecto de algunos programas, no hay forma de distinguir las que están en blanco y no se cuentan.
- **Identificador de línea repetido (D13):** el mensaje nombra las cinco primeras filas y cuántas más hay. Se guarda en cada una de las filas y, con todas, ocupaba el cuadrado: 94 MB para un archivo de 189 KB.
- **Excel dañado:** cualquier fallo de openpyxl al leerlo se explica como archivo dañado (422). Antes era un error 500 y, en Windows, el archivo del cliente se quedaba en la carpeta temporal.

### T48 · 2026-12-23 · Copias y borrados: no dar por bueno lo que no se ha comprobado

- **Archivo original dañado en las copias:** su huella buena es la de la copia más antigua que lo nombra, porque un original no cambia nunca. Si el guardado no coincide, la copia siguiente lo repone desde el almacenamiento. Si el del almacenamiento tampoco coincide, se apunta la huella buena, y `comprobar` avisa. Antes se apuntaba la del archivo dañado y `comprobar` pasaba.
- **Una copia ilegible** ya no impide crear, listar, comprobar ni restaurar las demás. Borrar las caducadas sigue parándose: sin saber qué archivos nombra, no se puede decidir cuáles sobran (D65).
- **S3:** responde 200 aunque no haya borrado algún archivo, y lo dice dentro. Ahora es un error, y el borrado se reintenta (T41).

### T49 · 2026-12-23 · El frontend ante los fallos

- **Reintentos:** solo la conexión y los errores del servidor (5xx), hasta tres veces. Un 4xx es la respuesta: repetirlo retrasaba 7 segundos el mensaje o el login. Los tests usan la misma configuración, sin las esperas.
- **Una pantalla que falla al dibujarse** se explica y ofrece recargar, en vez de dejar la página en blanco. Dentro de una empresa se conserva el menú, y al ir a otra sección se vuelve a intentar. Es una clase propia (`ErrorBoundary`), sin bibliotecas.
- **Cerrar sesión:** si la API no responde, se dice que sigue abierta. Antes se veía el login con la cookie todavía válida.

### T50 · 2026-12-23 · Confirmar con la contraseña y cortes del almacén de archivos

- **Confirmar con la contraseña** (cambiarla, borrar la cuenta o borrar la empresa) gasta los mismos intentos que el login: tras 5 fallos en total, 15 minutos de espera (D33). Antes no había límite, y quien consiguiera una sesión abierta podía probar contraseñas hasta acertar. Con la sesión abierta sí se dice que hay que esperar: no revela nada sobre qué cuentas existen. **Límite:** el recuento es uno por cuenta, así que quien falle a propósito en el login también hace esperar al dueño para confirmar.
- **Si el almacén de archivos no responde,** la carga vuelve a la cola sin gastar un intento, y el trabajador espera y reintenta como con PostgreSQL (T42). Antes quedaba fallida y había que subir el archivo otra vez. Cuenta como corte cualquier error de S3 menos «el archivo no existe»: también unas credenciales mal puestas, porque el archivo del cliente sigue estando bien. **Límite:** mientras dure, ese trabajador no procesa nada; en la cola, la carga se puede descartar.

### T51 · 2026-12-24 · Elegida por el usuario: el diseño en móvil, tablet y ordenador, y el modo oscuro

Amplía T27, que sigue vigente: mismo acento azul, misma letra y CSS propio. El usuario eligió el 24/12/2026 mantener el azul, la barra inferior en el móvil, el modo oscuro según el sistema y que el cambio llegue a toda la aplicación.

- **Tres pantallas,** decididas en un solo sitio (`useScreen`):

  | Pantalla | Ancho de la ventana | Navegación |
  |---|---|---|
  | Móvil | menos de 700 px, o en horizontal con menos de 500 px de alto | Barra abajo con Panel, Productos, Clientes, Devoluciones y «Más»; en horizontal, a la izquierda |
  | Tablet | de 700 a 1.099 px | Barra lateral estrecha, con icono y nombre |
  | Ordenador | desde 1.100 px | Barra lateral completa |

  Las secciones y sus permisos salen de una sola lista (`sections.tsx`). «Más» y «Cuenta» llevan la empresa y la sesión.
- **Modo oscuro:** sigue al sistema (`prefers-color-scheme`), sin botón. No invierte los colores: cada token tiene su valor oscuro, elegido y comprobado aparte. Los textos llegan a 4,5:1 y los bordes de los campos a 3:1 en los dos. Las cinco series de los gráficos se validaron de nuevo sobre el fondo oscuro, también con daltonismo.
- **Filtros en una barra (`FilterBar`):** en el móvil se ven los atajos del periodo y «Ver por»; las fechas y lo demás, en «Fechas y más filtros». Antes, el primer dato del panel empezaba a 1.200 px del borde de arriba; ahora, a 393.
- **Tablas en estrecho:** cada fila se lee como una ficha, con el nombre y la cifra principal arriba. Las de meses o productos comparados se desplazan con la primera columna fija. Sigue siendo la misma tabla en el HTML.
- **«Clientes»** empieza con un índice de sus apartados: es la página más larga.
- **Entrada:** en pantallas anchas, el formulario va junto a un panel de la marca; en el móvil, solo el formulario.

**Motivo:** la aplicación se podía usar en un móvil, pero se había pensado para un ordenador: había que bajar más de una pantalla para ver la primera cifra, las tablas se cortaban y el menú ocupaba la cabecera.

**Límite:** una tabla de seis columnas o más se ve como fichas en una tablet en vertical solo si el navegador admite consultas de estilo en contenedores (`style()`). Si no, se queda como tabla y se desplaza de lado.

### T52 · 2026-12-24 · Elegida por el usuario: el logo, «Confluencia»

Sustituye al cuadrado azul con tres barras. El usuario la eligió entre cuatro propuestas (`docs/logos/`) y pidió ponerla en toda la aplicación.

- **Idea:** varias corrientes que se juntan en una, como los archivos de orígenes distintos en un mismo modelo de datos. Las barras que crecen las usan muchas aplicaciones de análisis.
- **Dos dibujos,** los dos en `BrandMark`: el original, con los canales acabados en punta, para tamaños grandes; y uno con los canales más anchos hasta 28 px, para que no se cierren. El segundo es también el de `favicon.svg`, y un test comprueba que no se separen.
- **Color:** el del acento (T27), también en oscuro. En el icono del móvil, blanco sobre azul. El icono de la pestaña sigue al modo oscuro del sistema.
- **Nombre:** «InsightFlow» en Inter 600, con la clase `.brand`, igual en todas las pantallas.
- **Entrada:** el panel de la marca lleva el logo en grande, en lugar de las barras.

**Límite:** no se ha comprobado si se parece a una marca registrada. Conviene hacerlo antes de usarlo en público.

### T53 · 2026-12-27 · Elegida por el usuario: una página de presentación en la dirección principal

El usuario pidió una web para enseñar el producto a futuros clientes, con los colores y la letra de la aplicación, y fácil de rediseñar más adelante. Eligió que esté en la dirección principal y que su botón sea pedir una demo por correo.

- **Direcciones:** en `/`, quien no ha entrado ve la presentación; quien ha entrado va a sus empresas, como antes. El formulario está en `/entrar`. En una dirección de la aplicación, sin sesión, el formulario sale ahí mismo, para volver a ella al entrar. Al cerrar la sesión se va a `/entrar`.
- **No espera a la API:** la presentación sale aunque la API no responda. Solo espera quien ya abrió una empresa en ese navegador, para no verla pasar un instante antes de su panel.
- **Contacto:** `VITE_CONTACT_EMAIL`, en `.env`. El botón abre un correo ya empezado, y la dirección se ve al final de la página. Sin ella, el botón es «Entrar». Se descartó un formulario: necesitaría un endpoint público, protegerlo del correo basura y guardar datos personales.
- **Independiente:** está en `src/landing/`, con los textos en un archivo, cada sección en el suyo y las medidas en variables propias. Se carga aparte de la aplicación. La guía es `LANDING.md`.
- **Las pantallas son las de verdad:** las captura `npm run demo:presentacion` (desde D136, con «Lindera Moda»), en claro y en oscuro y para ordenador y móvil. Así siguen a la aplicación cuando cambia.
- **Qué dice:** solo lo que la aplicación hace. Sin precios, opiniones ni clientes inventados.

**Límite:** es una página que se dibuja en el navegador. Los buscadores que no ejecutan JavaScript, y las vistas previas al compartir el enlace, solo ven el título y la descripción de `index.html`. Si importa salir en buscadores, habrá que generarla al compilar.

### T55 · 2026-12-27 · Aprobada: ordenar las tablas por cualquier columna

**Decisión:**
- **El orden lo da la API** (`order` y `direction`) en las listas por páginas: productos (también los de un cliente), devoluciones por producto, clientes, clientes que se pierden y documentos de un cliente. Con la paginación por cursor, desempate por el identificador y lo que no tiene dato siempre al final.
- **Las listas que llegan enteras** (categorías, países, regiones y categorías devueltas) se ordenan en pantalla: no hay ningún cálculo de por medio.
- **Una pieza compartida:** un botón en la cabecera, con `aria-sort` y flecha; donde las filas son fichas, un selector «Ordenar por». Sustituye a los selectores que había.
- **El orden va en la dirección de la página** (`orden`, `orden_perdidos`, `orden_documentos`, `orden_categorias`, `orden_regiones`).
- **Las exportaciones no cambian.**

**Motivo:** pedida por el usuario entre las mejoras de uso diario. Ordenar en pantalla una lista a medias daría un orden falso.

**Detalles del asistente, revisables:**
- Sin elegir sentido, las cifras y las fechas van de más a menos, y el texto de la A a la Z; los días sin comprar y el número de segmento, de menos a más.
- Los órdenes de siempre son los que se abren.
- Devoluciones gana la columna «Devuelto y anulado» (antes, el orden «Importe»), que calcula la API.
- La exportación sigue la columna elegida solo si es uno de sus órdenes de antes; si no, sale en el de siempre.
- No se ordenan las tablas de distribución, las de evolución, las de comparación, la de segmentos ni las de cargas y miembros.

### T54 · 2026-12-27 · Códigos TOTP propios, con el secreto cifrado: `cryptography` y `segno`

**Decisión:**
- **Los códigos** (TOTP, RFC 6238) se calculan con la biblioteca estándar, en `app/services/totp.py`: son unas 20 líneas, comprobadas con los vectores de la RFC. `pyotp` no añadiría nada: no impide repetir un código, que es lo delicado. Vale el código actual y los de 30 segundos antes y después, por si el reloj del móvil no va exacto.
- **El secreto se cifra** (Fernet, de `cryptography`) con `TWO_FACTOR_KEY`, de `.env`. No basta un hash, porque hace falta entero para comprobar cada código. Quien lea la base de datos o una copia de seguridad no puede sacar códigos.
- **El QR** lo dibuja `segno` como SVG, en el servidor. Se envía como imagen `data:`, sin que el secreto pase por ninguna web de códigos QR.
- **Sin la clave** la aplicación arranca y no ofrece la verificación. Con una mal escrita, no arranca y lo dice. Si la clave falta o cambia cuando alguien ya la tiene activada, su cuenta sigue cerrada: entra con un código de recuperación o se la quita el administrador.
- **Tres tablas:** `two_factor`, `recovery_codes` y `login_challenges`. El rol de las peticiones de una empresa no puede leerlas (T23).

**Por qué dos dependencias:** la biblioteca estándar no cifra ni dibuja códigos QR. `cryptography` es la habitual en Python. `segno` no depende de ninguna otra; `qrcode` necesita Pillow para dibujar imágenes.

**Alternativas descartadas:** guardar el secreto sin cifrar, que haría de una copia robada un segundo factor robado; y un token firmado entre los dos pasos, que no se puede anular al cambiar la contraseña.

### T56 · 2026-12-27 · El protocolo MCP, a mano y sin biblioteca

**Decisión:** `POST /mcp` (`app/api/mcp.py`) implementa lo mínimo del transporte «Streamable HTTP»: `initialize`, `server/discover`, `ping`, `tools/list` y `tools/call`, con respuestas JSON, sin sesiones ni conexiones abiertas. Las herramientas están en `app/api/assistant_tools.py`.

- **Habla las dos épocas del protocolo:** la revisión vigente, `2026-07-28`, en la que cada petición dice su versión, y las de antes (`2025-11-25` y `2025-06-18`), que empiezan con `initialize`. Hay clientes de las dos.
- **`Origin`:** si viene, tiene que ser el de la propia web; si no, 403. Lo pide la especificación, contra páginas que usen el navegador de alguien para llegar a un servidor local.
- **Primero la clave, después el cuerpo,** con un límite de 64 KB.
- **Las herramientas llaman a los endpoints de las pantallas** como funciones de Python, y comparten sus resultados guardados (D68). Ninguna calcula.
- `tests/api/test_assistant.py` recorre todas las herramientas y comprueba lo que no puede salir. Falla si una nueva no está en su lista.

**Por qué sin la biblioteca `mcp`:** es bastante más grande que lo que hace falta aquí, trae su propio servidor y sesiones, y la autenticación, el aislamiento por empresa y el límite de peticiones habría que escribirlos igual. El protocolo son unas 200 líneas. A cambio, una revisión nueva de MCP se añade a mano.

**Para revisar:** si se quiere ChatGPT en la web, hace falta OAuth, y entonces la biblioteca puede compensar.

### T57 · 2026-12-28 · Elegida por el usuario: cinco secciones en el menú

**Decisión** (cambia T51): el menú pasa de 16 secciones a cinco, «Hoy», «Ventas», «Productos», «Clientes» e «Informes», con «Datos», «Ajustes» y «Ayuda» aparte y con menos peso. La barra del móvil es «Hoy», «Ventas», «Productos», «Clientes» y «Más». Las direcciones de antes redirigen a su nuevo sitio: las usan las vistas guardadas y los correos.

**Motivo:** con 16 secciones al mismo nivel no se sabía por dónde empezar, y «Ajustes» y «Ayuda» quedaban fuera de la vista. El reparto está en `REDESIGN_PROMPT.md`.

**Direcciones** (detalle del asistente): lo que cuelga de una sección lleva su nombre delante, como `/ventas/paises`, `/productos/existencias`, `/informes/mes`, `/datos/cargas` o `/ajustes/miembros`. La lista de las que cambian está en `MOVED`, en `features/layout/sections.tsx`.

### T58 · 2026-12-28 · Elegida por el usuario: el aspecto «Frío y calor»

**Decisión** (cambia T27 y T51 en letra, colores, formas y densidad): el usuario la eligió entre seis propuestas. Lo que se vende más que en el otro periodo se ve cálido, y lo que se vende menos, frío, como en un mapa del tiempo.

- **En «Hoy»,** una tabla de categorías por tienda con esos colores, junto a «Qué mirar esta semana». La misma escala vale para las demás tablas y gráficos que comparan.
- **Cálido no es bueno ni frío es malo:** es más o menos. Que suban las devoluciones también sale cálido. La cifra lleva siempre su signo.
- **El azul de la marca** queda solo para lo que se puede pulsar. La cabecera es de color petróleo.
- **Letra Sofia Sans,** servida desde el proyecto en lugar de Inter.

| Uso | Claro | Oscuro |
|---|---|---|
| Fondo y cabecera | `#FFFFFF`, `#12343B` | `#0C2126`, `#123038` |
| Más: poco, bastante, mucho | `#FBDCCD`, `#F5AC8B`, `#EF8256` | `#4B3027`, `#83462E`, `#B2532F` |
| Casi igual | `#EAEEED` | `#1D383E` |
| Menos: poco, bastante, mucho | `#D3EAEB`, `#94CCD0`, `#58AEB5` | `#1A444A`, `#1F6169`, `#23757F` |

El texto llega a 4,5:1 sobre todos ellos.

**Motivo:** el color dice algo, dónde sube y dónde baja la venta, en lugar de adornar. Se reconoce sin el logo y sirve igual en una tabla larga.

**Detalles del asistente, revisables:** los saltos de color están en el 3 %, el 15 % y el 35 %. Son solo de aspecto y no cambian ninguna cifra.

- **Gráficos:** una sola serie va en petróleo. Las que se comparan van en violeta, ocre, magenta, verde y malva, por ese orden: ninguna se confunde con el cálido y el frío, y se distinguen con daltonismo. Las tiendas usarán los mismos colores.
- **La página de presentación conservó su aspecto** y la letra Inter hasta D136: el encargo pedía no tocarla.

**Límite:** la tabla necesita otro periodo con el que comparar, tiendas y categorías. Qué sale cuando falta algo está sin decidir. Ningún endpoint da hoy las categorías de todas las tiendas a la vez: hace falta uno.

## Datos que llegan solos, qué hacer con ellos y lo necesario para publicar

El usuario pidió completar las carencias señaladas el 1/1/2027: los datos a mano, las pantallas que no dicen qué hacer, las comparaciones que se contradicen y lo que falta para tener clientes reales. Eligió qué se hace; **las reglas concretas de D137 a D149 y de T59 y T60 son del asistente, y son revisables.**

### D137 · 2027-01-01 · Confirmar solo las líneas nuevas

**Decisión** (cambia D69): si una carga repite líneas de otra confirmada, el botón principal es «Confirmar solo las nuevas». Las repetidas se borran de la carga y el resumen dice cuántas eran. «Confirmarlas todas» sigue estando, y pregunta antes.

- La misma línea es la de D69. Se empareja una a una: si la otra carga tiene dos iguales y esta tres, una es nueva.
- Una carga sin nada nuevo no se puede confirmar así: se descarta.

**Motivo:** exportar siempre el mes entero es lo cómodo. **Riesgo:** dos ventas distintas que coinciden en todo se toman por la misma. Por eso se enseña cuántas son y se puede elegir.

### D138 · 2027-01-01 · Un perfil puede confirmar solas sus cargas

**Decisión** (cambia D93): en cada perfil, quien los gestiona puede activar «Confirmar solas». Viene apagado. Ante la duda, la carga espera y dice por qué:

- tiene filas con errores;
- es la primera con el perfil tal como está: nadie ha confirmado aún que lo lee bien;
- trae una moneda nueva o ventas con fecha futura;
- sus ventas por día son más de cuatro veces, o menos de la cuarta parte, de la mediana de las 10 cargas anteriores;
- repite líneas de otra y alguna no lleva número de pedido. Si todas lo llevan, las repetidas se quitan (D137);
- todas sus líneas ya están en otra, o quien la subió ya no puede importar.

Queda apuntado en el registro de actividad como «Subió una carga que se confirmó sola», y se puede revertir como cualquiera.

### D139 · 2027-01-01 · Varios archivos de una vez

**Decisión:** se importan uno detrás de otro. Solo entran sin preguntar los que encajan con un único perfil; los demás se dejan para hacerlos con el asistente. La página tiene que seguir abierta hasta que termine.

### D140 · 2027-01-01 · Subir las existencias con una clave

**Decisión:** una clave es de ventas o de existencias, y no vale para lo otro. Las existencias se leen con las columnas del último archivo subido a mano. Si una sola fila no se puede leer, no se guarda nada.

### D141 · 2027-01-01 · Conexión con WooCommerce y Shopify

**Decisión:** el trabajador trae una vez al día los pedidos nuevos o cambiados, con una clave de solo lectura que crea el usuario en su tienda. Cada vez hace una carga normal, con su archivo, que se puede ver y revertir.

- **La primera carga la confirma una persona;** las siguientes siguen D138. Mientras haya una sin revisar, no trae más.
- **La clave se guarda cifrada** con `CONNECTIONS_KEY` y no se vuelve a enseñar. Sin esa variable, la función no se ofrece.
- **Solo direcciones `https://` públicas:** nunca a la red interna del servidor, ni siguiendo redirecciones.
- **Un pedido que cambia sustituye a su versión anterior** al confirmarse la carga: no cuenta dos veces.
- Un fallo se reintenta a la hora. En «Ajustes» se dice cuál es.
- **Los nombres de los clientes llegan** si la tienda los da (D142).
- **Shopify** solo da los pedidos de los últimos 60 días con el permiso `read_orders`. Los datos del cliente pueden necesitar un permiso aparte.

**Sin comprobar:** con una tienda de verdad. Está hecho con su documentación y probado contra un servidor simulado.

### D142 · 2027-01-01 · El nombre del cliente

**Decisión:** un perfil puede leer el nombre (`customer_name`) si también lee el cliente. Se enseña junto al código en las pantallas de clientes. Los análisis siguen trabajando con el código, y no cambian.

- Es un **dato personal**. Se pide aparte y nunca en la dirección. No está en los resultados guardados, ni en lo que ve el asistente de IA. Se borra al revertir la carga o con D146.
- Si un cliente tiene varios, vale el de su venta más reciente.

### D143 · 2027-01-01 · Qué pedir y cuánto

**Decisión:** en «Existencias», se propone pedir lo que, a su ritmo de venta, no llega al plazo del proveedor más un margen. La cantidad es ritmo × (plazo + margen + días que se quieren cubrir) − existencias, hacia arriba.

- El ritmo son las unidades netas de los 90 días anteriores a la foto.
- Plazo: 14 días si no se dice otro, y se cambia por proveedor. Margen: 7. Cubrir: 30.
- **No sabe** lo que ya se ha encargado, las temporadas ni los lotes mínimos. Lo dice en pantalla.

### D144 · 2027-01-01 · Avisos por correo

**Decisión:** cada persona los activa en «Avisos». Solo se envían los nuevos desde entonces, juntos en un correo, con un enlace para dejar de recibirlos sin entrar.

### D145 · 2027-01-01 · El informe del mes compara con el año anterior

**Decisión** (cambia D90): la comparación principal es con el mismo mes del año anterior, como en «Hoy». La del mes anterior se queda como segundo dato, con su nombre. Sin datos de hace un año, se usa el mes anterior y se dice.

**Motivo:** un mismo mes podía subir en una pantalla y bajar en la otra sin que se viera por qué.

### D146 · 2027-01-01 · Borrar los datos de un cliente

**Decisión:** el propietario y los administradores pueden borrar el código, el nombre y el correo de un cliente de todas sus ventas. Las ventas se quedan, sin cliente, y los totales no cambian. Se borran también los archivos originales de esas cargas.

- No se puede deshacer, y se pregunta antes. El registro de actividad dice que se borró uno, no cuál.
- **Sigue en las copias de seguridad** hasta que caducan, y vuelve si se importa otra vez.

### D147 · 2027-01-01 · Textos legales

**Decisión:** la política de privacidad y las condiciones están en `/privacidad` y `/condiciones`, solo en español. Son **un borrador escrito a partir de lo que hace la aplicación: las tiene que revisar quien sepa de leyes**. Los datos de quien responde salen de `.env`, y hasta que están no se enlazan desde ningún sitio.

### D148 · 2027-01-01 · Correo cuando la aplicación falla

**Decisión:** con `ERRORS_TO`, un fallo de la API o del trabajador se envía por correo, agrupado para no llenar el buzón. Lleva el tipo de error y el sitio del código, sin datos de las ventas. No usa ningún servicio de fuera.

### D149 · 2027-01-01 · La copia diaria abre Docker si está cerrado

**Decisión:** la copia programada abre Docker Desktop, espera hasta 4 minutos y arranca la base de datos. Si no puede, lo apunta como antes. Cuatro de las diez últimas habían fallado por eso.

### T59 · 2027-01-01 · Publicar en un solo servidor, con Docker Compose y Caddy

**Decisión:** `compose.produccion.yml` levanta todo en una máquina: PostgreSQL, migraciones, API, trabajador, copias diarias y Caddy, que sirve la web y pone el HTTPS. Solo Caddy se ve desde internet. Los archivos van a un volumen y no a S3: con una máquina no hace falta. Guía: [`DEPLOY.md`](DEPLOY.md).

**Alternativas descartadas:** los planes gratuitos de las plataformas que duermen el servicio o borran la base de datos a los 30 días, y que no dejan tener un trabajador en marcha.

### T60 · 2027-01-01 · Las tiendas, sin bibliotecas nuevas

**Decisión:** las API de WooCommerce y Shopify se llaman con la biblioteca estándar (`app/services/shops/`). Son pocas peticiones y así se controla a qué dirección se conecta. Los pedidos se convierten en un CSV que pasa por la importación de siempre: mismas validaciones, mismo historial.
