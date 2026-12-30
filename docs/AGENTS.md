# Convenciones de trabajo

Instrucciones para cualquier persona o agente (Claude u otro) que trabaje en InsightFlow. Se leen antes de empezar y se aplican siempre, salvo que el usuario diga otra cosa en la conversación.

**Para empezar una sesión,** lee primero [`NEXT_STEPS.md`](NEXT_STEPS.md): dónde quedó todo, cómo arrancar el entorno y qué decisiones están abiertas. Las demás referencias:

| Documento | Para qué |
|---|---|
| [`InsightFlow.md`](InsightFlow.md) | Qué se quiere construir, el alcance y el plan por etapas (§11) |
| [`IMPROVEMENTS.md`](IMPROVEMENTS.md) | Las mejoras, con lo que eligió el usuario |
| [`MARKET_RESEARCH.md`](MARKET_RESEARCH.md) | Qué ofrecen las aplicaciones parecidas y de qué se quejan sus usuarios |
| [`MARKET_RESEARCH_2.md`](MARKET_RESEARCH_2.md) | Qué más se podría añadir, de más a menos importante, con sus fuentes. Ya está hecho |
| [`MARKET_RESEARCH_3.md`](MARKET_RESEARCH_3.md) | Lo que falta después de esas mejoras, sin decidir |
| [`IMPORT_FORMAT.md`](IMPORT_FORMAT.md) | Modelo canónico y reglas de importación vigentes |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Vista de conjunto: piezas, flujo de una importación, aislamiento, pruebas y despliegue |
| [`DATA_MODEL.md`](DATA_MODEL.md) | Tablas, restricciones y cómo cambiar el esquema |
| [`DECISIONS.md`](DECISIONS.md) | Por qué se decidió cada regla: D de negocio, T técnicas |
| [`PROGRESS.md`](PROGRESS.md) | Estado actual e historial de cada bloque de trabajo |
| [`I18N.md`](I18N.md) | Cómo se escriben y traducen los textos, con su glosario |
| [`AI_ASSISTANT.md`](AI_ASSISTANT.md) | Cómo se conecta un asistente de IA y qué sale de InsightFlow |
| [`LANDING.md`](LANDING.md) | La página de presentación: cómo está hecha y cómo cambiarla |
| [`manuals/`](manuals/) | Dos PDFs: el manual de uso y la documentación del código. **Solo se actualizan si el usuario lo pide** (apartado 2) |

---

## 1. Reglas que no se saltan

1. **No inventar reglas de negocio que cambien resultados** (`InsightFlow.md` §15). Si una cifra depende de una decisión no tomada, como qué cuenta como venta, cómo se redondea o qué se hace con un dato ambiguo:
   - se pregunta al usuario con opciones y una recomendación;
   - se registra la respuesta en `DECISIONS.md` antes de implementarla.
2. **TDD.** Primero un test que falle por el motivo esperado; después el código mínimo para que pase. Un fallo se corrige reproduciéndolo antes con un test.
   - **Si un test pasa a la primera,** se comprueba que de verdad vigila algo: se rompe a propósito el código, se ve fallar el test y se restaura.
3. **Nada privado en Git** (§12 y §13):
   - ni `.env`, ni contraseñas, tokens o claves;
   - ni archivos de clientes ni datos personales reales.

   Solo datos públicos (Online Retail) o sintéticos (`backend/sample-data/examples/`), y los de demostración, identificados como tales.
4. **Los indicadores oficiales se calculan en el backend.** El frontend muestra, filtra y pide, pero no recalcula ni duplica reglas (§12).
5. **El aislamiento entre empresas no se relaja nunca.** Ver el apartado 4.
6. **Informar con honestidad:**
   - lo que no se ha probado se dice;
   - un test que falla se enseña, no se esconde;
   - un cambio respecto a lo aprobado se explica.

---

## 2. Forma de trabajar

