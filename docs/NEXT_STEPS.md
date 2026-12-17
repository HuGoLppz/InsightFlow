# Próximos pasos

Hoja para retomar el trabajo: cómo arrancar el entorno, dónde quedó todo y qué decisiones hay que tomar antes de seguir. Se reescribe al cerrar cada sesión; el historial detallado está en [`PROGRESS.md`](PROGRESS.md).

**Actualizado:** 17 de diciembre de 2026, con los segmentos de K-Means descritos.

---

## 1. Dónde quedó todo

- **Rama:** `master`. La Etapa 4 está en las entradas 36 a 38 de `PROGRESS.md`. **No hay nada subido** al repositorio remoto (sin push).
- **Terminado:** las etapas 0 a 4 y la etapa E de escalabilidad. La aplicación se usa de principio a fin:
  - elegir o crear una empresa;
  - importar un archivo, revisarlo y confirmarlo;
  - ver el panel con sus indicadores, su evolución y de qué cargas salen los datos;
  - consultar el historial de cargas y revertir una.
- **Criterio de aceptación de la Etapa 4:** cumplido. Online Retail completo, importado y confirmado desde el navegador, da en el panel las cifras que validan los tests.
- **Tests:**
  - **Backend:** 640 en verde (`pytest`, de 40 a 80 s).
  - **Aceptación con Online Retail:** 15 en verde (`pytest -m dataset`, unos 6 min).
  - **Frontend:** 81 en verde (`npm test`).
- **Base de datos de trabajo:** migrada hasta `4de2bbca2c71`, con el usuario de desarrollo y la «Empresa de demostración». Desde el 17/12/2026 tiene Online Retail completo importado y confirmado, con el perfil «Online Retail (UCI)». Revertir esa carga (en «Cargas») quita los datos.
- **En curso:** la Etapa 5. El cálculo RFM, la cobertura de los identificadores de cliente y la segmentación con K-Means en 4 grupos, descrita y evaluada, están hechos en el backend (entradas 39 a 42 de `PROGRESS.md`). Falta mostrarlo en el dashboard (5.5), que pide antes decidir la pantalla (apartado 4).

---

## 2. Arrancar el entorno

Desde la raíz del proyecto, en PowerShell y con Docker Desktop abierto:

```powershell
docker compose up -d --wait               # PostgreSQL (5432) y S3 (8333)
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt       # solo si hay dependencias nuevas (la última: boto3)
alembic upgrade head                      # solo si hay migraciones nuevas
pytest                                    # comprobar que todo sigue en verde
```

Para usar la aplicación hacen falta tres terminales:

| Terminal | Carpeta | Comando | Para qué |
|---|---|---|---|
| 1 | `backend/`, con el entorno activado | `uvicorn app.main:app --reload` | API en http://127.0.0.1:8000; documentación en `/docs`, estado en `/health` |
| 2 | `backend/`, con el entorno activado | `python -m app.worker` | Procesa las importaciones en cola, y borra en segundo plano lo revertido o descartado |
| 3 | `frontend/` | `npm run dev` (la primera vez, antes `npm install`) | La aplicación en **http://localhost:5173** |

**Si algo falla al arrancar:**
- **`docker compose` avisa de que falta `S3_SECRET_KEY`:** tu `.env` necesita las variables `S3_*` (ver `.env.example`). Ya se añadieron a tu `.env` el 17/12/2026.
- **La API responde 503:** falta el usuario de desarrollo. Ejecuta `python scripts/seed_dev.py`.
- **Los tests de S3 fallan con un error de conexión:** el contenedor `s3` no está levantado.
- **El navegador no abre `127.0.0.1:5173`:** Vite escucha en `localhost`; usa `http://localhost:5173`.
- **La aplicación dice que no puede conectar con la API:** la terminal 1 no está en marcha.
- **Una carga se queda «En cola»:** la terminal 2 no está en marcha.

**Para apagar:** `docker compose down`. Los datos se conservan; `down -v` los borraría.

---

## 3. Qué queda

### Etapa 4: dashboard con React: terminada

