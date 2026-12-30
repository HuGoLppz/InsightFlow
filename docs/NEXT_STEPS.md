# Próximos pasos

Hoja para retomar el trabajo: cómo arrancar el entorno, dónde quedó todo y qué decisiones hay que tomar antes de seguir. Se reescribe al cerrar cada sesión; el historial detallado está en [`PROGRESS.md`](PROGRESS.md).

**Actualizado:** 30 de diciembre de 2026. **Terminado:** el rediseño de [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md), en la rama `rediseno` (entradas 118 a 124). Falta unirla a `master` y subirla, cuando el usuario lo pida.

**Del rediseño, por decidir** (la crítica de diseño se quedó en 27 de 40; el encargo pedía 32):
- **Importar solo las líneas nuevas** de un archivo que repite días. Hoy se cuentan dos veces o se prepara otro archivo a mano (D69). Es lo que más pesa.
- **El informe del mes** compara con el mes anterior y «Hoy» con el año anterior: el mismo mes puede subir en uno y bajar en el otro.
- **El periodo de los grupos de clientes:** con el mes en curso dicen poco (D135 solo lo avisa).
- **Nombres de clientes,** porque la lista solo enseña códigos.
- **El ritmo del objetivo de cada tienda,** como el de la empresa (D127).
- **Varios archivos a la vez** al importar.
- **El correo de contacto** (`VITE_CONTACT_EMAIL`): sin él, «Ayuda» no lleva a nadie.
- **Las capturas del README y los dos PDFs,** con el aspecto nuevo.

Antes de eso, el 28/12/2026: están hechas la comparación en listas e informes y lo que deja de comprar cada cliente (D120 y D121), y los objetivos por tienda y vendedor, los descuentos con motivo y las tallas y colores (D122 a D124): cinco de la tercera investigación. **Antes de usarlo:** `alembic upgrade head` (dos migraciones nuevas) y reiniciar la API y el trabajador. Antes se hicieron las 21 mejoras de la segunda investigación (`IMPROVEMENTS.md`, apartado F; D99 a D119), y con ellas las 49 de la lista. Lo que queda es sobre todo trabajo de una persona: activar, probar con servicios de verdad y decidir (apartados 3 y 4).

---

## 1. Dónde quedó todo

- **Rama:** `rediseno` mientras dure el rediseño; lo demás, en `master`. Cada push se pide al usuario. Qué está subido y con qué pruebas, en la última entrada de [`PROGRESS.md`](PROGRESS.md), que tiene el historial completo.
- **Terminado:** las etapas 0 a 5 y la de escalabilidad; de la Etapa 6, todo salvo publicar la demo; y las 49 mejoras de [`IMPROVEMENTS.md`](IMPROVEMENTS.md). Qué hace la aplicación, en el README.
- **Base de datos de trabajo:** al día (`f1b6c8d2a745`) desde el 28/12/2026. Si hay migraciones nuevas: antes de usar la aplicación, copia de seguridad y `alembic upgrade head` (`alembic current` dice por dónde va). Hay una copia diaria a las 14:00 en `backups/` (D71). Las dos empresas tienen el ajuste de los analistas desactivado. Tiene:
  - el usuario de desarrollo (`dev@insightflow.local`), propietario de todas las empresas, y las cuatro cuentas de la demostración. Se creó de nuevo el 24/12/2026, tras borrar los anteriores (entrada 102);
  - la «Empresa de demostración» (`01a280d6-a74c-7564-a445-086b369fa273`), con Online Retail confirmado;
  - otra empresa, «Prueba», que no se creó en estas sesiones. No se toca sin preguntar.
- **Datos para una demostración:** «Lindera Moda», inventada. Se crea con `python scripts/seed_demo.py --cargar`; guía en [`DEMO.md`](DEMO.md). Cargada en la base de trabajo el 28/12/2026, con ventas hasta el 27; la contraseña de sus cuentas está en `credenciales-demo.txt`, que Git ignora.
- **Contraseña del usuario de desarrollo:** `DEV_USER_PASSWORD` sigue sin estar en `.env`. Si el login no la acepta, ver «Antes de nada», en el apartado 2.

### Cómo retomar en una sesión nueva