- **Explorar antes de modificar** (`InsightFlow.md` §15): revisar el código y las pruebas existentes antes de cambiar nada.
- **Explicar antes de introducir una biblioteca, un patrón o una abstracción:** qué problema resuelve y qué alternativa más sencilla hay. Se prioriza el código legible y explicable sobre la cantidad.
- **Unidades pequeñas.** Cada etapa se divide en tareas con un resultado comprobable. Antes de una etapa nueva se propone el plan y las decisiones pendientes, y se espera la aprobación.
- **Documentación al día, en el mismo commit que el código:**
  - **`PROGRESS.md`, al terminar cada bloque:**
    - actualizar «Estado actual», con los indicadores y el número de tests;
    - añadir una entrada nueva al principio del «Historial» con el objetivo, qué se hizo, la verificación y los problemas encontrados;
    - no reescribir las entradas anteriores.
  - **`DECISIONS.md`:** cada decisión nueva, con su motivo.
  - **`DATA_MODEL.md`, si cambia el esquema,** e **`IMPORT_FORMAT.md`, si cambian las reglas de importación.**
  - **`ARCHITECTURE.md`,** si cambian las piezas, el recorrido de una importación, el aislamiento o lo necesario para desplegar.
  - **El README,** si cambia cómo se arranca o se usa algo.
  - **`NEXT_STEPS.md`:** reescribirlo al cerrar la sesión.
- **Los dos PDFs de `docs/manuals/` no se actualizan salvo que el usuario lo diga expresamente.** Son `InsightFlow - Manual de uso.pdf` y `InsightFlow - Documentacion del codigo.pdf`. La regla incluye sus fuentes (`docs/manuals/fuentes/`).
  - **Tras una modificación sustancial del código, se pregunta al usuario si hay que actualizarlos.** Una sola vez, al cerrar el bloque de trabajo, diciendo qué ha quedado incorrecto y en cuál de los dos.
  - **Es sustancial lo que deja incorrecto alguno de los PDFs:** una pantalla, una opción o un permiso nuevo o cambiado; un endpoint, una tabla o una regla de cálculo; una pieza de la arquitectura o la forma de desplegar.
  - **No lo es:** un error menor, un cambio de estilos, los tests o una refactorización interna.
  - Si el usuario dice que no, no se tocan y no se vuelve a preguntar por ese mismo cambio.
  - **Para actualizarlos,** con el código ya en un commit: se corrigen los textos (`manual.html` y `tecnica.html`); si ha cambiado una pantalla, se rehacen las capturas con `npx playwright test --config demo/manual.config.ts` desde `frontend/`; y se generan con `node docs/manuals/fuentes/generar.mjs` desde la raíz. Después se miran las páginas.
- **Git:**
  - commits en `master`, uno por tarea, con los tests en verde;
  - **sin push,** salvo que el usuario lo pida;
  - pide permiso antes de cada commit, salvo que el usuario lo haya dado para un bloque entero de trabajo.

  Los mensajes van en español: un título corto y una lista de qué cambia y por qué.
- **Comprobar antes de dar algo por terminado:**
  - la suite habitual entera, no solo los tests nuevos; si se toca el frontend, también `npm test`, `npm run build` y `npm run lint`;
  - las pruebas de punta a punta (`npm run e2e`), si se toca un recorrido que cubren: la página de presentación, login, importación, panel, «Clientes» (también nuevos y recurrentes), «Países», «Productos», «Devoluciones», reversión, aislamiento, miembros e invitaciones, los analistas que importan, «Ajustes» (con perfiles, objetivos, subida con clave, descargar los datos y borrar la empresa), el margen y el filtro de tienda, «Horarios», el buscador y la página de un pedido, «Informe», «Cuadrar», la verificación en dos pasos o recuperar la contraseña;
  - la suite de aceptación, si se toca la importación o los indicadores;
  - `alembic check`, si se toca el esquema;
  - la API arrancada, si se toca un endpoint;
  - después de subir, que las pruebas de GitHub Actions pasen (T44). No incluyen la suite de aceptación.

  Contra la base de datos de trabajo, solo consultas que no dejen datos de prueba.
- **Idioma:**
  - con el usuario, en español;
  - documentación, mensajes de error y comentarios, en español;
  - identificadores del código (variables, funciones, tablas, columnas), en inglés.

---

## 3. Comandos

Desde `backend/`, con el entorno activado (`.\.venv\Scripts\Activate.ps1`) y los contenedores levantados (`docker compose up -d --wait` desde la raíz):

