# InsightFlow

[![Pruebas](https://github.com/HuGoLppz/InsightFlow/actions/workflows/pruebas.yml/badge.svg)](https://github.com/HuGoLppz/InsightFlow/actions/workflows/pruebas.yml)

Aplicación de análisis de ventas y clientes para varias empresas. Cada empresa importa sus propios archivos de ventas, que se transforman a un **modelo de datos canónico** común. Así, los mismos análisis sirven para archivos de origen distintos.

> Distintos archivos de origen, un mismo modelo interno de datos y los mismos criterios de análisis.

## Qué hace

- **Importar** ventas desde CSV o Excel, con un asistente para cada formato, revisión antes de confirmar y reversión. También desde otro programa, con una clave, o conectando una tienda de WooCommerce o Shopify. Aparte, un archivo de existencias.
- **Analizar:** panel con comparación y el porqué del cambio, previsión de 3 meses, productos, países, tiendas, proveedores, marcas y formas de pago, devoluciones, clientes (RFM, segmentos, segunda compra, retención), horarios, márgenes, impuestos, existencias y qué pedir a cada proveedor.
- **Llevarse las cifras:** informes a medida, Excel y CSV, informe mensual, correo semanal o mensual, listas de correos, todos los datos y consultas desde un asistente de IA.
- **Trabajar en equipo:** varias empresas y papeles, registro de actividad, vistas y notas compartidas, avisos y unión de clientes o productos repetidos.
- **Para cualquiera:** en español, inglés y francés, en el móvil (instalable), con modo oscuro y verificación en dos pasos.

## Estado

| Etapa | Estado |
|---|---|
| 0. Comprender los datos y cerrar el contrato | Terminada |
| 1. Prototipo de importación en Python | Terminada: dos orígenes muy distintos (Online Retail y un TPV ficticio) con el mismo motor |
| 2. Persistencia y multiempresa | Terminada: cargas por empresa con incidencias, reversión, permisos por rol y pruebas de aislamiento |
| 3. API de importación y consulta | Terminada: empresas, perfiles, importación con revisión, indicadores y aislamiento probado en todos los endpoints |
| E. Escalabilidad (añadida) | Terminada: totales precalculados, procesamiento por bloques, cola con turnos y cuotas, paginación por cursor, almacenamiento S3, PgBouncer y seguridad a nivel de fila |
| 4. Dashboard con React | Terminada: empresas, importación, historial de cargas, panel general con evolución y procedencia de los datos |
| 5. RFM y Machine Learning | Terminada: RFM, cobertura de los identificadores, 4 segmentos de K-Means (`docs/SEGMENTATION.md`) y la pantalla «Clientes» |
| 6. Endurecimiento y demo | En curso: login (D33), pruebas de punta a punta (T34), revisión de la experiencia, documento de arquitectura y demostración con capturas. Falta publicarla: está preparado (`docs/DEPLOY.md`) |
| Análisis de productos y países (añadido) | Terminado: productos por ventas netas o unidades, ventas por país, la evolución de cada uno y el filtro por país (D34 a D36) |
| Filtro por país y región (`InsightFlow.md` §7.3) | Terminado: en el panel, «Clientes» y «Productos» (D67) |
| Exportar a Excel y CSV | Terminado: productos, categorías, países, regiones y clientes, para todos menos los lectores (D72) |
| Cuántos clientes vuelven | Terminado: qué parte vuelve a comprar en los 12 meses siguientes a su primera compra (D77) |
| Devoluciones y descuentos | Terminado: pantalla «Devoluciones», con lo devuelto, lo anulado y lo descontado, por producto, categoría y periodo (D78), y qué vendió cada cupón o promoción (D123) |
| Clientes que se están perdiendo | Terminado: quién compraba con regularidad y ha dejado de hacerlo, y por qué está en la lista (D76) |
| Comparar con otro periodo | Terminado: en el panel (D74), y fila a fila en las listas y los informes a medida (D120) |
| Clientes que compran menos y productos que han dejado de pedir | Terminado: en «Clientes» y en la ficha de cada uno (D121) |
| Ficha de cliente | Terminado: sus cifras, segmento, evolución, productos y pedidos, con toda su historia (D73) |
| Márgenes, tiendas, canales y vendedores | Terminado: si el archivo los trae. El margen, con la parte de las ventas que cubre (D79, D80) |
| Más sobre los productos | Terminado: cuáles sostienen el negocio, cuáles se están parando y cuáles se compran juntos (D82 a D84), y ventas y existencias por modelo, talla y color (D124) |
| Horarios, y gasto de un cliente a 3, 6 y 12 meses | Terminado (D81, D85) |
| Objetivos, informe mensual y por correo, y cuadrar con otro programa | Terminado (D89 a D91); los objetivos, también por tienda y vendedor (D122) |
| Uso diario | Terminado: buscador, tablas que se ordenan por cualquier columna, más periodos y comparar con otras fechas, y ayuda (D86, D87, D98 y T55) |
| Entrada y salida de datos | Terminado: plantillas para Shopify, WooCommerce y PrestaShop, subir archivos con una clave y descargar todos los datos (D93, D96, D97). Las plantillas no se han probado con archivos reales |
| Para quien empieza | Terminado: empresa de ejemplo con ventas inventadas y lista de primeros pasos (D92) |
| Acceso | Terminado: verificación en dos pasos y registro abierto con 30 días de prueba, los dos apagados hasta configurarlos en `.env` (D94, D95) |
| Datos que llegan solos y qué hacer con ellos | Terminado: solo las líneas nuevas, cargas que se confirman solas, varios archivos, tiendas conectadas, qué pedir, nombres de clientes y avisos por correo (D137 a D145). Las conexiones no se han probado con una tienda real |
| Página de presentación (añadido) | Terminado: en la dirección principal, para quien no ha entrado, con el aspecto y las pantallas de la aplicación, y un botón para pedir una demo (T53, D136) |
| Últimas mejoras | Terminado: resultados de los análisis guardados, aviso de líneas ya importadas en otra carga, opciones avanzadas en perfiles ya creados y copia diaria programada (D68 a D71) |
| Clientes nuevos y recurrentes (añadido) | Terminado: en «Clientes», cuántos son, sus ventas netas y su evolución, con aviso si hay poca historia (D37) |
| Comparación, categorías y regiones (`InsightFlow.md` §7.2 y §7.3) | Terminado: comparar de 2 a 5 productos o categorías en un gráfico, y las ventas por categoría y por región, si el archivo las trae (D54 a D57) |
| Distribución y orden de los clientes (`InsightFlow.md` §7.4) | Terminado: en «Clientes», qué parte de las ventas reúne cada décima parte de los clientes, cuántos hay por pedidos y por última compra, y la lista por ventas netas, pedidos, última compra o identificador (D50 a D52) |
| Ajustes de la empresa (`InsightFlow.md` §5) | Terminado: el propietario y los administradores cambian el nombre y la zona horaria en «Ajustes» (D53) |
| Cuentas, borrados y copias (`InsightFlow.md` §13) | Terminado: contraseñas de 12 caracteres, «He olvidado mi contraseña», invitaciones por correo, borrar la cuenta o la empresa, archivar perfiles y copias de seguridad (D58 a D65) |
| Analistas que importan (`InsightFlow.md` §5) | Terminado: el propietario decide en «Miembros» si los analistas importan; entonces importan, confirman y descartan con los perfiles que ya hay, sin revertir ni tocar perfiles (D47 a D49) |
| Gestión de miembros (`InsightFlow.md` §5) | Terminada: en «Miembros», el propietario invita con un enlace, cambia roles y quita a alguien; cualquiera sale de la empresa. La invitación se acepta creando la cuenta o con la que ya hay (D44 a D46) |

## Las 21 mejoras de la segunda investigación

Hechas el 27 y el 28/12/2026 (D99 a D119). Lo que se eligió de cada una está en [`docs/IMPROVEMENTS.md`](docs/IMPROVEMENTS.md), apartado F.

| Bloque | Estado |
|---|---|
| Informes a medida, descargas programadas y vistas guardadas | Terminado (D99, D103, D113) |
| Por qué cambian las ventas, previsión y comparación con otras tiendas | Terminado; la comparación, apagada hasta que el propietario la activa (D108, D112, D115) |
| Segunda compra, impuestos, proveedor, marca y forma de pago | Terminado (D100, D101, D105, D106) |
| Existencias | Terminado, desde un archivo aparte (D102) |
| Listas de correos, avisos y notas en los gráficos | Terminado; las listas no se han probado en Mailchimp ni en Klaviyo (D104, D107, D111) |
| Varias empresas, semana y año propios, registro de actividad y unir repetidos | Terminado (D110, D114, D116, D118) |
| Asistente de IA | Terminado, apagado de serie y no probado con un asistente real (D109) |
| Instalable en el móvil e idiomas | Terminado; sin probar en un móvil real, y las traducciones sin revisar por un nativo (D117, D119) |

## Capturas

Con Online Retail, un conjunto de datos público, importado en una empresa de demostración; la del asistente, con el archivo inventado `tienda_online_cases.csv`. Se regeneran con `npm run demo:capturas` (apartado «Pruebas»).

| Panel general | Clientes: nuevos y recurrentes, RFM y segmentos |
|---|---|
| ![Panel general: ventas netas, pedidos, unidades e importe medio de los últimos 12 meses, con su evolución por meses](docs/screenshots/panel.png) | ![Clientes: cobertura de los identificadores, clientes nuevos y recurrentes con su evolución, 4 segmentos de K-Means y puntuaciones RFM](docs/screenshots/clientes.png) |

| Productos | Países |
|---|---|
| ![Productos de los últimos 12 meses por ventas netas, con lo que no incluyen y la evolución del primero](docs/screenshots/productos.png) | ![Ventas por país de los últimos 12 meses, con su peso y la evolución del Reino Unido](docs/screenshots/paises.png) |

| Crear un perfil con el asistente | Revisión de una carga antes de confirmarla |
|---|---|
| ![Asistente de importación: columnas sugeridas por su nombre, formatos, estados, devoluciones y la prueba con las primeras filas de un archivo de ejemplo inventado](docs/screenshots/asistente.png) | ![Resumen de la importación de Online Retail: filas, líneas por tipo e incidencias, pendiente de revisar](docs/screenshots/revision.png) |

| En una tablet | Modo oscuro, si el sistema lo usa |
|---|---|
| ![Panel general en una tablet en vertical, con las secciones en una barra de iconos](docs/screenshots/tablet.png) | ![Panel general con los colores del modo oscuro](docs/screenshots/oscuro.png) |

| Miembros: invitar con un enlace | En el móvil |
|---|---|
| ![Miembros de la empresa con su rol, una invitación recién creada con su enlace para copiar y la lista de invitaciones pendientes](docs/screenshots/miembros.png) | ![Panel general en un móvil, con las secciones en una barra inferior](docs/screenshots/movil.png) |

| Clientes: distribución de valor y actividad | Comparar productos |
|---|---|
| ![Qué parte de las ventas netas reúne cada décima parte de los clientes, y cuántos hay por número de pedidos y por días desde la última compra](docs/screenshots/distribucion.png) | ![Ventas netas de los cinco primeros productos, una línea por cada uno, con sus unidades, ventas y peso](docs/screenshots/comparacion.png) |

| Ficha de cliente | Clientes que se están perdiendo |
|---|---|
| ![Ficha de un cliente: ventas netas, pedidos, última compra, segmento, evolución por meses y sus productos](docs/screenshots/cliente.png) | ![Clientes que se están perdiendo: cada cuánto compraban, cuánto llevan sin comprar y su gasto](docs/screenshots/perdidos.png) |

| Cuántos clientes vuelven | Devoluciones |
|---|---|
| ![Qué parte de los clientes vuelve a comprar en los meses siguientes, por mes de su primera compra](docs/screenshots/retencion.png) | ![Tasa de devolución, importes devueltos, anulados y descontados, su evolución por meses y los productos con más importe](docs/screenshots/devoluciones.png) |

Las cuatro siguientes son de la empresa de ejemplo, con ventas inventadas (D92):

| Empresa de ejemplo, con su margen | Tiendas y vendedores |
|---|---|
| ![Panel general de la empresa de ejemplo: aviso de que sus datos son inventados, ventas y margen](docs/screenshots/ejemplo.png) | ![Ventas por tienda, con pedidos, importe medio, coste y margen, y la evolución de una de ellas](docs/screenshots/tiendas.png) |

| Horarios | Informe mensual, para imprimir o por correo |
|---|---|
| ![Ventas netas de media por día de la semana y hora, con las horas en que se vende más y menos](docs/screenshots/horarios.png) | ![Informe de un mes: cifras frente al mes anterior, evolución, mejores productos, países y clientes](docs/screenshots/informe.png) |

Datos: Chen, D. (2015). *Online Retail* [Conjunto de datos]. UCI Machine Learning Repository. <https://doi.org/10.24432/C5BW33>. Licencia CC BY 4.0.

## Documentación

- [Manual de uso](<docs/manuals/InsightFlow - Manual de uso.pdf>) (PDF): cómo se usa la aplicación, con capturas, para quien no programa.
- [Documentación del código](<docs/manuals/InsightFlow - Documentacion del codigo.pdf>) (PDF): arquitectura, cálculos, tablas, endpoints y cada módulo, con índice alfabético. Es una foto del commit que dice su portada: solo se actualiza cuando se pide.
- [`PRODUCT.md`](PRODUCT.md) y [`DESIGN.md`](DESIGN.md): para quién es la aplicación, y su aspecto y sus reglas de diseño.
- [`docs/InsightFlow.md`](docs/InsightFlow.md): visión del producto, alcance y plan por etapas.
- [`docs/IMPORT_FORMAT.md`](docs/IMPORT_FORMAT.md): modelo canónico, reglas de importación y perfiles de Online Retail y del TPV de ejemplo.
- [`docs/DEMO.md`](docs/DEMO.md): los datos inventados para una demostración y qué enseñar con ellos.
- [`docs/IMPROVEMENTS.md`](docs/IMPROVEMENTS.md): las mejoras previstas y cómo hacerlas.
- [`docs/MARKET_RESEARCH.md`](docs/MARKET_RESEARCH.md): qué ofrecen las aplicaciones parecidas y qué dicen sus usuarios.
- [`docs/MARKET_RESEARCH_2.md`](docs/MARKET_RESEARCH_2.md): qué más se podría añadir, de más a menos importante. Ya está hecho.
- [`docs/MARKET_RESEARCH_3.md`](docs/MARKET_RESEARCH_3.md): lo que falta después de esas mejoras, sin decidir.
- [`docs/AGENT_RUN_2026-12-28.md`](docs/AGENT_RUN_2026-12-28.md): tokens, tiempo y reparto entre agentes de las 21 mejoras; las veinte anteriores, en [`AGENT_RUN_2026-12-27.md`](docs/AGENT_RUN_2026-12-27.md).
- [`docs/LANDING.md`](docs/LANDING.md): la página de presentación, cómo cambiarla y dónde se pone el correo de contacto.
- [`docs/MAIL_AND_BACKUPS.md`](docs/MAIL_AND_BACKUPS.md): cómo activar el correo y la copia de seguridad diaria.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): piezas, cómo viaja un archivo hasta el panel, aislamiento entre empresas, pruebas y despliegue, con diagramas.
- [`docs/DEPLOY.md`](docs/DEPLOY.md): cómo publicarla en un servidor, también gratis.
- [`docs/AI_ASSISTANT.md`](docs/AI_ASSISTANT.md): cómo conectar un asistente de IA y qué sale de InsightFlow.
- [`docs/I18N.md`](docs/I18N.md): cómo se escriben y traducen los textos.
- [`docs/FORECASTING.md`](docs/FORECASTING.md) y [`docs/SEGMENTATION.md`](docs/SEGMENTATION.md): evaluación de la previsión y de los segmentos.
- [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md): tablas de la base de datos y reglas que garantiza.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): registro de decisiones.
- [`docs/PROGRESS.md`](docs/PROGRESS.md): registro de avances, con el estado actual y la bitácora de cada bloque de trabajo.
- [`docs/AGENTS.md`](docs/AGENTS.md): convenciones de trabajo para personas y agentes: reglas, documentación, commits, comandos y estructura del código.
- [`docs/NEXT_STEPS.md`](docs/NEXT_STEPS.md): para retomar el trabajo: cómo arrancar, qué queda y qué decisiones faltan.
- [`docs/inspection/online_retail.md`](docs/inspection/online_retail.md): informe de la inspección inicial del dataset Online Retail (Etapa 0).

