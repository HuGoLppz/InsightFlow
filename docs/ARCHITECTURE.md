# Arquitectura

Cómo está montado InsightFlow: qué piezas hay, cómo viaja un archivo de ventas hasta el panel y qué protege los datos de cada empresa. Es la vista de conjunto; el detalle está en otros documentos:

| Para | Documento |
|---|---|
| Qué se quiere construir y por qué | [`InsightFlow.md`](InsightFlow.md) |
| Tablas, restricciones e índices | [`DATA_MODEL.md`](DATA_MODEL.md) |
| Reglas de importación | [`IMPORT_FORMAT.md`](IMPORT_FORMAT.md) |
| Por qué se decidió cada cosa (D de negocio, T técnicas) | [`DECISIONS.md`](DECISIONS.md) |
| Cómo se trabaja en el código | [`AGENTS.md`](AGENTS.md) |

---

## 1. Piezas

```mermaid
flowchart LR
    U([Navegador]) -->|HTTPS| F[Frontend<br/>React + Vite]
    IA([Asistente de IA]) -->|/api/mcp, solo lectura| A
    P([Otro programa]) -->|sube archivos con clave| A
    F -->|/api, misma web| A[API<br/>FastAPI]
    A --> DB[(PostgreSQL)]
    A -->|archivo original| S[(Almacenamiento<br/>disco o S3)]
    W[Trabajador<br/>python -m app.worker] --> DB
    W -->|lee el archivo| S
```

| Pieza | Qué hace | Dónde |
|---|---|---|
| **Frontend** | La página de presentación (T53), que no usa la API, y las pantallas de la aplicación. No calcula indicadores: pide, muestra y da formato. En español, inglés y francés, e instalable como icono. | `frontend/src/` |
| **API** | Recibe las peticiones, comprueba la sesión y el acceso a la empresa, y llama a los servicios. Guarda el archivo subido y deja la carga en cola: no la procesa. | `backend/app/api/` |
| **Trabajador** | Toma las cargas en cola, las importa y las deja pendientes de revisar. También borra en segundo plano lo revertido o descartado y, cada hora, las sesiones caducadas, las cuentas sin confirmar y la actividad de más de 12 meses; calcula los avisos y la comparación con otras tiendas; y envía los informes y las descargas programadas por correo. Se pueden arrancar varios. | `backend/app/worker.py` |
| **PostgreSQL** | Los datos, los totales precalculados (con disparadores), la cola de cargas y la seguridad a nivel de fila. | Migraciones en `backend/migrations/` |
| **Almacenamiento** | Los archivos originales tal como se subieron, en `{empresa}/{carga}/`. En disco o en un servicio compatible con S3, con la misma interfaz (`Storage`). | `backend/app/services/storage.py` |

**Por qué un trabajador aparte (T9).** Importar Online Retail lleva unos 70 s. Dentro de una petición, el navegador esperaría todo ese tiempo y un corte de red perdería el trabajo. Con una cola en PostgreSQL (`FOR UPDATE SKIP LOCKED`) no hace falta otro servicio, como Redis: la API responde al momento y el trabajador procesa la carga aparte.

**En local** (Docker Compose): PostgreSQL 18 en el puerto 5432 y SeaweedFS (S3) en el 8333. La API (8000), el trabajador y Vite (5173) se arrancan a mano: ver el [README](../README.md).

---

## 2. Backend por capas

```mermaid
flowchart TB
    R[api/ — rutas finas] --> SC[schemas/ — entrada y salida, Pydantic]
    R --> SV[services/ — reglas de negocio y consultas]
    SV --> M[models/ — tablas, SQLAlchemy]
    SV --> I[services/imports/ — motor de importación]
    M --> DBL[db/ — motor, migraciones, empresa de la sesión]
```

- **Las rutas no tienen reglas:** validan, llaman a un servicio y dan forma a la respuesta.
- **Errores del servicio:** los servicios lanzan errores de dominio (`NotFound`, `Conflict`, `AccessDenied`…) y `app/main.py` los traduce a HTTP en un único sitio.
- **Errores de validación (422):** se reescriben en español en `app/api/validation.py`.
- **Las restricciones que deben cumplirse siempre están en la base de datos** (claves, `CHECK`, disparadores), no solo en el código.