| Para | Comando |
|---|---|
| Suite habitual (unos 2 min) | `pytest` |
| Solo lo que no necesita servicios | `pytest -m "not db and not s3 and not dataset"` |
| Aceptación con Online Retail completo (unos 6 min) | `pytest -m dataset` |
| Aplicar migraciones a la base de datos de trabajo | `alembic upgrade head` |
| Crear una migración | `alembic revision --autogenerate -m "qué cambia"` |
| Comprobar que los modelos y las migraciones coinciden | `alembic check` |
| API | `uvicorn app.main:app --reload` |
| Trabajador de la cola | `python -m app.worker` |
| Usuario y empresa de desarrollo | `python scripts/seed_dev.py` (contraseña: `DEV_USER_PASSWORD` de `.env`) |
| Crear cuentas, restablecer contraseñas, dar acceso | `python scripts/users.py crear …`, `clave …` o `acceso …` |
| Copias de seguridad (D65) | `python scripts/backup.py crear`, `listar`, `comprobar …` o `restaurar …`; la diaria, `scripts/schedule_backup.ps1` ([guía](MAIL_AND_BACKUPS.md)) |
| Probar el correo (D71) | `python scripts/send_test_mail.py <dirección>` |
| Medir importación e indicadores | `python scripts/benchmark.py` |
| Linter (también lo ejecuta `pytest`, en `tests/test_lint.py`) | `ruff check .` (`--fix` corrige lo que puede) |

**Marcas de pytest:** `db` (PostgreSQL), `s3` (servidor S3) y `dataset` (Excel completo; excluida por defecto). Los tests reconstruyen su propia base de datos (`insightflow_test`) y no tocan la de trabajo. `pytest` y `npm run e2e` comparten esa base de datos: un candado de PostgreSQL impide usarla a la vez, y el segundo en llegar se para con un mensaje.

**Frontend.** Desde `frontend/` (Node 22 o posterior; la primera vez, `npm install`):

| Para | Comando |
|---|---|
| Servidor de desarrollo, en http://localhost:5173 | `npm run dev` (con la API y el trabajador arrancados) |
| Tests (Vitest) | `npm test` |
| Comprobar los tipos y compilar | `npm run build` |
| Linter | `npm run lint` |
| Pruebas de punta a punta (Playwright, unos 2 min) | `npm run e2e` (con los contenedores levantados; nunca a la vez que `pytest`) |
| Regenerar los tipos de la API, si cambia un endpoint | `python scripts/export_openapi.py` (desde `backend/`) y después `npm run api:types` |

---

## 4. Convenciones del código (backend)

**Dónde va cada cosa**

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| API | `app/api/` | Rutas finas: validan la entrada, llaman a un servicio y dan forma a la respuesta. Sin reglas de negocio. |
| Esquemas | `app/schemas/` | Modelos Pydantic de entrada y salida de la API. |
| Servicios | `app/services/` | Reglas de negocio y consultas. La importación está en `app/services/imports/`. |
| Modelos | `app/models/` | Tablas SQLAlchemy. Las restricciones que deben cumplirse siempre van en la base de datos (claves, `CHECK`), no solo en el código. |
| Base de datos | `app/db/` | Motor, pool, seguridad a nivel de fila (`tenancy.py`). |

**Empresas, permisos y aislamiento**
- **Las operaciones de una empresa reciben un `CompanyAccess`, nunca un `company_id` suelto:**
  - comprueban el permiso con `access.require(Permission.X)`, según los roles de D19;
  - filtran siempre por `access.company_id`.
- **En la API, la dependencia `CompanyAccessDep` comprueba que el usuario es miembro** y hace entrar la sesión en la empresa en PostgreSQL. Una empresa ajena responde 404, igual que una inexistente.
- **Ruta nueva:** hay que clasificarla en `tests/api/test_isolation.py`; si no, falla el test de inventario.
- **Tabla nueva con `company_id`:** necesita la política `company_isolation` en su migración; si no, falla `tests/db/test_row_level_security.py`.
- **El trabajador y los scripts usan el rol propietario,** al que no se aplican las políticas, así que ahí el filtro por empresa depende del código.

