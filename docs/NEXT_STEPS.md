# Próximos pasos

Hoja para retomar el trabajo: cómo arrancar el entorno, dónde quedó todo y qué decisiones hay que tomar antes de seguir. Se reescribe al cerrar cada sesión; el historial detallado está en [`PROGRESS.md`](PROGRESS.md).

**Actualizado:** 27 de diciembre de 2026. Lo último, una segunda investigación de aplicaciones parecidas, con lo que falta por añadir ordenado por importancia: [`MARKET_RESEARCH_2.md`](MARKET_RESEARCH_2.md) (entrada 109). Antes, los dos PDFs de `docs/manuals/`, al día (entrada 108). Antes, veinte mejoras hechas con varios agentes: márgenes, tiendas y vendedores, horarios, informe, objetivos, buscador, importación automática, plantillas, empresa de ejemplo, registro con prueba, verificación en dos pasos y las demás (entrada 107, D79 a D98). Lo consumido, en [`AGENT_RUN_2026-12-27.md`](AGENT_RUN_2026-12-27.md). Antes, la investigación de aplicaciones parecidas (entrada 106) y la página de presentación (entrada 105, T53).

---

## 1. Dónde quedó todo

- **Rama:** `master`. Subido a GitHub (`origin/master`) hasta la entrada 108, el 27/12/2026, con permiso del usuario; cada push nuevo se pide al usuario.
- **Historial en `PROGRESS.md`:**

  | Qué | Entradas |
  |---|---|
  | Etapa 4 | 36 a 38 |
  | Etapa 5 | 39 a 43 |
  | Etapa 6: login | 44 |
  | Etapa 6: pruebas de punta a punta | 45 |
  | Etapa 6: Ruff | 46 |
  | Etapa 6: revisión de la experiencia | 47 |
  | Etapa 6: arquitectura | 48 |
  | Etapa 6: limpieza de sesiones | 49 |
  | Etapa 6: demostración y capturas | 50 |
  | Productos y países: API | 51 y 52 |
  | Productos y países: pantallas | 53 y 54 |
  | Productos y países: pruebas, capturas y documentos | 55 |
  | Clientes nuevos y recurrentes | 56 a 58 |
  | Asistente de importación | 59 a 64 |
  | Mensajes de las incidencias | 65 |
  | Importes del resumen por moneda | 66 y 67 |
  | Cobertura por encima del 100 % | 68 |
  | Gestión de miembros | 69 a 74 |
  | Analistas que importan | 75 a 78 |
  | Distribución y orden de los clientes | 79 |
  | Ajustes de la empresa | 80 |
  | Comparación, categorías y regiones | 81 |
  | Cuentas, correo, borrados y copias | 82 |
  | Revisión del código e integración continua | 83 a 87 |
  | Filtro por lugar y mejoras aplazadas | 88 |
  | Documento de mejoras | 89 |
  | Exportar a Excel y CSV | 91 |
  | Ficha de cliente | 92 |
  | Comparar con el año anterior | 93 y 94 |
  | Clientes que se están perdiendo | 95 |
  | Retención por cohortes | 96 |
  | Devoluciones y descuentos | 97 |
  | Segunda revisión del código | 98 |
  | Tercera revisión del código | 99 |
  | Manual de uso y documentación del código, en PDF | 100 |
  | Diseño en móvil, tablet y ordenador, y modo oscuro | 101 |
  | Logo «Confluencia» | 103 y 104 |
  | Página de presentación | 105 |
  | Investigación de aplicaciones parecidas | 106 |
  | Veinte mejoras, con varios agentes | 107 |
  | Los dos PDFs, al día | 108 |
  | Segunda investigación de aplicaciones parecidas | 109 |