## Puesta en marcha (Windows, PowerShell)

Requisitos: Python 3.14 (la versión con la que se ha probado), Git y Docker Desktop.

**1. Base de datos.** Desde la raíz del proyecto, con Docker Desktop abierto:

```powershell
Copy-Item .env.example .env    # y cambia POSTGRES_PASSWORD y S3_SECRET_KEY en .env
docker compose up -d --wait    # PostgreSQL 18 en localhost:5432 y S3 en localhost:8333
```

El servicio `s3` (SeaweedFS, compatible con S3) guarda los archivos originales cuando `STORAGE_BACKEND=s3`; por defecto se guardan en `storage/`. Los tests de S3 lo usan siempre.

La primera vez crea dos bases de datos: `insightflow` para trabajar e `insightflow_test` para los tests. `.env` está fuera de Git. Los datos se guardan en un volumen de Docker: `docker compose down` para el contenedor y los conserva; `docker compose down -v` los borra.

Si cambias la contraseña o los nombres en `.env` después de la primera vez, el volumen ya existente no se actualiza: bórralo con `docker compose down -v` y vuelve a levantarlo.

**2. Backend:**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
alembic upgrade head           # crea las tablas en la base de datos de trabajo
python scripts/seed_dev.py     # crea el usuario de desarrollo (con DEV_USER_PASSWORD de .env) y una empresa
```

Si PowerShell bloquea `Activate.ps1`, ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Cada vez que traigas cambios que incluyan migraciones nuevas, vuelve a ejecutar `alembic upgrade head`. Los tests no lo necesitan: reconstruyen su propia base de datos aplicando las migraciones. Cómo cambiar el esquema: [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md) §5.

**3. API:**

```powershell
uvicorn app.main:app --reload   # desde backend/, con el entorno activado
```

Y, en otra terminal, el trabajador que procesa las importaciones en cola (se pueden arrancar varios):

```powershell
python -m app.worker            # desde backend/, con el entorno activado; Ctrl+C para parar
```

La API tiene 157 operaciones en 136 rutas; la documentación interactiva queda en http://127.0.0.1:8000/docs. `GET /health` dice si la base de datos responde y cómo va la cola de importaciones. Los registros salen en texto legible; con `LOG_FORMAT=json` en `.env`, en JSON (una línea por registro). Para medir importación e indicadores con Online Retail: `python scripts/benchmark.py` (usa la base de datos de tests).

Para importar un archivo:

0. Opcional: `POST /companies/{id}/imports/inspect` con el archivo lee sus columnas y unas filas sin guardar nada. Dice qué perfiles de la empresa encajan y qué columna parece cada campo (T36, D39). Acepta `sheet_name`, `encoding`, `csv_delimiter` y `skip_rows`; lo que no se envía, se detecta. `POST /companies/{id}/imports/preview`, con el archivo y la definición de un perfil en JSON (campo `profile`), prueba ese perfil con las primeras 50 filas sin guardar nada: devuelve las líneas que saldrían, sus incidencias y un recuento. `POST /companies/{id}/imports/overview`, con el archivo y `profile_id`, dice qué ventas trae leído con ese perfil: importe por moneda, días, ventas y pedidos de las primeras 20.000 filas (D133).
1. `POST /companies/{id}/profiles` con una plantilla de `GET /profile-templates`, una vez por empresa y origen.
2. `POST /companies/{id}/imports` con el archivo y el `profile_id`. Responde al instante: la carga queda en cola.
3. El trabajador la procesa. `GET /companies/{id}/imports/{carga}` muestra el estado y el resumen, y `…/issues` las incidencias.

   El historial (`GET /companies/{id}/imports`) y las incidencias se piden por páginas. Cada respuesta trae `items` y `next_cursor`; para la página siguiente se envía `?cursor=<next_cursor>`. Si `next_cursor` es `null`, no hay más.
4. `POST …/confirm` para que cuente en los análisis, o `POST …/discard` para descartarla. Una carga confirmada se deshace con `POST …/revert`. Una empresa puede tener como mucho 10 importaciones sin terminar de procesar; la siguiente subida responde 429 (D25). Descartar y revertir son inmediatos; el trabajador borra después las líneas y el archivo (`purged_at` indica cuándo terminó).

Los indicadores están en `GET /companies/{id}/indicators?date_from=…&date_to=…` y `GET …/indicators/evolution?…&granularity=day|week|month`. Cada indicador trae su definición y, si no se puede calcular de forma fiable, el motivo; con comparación, también la variación en % frente al periodo anterior (D26) o, con `compare=year`, al mismo del año anterior (D74). `GET …/indicators/coverage` da el primer y el último día con ventas confirmadas (D27). El RFM de un periodo está en `GET /companies/{id}/rfm?date_from=…&date_to=…`, por moneda, y sus clientes, por páginas, en `GET …/rfm/customers?currency=…&date_from=…&date_to=…` (D28). Si menos de la mitad de las ventas netas tiene cliente identificado, el RFM no está disponible y se dice por qué (D29). Los 4 segmentos de K-Means de una moneda y un periodo, descritos y con sus limitaciones, están en `GET /companies/{id}/segments?currency=…&date_from=…&date_to=…`, y los clientes con su segmento en `GET …/segments/customers` (D31 y D32), en el orden de `order=net_sales|orders|last_purchase|customer` (D52). Cada resultado se calcula la primera vez y se guarda hasta que cambian los datos (D68). Cómo se reparten el valor y la actividad de los clientes está en `GET …/rfm/distribution?currency=…&date_from=…&date_to=…` (D50, D51). Las ventas por producto están en `GET /companies/{id}/products?currency=…&date_from=…&date_to=…&order=net_sales|units`, por páginas, con lo que no incluyen en `GET …/products/summary` (D34, D35); las de cada país en `GET /companies/{id}/countries` (D36). Todos los análisis aceptan `country=<clave del país>` y, con él, `region=<clave de la región>` (D67). La ficha de un cliente está en `GET …/customers/detail?customer=…&currency=…&date_from=…&date_to=…`, con sus documentos, productos y segmento en `…/customers/documents`, `…/products` y `…/segment` (D73). Los que se están perdiendo están en `GET …/customers/lapsing?currency=…` (D76), los que compran menos que hace un año en `…/customers/declining` y los productos que cada uno ha dejado de pedir en `…/customers/dropped-products` (D121). Las listas y los informes a medida se comparan fila a fila con `compare=previous|year|custom` (D120), y cuántos vuelven tras su primera compra, en `GET …/cohorts?currency=…` (D77). Lo devuelto, lo anulado y lo descontado, con su tasa, está en `GET …/returns?date_from=…&date_to=…`, y de una moneda, en `…/returns/evolution`, `…/products` y `…/categories` (D78). Las tablas de productos, categorías, países, regiones y clientes se descargan enteras en `…/export?currency=…&format=csv|xlsx`, con sus mismos filtros (D72). Productos y países dan además la evolución de uno en `…/evolution`. Los clientes nuevos y recurrentes de un periodo, por moneda, están en `GET /companies/{id}/new-customers?date_from=…&date_to=…`, y su evolución en `GET …/new-customers/evolution?currency=…&granularity=…` (D37). Todo endpoint de datos exige una sesión iniciada (D33): sin ella responde 401. Se entra con `POST /auth/login`, que deja la sesión en una cookie `HttpOnly`; `POST /auth/logout` la cierra, `GET /auth/me` dice quién ha entrado y `POST /auth/password` cambia la contraseña (T33). En local se entra con el usuario de desarrollo: `DEV_USER_EMAIL` (por defecto, dev@insightflow.local) y `DEV_USER_PASSWORD` de `.env`, que pone `scripts/seed_dev.py`. El propietario de una empresa ve sus miembros en `GET /companies/{id}/members`, les cambia el rol con `PATCH …/members/{user_id}` y los quita con `DELETE …/members/{user_id}`; cualquier miembro sale con `DELETE /companies/{id}/membership`. Nunca se puede dejar una empresa sin propietario (D45, D46). Cada empresa de `GET /companies` trae el rol del usuario y lo que puede hacer en ella (`permissions`). El propietario decide si los analistas pueden importar con `PATCH /companies/{id}` y `analysts_can_import` (D47 a D49): importan, confirman y descartan con los perfiles que ya hay, pero no revierten ni crean perfiles. También invita: `POST /companies/{id}/invitations` con el email y el rol devuelve, una sola vez, el token del enlace, que caduca a los 7 días; `GET …/invitations` las lista y `DELETE …/invitations/{id}` las revoca. Quien recibe el enlace lo acepta sin sesión: `POST /invitations/info` dice a qué empresa (su id y su nombre) y con qué rol invita, `POST /invitations/register` crea la cuenta y `POST /invitations/accept` entra con una que ya existe; las dos dejan la sesión iniciada (D44). No hay registro abierto: además de por invitación, las cuentas se crean con `python scripts/users.py crear <email> --empresa <id> --rol analyst`, que pide la contraseña sin mostrarla; `users.py clave <email>` la restablece y `users.py acceso` da acceso a otra empresa. El experimento de K-Means sobre el RFM se repite con `python scripts/segment_experiment.py --company <id>` desde `backend/`: lee la base de datos sin cambiar nada y reescribe `docs/SEGMENTATION.md` (D30).

**4. Frontend.** Requisito: Node 22 o posterior. Desde la raíz, en una tercera terminal, con la API y el trabajador arrancados:

```powershell
cd frontend
npm install        # la primera vez, o si cambian las dependencias
npm run dev        # http://localhost:5173
```

Vite reenvía las peticiones a `/api` hacia la API en el puerto 8000, así que la API no necesita CORS. Abre `http://localhost:5173`; `127.0.0.1:5173` no responde, porque Vite escucha en `localhost`. Pantallas:
- `/`: sin haber entrado, la página de presentación; si no, elegir o crear una empresa (lleva a la última abierta);
- `/entrar`: el formulario de entrada;
- `/empresas/<id>`: «Hoy», con ventas netas, pedidos, unidades e importe medio por moneda, la variación frente al periodo anterior y el objetivo del mes;
- `/empresas/<id>`: además, la evolución de las ventas netas por día, semana o mes, y de qué cargas salen los datos;
- `/empresas/<id>/datos/importar`: importar un archivo. Primero se elige el archivo, y después uno de los perfiles que encajan con él o uno nuevo, desde una plantilla o asignando las columnas a mano y probándolo con el archivo antes de guardarlo. Un perfil ya creado se puede corregir: cómo leer el archivo, qué columna es cada dato y las opciones avanzadas (D70);
- `/empresas/<id>/datos/cargas`: el historial de cargas. Cada carga tiene su página, con su resumen y sus incidencias, para confirmarla, descartarla o revertirla. Antes de confirmarla, avisa de las líneas que ya están en otra (D69);
- `/empresas/<id>/ajustes`: el nombre y la zona horaria de la empresa. Aparte, `/objetivos`, `/archivos` (perfiles y códigos repetidos), `/conexiones` (subida automática y asistente), `/miembros` y `/copia` (descargar los datos o borrar la empresa). Cada persona ve las que su rol permite;
- `/empresas/<id>/ventas/horarios`, `/informes/mes`, `/ventas/tiendas`, `/datos/cuadrar` y `/ventas/pedido`: días y horas de venta, el mes en una o dos hojas para imprimir, tiendas, canales y vendedores comparados, la diferencia con otro programa y las líneas de un pedido;
- `/empresas/<id>/avisos`, `/productos/existencias`, `/informes` e `/informes/impuestos`: avisos, existencias, informes a medida y resumen de impuestos;
- `/ayuda`: dudas frecuentes y contacto, con sesión o sin ella;
- `/crear-cuenta` y `/confirmar-cuenta#…`: solo con el registro abierto (D94);
- `/olvide` y `/restablecer#…`: pedir el enlace y elegir otra contraseña, sin haber entrado.

