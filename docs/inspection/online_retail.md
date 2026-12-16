# Inspección de Online Retail

> Informe generado automáticamente por el script de inspección de la Etapa 0, ya retirado del repositorio (se puede recuperar del commit `9ae2ef3`). Es un registro de lo que se encontró: no se edita a mano. Sus cifras principales las comprueban los tests de aceptación (`pytest -m dataset`).

- Archivo: `Online Retail.xlsx` (22,6 MiB)
- SHA-256: `43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d`
- Hojas: `Online Retail` (se analiza la primera)
- Filas: **541.909** · columnas: **8**
- Generado: 2026-12-16 19:25 · lectura del Excel: 14,2 s

## 1. Columnas

| Columna | dtype Pandas | Tipos Python | Nulos | % nulos | Textos vacíos | Distintos |
|---|---|---|---|---|---|---|
| InvoiceNo | object | int, str | 0 | 0,00 % | 0 | 25.900 |
| StockCode | object | int, str | 0 | 0,00 % | 0 | 4.070 |
| Description | object | int, str | 1.454 | 0,27 % | 0 | 4.223 |
| Quantity | int64 | int | 0 | 0,00 % | 0 | 722 |
| InvoiceDate | datetime64[us] | Timestamp | 0 | 0,00 % | 0 | 23.260 |
| UnitPrice | float64 | float | 0 | 0,00 % | 0 | 1.630 |
| CustomerID | float64 | float | 135.080 | 24,93 % | 0 | 4.372 |
| Country | str | str | 0 | 0,00 % | 0 | 38 |

Filas completamente vacías: **0**.

## 2. InvoiceNo (documento)

Documentos distintos: **25.900**.

Clasificación por prefijo alfabético del número de documento:

| Prefijo | Filas | Documentos | Qty < 0 | Qty > 0 | Precio < 0 | Precio = 0 | Con cliente | Ejemplos |
|---|---|---|---|---|---|---|---|---|
| (sin prefijo) | 532.618 | 22.061 | 1.336 | 531.282 | 0 | 2.515 | 397.924 | 536365, 536366, 536367 |
| A | 3 | 3 | 0 | 3 | 2 | 0 | 0 | A563185, A563186, A563187 |
| C | 9.288 | 3.836 | 9.288 | 0 | 0 | 0 | 8.905 | C536379, C536383, C536391 |

Números de documento que no siguen el patrón `[letra opcional] + 6 dígitos`: **0**.

## 3. Quantity

- Mínimo: -80.995 · máximo: 80.995 · mediana: 3
- Negativas: **10.624** (1,96 %)
- Cero: **0**

### Cantidades negativas según el prefijo del documento

| Prefijo | Qty ≥ 0 | Qty < 0 |
|---|---|---|
| (sin prefijo) | 531.282 | 1.336 |
| A | 3 | 0 |
| C | 0 | 9.288 |

### Cantidades negativas en documentos sin prefijo

- Filas: **1.336**
- Con precio 0: 1.336 · con cliente: 0

| Description | Filas |
|---|---|
| — | 862 |
| check | 120 |
| damages | 45 |
| damaged | 42 |
| ? | 41 |
| sold as set on dotcom | 20 |
| Damaged | 14 |
| thrown away | 9 |
| Unsaleable, destroyed. | 9 |
| ?? | 7 |
| damages? | 5 |
| wet damaged | 5 |
| ebay | 5 |
| smashed | 4 |
| missing | 3 |

### Valores extremos (mayor valor absoluto)