- **Terminado:**
  - las etapas 0 a 5 y la etapa E de escalabilidad;
  - de la Etapa 6, todo salvo publicar la demo;
  - el análisis de productos y de países de `InsightFlow.md` §7.2 y §7.3 (añadido), con la comparación, las categorías y las regiones (D54 a D57);
  - los clientes nuevos y recurrentes de §7.4 (añadido), su distribución de valor y actividad, y la lista por ventas netas (D50 a D52);
  - el asistente de importación de §6.2: leer el archivo, elegir, corregir o crear un perfil y probarlo antes de guardarlo;
  - la gestión de miembros de §5: el propietario invita con un enlace, cambia roles y quita a alguien; cualquiera sale de la empresa (D44 a D46);
  - que los analistas importen, si el propietario lo permite (§5, D47 a D49).

  La aplicación se usa de principio a fin:
  - la página de presentación, para quien no ha entrado (`LANDING.md`);
  - entrar, cambiar la contraseña y salir;
  - elegir o crear una empresa;
  - importar, revisar y confirmar un archivo, también de un origen nuevo, creando su perfil con el asistente;
  - el panel con su evolución y de dónde salen los datos;
  - «Productos» (por ventas netas o unidades, o por categorías, con filtro por país y región y comparación de hasta 5) y «Países» (o regiones), cada uno con su evolución;
  - «Devoluciones»: cuánto se devuelve, se anula y se descuenta, por producto, categoría y mes;
  - el historial de cargas y revertir una;
  - márgenes, «Tiendas y vendedores» y sus filtros, si el archivo trae esas columnas; «Horarios»; objetivos por mes; «Informe» para imprimir o por correo; «Cuadrar con tu programa»;
  - el buscador (Ctrl+K), la página de cada pedido, ordenar cualquier tabla y «Ayuda»;
  - la empresa de ejemplo, con ventas inventadas, desde «Elige una empresa»;
  - subir archivos desde otro programa con una clave, y descargar todos los datos, en «Ajustes»;
  - en «Clientes», los nuevos y recurrentes, el RFM, los segmentos, la distribución de valor y actividad y la lista en el orden que se elija;
  - en «Miembros», invitar a alguien con un enlace, que esa persona acepta creando su cuenta o con la que ya tiene.
  - en «Ajustes», cambiar el nombre y la zona horaria de la empresa, borrar o archivar perfiles y borrar la empresa;
  - recuperar la contraseña con un enlace por correo, y borrar la propia cuenta.
- **Tests**, todos en verde con la entrada 107:
  - **Backend:** 2279 (`pytest`, entre 5 y 10 min, con Ruff).
  - **Aceptación con Online Retail:** 15 (`pytest -m dataset`, unos 6 min).
  - **Frontend:** 516 (`npm test`), con lint y build sin avisos.
  - **Punta a punta:** 58 (`npm run e2e`, unos 2 min, en Chrome).
  - **Recorrido de las capturas:** `npm run demo:capturas`, entre 2 y 5 min, y rehace `docs/screenshots/` y las imágenes de la presentación. Rehechas en la entrada 107.
- **Documentos:** D44 a D98 y T38 a T55 en `DECISIONS.md`; las tablas y el ajuste `analysts_can_import` en `DATA_MODEL.md`; `ARCHITECTURE.md`, `AGENTS.md` y el README al día.
- **Base de datos de trabajo:** migrada hasta `f2a9c6d4e1b7`, la última, el 27/12/2026, con copia de seguridad antes (entrada 107). Hay una copia diaria a las 14:00 en `backups/` (D71). Las dos empresas tienen el ajuste de los analistas desactivado. Tiene:
  - un solo usuario, el de desarrollo (`dev@insightflow.local`), propietario de las dos empresas. Se creó de nuevo el 24/12/2026, tras borrar los anteriores (entrada 102);
  - la «Empresa de demostración» (`01a280d6-a74c-7564-a445-086b369fa273`), con Online Retail confirmado;
  - otra empresa, «Prueba», que no se creó en estas sesiones. No se toca sin preguntar.
- **Contraseña del usuario de desarrollo:** `DEV_USER_PASSWORD` sigue sin estar en `.env`. Si el login no la acepta, ver «Antes de nada», en el apartado 2.

### Cómo retomar en una sesión nueva

1. Lee esta hoja entera y [`AGENTS.md`](AGENTS.md); para el detalle, la entrada de `PROGRESS.md` y la decisión de `DECISIONS.md`.
2. Comprueba que el repositorio está como lo deja esta hoja: `git status` limpio y `git log -1` en el de la última entrada, o en uno posterior que tenga la suya en `PROGRESS.md`.
3. Arranca el entorno (apartado 2) y pasa `pytest` en `backend/`, y `npm test`, `npm run build` y `npm run e2e` en `frontend/` (nunca `pytest` y `npm run e2e` a la vez: el candado para al segundo). Si algo no está en verde, se arregla antes de seguir.
4. Pregunta al usuario las decisiones del apartado 4.

---

## 2. Arrancar el entorno

Ningún proceso queda en marcha entre sesiones: la API, el trabajador y Vite se arrancan cada vez.