Un lector o un analista no ve lo que su rol no permite: importar, confirmar, descartar ni revertir.

Si cambia un endpoint, regenera los tipos del frontend: `python scripts/export_openapi.py` desde `backend/` y `npm run api:types` desde `frontend/`. Un test del backend falla si se olvida.

Para trabajar con el dataset real, descárgalo siguiendo [`backend/sample-data/README.md`](backend/sample-data/README.md).

## Correo

Es opcional. Lo necesitan también el informe por correo (D90), las descargas programadas (D113) y el registro abierto (D94). Sin configurarlo, el propietario entrega a mano el enlace de cada invitación y «He olvidado mi contraseña» no está disponible. Para enviarlos, pon en `.env` las variables `SMTP_*`, `MAIL_FROM` y `APP_URL` (ver `.env.example`). Para probarlo sin servidor, `MAIL_DIR` escribe cada correo en un archivo. Los pasos, y un comando para enviar un correo de prueba: [`docs/MAIL_AND_BACKUPS.md`](docs/MAIL_AND_BACKUPS.md).

## Copias de seguridad

Desde `backend/`, con el entorno activado:

```powershell
python scripts/backup.py crear       # base de datos y archivos originales; borra las caducadas
python scripts/backup.py listar
python scripts/backup.py comprobar 20261222T031500Z
python scripts/backup.py restaurar 20261222T031500Z --base insightflow_restaurada --archivos C:/restaurado
```