| InvoiceNo | StockCode | Description | Quantity | UnitPrice | InvoiceDate | ¿Cliente? |
|---|---|---|---|---|---|---|
| 581483 | 23843 | PAPER CRAFT , LITTLE BIRDIE | 80995 | 2.08 | 2011-12-09 09:15:00 | sí |
| C581484 | 23843 | PAPER CRAFT , LITTLE BIRDIE | -80995 | 2.08 | 2011-12-09 09:27:00 | sí |
| 541431 | 23166 | MEDIUM CERAMIC TOP STORAGE JAR | 74215 | 1.04 | 2011-01-18 10:01:00 | sí |
| C541433 | 23166 | MEDIUM CERAMIC TOP STORAGE JAR | -74215 | 1.04 | 2011-01-18 10:17:00 | sí |
| 578841 | 84826 | ASSTD DESIGN 3D PAPER STICKERS | 12540 | 0.0 | 2011-11-25 15:57:00 | sí |
| 556690 | 23005 | printing smudges/thrown away | -9600 | 0.0 | 2011-06-14 10:37:00 | no |
| 556691 | 23005 | printing smudges/thrown away | -9600 | 0.0 | 2011-06-14 10:37:00 | no |
| C536757 | 84347 | ROTATING SILVER ANGELS T-LIGHT HLDR | -9360 | 0.03 | 2010-12-02 14:23:00 | sí |
| 556687 | 23003 | Printing smudges/thrown away | -9058 | 0.0 | 2011-06-14 10:36:00 | no |
| 542504 | 37413 | — | 5568 | 0.0 | 2011-01-28 12:03:00 | no |

## 4. UnitPrice

- Mínimo: -11.062,06 · máximo: 38.970,00
- Percentiles 1/25/50/75/99: 0,19 · 1,25 · 2,08 · 4,13 · 18,00
- Precio 0: **2.515** (0,46 %)
- Precio negativo: **2**

### Precios negativos

| InvoiceNo | StockCode | Description | Quantity | UnitPrice | InvoiceDate | ¿Cliente? |
|---|---|---|---|---|---|---|
| A563186 | B | Adjust bad debt | 1 | -11062.06 | 2011-08-12 14:51:00 | no |
| A563187 | B | Adjust bad debt | 1 | -11062.06 | 2011-08-12 14:52:00 | no |

### Precio 0

Con cliente: 40 · sin cliente: 2.475 · sin descripción: 1.454.

| Description | Filas |
|---|---|
| — | 1.454 |
| check | 159 |
| ? | 47 |
| damages | 45 |
| damaged | 43 |
| found | 25 |
| sold as set on dotcom | 20 |
| adjustment | 16 |
| Damaged | 14 |
| FRENCH BLUE METAL DOOR SIGN 1 | 9 |

### Decimales del precio

Número de decimales con que aparece el precio (usando la representación más corta del valor leído). Sirve para decidir la precisión de `NUMERIC`.

| Decimales | Filas |
|---|---|
| 1 | 31.273 |
| 2 | 510.632 |
| 3 | 4 |

Ejemplos con más de 2 decimales:

| InvoiceNo | StockCode | Description | Quantity | UnitPrice | InvoiceDate | ¿Cliente? |
|---|---|---|---|---|---|---|
| 550193 | PADS | PADS TO MATCH ALL CUSHIONS | 1 | 0.001 | 2011-04-15 09:27:00 | sí |
| 561226 | PADS | PADS TO MATCH ALL CUSHIONS | 1 | 0.001 | 2011-07-26 10:13:00 | sí |
| 568200 | PADS | PADS TO MATCH ALL CUSHIONS | 1 | 0.001 | 2011-09-25 14:58:00 | sí |
| 568375 | BANK CHARGES | Bank Charges | 1 | 0.001 | 2011-09-26 17:01:00 | sí |

## 5. StockCode (producto)

Tipos con que Pandas lee la columna: `int` (487.036), `str` (54.873).

Códigos distintos: **4.070**.

### Códigos que no siguen el patrón `5 dígitos + letras opcionales`

Filas: **2.995** · códigos distintos: **33**.