---

## 3. De un archivo al panel

```mermaid
sequenceDiagram
    actor U as Usuario
    participant API
    participant DB as PostgreSQL
    participant S as Almacenamiento
    participant W as Trabajador

    U->>API: Sube el archivo con un perfil
    API->>S: Guarda el original
    API->>DB: Carga «en cola»
    API-->>U: 202, la página de la carga
    W->>DB: Toma la carga (SKIP LOCKED, por turnos entre empresas)
    W->>S: Lee el archivo por bloques
    W->>DB: Líneas e incidencias, bloque a bloque
    W->>DB: Carga «pendiente de revisar», con su resumen
    U->>API: Revisa el resumen y las incidencias, y confirma
    API->>DB: Carga «confirmada»
    Note over DB: Los disparadores ya sumaron sus líneas<br/>a los totales por tramo y moneda
    U->>API: Abre el panel
    API->>DB: Indicadores desde los totales de las cargas confirmadas
```

**0. Antes de subirlo, el asistente lo inspecciona (T36).** `POST …/imports/inspect` recibe el archivo, lo lee en una carpeta temporal y lo borra al responder: no guarda nada ni crea ninguna carga. Devuelve cómo se ha leído (codificación, separador, filas de título y hoja, detectados si el usuario no los indica), las columnas, unas filas de muestra, qué perfiles de la empresa encajan y qué columna parece cada campo (D39). Por eso el archivo viaja otra vez al subirlo. Con `POST …/imports/preview`, el asistente prueba un perfil todavía sin guardar: el mismo motor de importación transforma las primeras 50 filas, como si el archivo terminara ahí, y tampoco se guarda nada. Con un perfil que ya encaja, `POST …/imports/overview` da el importe, los días y las ventas de las primeras 20.000 filas, y la inspección dice cómo están escritos los números y las fechas de cada columna (D133). Un perfil nuevo creado con el asistente lo arma el frontend (`newProfile.ts`), reglas de clasificación incluidas (D38, D41 y D42); la API lo valida igual que cualquier otro perfil.

**1. El perfil dice cómo leer el archivo** (`IMPORT_FORMAT.md`):
- columnas, formatos de fecha y número, moneda e impuestos;
- qué es una devolución o una anulación.

El motor no sabe nada de Online Retail ni del TPV: un origen nuevo es un perfil nuevo, en JSON.

**2. Nada cuenta hasta confirmarlo (D20).** Mientras se procesa y mientras espera revisión, sus líneas existen pero ningún análisis las ve. Así:
- el procesamiento por bloques es todo o nada;
- revertir o descartar solo cambia el estado al momento, y el trabajador borra las líneas después.

**3. Totales precalculados (E2).** Al insertar líneas, un disparador por sentencia suma sus importes en `sales_buckets`, por carga, moneda y tramo de 15 minutos en UTC. Con tramos de 15 minutos, el día local de cualquier zona horaria es una suma exacta de tramos (`DATA_MODEL.md`). El panel suma esos totales en vez de recorrer cientos de miles de líneas. Las líneas no se modifican nunca: un `UPDATE` da error, porque dejaría los totales desfasados.

**4. Monedas (D24).** Cada moneda va por su lado de principio a fin: nunca se suman importes de monedas distintas.

**Líneas repetidas entre archivos (D69).** Al revisar una carga, `GET …/imports/{id}/overlaps` dice cuántas de sus líneas ya están en otra confirmada (`app/services/imports/overlaps.py`). Solo avisa.

**5. La cola es justa (D25):**
- reparto por turnos entre empresas;
- como mucho 2 cargas de una empresa procesándose a la vez, y 10 sin terminar;
- un latido del trabajador distingue una carga lenta de una abandonada (E5).

### Resultados guardados y filtro por lugar

Los análisis se calculan la primera vez y se guardan (D68, `app/services/saved_results.py`): repetir la misma consulta no vuelve a recorrer las líneas. Los tiempos de los apartados siguientes son los de esa primera vez.

Todos aceptan `country` y `region` (D67, `app/services/places.py`). Con filtro, el panel también suma las líneas: los totales precalculados no guardan el lugar.