**Registro de actividad y códigos unidos**
- **Una ruta que escribe deja apunte** (`activity.record(…)` en su servicio, antes del commit, D116) o dice por qué no en `NOT_LOGGED`. Una acción nueva va en `Action`, y su texto en `frontend/src/features/settings/activity.ts`. Lo comprueba `tests/api/test_activity_routes.py`.
- **Una ruta que lee ventas aplica los códigos unidos** (D118): se añade a `ANALYSES` en `tests/api/test_merged_codes.py`, o a `NOT_ANALYSES` con el motivo.
- **Los análisis leen de `SalesLine`** (`app/models/merges.py`), que es solo de lectura. Para escribir, borrar o ver lo que traía el archivo está `ImportedLine`, y solo la usan la importación y el borrado.
- **Una herramienta del asistente de IA** (`app/api/assistant_tools.py`, D109) usa el mismo camino que la pantalla, no calcula nada y se prueba en `tests/api/test_assistant.py`. Nunca saca correos ni nombres de archivo.

**Errores**
- **Los servicios lanzan errores de dominio,** que se traducen a HTTP en un único sitio (`app/main.py`):
  - `NotFound`: 404;
  - `Conflict`: 409;
  - `AccessDenied`: 403;
  - `ImportRejected`: 422 (un límite superado o un archivo sin filas válidas);
  - `TooManyImports`: 429;
  - `InvalidCursor`: 422.
- **Los mensajes son en español y para el usuario:** dicen qué pasa y qué hacer, sin trazas ni detalles internos.
- **Errores de validación (422):** los reescribe en español `app/api/validation.py`. Un campo nuevo de la API necesita su nombre en pantalla en `FIELD_LABELS`; si no, el mensaje muestra su nombre interno.

**Datos e importación**
- **Importes en `Decimal`,** nunca `float`. **Nunca se suman importes de monedas distintas** (D24).
- **Fechas con zona horaria.** Se guardan en UTC y se agrupan en la zona horaria de la empresa.
- **Las reglas de importación salen del perfil.** No hay nada específico de Online Retail en el motor: un origen nuevo es un perfil nuevo.
- **Solo cuentan en los análisis las cargas confirmadas.**
- **Un análisis nuevo** acepta el lugar (`PlaceDep`, D67) y responde con `saved.respond(…)` (`SavedDep`, D68), de `app/api/analysis.py`.
- **Los archivos originales se manejan con la interfaz `Storage`** (`app/services/storage.py`), nunca con rutas directas. Así funcionan igual en disco y en S3.
- **Esquema:** solo con migraciones de Alembic, generadas y revisadas a mano (`DATA_MODEL.md` §5). Una migración aplicada no se modifica: se crea otra.

**Idiomas (D119, [`I18N.md`](I18N.md))**
- Todo texto que ve alguien se marca: `t(…)`, `tn(…)` o `tx(…)` en las pantallas; `_(…)`, `_n(…)` o `msg(…)` en la API, las descargas y los correos. El texto español es la clave; las traducciones, en `en/` y `fr/`, con el glosario de la guía.
- Frases enteras, nunca trozos pegados. Nunca se traduce al importar un módulo.
- Antes del commit: `npm run i18n` desde `frontend/` y `python scripts/check_i18n.py` desde `backend/`.

**Dependencias:** versiones fijadas en `requirements.txt` (producción) y `requirements-dev.txt` (tests). Una dependencia nueva se justifica en `PROGRESS.md`.

---

## 4b. Convenciones del código (frontend)

**Dónde va cada cosa**