| StockCode | Descripción más frecuente | Filas | Qty < 0 | Con cliente | Σ Qty×Precio |
|---|---|---|---|---|---|
| `POST` | POSTAGE | 1.256 | 126 | 1.196 | 66.230,64 |
| `DOT` | DOTCOM POSTAGE | 710 | 1 | 16 | 206.245,48 |
| `M` | Manual | 571 | 244 | 465 | -68.674,19 |
| `C2` | CARRIAGE | 144 | 2 | 134 | 6.986,00 |
| `D` | Discount | 77 | 77 | 77 | -5.696,22 |
| `S` | SAMPLES | 63 | 61 | 0 | -3.049,39 |
| `BANK CHARGES` | Bank Charges | 37 | 25 | 12 | -7.175,64 |
| `AMAZONFEE` | AMAZON FEE | 34 | 32 | 0 | -221.520,50 |
| `CRUK` | CRUK Commission | 16 | 16 | 16 | -7.933,43 |
| `DCGSSGIRL` | GIRLS PARTY BAG | 13 | 0 | 0 | 144,43 |
| `DCGSSBOY` | BOYS PARTY BAG | 11 | 0 | 0 | 150,55 |
| `gift_0001_20` | Dotcomgiftshop Gift Voucher £20.00 | 10 | 0 | 0 | 167,05 |
| `gift_0001_10` | Dotcomgiftshop Gift Voucher £10.00 | 9 | 0 | 0 | 74,97 |
| `gift_0001_30` | Dotcomgiftshop Gift Voucher £30.00 | 8 | 0 | 0 | 175,53 |
| `DCGS0003` | BOXED GLASS ASHTRAY | 5 | 1 | 0 | 9,94 |
| `PADS` | PADS TO MATCH ALL CUSHIONS | 4 | 0 | 4 | 0,00 |
| `gift_0001_50` | Dotcomgiftshop Gift Voucher £50.00 | 4 | 0 | 0 | 167,56 |
| `B` | Adjust bad debt | 3 | 0 | 0 | -11.062,06 |
| `gift_0001_40` | Dotcomgiftshop Gift Voucher £40.00 | 3 | 0 | 0 | 100,70 |
| `DCGS0069` | OOH LA LA DOGS COLLAR | 2 | 1 | 0 | 15,79 |
| `DCGS0070` | CAMOUFLAGE DOG COLLAR | 2 | 1 | 0 | 12,72 |
| `DCGS0076` | SUNJAR LED NIGHT NIGHT LIGHT | 2 | 0 | 0 | 48,39 |
| `DCGS0004` | HAYNES CAMPER SHOULDER BAG | 1 | 0 | 0 | 16,63 |
| `DCGS0055` | — | 1 | 1 | 0 | 0,00 |
| `DCGS0057` | — | 1 | 1 | 0 | 0,00 |
| `DCGS0066P` | — | 1 | 1 | 0 | 0,00 |
| `DCGS0067` | ebay | 1 | 1 | 0 | 0,00 |
| `DCGS0068` | ebay | 1 | 1 | 0 | 0,00 |
| `DCGS0071` | — | 1 | 1 | 0 | 0,00 |
| `DCGS0072` | — | 1 | 1 | 0 | 0,00 |
| `DCGS0073` | ebay | 1 | 1 | 0 | 0,00 |
| `DCGS0074` | — | 1 | 1 | 0 | 0,00 |
| `m` | Manual | 1 | 0 | 0 | 2,55 |

Códigos que solo se diferencian en mayúsculas/minúsculas: **112** grupos.

- `15056BL`, `15056bl`
- `15056N`, `15056n`
- `15056P`, `15056p`
- `15060B`, `15060b`
- `18098C`, `18098c`
- `35809A`, `35809a`
- `46776A`, `46776a`
- `46776B`, `46776b`
- `46776E`, `46776e`
- `46776F`, `46776f`

### Códigos con varias descripciones

Códigos con más de una descripción distinta: **650** de 4.070.

| StockCode | Nº descripciones | Algunas descripciones |
|---|---|---|
| `20713` | 8 | JUMBO BAG OWLS / wrongly marked. 23343 in box / wrongly coded-23343 / found / Found |
| `23084` | 7 | RABBIT NIGHT LIGHT / temp adjustment / allocate stock for dotcom orders ta / add stock to allocate online orders / for online retail orders |
| `21830` | 6 | ASSORTED CREEPY CRAWLIES / MERCHANT CHANDLER CREDIT ERROR, STO / sold as 1 / ? / damaged |
| `85175` | 6 | CACTI T-LIGHT CANDLES / Amazon sold sets / dotcom sold sets / wrongly sold sets / ? sold as sets? |
| `21181` | 5 | PLEASE ONE PERSON METAL SIGN / on cargo order / adjustment / check / dotcom |

## 6. Description

- Guardadas por Excel como número: 1 (`20713`)
- Nulas: **1.454** · de ellas con precio 0: 1.454 · con cliente: 0
- Con espacios al inicio o al final: 113.452