### Ficha de cliente

`…/customers/detail`, `documents`, `products` y `segment` (D73, `app/services/customer_detail.py`). El identificador va como parámetro, porque puede llevar «/». Los indicadores y los productos salen de las mismas funciones que el panel y «Productos», con las líneas de ese cliente. No hay índice por cliente: la consulta del que más líneas tiene en Online Retail (7.983) tarda unos 50 ms.

### Retención

`…/cohorts` (D77, `app/services/cohorts.py`). Una sola consulta sobre toda la historia: los meses con alguna venta de cada cliente y, de ellos, el primero, que es su grupo. Los porcentajes salen de esos recuentos.

### Clientes que se están perdiendo

`…/customers/lapsing` (D76, `app/services/lapsing.py`). Una sola consulta sobre toda la historia de la empresa: las compras de cada cliente por día, los días entre ellas y su mediana. La respuesta se guarda como las demás (D68).

### Devoluciones y descuentos

`…/returns`, con `evolution`, `products` y `categories` (D78, `app/services/returns.py`), y `promotions` (D123, `promotions.py`). Las cuatro primeras cuentan igual, con las mismas expresiones de SQL, sobre las líneas confirmadas. La tasa se calcula en la consulta, porque la lista se ordena por ella. El nombre de cada producto sale de la misma función que en «Productos» (`products.ranked_names`, D35).

### Códigos unidos (D118)

Los análisis no leen la tabla `sales_lines` sino `SalesLine` (`app/models/merges.py`): la misma tabla con los códigos de cliente y producto cambiados por el principal, según `merged_codes`. No es una vista de la base de datos, sino una subconsulta mapeada, y **solo se lee**. Para escribir o borrar está `ImportedLine`, que es la tabla tal como se importó. El buscador hace lo mismo. Las líneas no se tocan, así que separar los códigos deja todo como estaba. Sugerencias y uniones: `matches.py` y `merges.py`.

### Existencias (D102)

Se suben en un archivo aparte (`stock_file.py`, `…/stock/…`) a sus propias tablas, `stock_snapshots` y `stock_items`, y no se mezclan con las ventas. Cada foto confirmada es la actual; se guardan las 12 últimas. `stock.py` calcula lo parado, la cobertura y lo vendido, cruzando la foto con las ventas de los 90 días anteriores.

### Avisos y tareas del trabajador

Cuando no hay cargas en cola, el trabajador ejecuta lo periódico (`app/worker.py`):

- **Avisos** (`alerts.py`, D111): tras cambiar las cargas confirmadas y una vez al día. Solo dentro de la aplicación.
- **Comparación con otras tiendas** (`benchmark.py`, D115): a partir del día 8, el mes anterior, solo de las empresas que participan. Guarda cuartiles por sector y moneda en `benchmark_results`, nunca datos de una empresa, y solo con 10 o más.
- **Informe por correo y descargas programadas** (`report_mail.py` y `scheduled_downloads.py`), si hay correo configurado.
- **Limpieza:** sesiones, enlaces y cuentas sin confirmar caducados, y actividad de más de 12 meses.

### Informes a medida (D99)

`…/reports/catalog`, `run` y `export` (`custom_reports.py`). La lista de agrupaciones y cifras es cerrada: de la petición solo llegan sus claves. Los guardados comparten tabla con las vistas (`saved_views`, D103) y se pueden programar (`report_downloads`, D113); el Excel lo escribe `report_files.py`.

### Preguntar desde un asistente de IA (D109)

`POST /api/mcp` (`app/api/mcp.py`, T56) es un servidor MCP de solo lectura, hecho a mano. La clave (`assistant_keys.py`) dice de qué empresa se trata, y la sesión entra en ella como en cualquier petición. Cada herramienta (`assistant_tools.py`) usa el mismo endpoint o servicio que la pantalla, así que no calcula nada propio. Cómo conectarlo: [`AI_ASSISTANT.md`](AI_ASSISTANT.md).

### Coste, tienda, canal y vendedor