| Carpeta | Responsabilidad |
|---|---|
| `src/api/` | Cliente de la API (`client.ts`), tipos (`types.ts`) y el esquema OpenAPI con los tipos generados (`openapi.json`, `schema.d.ts`: no se editan a mano). |
| `src/features/<funcionalidad>/` | Pantallas y sus componentes, con sus tests (`*.test.tsx`) y su hoja de estilos (`*.css`) al lado. |
| `src/landing/` | La página de presentación (T53). No depende de la aplicación, ni la aplicación de ella: ver `LANDING.md`. |
| `src/components/` | Piezas compartidas entre funcionalidades: iconos (`icons.tsx`), el logo (`BrandMark`), la cabecera de cada pantalla (`PageHeader`), el hueco de lo que se carga (`Loading`), ventanas (`ConfirmDialog`, `Sheet`, `Popover`), opciones (`SegmentedField`), tarjetas de ajustes (`SplitCard`) y el tipo de pantalla (`useScreen`). |
| `src/app.css` | Sistema visual (T27, T51 y T58): tokens de los dos esquemas, claro y oscuro, y piezas compartidas (`.brand`, `.btn`, `.input`, `.card`, `.table`, `.badge`, `.alert`). |
| `src/App.tsx` | Direcciones de la aplicación (T28). |
| `src/format.ts`, `src/labels.ts` | Formatos de España y nombres en español de los valores de la API. |
| `src/test/` | `fetch` falso, datos de prueba y renderizado con la API para los tests; `navigation.ts` y `filters.ts` abren los menús y los filtros. |

**Reglas**
- **El frontend no calcula indicadores ni decide reglas** (apartado 1). Muestra lo que da la API, y sus mensajes de error tal cual.
- **Toda llamada a la API pasa por `src/api/client.ts`** y se usa con TanStack Query (`useQuery`, `useMutation`). El cliente se obtiene con `useApi()`.
- **Endpoint nuevo o cambiado:** se regenera el esquema y los tipos (comandos del apartado 3); si no, falla `tests/api/test_openapi_contract.py`.
- **Importes:** llegan como texto y se formatean desde ese texto, nunca con `Number()`: con `formatAmount` en las tablas (1.234,50 EUR), con `formatMoney` en titulares y resúmenes (1.235 €) y con `formatPrice` en las cifras sueltas (1.234,50 €). Siempre con su moneda, y nunca juntos importes de monedas distintas (D24).
- **Fechas:** se muestran en la zona horaria de la empresa (`company.timezone`).
- **Tests:** con el `fetch` falso de `src/test/fakeApi.ts` y `renderWithApi`. Buscan los elementos como el usuario: por papel, etiqueta y texto.
- **Tests de una pantalla con gráficos:** importan `src/test/charts.ts`, que carga Recharts antes de empezar. Si no, fallan a veces con el equipo ocupado.
- **HTML semántico primero:** formularios con `label`, tablas con `caption`, errores con `role="alert"`, estados con su texto. Los tests dependen de ello.
- **Estilos (T27, T51 y T58):**
  - CSS propio con los tokens de `app.css` (`var(--accent)`, `var(--space-4)`…), nunca colores ni medidas sueltos;
  - las piezas compartidas van en `app.css`; lo de una pantalla, en su hoja;
  - el color nunca va solo: un estado o una variación llevan también texto o flecha;
  - el azul es solo para lo que se pulsa; el petróleo, para la cabecera; y el cálido y el frío, para «más» y «menos» que en el otro periodo, que no es lo mismo que bien o mal;
  - las series de un gráfico salen de `--series-main` y `--series-1` a `--series-5`, en ese orden;
  - la página de presentación usa los mismos (D136): un cambio en `app.css` también la cambia. Sus medidas propias están en `landing/landing.css`;
  - el logo sale siempre de `BrandMark`, y el nombre a su lado, de la clase `.brand` (T52). Si cambia el dibujo, se rehacen `favicon.svg`, `favicon.ico` y `apple-touch-icon.png`, en `frontend/public/`; este último sale de `docs/logos/icono-app.svg`;
  - un color nuevo es un token con su valor claro y su valor oscuro, los dos con el contraste comprobado. `--accent` es para texto e iconos; el fondo de un botón es `--accent-fill`, con `--on-fill` encima.