### Descripciones solo en minúsculas

El catálogo está en mayúsculas; las descripciones en minúsculas suelen ser anotaciones manuales. Filas: **493**.

| Description | Filas | Σ Quantity |
|---|---|---|
| check | 159 | -12.030 |
| damages | 45 | -4.338 |
| damaged | 43 | -1.632 |
| found | 25 | 1.990 |
| sold as set on dotcom | 20 | -2.393 |
| adjustment | 16 | 328 |
| thrown away | 9 | -4.110 |
| amazon | 8 | 161 |
| dotcom | 6 | 22 |
| damages? | 5 | -576 |
| had been put aside | 5 | 248 |
| ebay | 5 | -37 |
| wet damaged | 5 | -509 |
| smashed | 4 | -350 |
| mailout | 3 | 300 |
| wet pallet | 3 | -1.608 |
| missing | 3 | -1.318 |
| test | 3 | 1 |
| damages wax | 2 | -2.844 |
| wet rusty | 2 | -1.152 |

## 7. CustomerID

- Nulos: **135.080** (24,93 %)
- Clientes distintos: **4.372**
- dtype leído: `float64` · ¿todos los valores son enteros?: sí
- Rango: 12.346 – 18.287

Documentos según tengan cliente:

| Situación | Documentos |
|---|---|
| Todas las líneas con cliente | 22.190 |
| Ninguna línea con cliente | 3.710 |
| Mezcla | 0 |

Clientes asociados a más de un país: **8**.

## 8. Coherencia dentro de cada documento

Un mismo documento debería tener una sola fecha, un solo país y un solo cliente.

| Comprobación | Documentos que la incumplen |
|---|---|
| Más de una fecha/hora | 43 |
| Más de un país | 0 |
| Más de un cliente (vacío cuenta como valor) | 0 |

Ejemplos de documentos con varias fechas:

| InvoiceNo | Primera | Última | Fechas distintas |
|---|---|---|---|
| 536591 | 2010-12-01 16:57:00 | 2010-12-01 16:58:00 | 2 |
| 540185 | 2011-01-05 13:40:00 | 2011-01-05 13:41:00 | 2 |
| 541596 | 2011-01-19 16:18:00 | 2011-01-19 16:19:00 | 2 |
| 541631 | 2011-01-20 10:47:00 | 2011-01-20 10:48:00 | 2 |
| 541809 | 2011-01-21 14:58:00 | 2011-01-21 14:59:00 | 2 |
| 541816 | 2011-01-21 15:56:00 | 2011-01-21 15:57:00 | 2 |
| 541849 | 2011-01-23 13:33:00 | 2011-01-23 13:34:00 | 2 |
| 542217 | 2011-01-26 12:35:00 | 2011-01-26 12:36:00 | 2 |

## 9. InvoiceDate

- Desde **2010-12-01 08:26:00** hasta **2011-12-09 12:50:00**
- Días con datos: 305 de 374 días naturales
- Filas con segundos distintos de 0: 0
- Hora mínima: 6:00 · hora máxima: 20:00
- Zona horaria: no indicada (fechas *naive*)

### Filas y documentos por mes

| Mes | Filas | Documentos |
|---|---|---|
| 2010-12 | 42.481 | 2.025 |
| 2011-01 | 35.147 | 1.476 |
| 2011-02 | 27.707 | 1.393 |
| 2011-03 | 36.748 | 1.983 |
| 2011-04 | 29.916 | 1.744 |
| 2011-05 | 37.030 | 2.162 |
| 2011-06 | 36.874 | 2.012 |
| 2011-07 | 39.518 | 1.927 |
| 2011-08 | 35.284 | 1.737 |
| 2011-09 | 50.226 | 2.327 |
| 2011-10 | 60.742 | 2.637 |
| 2011-11 | 84.711 | 3.462 |
| 2011-12 | 25.525 | 1.015 |

### Filas por día de la semana

| Día | Filas |
|---|---|
| lunes | 95.111 |
| martes | 101.808 |
| miércoles | 94.565 |
| jueves | 103.857 |
| viernes | 82.193 |
| sábado | 0 |
| domingo | 64.375 |

## 10. Duplicados y claves candidatas