Se guardan en `backups/`, fuera de Git, o en `BACKUP_DIR`: mejor en otro disco. Se conservan 7 diarias y 4 semanales (D65). No se hacen solas: en Windows, `scripts/schedule_backup.ps1` las programa cada día ([guía](docs/MAIL_AND_BACKUPS.md)); en Linux, cron. `restaurar` solo escribe en una base de datos vacía. Las copias contienen datos de clientes.

## Subir archivos sin entrar en la aplicación

En «Ajustes → Conexiones», el propietario o un administrador crea una clave de importación. Con ella, `backend/scripts/upload_folder.py` sube los archivos de una carpeta, y se puede programar cada día. Las cargas quedan pendientes de revisar, salvo que el perfil las confirme solas (D138). Cómo se usa: `python scripts/upload_folder.py --help` y D93.

## Verificación en dos pasos y registro abierto

Los dos vienen apagados. Se activan en `.env`, con `TWO_FACTOR_KEY` y `SIGNUP_ENABLED=true`; `.env.example` explica cómo se hace la clave y qué hace falta antes de abrir el registro. Desde `backend/`, `python scripts/users.py ampliar <correo> <días>` alarga una prueba, y `quitar-dos-pasos` ayuda a quien haya perdido el móvil.

## Preguntar desde un asistente de IA