- **Todos los tamaños (T51):** cada pantalla se mira a 320, 390, 768, 1024 y 1280 px, en claro y en oscuro.
  - El tipo de pantalla (móvil, tablet u ordenador) solo lo decide `useScreen`. Lo demás se adapta con consultas de contenedor, que miran el sitio que hay y no el de la ventana;
  - una tabla ancha lleva `table-records`: en estrecho, cada fila es una ficha. La celda con el nombre lleva `cell-title`; la de la cifra principal, `cell-main`; y las demás, su nombre en `data-label`. Con seis columnas o más, también `records-wide`; con pocas y cortas, `records-narrow`. Si las columnas son una serie (meses, productos comparados), `table-sticky`: se desplaza y la primera se queda;
  - un análisis se monta con `AnalysisPage` y sus filtros van en `FilterBar`: una fila, de 64 px como mucho. El periodo, la comparación y el lugar están en la dirección y pasan de una pantalla a otra (D125): los enlaces entre pantallas se hacen con `useScreenLink`, y qué admite cada una se dice en `features/filters/keys.ts`;
  - lo que se pulsa mide al menos 44 px con el dedo;
  - los tests simulan una pantalla con `setScreen` (`src/test/screen.ts`); si no, es un ordenador.
- **Página de presentación (T53):** solo dice lo que la aplicación hace. Si cambia una función, se revisa `src/landing/content.ts`; si cambia una pantalla de las que enseña, se rehacen sus imágenes, y las cifras de su mapa, con `npm run demo:presentacion`.
- **El formulario de entrada está en `/entrar`,** no en `/` (T53): ahí lo abren las pruebas de punta a punta.
- **Pantalla nueva:** su ruta en `App.tsx` y, si es de una empresa, su sitio en una de las secciones de `features/layout/sections.tsx`, de donde salen los menús de ordenador, tablet y móvil y el buscador (T57). Empieza por `PageHeader`, que pone el título de la pestaña y recibe el foco. Si cambia una dirección, la de antes se añade a `MOVED`. Los tests que necesitan una dirección la pasan a `renderWithApi(…, { route })`.
- **Permisos (T29):** lo que el usuario no puede hacer no se muestra, con `canExport(company)`, `canImport`, `canRevert`, `canManageProfiles`, `canManageCompany`, `canDeleteCompany` o `canManageMembers` de `src/permissions.ts`. Consultan `company.permissions`, que la API calcula con el rol y los ajustes de la empresa (D19, D47): el frontend no repite la tabla. Un permiso nuevo se añade en `access.py` y, si hace falta mostrarlo, aquí.
- **Gráficos (T30):** con Recharts, siempre con una tabla con los mismos datos. Los colores se ponen con clases que usan los tokens, no escritos en el código. El componente se carga con `lazy`, para no engordar el paquete principal.
- **Acciones que no se deshacen:** se confirman con `ConfirmDialog`.
- **Pruebas de punta a punta (T34):** en `e2e/`, con Playwright, contra la API y el trabajador de verdad sobre `insightflow_test`. Los usuarios y las empresas salen de `e2e/seed.json`, que también lee el backend para crearlos. Las cifras esperadas se calculan a mano desde el archivo, no se copian de la API.
  - Tras ir a otra sección, se espera a que el menú la marque como la actual antes de tocar nada (`goTo`): la página anterior sigue en pantalla un momento.
  - Los archivos se ejecutan de uno en uno, por orden alfabético, y comparten la base de datos: cada uno deja las empresas como las encontró, y si depende de otro anterior lo dice en su comentario inicial (como `members-analysts.spec.ts`, que usa el perfil que crea `import.spec.ts`).
- **Dependencias:** fijadas en `package-lock.json`, justificadas en `PROGRESS.md`.

---

## 5. Entorno local

- **Sistema:** Windows, con PowerShell como terminal principal. Python 3.14 en `backend/.venv`. Node 24 para el frontend.
- **Docker Compose (proyecto `insightflow`):**
  - **PostgreSQL 18** en `localhost:5432`, con la base de datos de trabajo `insightflow` y la de tests `insightflow_test`;
  - **SeaweedFS (S3)** en `localhost:8333`;
  - **PgBouncer**, opcional, con `--profile pgbouncer`, en `localhost:6432`.
- **Configuración:** en `.env`, fuera de Git. `.env.example` lista todas las variables con valores de ejemplo.
- **Login (D33):** todo endpoint de datos exige sesión; los tests de la API entran con el usuario de desarrollo por `POST /auth/login` (fixture `dev_user`). Las cuentas se crean con `scripts/users.py`; no hay registro.
