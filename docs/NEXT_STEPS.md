# Próximos pasos

Hoja para retomar el trabajo: cómo arrancar el entorno, dónde quedó todo y qué decisiones hay que tomar antes de seguir. Se reescribe al cerrar cada sesión; el historial detallado está en [`PROGRESS.md`](PROGRESS.md).

**Actualizado:** 20 de diciembre de 2026. En curso la gestión de miembros (`InsightFlow.md` §5), en cinco tareas; hechas la 1 a la 4: las API de miembros y de invitaciones, la pantalla «Miembros» e invitar y aceptar desde la aplicación (entradas 69 a 72, D44 a D46). Antes se terminó el asistente de importación (entradas 59 a 64), productos y países (51 a 55) y clientes nuevos y recurrentes (56 a 58). De la Etapa 6 solo queda publicar la demo, que necesita decisiones del usuario.

---

## 1. Dónde quedó todo

- **Rama:** `master`. Último commit: el de la entrada 75 («Analistas que importan, tarea 1: el ajuste y los permisos en la API»). Subido a GitHub (`origin/master`) hasta la entrada 74; cada push nuevo se pide al usuario.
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
  | Analistas que importan | 75 |
- **Terminado:**
  - las etapas 0 a 5 y la etapa E de escalabilidad;
  - de la Etapa 6, todo salvo publicar la demo;
  - el análisis de productos y de países de `InsightFlow.md` §7.2 y §7.3 (añadido);
  - los clientes nuevos y recurrentes de §7.4 (añadido);
  - el asistente de importación de §6.2: leer el archivo, elegir, corregir o crear un perfil y probarlo antes de guardarlo;
  - la gestión de miembros de §5: el propietario invita con un enlace, cambia roles y quita a alguien; cualquiera sale de la empresa (D44 a D46).

  La aplicación se usa de principio a fin:
  - entrar, cambiar la contraseña y salir;
  - elegir o crear una empresa;
  - importar, revisar y confirmar un archivo, también de un origen nuevo, creando su perfil con el asistente;
  - el panel con su evolución y de dónde salen los datos;
  - «Productos» (por ventas netas o unidades, con filtro por país) y «Países», cada uno con su evolución;
  - el historial de cargas y revertir una;
  - en «Clientes», los nuevos y recurrentes, el RFM y los segmentos;
  - en «Miembros», invitar a alguien con un enlace, que esa persona acepta creando su cuenta o con la que ya tiene.
- **Tests**, todos en verde con el último commit:
  - **Backend:** 1034 (`pytest`, unos 2 min, con Ruff).
  - **Aceptación con Online Retail:** 15 (`pytest -m dataset`, unos 6 min).
  - **Frontend:** 200 (`npm test`), con lint y build sin avisos.
  - **Punta a punta:** 22 (`npm run e2e`, unos 40 s, en Chrome).
  - **Recorrido de las capturas:** `npm run demo:capturas`, unos 2 min, y rehace `docs/screenshots/`, ahora también `miembros.png`.
- **Documentos:** D44 a D46 en `DECISIONS.md`; la tabla `invitations` en `DATA_MODEL.md`; `ARCHITECTURE.md` y el README al día, con la página pública para aceptar y la captura nueva.
- **Base de datos de trabajo:** migrada hasta `31c5d39ad299` el 20/12/2026, con permiso del usuario (entrada 74). **Le falta `8b90f164643d`** (el ajuste de los analistas, entrada 75): hasta aplicarla, la API de desarrollo falla al leer las empresas. Se aplica con permiso del usuario (`alembic upgrade head`). Tiene:
  - el usuario de desarrollo (`dev@insightflow.local`);
  - la «Empresa de demostración» (`01a280d6-a74c-7564-a445-086b369fa273`), con Online Retail confirmado;
  - otra empresa, «Prueba», que no se creó en estas sesiones. No se toca sin preguntar.
- **Contraseña del usuario de desarrollo:** `DEV_USER_PASSWORD` sigue sin estar en `.env`. Si el login no la acepta, ver «Antes de nada», en el apartado 2.

### Cómo retomar en una sesión nueva

1. Lee esta hoja entera y [`AGENTS.md`](AGENTS.md); para el detalle, la entrada de `PROGRESS.md` y la decisión de `DECISIONS.md`.
2. Comprueba que el repositorio está como lo deja esta hoja: `git status` limpio y `git log -1` en el commit de la entrada 68, o en uno posterior que tenga su entrada en `PROGRESS.md`.
3. Arranca el entorno (apartado 2) y pasa `pytest` en `backend/`, y `npm test`, `npm run build` y `npm run e2e` en `frontend/` (nunca `pytest` y `npm run e2e` a la vez: el candado para al segundo). Si algo no está en verde, se arregla antes de seguir.
4. Pregunta al usuario las decisiones del apartado 4.

---

## 2. Arrancar el entorno

Ningún proceso queda en marcha entre sesiones: la API, el trabajador y Vite se arrancan cada vez.