Son cuatro columnas opcionales de `sales_lines` (D79, D80) que el perfil asigna como las demás. El coste se guarda con el signo de la línea, así que el margen es una suma. `app/services/margins.py` decide si se enseña, según la parte de las ventas que lo trae. Después se añadieron, igual de opcionales, `supplier`, `brand` y `payment_method` (D105, D106), `tax_rate` (D101) y `customer_email` (D107). La tienda, el canal, el vendedor, el proveedor, la marca y la forma de pago son parte del filtro de lugar (`places.py`), así que cualquier análisis los acepta sin código propio; `origins.py` los compara entre sí.

### Más análisis

Todos salen de las líneas confirmadas, aceptan el filtro de lugar y guardan su resultado (D68):

| Qué | Dónde | Decisión |
|---|---|---|
| Días y horas de venta | `sales_times.py` | D81 |
| Productos A, B y C | `product_abc.py` | D82 |
| Productos que se están parando | `product_stopping.py`, con la regla de `lapsing.py` | D83 |
| Productos que se compran juntos | `baskets.py` | D84 |
| Gasto de un cliente a 3, 6 y 12 meses | `customer_spend.py`, con los grupos de `cohorts.py` | D85 |
| De la primera a la segunda compra | `second_purchase.py` | D100 |
| Impuestos | `taxes.py` | D101 |
| Por qué han cambiado las ventas | `why_changed.py` | D108 |
| Previsión de 3 meses | `forecast.py` | D112 |
| Listas de correos | `contacts.py` | D107 |

Además: el resumen de varias empresas (`company_overview.py`, D110, sin sumar unas con otras), la semana y el año propios (`company_calendar.py`, D114), las notas de los gráficos (`notes.py`, D104) y las vistas guardadas (`saved_views.py`, D103).

El objetivo del mes (`targets.py`, D89) sale de los totales precalculados. Cuadrar con otro programa (`reconciliation.py`, D91) recorre las líneas del periodo.

### Buscador

`…/search` (D87, `app/services/search.py`). Buscar en las líneas sería lento, así que hay una tabla aparte, `search_entries`, con cada cliente, producto y pedido una sola vez. La mantienen al día los disparadores, como los totales precalculados.

### Plantillas de tiendas online

`app/services/imports/templates.py` (D97) reconoce por sus columnas una exportación de Shopify, WooCommerce o PrestaShop y prepara su perfil. En esas exportaciones los datos del pedido van solo en su primera fila, y el descuento, el envío y el reembolso son del pedido entero: el motor completa las filas y da a cada importe una línea propia (`row_part`), así que **una fila del archivo puede dar varias líneas de venta**.

### Informe por correo

El trabajador lo envía a quien se apunta (D90, `app/services/report_mail.py`), con las mismas funciones que las pantallas. El enlace para dejar de recibirlo no pide entrar.

### Importar con una clave

Otro programa sube archivos con `Authorization: Bearer …` (D93, `app/services/api_keys.py`). La clave es de una empresa y un perfil, y solo sirve para esa ruta. La carga queda pendiente de revisar, como cualquier otra. `backend/scripts/upload_folder.py` sube los de una carpeta.

### Confirmar solo lo nuevo, y confirmar solas (D137, D138)

`services/imports/overlaps.py` empareja las líneas con las de otras cargas y `queue.confirm_batch(only_new=True)` quita las repetidas. `auto_confirm.py` lo usa el trabajador al acabar de leer una carga.

### Tiendas conectadas (D141, T60)

`services/shops/`: `woocommerce.py` y `shopify.py` leen pedidos, `rows.py` los convierte en filas, `http.py` impide conectar con direcciones internas y `connections.py` decide cuándo toca. El trabajador crea la carga.

### Qué pedir, nombres, avisos por correo y borrar un cliente

`services/reorder.py` (D143), `customer_names.py` (D142), `alert_mail.py` (D144) y `customer_erasure.py` (D146). `error_mail.py` avisa de los fallos (D148).

### Exportar

Cada tabla tiene su `…/export` (D72, `app/api/exports.py`): pide las filas al mismo servicio que la pantalla, sin paginar, y `app/services/export.py` las escribe en CSV o Excel. Exige el permiso `export`. El archivo no se guarda.