**Antes de nada, una sola vez:** el usuario de desarrollo necesita contraseña para entrar.
1. Pon `DEV_USER_PASSWORD=` con una contraseña de al menos 12 caracteres (D58) en `.env`, que está fuera de Git; ver `.env.example`.
2. Con el entorno activado, ejecuta `python scripts/seed_dev.py` desde `backend/`.

Si ya la tiene, el script no la cambia.

Desde la raíz del proyecto, en PowerShell y con Docker Desktop abierto:

```powershell
docker compose up -d --wait               # PostgreSQL (5432) y S3 (8333)
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt       # solo si hay dependencias nuevas (las últimas: cryptography y segno, ya instaladas)
alembic upgrade head                      # solo si hay migraciones nuevas (la última: f2a9c6d4e1b7, ya aplicada)
pytest                                    # comprobar que todo sigue en verde
```

Para usar la aplicación hacen falta tres terminales:

| Terminal | Carpeta | Comando | Para qué |
|---|---|---|---|
| 1 | `backend/`, con el entorno activado | `uvicorn app.main:app --reload` | API en http://127.0.0.1:8000; documentación en `/docs`, estado en `/health` |
| 2 | `backend/`, con el entorno activado | `python -m app.worker` | Procesa las importaciones en cola, y borra en segundo plano lo revertido o descartado |
| 3 | `frontend/` | `npm run dev` (la primera vez, antes `npm install`) | La aplicación en **http://localhost:5173**: entra con `dev@insightflow.local` y la contraseña de `DEV_USER_PASSWORD` |

**Lo que viene apagado.** Se activa añadiendo líneas a `.env` (la explicación, en `.env.example`) y reiniciando la API, el trabajador y Vite:

| Línea | Qué activa |
|---|---|
| `TWO_FACTOR_KEY=` | La verificación en dos pasos (D95). La clave se genera con la orden que da `.env.example`; hay que guardar una copia fuera del equipo |
| `VITE_CONTACT_EMAIL=` | El botón de pedir una demo y el correo de contacto de la ayuda (T53, D98). Queda a la vista de cualquiera |
| `SMTP_HOST`, `MAIL_FROM` y las demás del correo | El informe por correo (D90), las invitaciones y recuperar la contraseña (`MAIL_AND_BACKUPS.md`) |
| `SIGNUP_ENABLED=true` | El registro abierto con 30 días de prueba (D94). Necesita el correo; antes de abrirlo en internet, ver el apartado 4 |

**Si algo falla al arrancar:**
- **`docker compose` avisa de que falta `S3_SECRET_KEY`:** tu `.env` necesita las variables `S3_*` (ver `.env.example`). Ya se añadieron a tu `.env` el 17/12/2026.
- **El login no acepta el usuario de desarrollo:** falta `DEV_USER_PASSWORD` en `.env`, o no se ha ejecutado `python scripts/seed_dev.py` después de ponerla. Si se cambió en la aplicación y se ha olvidado: `python scripts/users.py clave dev@insightflow.local`.
- **El login parece funcionar pero vuelve a pedir la contraseña:** `COOKIE_SECURE=true` en local, sin HTTPS; déjalo en `false`.
- **Los tests de S3 fallan con un error de conexión:** el contenedor `s3` no está levantado.
- **El navegador no abre `127.0.0.1:5173`:** Vite escucha en `localhost`; usa `http://localhost:5173`.
- **La aplicación dice que no puede conectar con la API:** la terminal 1 no está en marcha.
- **Una carga se queda «En cola»:** la terminal 2 no está en marcha.

**Para apagar:** `docker compose down`. Los datos se conservan; `down -v` los borraría.

---

## 3. Qué queda

### Etapa 4: dashboard con React: terminada

Las seis tareas están hechas (entradas 36 a 38 de `PROGRESS.md`). Fuera del primer corte quedó el asistente de §6.2 con vista previa del archivo y asignación de columnas a mano; se hizo después (entradas 59 a 64).

### Etapa 5: RFM y Machine Learning: terminada

Las cinco tareas están hechas (entradas 39 a 43 de `PROGRESS.md`, D28 a D32): el cálculo RFM, la cobertura de los identificadores, K-Means con 4 grupos, su descripción y evaluación (`docs/SEGMENTATION.md`) y la pantalla «Clientes».


### Etapa 6: endurecimiento y demostración