**Antes de nada, una sola vez:** el usuario de desarrollo necesita contraseña para entrar.
1. Pon `DEV_USER_PASSWORD=` con una contraseña en `.env`, que está fuera de Git; ver `.env.example`.
2. Con el entorno activado, ejecuta `python scripts/seed_dev.py` desde `backend/`.

Si ya la tiene, el script no la cambia.

Desde la raíz del proyecto, en PowerShell y con Docker Desktop abierto:

```powershell
docker compose up -d --wait               # PostgreSQL (5432) y S3 (8333)
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt       # solo si hay dependencias nuevas (la última: argon2-cffi, ya instalada)
alembic upgrade head                      # solo si hay migraciones nuevas (la última: c526ddfa23c4, ya aplicada)
pytest                                    # comprobar que todo sigue en verde
```

Para usar la aplicación hacen falta tres terminales:

| Terminal | Carpeta | Comando | Para qué |
|---|---|---|---|
| 1 | `backend/`, con el entorno activado | `uvicorn app.main:app --reload` | API en http://127.0.0.1:8000; documentación en `/docs`, estado en `/health` |
| 2 | `backend/`, con el entorno activado | `python -m app.worker` | Procesa las importaciones en cola, y borra en segundo plano lo revertido o descartado |
| 3 | `frontend/` | `npm run dev` (la primera vez, antes `npm install`) | La aplicación en **http://localhost:5173**: entra con `dev@insightflow.local` y la contraseña de `DEV_USER_PASSWORD` |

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

`InsightFlow.md` §7.4, en tres tareas (entradas 56 a 58, D37): la API, la sección en «Clientes» y las pruebas, las capturas y los documentos. De §7.4 falta «distribución de valor y actividad de clientes». Elegir la hoja de un Excel (§6.1) llegó con la tarea 4 del asistente.

### Asistente de importación completo: terminado

`InsightFlow.md` §6.2, en seis tareas (plan en la entrada 59; decisiones D38 a D40 y T36):

1. **Hecha:** `POST …/imports/inspect` lee el archivo sin guardarlo (entrada 59).
2. **Hecha:** `POST …/imports/preview` prueba un perfil todavía sin guardar con las primeras 50 filas (entrada 60).
3. **Hecha:** el asistente empieza por el archivo y solo deja elegir los perfiles que encajan; los demás, con lo que les falta (entrada 61).
4. **Hecha:** «Corregir el perfil» en los que no encajan (D40): lectura del archivo (también la hoja de un Excel) y columnas, con las sugerencias de D39 marcadas (entrada 62).
5. **Hecha:** «Crear un perfil nuevo»: columnas, formatos, moneda, impuestos, estados y devoluciones; las reglas salen de D38, D41 y D42. Hay que probarlo con el archivo antes de guardarlo; al corregir, la prueba es opcional (entrada 63).
6. **Hecha:** pruebas de punta a punta con un tercer archivo sintético de otra estructura (`tienda_online_cases.csv`), cuyo perfil se crea desde cero; la captura `asistente.png` y los documentos (entrada 64).

Fuera del bloque: las reglas avanzadas (prefijos de documento, referencias especiales, países propios, envíos y comisiones, clave de duplicados con varios campos), una pantalla de «Perfiles» y borrar o archivar perfiles.

### Gestión de miembros: terminada

`InsightFlow.md` §5, en cinco tareas (plan en la entrada 69; decisiones D44 a D46):

1. **Hecha:** la API de miembros: `GET …/members`, `PATCH` y `DELETE …/members/{user_id}`, y `DELETE …/membership` para salir. Solo el propietario; nunca sin propietario (entrada 69).
2. **Hecha:** la API de invitaciones (D44): tabla `invitations` (migración `31c5d39ad299`); el propietario crea, lista y revoca; `POST /invitations/info`, `/register` y `/accept`, públicos, con el token en el cuerpo (entrada 70).
3. **Hecha:** la pantalla «Miembros» (entrada 71). En el menú para todos; la lista, solo para el propietario: cambiar el rol, quitar con confirmación. Salir de la empresa, cualquiera.
4. **Hecha:** invitar y revocar en «Miembros», y la página pública `/invitacion#token` para aceptar: «No tengo cuenta» o «Ya tengo cuenta» (entrada 72). El token va tras «#», así que no sale del navegador.
5. **Hecha:** `e2e/members.spec.ts` (invitar, aceptar con cuenta nueva y con la que ya hay, ver solo lo que el rol permite, el enlace usado no sirve, quitar y perder el acceso), la captura `miembros.png` y los documentos (entrada 73).

Fuera del bloque: enviar las invitaciones por correo, que el analista pueda importar y borrar cuentas.

### Analistas que importan: en curso

`InsightFlow.md` §5, en tres tareas (plan en la entrada 75; decisiones D47 a D49):