**Todos los datos** (D96, `app/services/data_export.py`): el propietario descarga un ZIP con las ventas, los perfiles y los archivos originales. Se escribe mientras se descarga, sin guardarlo ni tenerlo entero en memoria.

### Productos y países

Las ventas por producto (D34, D35), categoría (D55), modelo (D124, `variants.py`), país (D36) y región (D56) se calculan al pedirlas desde las líneas confirmadas (`app/services/analysis.py`, `products.py`, `categories.py` y `geography.py`), no desde los totales precalculados: estos no guardan ni el producto, ni la categoría, ni el país, ni la región. Con Online Retail, un año entero tarda de 0,1 a 1,3 s. Los productos no incluyen los descuentos y los países sí, así que los países suman las ventas netas del panel y los productos no: la pantalla dice cuánto queda fuera.

### Clientes nuevos y recurrentes

También se calculan al pedirlos, desde las líneas confirmadas (`app/services/new_customers.py`, D37). La primera venta de cada cliente se busca en toda la historia confirmada, no solo en el periodo, así que la consulta recorre todas las ventas con cliente de la empresa: unos 0,25 s con Online Retail.

### RFM y segmentos

El RFM y los segmentos de K-Means se calculan al pedirlos (D32), desde las líneas confirmadas con cliente. Con Online Retail tardan unos 4 s. Los segmentos se guardan aparte, así que la lista de clientes no los repite. La distribución de valor y actividad (`app/services/customer_distribution.py`, D50 y D51) sale de los mismos clientes, también al pedirla: 1,1 s. La descripción y la evaluación de los segmentos está en [`SEGMENTATION.md`](SEGMENTATION.md).

---

## 4. Usuarios, empresas y aislamiento

```mermaid
flowchart LR
    C[Cookie de sesión<br/>HttpOnly] --> GU[get_current_user<br/>sin sesión: 401]
    GU --> GA[get_company_access<br/>¿es miembro? si no: 404]
    GA --> RL[SET LOCAL ROLE insightflow_app<br/>+ app.company_id]
    RL --> Q[Consultas del servicio<br/>filtradas por empresa]
    Q --> P[(Políticas RLS de PostgreSQL<br/>solo filas de esa empresa)]
```

- **Sesión (D33, T33):**
  - la contraseña se cifra con Argon2id;
  - la sesión es un token aleatorio en una cookie `HttpOnly`, y en la base de datos solo se guarda su SHA-256;
  - se puede cerrar de verdad: al salir, al cambiar la contraseña o al caducar;
  - los intentos fallidos se limitan por cuenta (D33) y por dirección IP (T40, `app/api/login_throttle.py`).
- **Verificación en dos pasos (D95, T54):** opcional. Con ella, la contraseña correcta no abre la sesión: deja un reto de unos minutos que se cambia por la sesión con un código (`app/services/two_factor.py`, `totp.py`). El secreto se guarda cifrado con `TWO_FACTOR_KEY`; los códigos de recuperación, solo su hash.
- **Registro abierto (D94):** `app/services/signup.py`, apagado salvo con `SIGNUP_ENABLED=true`. La cuenta se crea al confirmar el correo, con 30 días de prueba. La fecha la heredan las empresas que cree, y al pasar se quedan en solo consulta: es `permissions_for` quien quita los permisos, así que vale para toda la API.
- **Acceso a una empresa (D14, D19):** cada operación recibe un `CompanyAccess` con el rol del usuario y el ajuste de la empresa que lo amplía (los analistas que importan, D47), nunca un identificador de empresa suelto. La API devuelve con cada empresa lo que el usuario puede hacer en ella (`permissions`). Una empresa ajena responde 404, igual que una que no existe, para no revelar cuáles hay.
- **Invitaciones (D44):** `app/services/invitations.py`. El enlace lleva un token aleatorio del que solo se guarda el SHA-256, como el de las sesiones. Aceptarlo es público: crea la cuenta o pide la contraseña de la existente, y en los dos casos deja la sesión iniciada. El token viaja en el cuerpo de la petición, no en la ruta, para que no quede en los registros.
- **Correo (D59):** `app/services/mail.py`. Por SMTP, a archivos (`MAIL_DIR`) o ninguno. Si falla, la operación sigue adelante y la pantalla lo dice.
- **Recuperar la contraseña (D60):** `app/services/password_reset.py`. Público: responde igual exista o no la cuenta, y busca la cuenta y envía el correo después de responder.
- **Borrar (D61, D62):** al borrar una empresa se pone `delete_after`: desde entonces `require_access` la trata como inexistente. Pasados 7 días, el trabajador borra sus líneas por bloques, sus archivos y, al final, la empresa. Una cuenta se borra al momento, salvo que deje alguna empresa sin propietario.
- **Miembros (D45, D46):** solo el propietario los gestiona (`app/services/members.py`). Como la pertenencia se comprueba en cada petición, quitar a alguien le corta el acceso en su siguiente petición, sin cerrar sus sesiones. Cada cambio bloquea antes la fila de la empresa, para que la empresa nunca se quede sin propietario.
- **Dos barreras:**
  - el código filtra siempre por empresa;
  - la base de datos aplica políticas de seguridad a nivel de fila (E11): aunque una consulta olvide el filtro, PostgreSQL no devuelve filas de otra empresa.

  El trabajador y los scripts usan el rol propietario, al que no se aplican las políticas: ahí el filtro depende del código.