1. Autenticación real: **hecho** (D33, entrada 44).
2. Pruebas de integración: **hecho** (T34, entrada 45), y el linter Ruff (entrada 46).
3. Revisión de la experiencia de usuario: **hecho** (entrada 47). Incluye los mensajes 422 en español y el candado de la base de datos de tests.
4. Documentación de la arquitectura: **hecho** (entrada 48).
5. Datos de demostración y capturas: **hecho** (T35, entrada 50). **Falta publicar una demo**: ver el apartado 4.

### Análisis de productos y de países (añadido): terminado

`InsightFlow.md` §7.2 y §7.3, en cinco tareas (entradas 51 a 55, D34 a D36): la API de países y la de productos, sus dos pantallas, y las pruebas de punta a punta, las capturas y los documentos.

### Clientes nuevos y recurrentes (añadido): terminado

`InsightFlow.md` §7.4, en tres tareas (entradas 56 a 58, D37): la API, la sección en «Clientes» y las pruebas, las capturas y los documentos. La «distribución de valor y actividad de clientes» de §7.4 se hizo después (entrada 79). Elegir la hoja de un Excel (§6.1) llegó con la tarea 4 del asistente.

### Asistente de importación completo: terminado

`InsightFlow.md` §6.2, en seis tareas (plan en la entrada 59; decisiones D38 a D40 y T36):

1. **Hecha:** `POST …/imports/inspect` lee el archivo sin guardarlo (entrada 59).
2. **Hecha:** `POST …/imports/preview` prueba un perfil todavía sin guardar con las primeras 50 filas (entrada 60).
3. **Hecha:** el asistente empieza por el archivo y solo deja elegir los perfiles que encajan; los demás, con lo que les falta (entrada 61).
4. **Hecha:** «Corregir el perfil» en los que no encajan (D40): lectura del archivo (también la hoja de un Excel) y columnas, con las sugerencias de D39 marcadas (entrada 62).
5. **Hecha:** «Crear un perfil nuevo»: columnas, formatos, moneda, impuestos, estados y devoluciones; las reglas salen de D38, D41 y D42. Hay que probarlo con el archivo antes de guardarlo; al corregir, la prueba es opcional (entrada 63).
6. **Hecha:** pruebas de punta a punta con un tercer archivo sintético de otra estructura (`tienda_online_cases.csv`), cuyo perfil se crea desde cero; la captura `asistente.png` y los documentos (entrada 64).

Fuera del bloque quedaron las reglas avanzadas y borrar o archivar perfiles, que se hicieron en la entrada 82.

### Gestión de miembros: terminada

`InsightFlow.md` §5, en cinco tareas (plan en la entrada 69; decisiones D44 a D46):

1. **Hecha:** la API de miembros: `GET …/members`, `PATCH` y `DELETE …/members/{user_id}`, y `DELETE …/membership` para salir. Solo el propietario; nunca sin propietario (entrada 69).
2. **Hecha:** la API de invitaciones (D44): tabla `invitations` (migración `31c5d39ad299`); el propietario crea, lista y revoca; `POST /invitations/info`, `/register` y `/accept`, públicos, con el token en el cuerpo (entrada 70).
3. **Hecha:** la pantalla «Miembros» (entrada 71). En el menú para todos; la lista, solo para el propietario: cambiar el rol, quitar con confirmación. Salir de la empresa, cualquiera.
4. **Hecha:** invitar y revocar en «Miembros», y la página pública `/invitacion#token` para aceptar: «No tengo cuenta» o «Ya tengo cuenta» (entrada 72). El token va tras «#», así que no sale del navegador.
5. **Hecha:** `e2e/members.spec.ts` (invitar, aceptar con cuenta nueva y con la que ya hay, ver solo lo que el rol permite, el enlace usado no sirve, quitar y perder el acceso), la captura `miembros.png` y los documentos (entrada 73).

Fuera del bloque quedaron enviar las invitaciones por correo y borrar cuentas, que se hicieron en la entrada 82. Que el analista pueda importar se hizo después, en su propio bloque.

### Analistas que importan: terminado

`InsightFlow.md` §5, en tres tareas (plan en la entrada 75; decisiones D47 a D49):

1. **Hecha:** el ajuste `analysts_can_import` de la empresa (migración `8b90f164643d`), el permiso `revert` aparte y `permissions` con cada empresa en la API (entrada 75).
2. **Hecha:** el frontend muestra lo que permite `company.permissions` (resuelve T29); el analista con el ajuste importa sin «Revertir» ni crear o corregir perfiles; la casilla en «Miembros» (entrada 77).
3. **Hecha:** `e2e/members-analysts.spec.ts`, la captura `miembros.png` y los documentos. Se corrigió que la casilla volviera atrás un instante al marcarla (entrada 78).

