# Registro de avances

Bitácora del proyecto: qué se ha hecho, cómo se ha comprobado, qué problemas aparecieron y qué queda pendiente. Complementa a los otros documentos:

- `docs/InsightFlow.md`: qué se quiere construir y en qué orden.
- `docs/IMPORT_FORMAT.md`: las reglas vigentes de importación.
- `docs/DECISIONS.md`: por qué se decidió cada regla.
- **Este archivo:** cómo ha avanzado el trabajo.

**Cómo se mantiene:**
- Al terminar cada bloque de trabajo se actualiza «Estado actual» y se añade una entrada al principio del «Historial», la más reciente primero.
- Las entradas no se reescriben después. Si algo cambia, se explica en una entrada nueva.

---

## Estado actual

**Actualizado:** 16 de diciembre de 2026

| Etapa (`InsightFlow.md` §11) | Estado |
|---|---|
| 0. Comprender los datos y cerrar el contrato | Terminada |
| 1. Prototipo de importación en Python | Terminada: hito de §17 cumplido |
| 2. Persistencia y multiempresa | Siguiente: pendiente de tres decisiones de §16 |
| 3. API de importación y consulta | Pendiente |
| 4. Dashboard con React | Pendiente |
| 5. RFM y Machine Learning | Pendiente |
| 6. Endurecimiento y demostración | Pendiente |

**Indicadores**

| Indicador | Valor |
|---|---|
| Tests rápidos (`pytest`) | 192, en menos de 1 s |
| Tests de aceptación (`pytest -m dataset`) | 11, en unos 28 s |
| Orígenes de datos soportados | 2: Online Retail (UCI) y un TPV ficticio |
| Importación completa de Online Retail | 541.909 filas en unos 26 s, 0 errores |
| Decisiones registradas | D1–D13 de negocio y T1–T2 técnicas |

**Pendiente inmediato**

1. Cerrar las decisiones de `InsightFlow.md` §16 que bloquean la Etapa 2:
   - si el prototipo tendrá autenticación o un usuario de desarrollo;
   - cómo y cuánto tiempo se guardan los archivos originales;
   - qué límites de tamaño y filas tienen las importaciones.
2. Hacer commit de la generalización del importador (la entrada 5 del historial está sin commit).
3. Detectar un archivo importado dos veces por su SHA-256 (D4). Necesita el historial de cargas de la Etapa 2.

---

## Historial

### 5 · 16/12/2026 · Etapa 1: el importador admite orígenes distintos de Online Retail

**Commit:** pendiente.

**Objetivo.** Resolver las nueve carencias detectadas al revisar si el código servía para otros datos y demostrarlo con un segundo origen, como pide §17.

**Qué se hizo**
- Decisiones de negocio D10–D13, tomadas por el usuario antes de programar:
  - D10: el importe canónico es siempre sin impuestos.
  - D11: el importe es después de descuentos.
  - D12: un estado desconocido da error.
  - D13: un identificador de línea repetido se descarta si es copia exacta y da error si los datos difieren.
- Decisiones técnicas: T1 (catálogo de países con `pycountry`) y T2 (perfiles en JSON).
- Motor ampliado, sin tocar la lógica específica de Online Retail:

| Carencia | Solución |
|---|---|
| Devoluciones exportadas en positivo | Las reglas pueden forzar el signo (`force_sign`) |
| Estados | Vocabulario canónico cerrado, traducción por perfil y `status_label` con el valor original |
| Impuestos y descuentos | Orden de cálculo fijo (`IMPORT_FORMAT.md` §1.4) y redondeo a 4 decimales |
| Formato del CSV | Separador, codificación y filas omitidas antes de la cabecera, configurables |
| Números | Separador de miles validado, símbolo de moneda, paréntesis y signo menos final |
| Países | Catálogo ISO común en inglés y español; las equivalencias del perfil tienen prioridad |
| Duplicados | Identificador de línea (D13) y clave de duplicado configurable |
| Fechas | Hora en otra columna, números de serie de Excel y fechas numéricas con formato |
| Perfiles | Archivos JSON validados al cargarlos; el script acepta un nombre o una ruta |

- Segundo origen: `profiles/tpv_tienda.json` y `sample-data/examples/tpv_tienda_cases.csv`, con 16 filas de casos. Es una tienda española ficticia: cp1252, `;`, fila de título, IVA incluido, estados, devoluciones en positivo y países en español.
- El perfil de Online Retail se generó como JSON a partir del objeto Python anterior, para garantizar que es idéntico.

**Verificación**
- Ciclo TDD en cada bloque: los tests se escribieron primero y se comprobó que fallaban antes de implementar.
- 192 tests rápidos y 11 de aceptación en verde.
- Online Retail da exactamente las mismas cifras que antes del cambio y tarda lo mismo.
- Importar el CSV del TPV con el perfil equivocado se detiene con el mensaje de codificación, en vez de leer caracteres mal interpretados.

**Problemas encontrados**
- Un test propio estaba mal planteado: el JSON «roto» no tenía zona horaria, así que fallaba antes de la comprobación que quería probar. Se corrigió el test; el código no tenía ese fallo.
- En Windows, pasar texto con tildes a Python por la entrada estándar lo corrompe (cp1252). Los scripts auxiliares se guardan como archivo UTF-8 antes de ejecutarlos.