- **Registro de actividad (D116):** `activity.record` apunta cada cambio en la misma transacción; la aplicación solo puede añadir y leer (`activity_log`).
- **Comprobación continua:**
  - `tests/api/test_activity_routes.py` exige que cada ruta que escribe deje apunte o diga por qué no;
  - `tests/api/test_merged_codes.py` exige que cada ruta que lee aplique los códigos unidos;
  - `tests/api/test_isolation.py` exige que cada ruta esté clasificada, y prueba sin sesión y con una empresa ajena;
  - `tests/db/test_row_level_security.py` exige la política en cada tabla con `company_id`;
  - las pruebas de punta a punta lo repiten en el navegador.

---

## 5. Frontend

- **Datos:** toda llamada pasa por `src/api/client.ts` y se usa con TanStack Query, que guarda en caché, reintenta los fallos pasajeros (`src/api/queryClient.ts`, T49) y vuelve a pedir. Los tipos salen del esquema OpenAPI de la API (`src/api/schema.d.ts`), y un test del backend falla si el esquema publicado no está al día.
- **Sin reglas de negocio:** la variación, los indicadores y los segmentos llegan calculados. El frontend formatea los importes desde texto, sin pasar por `Number`, en la zona horaria de la empresa.
- **Direcciones** (`src/App.tsx`): `/` para elegir empresa; `/empresas/:id` para «Hoy», y una por pantalla, agrupadas por sección (`…/ventas/horarios`, `…/productos`, `…/informes/mes`, `…/ajustes/objetivos`…). Las antiguas redirigen (T57). Los filtros, el periodo y el orden de las tablas van en la dirección (`?pais=`, `?tienda=`…).
- **Idiomas (D119):** español, inglés y francés, sin bibliotecas. El texto español es la clave y las traducciones van en JSON (`src/i18n` y `backend/app/i18n`); cada persona elige el suyo. Guía: [`I18N.md`](I18N.md).
- **Instalable (D117):** manifiesto y un service worker a mano (`public/sw.js`) que guarda la página «Sin conexión» y los archivos compilados, nunca `/api`.
- **Desarrollo:** Vite reenvía `/api` a la API, así que el navegador habla con un solo origen y no hace falta CORS (T26).

---

## 6. Pruebas