### Cuentas, correo, borrados y copias: terminado

Entrada 82, D58 a D65 y T38: contraseñas de 12 caracteres, «He olvidado mi contraseña», invitaciones por correo, borrar la cuenta o la empresa, borrar o archivar perfiles, reglas avanzadas en el asistente, el esquema del resumen de cada carga y las copias de seguridad.

### Filtro por lugar y mejoras aplazadas: terminado

Entrada 88, D67 a D71: el filtro por país y región, los resultados guardados, el aviso de líneas repetidas entre archivos, las opciones avanzadas de perfiles ya creados, la copia diaria y la guía de correo.

### Pendientes conocidos

| Pendiente | Dónde se anotó | Cuándo encaja |
|---|---|---|
| Probar las plantillas con una exportación real de Shopify, WooCommerce y PrestaShop: se hicieron con su documentación | PROGRESS, entrada 107 | En cuanto haya un archivo real |
| El trabajo de la entrada 107 no está subido a GitHub | PROGRESS, entrada 107 | Cuando el usuario lo pida |
| Mirar el diseño nuevo en un móvil de verdad y en Safari: solo se ha probado con Chrome, simulando los tamaños | PROGRESS, entrada 101 | Antes de publicar la demo |
| Revisar si alguna carga hecha con coma decimal y sin separador de miles en el perfil tiene importes o unidades divididos entre 1.000 | PROGRESS, entrada 98 | Antes de usar esas cifras |
| `npm run demo:capturas` falló una vez de cuatro el 20/12/2026, sin guardar el motivo | PROGRESS, entrada 78 | Si vuelve a fallar: mirar `e2e-results/demo/` antes de repetirlo |
| Guardar las copias de seguridad en otro disco: ya se hacen cada día, pero en el mismo que los datos | D71 | Cuando haya otro disco, o al desplegar |
| Configurar un servidor de correo: solo se ha probado escribiendo los correos en archivos y con un servidor SMTP simulado. Pasos en `MAIL_AND_BACKUPS.md` | D59, D71 | Cuando el usuario tenga proveedor |
| El límite de logins por dirección está en memoria de cada proceso y necesita `--forwarded-allow-ips` detrás de un proxy | T40 | Al desplegar |
| CORS para desplegar frontend y API en orígenes distintos | `DECISIONS.md`, T26 | Al desplegar |

---

## 4. Decisiones abiertas

Lo que queda de la Etapa 6 lo decide el usuario (`AGENTS.md`, apartado 1):

| # | Decisión | Comentario |
|---|---|---|
| 1 | ¿Publicar una demo en internet? Dónde y cómo | El 22/12/2026 el usuario dijo que de momento no. Hace falta alojar la API, el trabajador, PostgreSQL y el frontend; algunas opciones cuestan dinero. Recomendado: una sola máquina con Docker Compose, con Online Retail precargado, y los visitantes con el rol `reader`, que no importa ni revierte. Los datos se restauran cada noche. Antes: HTTPS (`COOKIE_SECURE=true`). Y poner el email de la cuenta compartida en `SHARED_ACCOUNT_EMAIL` (D66): así solo consulta, y nadie puede cerrarla a los demás. Ver `ARCHITECTURE.md`, apartado 7. |
| 2 | ¿Qué correo recibe las peticiones de demo? | `VITE_CONTACT_EMAIL`, en `.env` (T53). Hasta que se ponga, el botón de la presentación es «Entrar». Quedará a la vista de cualquiera |
| 3 | ¿Cuáles de las mejoras que quedan se hacen? | Ocho de `IMPROVEMENTS.md`: 6, 12, 15, 19, 23, 24, 31 y 33. La 6 y la 15 están aprobadas sin hacer, la 12 está aplazada y el resto, sin decidir. Con las ideas nuevas, ordenadas en `MARKET_RESEARCH_2.md` |
| 4 | ¿Abrir el registro a cualquiera? | Está hecho y apagado (D94). Antes hacen falta condiciones de uso y política de privacidad, HTTPS y correo. La prueba de 30 días se puede repetir con otro email |

---

## 5. Cómo se trabaja en este proyecto

Las convenciones de trabajo están en [`AGENTS.md`](AGENTS.md):
- las reglas que no se saltan;
- cómo se documenta y se hacen los commits;
- los comandos, también los del frontend;
- las convenciones del código, del backend y del frontend, y el entorno local.