**Documentación:** `IMPORT_FORMAT.md` pasa a la versión 1.1 (nuevas §1.4, §2.8–2.10 y §4; los ejemplos pasan a §5 y las decisiones a §6). También se actualizaron `DECISIONS.md`, el README (sección «Importar un archivo nuevo») y `sample-data/README.md`.

### 4 · 16/12/2026 · Revisión: ¿sirve el código para otros datos?

**Objetivo.** Responder con honestidad si el prototipo funciona con datos distintos de Online Retail.

**Conclusión**
- La arquitectura ya era genérica: un motor común y un perfil por origen.
- Pero solo se había probado con un origen, y tenía nueve carencias.
- Dos de ellas podían dar resultados incorrectos **sin avisar**: devoluciones con importe positivo y estados sin traducir.
- El resto fallaban de forma visible o solo generaban advertencias.

El usuario pidió resolverlas todas: es la entrada 5.

### 3 · 16/12/2026 · Etapa 1: prototipo de importación para Online Retail

**Commit:** `9ae2ef3` (hecho por el usuario e incluye todo lo anterior).

**Objetivo.** Primer hito de §17: convertir Online Retail al modelo canónico y generar un informe fiable de calidad de datos.

**Qué se hizo**
- Paquete `backend/app/services/imports/`:

| Módulo | Función |
|---|---|
| `parsing.py` | Interpretación de valores |
| `canonical.py` | Modelo canónico |
| `profile.py` | Perfil Pydantic |
| `classification.py` | Reglas de clasificación |
| `pipeline.py` | Pipeline completo |
| `report.py` | Informe legible |

- `scripts/run_import.py`: lanza la importación desde la terminal y muestra el informe.
- Tests escritos antes del código (TDD): 94 rápidos, incluidos los 16 casos de ejemplo, y 11 de aceptación sobre el Excel completo, marcados como `dataset`.

**Resultados sobre el archivo completo (541.909 filas)**
- 0 errores.
- Las cifras coinciden con la inspección, que se obtuvo de forma independiente:
  - envíos 2.110, comisiones 87, descuentos 77, ajustes 575 y `other` 97;
  - 5.268 posibles duplicados, 135.080 líneas sin cliente y 1.265 países sin código ISO;
  - importe neto total de 9.747.747,93, idéntico calculado con `Decimal` y con `float`.
- Cifras nuevas que no salen de la inspección: 527.795 ventas, 8.704 cancelaciones y 2.464 movimientos de inventario.

**Problemas encontrados**
- `zoneinfo` necesita el paquete `tzdata` en Windows. Ya lo traía Pandas, pero se declaró como dependencia explícita.

### 2 · 16/12/2026 · Etapa 0: contrato de importación (D1–D9)

**Qué se hizo**
- `docs/IMPORT_FORMAT.md` v1.0: modelo canónico, 9 tipos de línea, reglas generales, perfil de Online Retail y 16 ejemplos de entrada y salida.
- Nueve decisiones aprobadas por el usuario, registradas en `docs/DECISIONS.md`:
  - D1: qué entra en las ventas netas.
  - D2: ajustes de inventario.
  - D3: cancelaciones.
  - D4: duplicados.
  - D5: códigos de producto en mayúsculas.
  - D6: moneda y zona horaria.
  - D7: precisión numérica.
  - D8: códigos dudosos.
  - D9: documentos con varias horas.
- `sample-data/examples/online_retail_cases.csv`: los 16 casos, con datos inventados.

### 1 · 16/12/2026 · Etapa 0: entorno e inspección de Online Retail

**Qué se hizo**
- Entorno:
  - repositorio Git;
  - `backend/` con entorno virtual y dependencias fijadas (`requirements.txt` y `requirements-dev.txt`);
  - pytest y `.gitignore`.
- Descarga de Online Retail desde UCI en `backend/sample-data/raw/`, fuera de Git. SHA-256: `43465a06…676d`.
- `scripts/inspect_online_retail.py`: genera `docs/inspection/online_retail.md` (13 secciones y ningún identificador de cliente).

**Hallazgos principales del archivo**
- Hay tres tipos de documento: ventas, cancelaciones con prefijo `C` y ajustes con prefijo `A`.
- 33 códigos no son productos: envíos, comisiones, descuentos y ajustes manuales.
- El 24,93 % de las líneas no tienen cliente.
- Hay 5.268 filas idénticas y ninguna clave única de línea.
- Algunos precios tienen 3 decimales.
- La moneda no aparece en el archivo y las fechas no tienen zona horaria.

**Problemas encontrados**
- Durante la inspección, `sample-data/` se movió a `backend/`. Las reglas del `.gitignore` estaban ancladas a la raíz y dejaron de proteger la carpeta `raw/`. Se corrigieron con `**/` y se comprobó con `git check-ignore`.
- Una cifra sospechosa (113.452 descripciones con espacios sobrantes) se verificó aparte antes de darla por buena: era correcta.