Las seis tareas están hechas (entradas 36 a 38 de `PROGRESS.md`). Fuera del primer corte quedó el asistente de §6.2 con vista previa del archivo y asignación de columnas a mano. Necesita antes un endpoint que lea las columnas y unas filas de muestra del archivo subido, que no existe.

### Etapa 5: RFM y Machine Learning

1. Cálculo RFM: **hecho** en el backend (D28, entrada 39 de `PROGRESS.md`). Falta su pantalla, que va con la 5.
2. Calidad de los identificadores de cliente: **hecho**, solo la cobertura (D29, entrada 40).
3. K-Means con variables escaladas: **hecho** (D30, entrada 41, `docs/SEGMENTATION.md`). 4 grupos (D31).
4. Segmentos explicados: **hecho** (entrada 42): descripción frente a todos los clientes, silueta de cada grupo y limitaciones.
5. Mostrarlos en el dashboard.


### Etapa 6: endurecimiento y demostración

1. Autenticación real, que sustituye al usuario de desarrollo (D21).
2. Pruebas de integración.
3. Revisión de la experiencia de usuario.
4. Documentación de la arquitectura.
5. Datos de demostración, capturas y una demo pública sin información privada.

### Pendientes conocidos

| Pendiente | Dónde se anotó | Cuándo encaja |
|---|---|---|
| El resumen de una carga suma los importes por tipo sin separar monedas (contradice D24 con varias monedas). El frontend no los muestra en ese caso | PROGRESS, entrada 36 | Antes de importar archivos con varias monedas: corregirlo en `pipeline.py` |
| El resumen de una carga no tiene forma fija en OpenAPI; el frontend escribe su tipo a mano | PROGRESS, entrada 36 | Al tocar el resumen: publicarlo con un esquema de Pydantic |
| Los mensajes propios de Pydantic (422) salen en inglés; el prefijo «Value error, » ya se quita en el frontend | PROGRESS, entradas 15, 16 y 36 | Etapa 6 |
| Borrar perfiles: uno ya usado no se puede borrar; ¿archivarlo? | PROGRESS, entrada 16 | Cuando haya pantalla de perfiles |
| Archivos distintos que se solapan en el tiempo, sin identificador de línea | `IMPORT_FORMAT.md` §2.6 | Cuando haya un caso real |
| CORS para desplegar frontend y API en orígenes distintos | `DECISIONS.md`, T26 | Al desplegar |
| Los permisos por rol están en la API (D19) y repetidos en `frontend/src/permissions.ts` | `DECISIONS.md`, T29; PROGRESS, entrada 38 | Si cambian los roles: publicar los permisos con la empresa en la API |
| Asistente con vista previa del archivo y asignación de columnas a mano (`InsightFlow.md` §6.2) | PROGRESS, entrada 36 | Cuando haga falta un origen sin plantilla: necesita un endpoint que lea las columnas |
| La rama `importador-multiorigen` ya está integrada en `master` | PROGRESS, «Estado actual» | Se puede borrar: `git branch -d importador-multiorigen` |

---

## 4. Decisiones abiertas

Las reglas del RFM, de la cobertura y de K-Means están cerradas en D28 a D31. Quedan, y las decide el usuario (`AGENTS.md`, apartado 1):

| # | Decisión | Comentario |
|---|---|---|
| 1 | Pantalla del RFM y de los segmentos (5.5) | Qué muestra primero: el reparto de puntuaciones, los segmentos o la lista de clientes, y si van en una pantalla o en dos. Periodo por defecto: los 12 meses que terminan en la última venta (D28). |
| 2 | Cuándo se calcula la segmentación | K-Means con Online Retail tarda unos segundos. ¿Se calcula al pedirla, con el periodo que elija el usuario, o se guarda y se recalcula al confirmar o revertir una carga? |

---

## 5. Cómo se trabaja en este proyecto

Las convenciones de trabajo están en [`AGENTS.md`](AGENTS.md):
- las reglas que no se saltan;
- cómo se documenta y se hacen los commits;
- los comandos, también los del frontend;
- las convenciones del código, del backend y del frontend, y el entorno local.