1. **Hecha:** el ajuste `analysts_can_import` de la empresa (migración `8b90f164643d`), el permiso `revert` aparte y `permissions` con cada empresa en la API (entrada 75).
2. **Siguiente:** el frontend muestra lo que permite `company.permissions` en vez de `permissions.ts` (resuelve T29): «Importar» para el analista con el ajuste, sin «Crear un perfil nuevo», «Corregir el perfil» ni «Revertir». En «Miembros», la casilla «Los analistas pueden importar», solo para el propietario.
3. Prueba de punta a punta (el propietario activa el ajuste; un analista importa el TPV con un perfil que ya existe, confirma y no ve «Revertir»; al desactivarlo, «Importar» desaparece) y documentos.

### Pendientes conocidos

| Pendiente | Dónde se anotó | Cuándo encaja |
|---|---|---|
| El resumen de una carga no tiene forma fija en OpenAPI; el frontend escribe su tipo a mano | PROGRESS, entrada 36 | Al tocar el resumen: publicarlo con un esquema de Pydantic |
| Borrar perfiles: uno ya usado no se puede borrar; ¿archivarlo? | PROGRESS, entrada 16 | Cuando haya pantalla de perfiles |
| El asistente no configura las reglas avanzadas (prefijos de documento, referencias especiales, países propios, envíos y comisiones, clave de duplicados con varios campos); siguen disponibles en las plantillas | PROGRESS, entradas 59 y 64 | Cuando un origen real las necesite |
| Archivos distintos que se solapan en el tiempo, sin identificador de línea | `IMPORT_FORMAT.md` §2.6 | Cuando haya un caso real |
| CORS para desplegar frontend y API en orígenes distintos | `DECISIONS.md`, T26 | Al desplegar |
| Los permisos por rol están en la API (D19) y repetidos en `frontend/src/permissions.ts` | `DECISIONS.md`, T29; PROGRESS, entrada 38 | En la tarea 2 de «Analistas que importan»: la API ya los publica con cada empresa (entrada 75) |
| La segmentación se calcula en cada petición (unos 4 s con Online Retail) y la lista de clientes la repite | PROGRESS, entrada 43; D32 | Si se vuelve lenta: compartir el cálculo entre las dos peticiones o guardarlo |
| Contraseñas sin requisitos (riesgo aceptado) y sin «He olvidado mi contraseña» | `DECISIONS.md`, D33 | Antes de un uso real, y antes de una demo pública: longitud mínima; recuperación por correo si hay registro |
| Las pruebas de punta a punta no corren en integración continua; faltan recorridos como cambiar la contraseña, descartar una carga o los roles sin permiso para importar | PROGRESS, entrada 45 | Cuando haya integración continua, o al tocar esos recorridos |
| Un test del panel («muestra la variación con signo…») falló una vez con la máquina muy cargada. Causa probable: el gráfico se carga aparte y pasaba del segundo de espera; ahora se esperan 3 s | PROGRESS, entradas 47 y 53 | Si vuelve a fallar: buscar otra causa |
| Productos y países se calculan desde las líneas, no desde los totales precalculados (hasta 1,3 s con Online Retail) | PROGRESS, entradas 51 y 52 | Si se vuelven lentos con más datos: totales precalculados por producto y por país |
| Enviar las invitaciones por correo; hoy el propietario entrega el enlace (D44) | PROGRESS, entrada 70 | Cuando haya servidor de correo, a la vez que «He olvidado mi contraseña» |
| Distribución del valor y de la actividad de los clientes (`InsightFlow.md` §7.4) | Respuesta «qué falta», 17/12/2026 | Cuando el usuario lo pida. Elegir la hoja de un Excel (§6.1): hecho en la tarea 4 del asistente (entrada 62) |
| Nuevos y recurrentes busca la primera venta de cada cliente en toda la historia en cada petición (0,25 s con Online Retail) | PROGRESS, entrada 56; `ARCHITECTURE.md` | Si se vuelve lento: guardar la primera venta de cada cliente al confirmar |

---

## 4. Decisiones abiertas

Lo que queda de la Etapa 6 lo decide el usuario (`AGENTS.md`, apartado 1):

| # | Decisión | Comentario |
|---|---|---|
| 1 | ¿Publicar una demo en internet? Dónde y cómo | Hace falta alojar la API, el trabajador, PostgreSQL y el frontend; algunas opciones cuestan dinero. Recomendado: una sola máquina con Docker Compose, con Online Retail precargado, y los visitantes con el rol `reader`, que no importa ni revierte. Los datos se restauran cada noche. Antes: HTTPS (`COOKIE_SECURE=true`) y una contraseña mínima (D33). Además, con una cuenta compartida, cualquier visitante puede cambiar su contraseña y dejar fuera a los demás: hay que impedirlo para esa cuenta o restaurarla cada poco. Ver `ARCHITECTURE.md`, apartado 7. |

---

## 5. Cómo se trabaja en este proyecto

Las convenciones de trabajo están en [`AGENTS.md`](AGENTS.md):
- las reglas que no se saltan;
- cómo se documenta y se hacen los commits;
- los comandos, también los del frontend;
- las convenciones del código, del backend y del frontend, y el entorno local.