Apagado de serie. El propietario crea una clave en «Ajustes → Conexiones» y la pone en su asistente, que consulta las cifras en `/api/mcp`, solo para leer. Pasos y límites: [`docs/AI_ASSISTANT.md`](docs/AI_ASSISTANT.md).

## Pruebas

Desde `backend/`, con el entorno activado:

```powershell
pytest                              # suite habitual (varios minutos; necesita la base de datos levantada)
pytest -m "not db and not dataset"  # solo lo que no necesita base de datos
pytest -m dataset                   # aceptación sobre el Excel completo (unos 6 min; necesita el archivo y la base de datos)
```

Y el frontend, desde `frontend/`:

```powershell
npm test           # tests de las pantallas, con la API simulada
npm run build      # comprueba los tipos y compila
npm run lint
npm run e2e        # de punta a punta, en Chrome, con la API y el trabajador de verdad (unos 2 min)
npm run demo:capturas  # importa Online Retail en una empresa de demostración y rehace docs/screenshots/ (entre 2 y 5 min)
npm run demo:presentacion  # con «Lindera Moda» (docs/DEMO.md), rehace las pantallas y las cifras de la presentación (unos 2 min)
```

`npm run e2e` arranca por su cuenta la API (puerto 8001), el trabajador y un Vite (puerto 5174) sobre `insightflow_test`, que reconstruye al empezar: necesita los contenedores levantados y el entorno virtual del backend, y no se ejecuta a la vez que `pytest`: un candado lo impide y el segundo en llegar se para con un mensaje. Los procesos de desarrollo (8000 y 5173) pueden seguir abiertos. Usa el Chrome instalado; sin Chrome, `$env:E2E_BROWSER_CHANNEL="msedge"`. Si una prueba falla, `npx playwright show-report e2e-report` enseña la traza y la captura.