1. Lee esta hoja entera y [`AGENTS.md`](AGENTS.md); para el detalle, la entrada de `PROGRESS.md` y la decisión de `DECISIONS.md`.
2. Comprueba que el repositorio está como lo deja `PROGRESS.md`: `git status` limpio y `git log -1` en el de la última entrada, o en uno posterior que tenga la suya.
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
pip install -r requirements-dev.txt       # solo si hay dependencias nuevas
alembic upgrade head                      # solo si hay migraciones nuevas; antes, python scripts/backup.py crear
pytest                                    # comprobar que todo sigue en verde
```

Para usar la aplicación hacen falta tres terminales:

| Terminal | Carpeta | Comando | Para qué |
|---|---|---|---|
| 1 | `backend/`, con el entorno activado | `uvicorn app.main:app --reload` | API en http://127.0.0.1:8000; documentación en `/docs`, estado en `/health` |
| 2 | `backend/`, con el entorno activado | `python -m app.worker` | Procesa las importaciones en cola, borra lo revertido o descartado, calcula los avisos y envía los correos programados |
| 3 | `frontend/` | `npm run dev` (la primera vez, antes `npm install`) | La aplicación en **http://localhost:5173**: entra con `dev@insightflow.local` y la contraseña de `DEV_USER_PASSWORD` |

**Lo que viene apagado.** Se activa añadiendo líneas a `.env` (la explicación, en `.env.example`) y reiniciando la API, el trabajador y Vite:

| Línea | Qué activa |
|---|---|
| `TWO_FACTOR_KEY=` | La verificación en dos pasos (D95). La clave se genera con la orden que da `.env.example`; hay que guardar una copia fuera del equipo |
| `VITE_CONTACT_EMAIL=` | El botón de pedir una demo y el correo de contacto de la ayuda (T53, D98). Queda a la vista de cualquiera |
| `SMTP_HOST`, `MAIL_FROM` y las demás del correo | El informe por correo (D90), las descargas programadas (D113), las invitaciones y recuperar la contraseña (`MAIL_AND_BACKUPS.md`) |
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

### Para activar (lo hace una persona)

| Qué | Cómo |
|---|---|
| Correo, registro abierto, verificación en dos pasos y correo de contacto | Las líneas de `.env` del apartado 2 |
| Asistente de IA (D109) | En «Ajustes», el propietario crea una clave; los pasos, en `AI_ASSISTANT.md` |
| Comparación con otras tiendas (D115) | En «Ajustes», el propietario elige el sector. No da cifras hasta que participen 10 empresas del mismo sector y moneda |
| Existencias (D102) | Subir un archivo en «Existencias» |
| Impuestos, proveedor, marca, forma de pago y correo del cliente | Añadir esas columnas al perfil (el tipo de impuesto, también fijo). Solo vale para lo que se importe después: lo anterior sale como «Sin…»; para tenerlo, revertir la carga y volver a subirla |
| Semana y año de la empresa (D114) | En «Ajustes» |

### Pruebas que faltan, con cosas de verdad

| Pendiente | Detalle |
|---|---|
| Un asistente de IA real | No se ha probado con Claude ni con ChatGPT. ChatGPT en la web no se puede conectar todavía: pide OAuth |
| Móvil de verdad y Safari | Instalar el icono, la página «Sin conexión» y el diseño: solo se ha probado en Chrome, simulando tamaños |
| Correo real | Solo se ha probado escribiendo en archivos y con un SMTP simulado: informe, descargas programadas, invitaciones y contraseñas |
| Listas en Mailchimp y Klaviyo | Las columnas salen de su ayuda; no se ha importado ninguna |
| Traducciones | Que las revise alguien que hable bien inglés y francés |
| Plantillas de Shopify, WooCommerce y PrestaShop | Hechas con su documentación; falta un archivo real de cada una. También el cupón de Shopify y WooCommerce (D123) |
| Previsión | Solo se ha evaluado con datos sintéticos (`FORECASTING.md`): no hay 24 meses reales |

### Antes de usarlo con datos de clientes reales

- **Textos legales:** condiciones de uso y política de privacidad. El correo del cliente (D107) es un dato personal nuevo: hay que decir para qué se guarda, con qué permiso se le escribe y cómo se borra. Lo mismo con lo que sale hacia la empresa de un asistente de IA (D109) y con la comparación anónima (D115). Lo tiene que revisar alguien que sepa.
- Revisar si alguna carga hecha con coma decimal y sin separador de miles en el perfil tiene importes o unidades divididos entre 1.000 (entrada 98).

### Lo que falta de verdad

| Pendiente | Dónde se anotó | Cuándo encaja |
|---|---|---|
| Publicar una demo (Etapa 6) | Apartado 4 | Cuando el usuario quiera |
| Conectar ChatGPT en la web (haría falta OAuth) | D109 | Si se quiere |
| Copias de seguridad en otro disco | D71 | Cuando haya otro disco, o al desplegar |
| Los límites de intentos de login y de peticiones de un asistente están en la memoria de cada proceso; el de login necesita `--forwarded-allow-ips` detrás de un proxy | T40, D109 | Al desplegar |
| `sw.js` sin caché larga y con la raíz como ámbito | D117 | Al desplegar |
| CORS, si frontend y API van en orígenes distintos | T26 | Al desplegar |

---

## 4. Decisiones abiertas

| # | Decisión | Comentario |
|---|---|---|
| 1 | ¿Publicar una demo en internet? Dónde y cómo | El 22/12/2026 el usuario dijo que de momento no. Hace falta alojar la API, el trabajador, PostgreSQL y el frontend; algunas opciones cuestan dinero. Recomendado: una sola máquina con Docker Compose, con Online Retail precargado, y los visitantes con el rol `reader`. Antes: HTTPS (`COOKIE_SECURE=true`) y la cuenta compartida en `SHARED_ACCOUNT_EMAIL` (D66). Ver `ARCHITECTURE.md`, apartado 7 |
| 2 | ¿Qué correo recibe las peticiones de demo? | `VITE_CONTACT_EMAIL`, en `.env` (T53). Hasta que se ponga, el botón de la presentación es «Entrar». Quedará a la vista de cualquiera |
| 3 | ¿Abrir el registro a cualquiera? | Está hecho y apagado (D94). Antes hacen falta condiciones de uso y política de privacidad, HTTPS y correo. La prueba de 30 días se puede repetir con otro email |
| 4 | ¿Se revisan los detalles «del asistente, revisables» de D99 a D119? | Son las reglas que no eligió el usuario |
| 5 | ¿Qué se añade ahora? | De las 13 propuestas de [`MARKET_RESEARCH_3.md`](MARKET_RESEARCH_3.md) están hechas de la 3 a la 7 (D120 a D124). La siguiente recomendada: confirmar solas las cargas sin errores, que cambia D93 |
| 6 | ¿Se alarga la empresa de ejemplo de 14 a 16 meses? | Con 14, «Clientes que compran menos» no enseña a nadie en ella: necesita 15. Cambia sus cifras y las capturas |

---

## 5. Cómo se trabaja en este proyecto

Las convenciones de trabajo están en [`AGENTS.md`](AGENTS.md):
- las reglas que no se saltan;
- cómo se documenta y se hacen los commits;
- los comandos, también los del frontend;
- las convenciones del código, del backend y del frontend, y el entorno local.