- Filas idénticas en las 8 columnas (copias sobrantes): **5.268**
- Grupos de filas idénticas: 4.879 · tamaño máximo de grupo: 20
- Copias sobrantes por prefijo: (sin prefijo): 5.231, C: 37

Que dos filas sean idénticas no prueba que sean un error: pueden ser dos líneas legítimas iguales dentro del mismo pedido (ver sección 6.7 del documento de producto). El archivo no tiene identificador de línea.

### ¿Qué combinación de columnas identifica una línea?

| Clave | Filas que no son únicas | % |
|---|---|---|
| InvoiceNo + StockCode | 20.378 | 3,76 % |
| InvoiceNo + StockCode + Quantity | 10.426 | 1,92 % |
| InvoiceNo + StockCode + Quantity + UnitPrice | 10.153 | 1,87 % |
| InvoiceNo + StockCode + Description + Quantity + UnitPrice | 10.149 | 1,87 % |

## 11. Country

Valores distintos: **38**.

| Country | Filas | Documentos | Clientes |
|---|---|---|---|
| United Kingdom | 495.478 | 23.494 | 3.950 |
| Germany | 9.495 | 603 | 95 |
| France | 8.557 | 461 | 87 |
| EIRE | 8.196 | 360 | 3 |
| Spain | 2.533 | 105 | 31 |
| Netherlands | 2.371 | 101 | 9 |
| Belgium | 2.069 | 119 | 25 |
| Switzerland | 2.002 | 74 | 21 |
| Portugal | 1.519 | 71 | 19 |
| Australia | 1.259 | 69 | 9 |
| Norway | 1.086 | 40 | 10 |
| Italy | 803 | 55 | 15 |
| Channel Islands | 758 | 33 | 9 |
| Finland | 695 | 48 | 12 |
| Cyprus | 622 | 20 | 8 |
| Sweden | 462 | 46 | 8 |
| Unspecified | 446 | 13 | 4 |
| Austria | 401 | 19 | 11 |
| Denmark | 389 | 21 | 9 |
| Japan | 358 | 28 | 8 |
| Poland | 341 | 24 | 6 |
| Israel | 297 | 9 | 4 |
| USA | 291 | 7 | 4 |
| Hong Kong | 288 | 15 | 0 |
| Singapore | 229 | 10 | 1 |
| Iceland | 182 | 7 | 1 |
| Canada | 151 | 6 | 4 |
| Greece | 146 | 6 | 4 |
| Malta | 127 | 10 | 2 |
| United Arab Emirates | 68 | 3 | 2 |
| European Community | 61 | 5 | 1 |
| RSA | 58 | 1 | 1 |
| Lebanon | 45 | 1 | 1 |
| Lithuania | 35 | 4 | 1 |
| Brazil | 32 | 1 | 1 |
| Czech Republic | 30 | 5 | 1 |
| Bahrain | 19 | 4 | 2 |
| Saudi Arabia | 10 | 2 | 1 |

## 12. Importe de línea calculado (Quantity × UnitPrice)

Cálculo exploratorio con `float`. La moneda no aparece en el archivo.

| Prefijo | Σ positivos | Σ negativos | Σ neto |
|---|---|---|---|
| (sin prefijo) | 10.655.622,48 | 0,00 | 10.655.622,48 |
| A | 11.062,06 | -22.124,12 | -11.062,06 |
| C | 0,00 | -896.812,49 | -896.812,49 |
| **Total** | 10.666.684,54 | -918.936,61 | 9.747.747,93 |

Importe neto de líneas con código no estándar: **-44.562,50** (2.995 filas).

## 13. ¿Las cancelaciones tienen una venta previa?

Heurística: una línea de un documento `C` con cliente se considera emparejada si existe una venta (sin prefijo, Qty > 0) del mismo cliente y el mismo StockCode con fecha igual o anterior.

| Situación | Líneas de cancelación |
|---|---|
| Con venta previa encontrada | 7.599 |
| Sin venta previa en el archivo | 1.306 |
| Cancelaciones sin cliente (no evaluables) | 383 |

Las cancelaciones sin venta previa pueden referirse a ventas anteriores al inicio del archivo; restarlas haría negativo el periodo en que aparecen.