| Nivel | Qué prueba | Dónde | Cuánto |
|---|---|---|---|
| Unidad | Motor de importación, formatos, traducción de errores | `backend/tests/services/`, `frontend/src/**/*.test.ts` | Segundos |
| Base de datos | Servicios contra PostgreSQL de verdad, con las migraciones | `backend/tests/db/` | |
| API | Endpoints con sesión real, aislamiento y contrato OpenAPI | `backend/tests/api/` | `pytest`: 2981, unos 25 min en el equipo de desarrollo (28/12/2026) |
| Pantallas | Componentes con la API simulada | `frontend/src/**/*.test.tsx` | `npm test`: 684 (28/12/2026), unos 2 min |
| Aceptación | Online Retail completo: 541.909 filas, cifras de referencia | `pytest -m dataset` | 15 en unos 6 min |
| Punta a punta | La aplicación montada en Chrome: la página de presentación, login, importar, crear un perfil con el asistente, panel, clientes (con nuevos y recurrentes), países, productos, devoluciones, el filtro por país, exportar, la ficha de un cliente, descartar una carga repetida, revertir, lo que un lector no puede hacer, aislamiento, invitar y quitar miembros, analistas que importan, recuperar la contraseña, borrar y recuperar una empresa, archivar un perfil, todas las secciones en inglés y francés | `frontend/e2e/` (T34) | `npm run e2e`: 61 |

Además, `pytest` ejecuta el linter (Ruff) y falla si encuentra nombres sin definir o importaciones sin usar.

**Integración continua (T44).** `.github/workflows/pruebas.yml` las ejecuta en GitHub, en Linux, con cada subida a `master` y en cada pull request; todas menos la aceptación.

**Base de datos de las pruebas.** Todas las pruebas usan `insightflow_test`, nunca la de trabajo, y la reconstruyen con las migraciones al empezar. Un candado de PostgreSQL impide que `pytest` y las pruebas de punta a punta la usen a la vez.

---

## 7. Para desplegar

**La forma preparada es un servidor con `compose.produccion.yml` (T59): guía en [`DEPLOY.md`](DEPLOY.md).** Lo que sigue explica cada pieza, también para otros montajes:

- **Procesos:**
  - la API (`uvicorn app.main:app`, con `--workers N` para más procesos);
  - uno o varios trabajadores;
  - el frontend compilado (`npm run build`), servido como archivos estáticos.
- **Servicios:** PostgreSQL y un almacenamiento compatible con S3 (`STORAGE_BACKEND=s3`), para que la API y los trabajadores puedan estar en máquinas distintas.
- **Conexiones:** cada proceso abre como mucho `DB_POOL_SIZE + DB_MAX_OVERFLOW` (5 + 10). Con muchos procesos: PgBouncer en modo transacción (`DB_PGBOUNCER=true`, E9).
- **Demo pública (D66):** `SHARED_ACCOUNT_EMAIL` con el email de la cuenta compartida, que tiene que ser lectora de su empresa.
- **HTTPS y la cookie:** `COOKIE_SECURE=true`.
- **Verificación en dos pasos:** `TWO_FACTOR_KEY`. Sin ella no se ofrece. Hay que guardar una copia aparte: si se pierde, quien la usa solo entra con un código de recuperación.
- **Registro abierto:** `SIGNUP_ENABLED=true`, con el correo configurado y, antes, unas condiciones de uso y una política de privacidad revisadas por alguien que sepa.
- **Correo:** `SMTP_*`, `MAIL_FROM` y `APP_URL`, la dirección pública de la web. Sin él, no hay «He olvidado mi contraseña». Cómo configurarlo y probarlo: [guía](MAIL_AND_BACKUPS.md).
- **Copias de seguridad (D65):** `python scripts/backup.py crear`, programado una vez al día ([guía](MAIL_AND_BACKUPS.md)), con `BACKUP_DIR` en otro disco o máquina y `PG_TOOLS=local` si `pg_dump` está instalado. Contienen datos de clientes: hay que restringir quién las lee, y probar de vez en cuando a restaurar una.
- **Reinicios de PostgreSQL o del almacén de archivos:** el trabajador espera y sigue solo (T42, T50).
- **Registros:** `LOG_FORMAT=json` para el agregador de registros. `GET /health` da el estado de la base de datos y de la cola.
- **Instalable:** el servidor debe entregar `sw.js` sin caché larga y con la raíz como ámbito (D117).
- **Asistente de IA:** para Claude en la web hace falta una dirección pública con HTTPS. El límite de 60 peticiones por minuto y clave está en la memoria de cada proceso.
- **Pendiente:** si el frontend y la API van en orígenes distintos, hay que configurar CORS (T26).

Las sesiones caducadas las borra el trabajador, como mucho una vez por hora, cuando no tiene importaciones.