`npm run demo:presentacion` y `npm run demo:capturas` usan lo mismo, con la empresa de `frontend/demo/seed.json` (usuario `demo@insightflow.example`, contraseña `demo-insightflow`, que solo vale en `insightflow_test`). La segunda necesita Online Retail descargado en `backend/sample-data/raw/` ([cómo](backend/sample-data/README.md)); sin él, se salta. Para explorar la demostración a mano: `python scripts/e2e_backend.py --seed ../frontend/demo/seed.json` desde `backend/`, y desde `frontend/`, `$env:API_PROXY_TARGET="http://127.0.0.1:8001"; npm run dev`. Se entra con ese usuario y se importa el Excel desde «Importar».

Si la base de datos no está levantada, las pruebas marcadas como `db` fallan con un mensaje que lo indica. Usan siempre `insightflow_test`, nunca la base de datos de trabajo.

## Scripts

Para una demostración, `python scripts/seed_demo.py --cargar` (desde `backend/`) crea «Lindera Moda (demo)», una marca de ropa inventada con 30 meses de ventas, sus perfiles y una persona de cada rol. Qué enseñar, en [`docs/DEMO.md`](docs/DEMO.md).

Desde `backend/`, con el entorno activado:

```powershell
# Importación: muestra el informe de calidad de la carga
python scripts/run_import.py                                            # Excel completo
python scripts/run_import.py sample-data/examples/online_retail_cases.csv
python scripts/run_import.py sample-data/examples/tpv_tienda_cases.csv --profile tpv_tienda
python scripts/run_import.py mis_ventas.csv --profile ruta/a/mi_perfil.json
python scripts/run_import.py --report informe.md --export-csv sample-data/processed/lineas.csv
```

El CSV exportado contiene identificadores de cliente y Git lo ignora: no lo subas al repositorio.

## Importar un archivo nuevo

No hace falta programar: basta con escribir un **perfil** en JSON que describa el archivo (columnas, separadores, formato de fecha, moneda, impuestos, estados y reglas de clasificación). Lo más rápido es copiar uno de [`backend/app/services/imports/profiles/`](backend/app/services/imports/profiles/) y adaptarlo. Todas las opciones están explicadas en [`docs/IMPORT_FORMAT.md`](docs/IMPORT_FORMAT.md), §2 y §4.

Si el perfil no es coherente (por ejemplo, lee una columna de estado sin traducir sus valores), se rechaza al cargarlo con un mensaje que explica el problema. Si el archivo no encaja con el perfil, la importación lo dice: no importa datos ambiguos en silencio.

## Estructura

```text
docker-compose.yml          # PostgreSQL local (variables en .env; ver .env.example)
docker/postgres/init/       # script que crea la base de datos de tests
backend/
├── app/main.py             # aplicación FastAPI
├── app/worker.py           # trabajador que procesa las importaciones en cola
├── app/api/                # endpoints y dependencias (sesión, usuario actual, acceso a la empresa)
├── app/schemas/            # formato de entrada y salida de la API
├── app/core/config.py      # configuración leída de .env
├── app/core/logging.py     # registros estructurados (texto o JSON)
├── app/api/observability.py # identificador y registro de cada petición
├── app/db/                 # conexión a PostgreSQL y migraciones desde el código
├── app/models/             # tablas (SQLAlchemy): empresas, usuarios, perfiles, cargas, líneas, incidencias
├── app/services/access.py  # acceso a una empresa y permisos por rol
├── app/services/companies.py # empresas de un usuario: listar y crear
├── app/services/members.py # miembros de una empresa: listar, cambiar el rol, quitar y salir (D45, D46)
├── app/services/invitations.py # invitaciones con enlace de un solo uso: crear, revocar y aceptar (D44)
├── app/services/mail.py    # correos: por SMTP, a archivos o ninguno (D59)
├── app/services/password_reset.py # enlace para elegir otra contraseña (D60)
├── app/services/company_deletion.py # borrar una empresa, con 7 días para recuperarla (D61)
├── app/services/accounts.py # borrar la propia cuenta (D62)
├── app/services/backup.py  # copias de seguridad: crear, caducar y restaurar (D65)
├── app/services/profiles.py  # perfiles de importación de una empresa y plantillas incluidas
├── app/services/errors.py    # errores comunes (no encontrado, conflicto), traducidos a HTTP en main.py
├── app/services/sales.py     # líneas que cuentan en los análisis (solo cargas confirmadas)
├── app/services/indicators.py # indicadores del panel general y su evolución (D24)
├── app/services/products.py # ventas por producto, sin descuentos, su evolución y su comparación (D34, D35, D54)
├── app/services/categories.py # ventas por categoría y su comparación (D55)
├── app/services/geography.py # ventas por país y por región, y su evolución (D36, D56)
├── app/services/new_customers.py # clientes nuevos y recurrentes, y su evolución (D37)
├── app/services/rfm.py      # RFM: recencia, frecuencia y valor de cada cliente (D28)
├── app/services/segmentation.py # K-Means sobre el RFM: variables, evaluación, grupos y su descripción (D30 a D32)
├── app/services/auth.py     # login, sesiones y contraseñas (D33, T33)
├── app/services/custom_reports.py, scheduled_downloads.py # informes a medida y su envío (D99, D113)
├── app/services/stock.py, stock_file.py # existencias (D102)
├── app/services/movers.py, pace.py, attention.py # lo que solo usa «Hoy»: qué sube y baja, el ritmo y qué mirar (D131)
├── app/services/alerts.py, benchmark.py # avisos y comparación con otras tiendas, del trabajador (D111, D115)
├── app/services/merges.py, matches.py # códigos unidos; los análisis leen SalesLine (D118)
├── app/services/assistant_keys.py, app/api/mcp.py # consultas desde un asistente de IA (D109)
├── app/i18n/                # idiomas de la API, las descargas y los correos (D119)
├── app/services/…          # y uno por análisis: márgenes, horarios, objetivos, informe… (ARCHITECTURE.md §3)
├── app/services/two_factor.py, totp.py # verificación en dos pasos (D95)
├── app/services/signup.py, trial.py # registro abierto y prueba (D94)
├── app/services/api_keys.py # claves para subir archivos desde otro programa (D93)
├── app/services/user_admin.py # órdenes de scripts/users.py: crear cuentas, contraseñas y accesos
├── app/services/dev_seed.py # usuario de desarrollo y empresa de demostración (D33)
├── migrations/             # migraciones de Alembic (configuración en alembic.ini)
├── app/services/imports/   # pipeline de importación
│   ├── parsing.py          #   interpretación de valores (texto, números, fechas, horas)
│   ├── canonical.py        #   modelo canónico, tipos de línea y estados
│   ├── profile.py          #   perfil de importación (Pydantic) y carga desde JSON
│   ├── classification.py   #   reglas de clasificación
│   ├── countries.py        #   catálogo común de países ISO 3166
│   ├── source.py           #   lectura del archivo fila a fila (CSV por bloques, Excel en solo lectura)
│   ├── pipeline.py         #   archivo -> líneas canónicas + incidencias, por bloques
│   ├── persistence.py      #   guardar, consultar y revertir cargas
│   ├── queue.py            #   cola: encolar, tomar, procesar, confirmar, descartar
│   ├── report.py           #   informe legible
│   ├── templates.py        #   reconocer una exportación de Shopify, WooCommerce o PrestaShop (D97)
│   └── profiles/           #   perfiles incluidos en JSON
├── scripts/                # importación desde la terminal, cuentas, copias de seguridad y datos de desarrollo
├── sample-data/            # ejemplos versionados; datos reales fuera de Git
└── tests/
frontend/                   # React + Vite + TypeScript (Etapa 4)
├── vite.config.ts          # proxy /api -> API en el puerto 8000, y configuración de los tests
├── public/                 # iconos de la pestaña y del móvil, con el logo (T52)
└── src/
    ├── app.css             #   sistema visual: tokens y piezas compartidas (T27 y T58)
    ├── Root.tsx            #   la presentación, aceptar una invitación y recuperar la contraseña, sin sesión; el resto, tras el login
    ├── landing/            #   la página de presentación, aparte de la aplicación (T53)
    ├── App.tsx             #   direcciones de la aplicación (T28)
    ├── api/                #   cliente de la API, tipos y esquema OpenAPI (generado desde el backend)
    ├── features/auth/      #   login, sesión, cambiar o recuperar la contraseña y borrar la cuenta
    ├── features/companies/ #   elegir, crear o recuperar una empresa
    ├── features/layout/    #   navegación: cinco secciones arriba, y abajo en el móvil (T57)
    ├── features/filters/   #   los filtros de la dirección, que pasan de una pantalla a otra (D125)
    ├── features/today/     #   partes de «Hoy»: la frase, el objetivo, la tabla de colores, qué mirar y el mes día a día (D131)
    ├── features/panel/     #   pantalla «Hoy»: periodos, indicadores, por qué han cambiado, evolución y procedencia
    ├── features/customers/ #   pantalla «Clientes»: la lista por grupos, a recuperar, comportamiento, y la ficha de cada uno (D132)
    ├── features/products/  #   pantalla «Productos»: modelos, productos y categorías, con lo elegido al lado (D132)
    ├── features/geography/ #   pantalla «Países»: ventas por país o por región, y su evolución; el filtro por lugar
    ├── features/imports/   #   asistente de importación: archivo, perfil y subida
    ├── features/batches/   #   historial de cargas y página de cada carga: revisión y revertir
    ├── features/members/   #   pantalla «Miembros»: roles, quitar a alguien, salir de la empresa, invitar y revocar (D44 a D46)
    ├── features/invitations/ # página /invitacion#…: crear la cuenta o entrar con la que hay, y aceptar (D44)
    ├── permissions.ts      #   lo que la API dice que el usuario puede hacer, para no mostrar botones inútiles (T29)
    ├── format.ts           #   números, importes, porcentajes y fechas en el formato de cada idioma
    ├── i18n/               #   español, inglés y francés (D119)
    ├── pwa/                #   instalable en el móvil (D117)
    └── test/               #   fetch falso y datos de prueba
docs/                       # producto, formato de importación y decisiones
```
