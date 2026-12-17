# Próximos pasos

Hoja para retomar el trabajo: cómo arrancar el entorno, dónde quedó todo y qué decisiones hay que tomar antes de seguir. Se reescribe al cerrar cada sesión; el historial detallado está en [`PROGRESS.md`](PROGRESS.md).

**Actualizado:** 17 de diciembre de 2026, al terminar la etapa E.

---

## 1. Dónde quedó todo

- **Rama:** `master`, último commit `63a1686` («Etapa E11: seguridad a nivel de fila en PostgreSQL»). **No hay nada subido** al repositorio remoto (sin push).
- **Terminado:** Etapas 0 a 3 y la etapa E de escalabilidad (las 12 mejoras de la revisión).
- **Tests:**
  - **Suite habitual:** 556 en verde (`pytest`, unos 40 s).
  - **Aceptación con Online Retail:** 14 en verde (`pytest -m dataset`, unos 4 min).
- **Base de datos de trabajo:** migrada hasta `4de2bbca2c71`, con el usuario de desarrollo y la «Empresa de demostración», sin ventas.
- **Siguiente:** Etapa 4, el dashboard con React. **Todavía no hay plan ni código**: lo primero es cerrar las decisiones del apartado 4.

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

Para usar la API hacen falta dos terminales, las dos en `backend/` con el entorno activado:

| Terminal | Comando | Para qué |
|---|---|---|
| 1 | `uvicorn app.main:app --reload` | API en http://127.0.0.1:8000; documentación en `/docs`, estado en `/health` |
| 2 | `python -m app.worker` | Procesa las importaciones en cola, y borra en segundo plano lo revertido o descartado |

**Si algo falla al arrancar:**
- **`docker compose` avisa de que falta `S3_SECRET_KEY`:** tu `.env` necesita las variables `S3_*` (ver `.env.example`). Ya se añadieron a tu `.env` el 17/12/2026.
- **La API responde 503:** falta el usuario de desarrollo. Ejecuta `python scripts/seed_dev.py`.
- **Los tests de S3 fallan con un error de conexión:** el contenedor `s3` no está levantado.

**Para apagar:** `docker compose down`. Los datos se conservan; `down -v` los borraría.

---

## 3. Qué queda

### Etapa 4: dashboard con React (`InsightFlow.md` §11)

Objetivo: la primera aplicación utilizable de principio a fin. Lo que pide el plan:
1. Selección de empresa.
2. Asistente de importación.
3. Panel general.
4. Filtros y gráficos.
5. Información sobre la calidad y la procedencia de los datos.

**Desglose propuesto, pendiente de aprobar:**

| Tarea | Contenido | Usa de la API |
|---|---|---|
| 4.1 | Proyecto con Vite, conexión con la API y selección de empresa | `GET/POST /companies` |
| 4.2 | Asistente de importación: elegir o crear un perfil, subir el archivo, seguir el estado, revisar el informe y confirmar o descartar | `/profile-templates`, `/profiles`, `/imports`, `…/confirm`, `…/discard` |
| 4.3 | Historial de cargas e incidencias paginadas, y revertir | `GET …/imports`, `…/issues`, `…/revert` |
| 4.4 | Panel general: ventas netas, pedidos, unidades e importe medio, con la comparación con el periodo anterior | `GET …/indicators` |
| 4.5 | Evolución por día, semana o mes, y filtros de periodo | `GET …/indicators/evolution` |
| 4.6 | Calidad y procedencia: de qué cargas salen los datos, incidencias y por qué un indicador no está disponible | Resúmenes de carga y motivos de los indicadores |

**Criterio de aceptación de la etapa (propuesto):** importar Online Retail desde el navegador, confirmarlo y ver en el panel las mismas cifras que ya validan los tests: 9.787.012,66 de ventas netas, 19.776 pedidos, 5.318.951 unidades y 494,89 de importe medio.

### Etapa 5: RFM y Machine Learning

1. Cálculo RFM.
2. Calidad de los identificadores de cliente.
3. K-Means con variables escaladas.
4. Segmentos explicados.
5. Mostrarlos en el dashboard.

Habrá decisiones de negocio que tomar, como qué cuenta como cliente identificado o qué periodo usar.

### Etapa 6: endurecimiento y demostración

1. Autenticación real, que sustituye al usuario de desarrollo (D21).
2. Pruebas de integración.
3. Revisión de la experiencia de usuario.
4. Documentación de la arquitectura.
5. Datos de demostración, capturas y una demo pública sin información privada.

### Pendientes conocidos

| Pendiente | Dónde se anotó | Cuándo encaja |
|---|---|---|
| Los errores de validación (422) salen en inglés y con el prefijo «Value error, » | PROGRESS, entradas 15 y 16 | Etapa 4, al mostrarlos en la interfaz |
| Borrar perfiles: uno ya usado no se puede borrar; ¿archivarlo? | PROGRESS, entrada 16 | Etapa 4, en la pantalla de perfiles |
| Archivos distintos que se solapan en el tiempo, sin identificador de línea | `IMPORT_FORMAT.md` §2.6 | Cuando haya un caso real |
| La API no tiene CORS configurado | Este documento | Tarea 4.1: un proxy de Vite en desarrollo, o CORS limitado al origen del frontend |
| `docs/AGENTS.md` está vacío desde el primer commit | Este documento | Cuando quieras: podría recoger las convenciones del apartado 5 |
| La rama `importador-multiorigen` ya está integrada en `master` | PROGRESS, «Estado actual» | Se puede borrar: `git branch -d importador-multiorigen` |

---

## 4. Decisiones que necesito antes de empezar la Etapa 4

| # | Decisión | Opciones | Comentario |
|---|---|---|---|
| 1 | Lenguaje | JavaScript o TypeScript | `InsightFlow.md` §8 deja las dos abiertas. TypeScript detecta antes los errores con las respuestas de la API, y se pueden generar los tipos desde OpenAPI. |
| 2 | Librería de gráficos | Recharts, Chart.js, ECharts u otra | Para el primer corte bastan líneas y barras. |
| 3 | Estilos y componentes | CSS propio, Tailwind o una librería de componentes | Influye en el aspecto y en lo que se tarda en hacer tablas y formularios. |
| 4 | Diseño visual | Sobrio y de herramienta de trabajo, o más vistoso | Colores, tipografía y densidad de la información. |
| 5 | Pantallas del primer corte | Todo el desglose 4.1–4.6, o empezar por 4.1, 4.2 y 4.4 | Lo más corto para algo utilizable es importar y ver el panel. |
| 6 | Llamadas a la API | `fetch` directo o una librería de caché como TanStack Query | Importa para refrescar el estado de una carga mientras se procesa. |
| 7 | Formatos | Español de España (`1.234,56`, fechas `dd/mm/aaaa`) y la moneda de cada importe | Los importes nunca se suman entre monedas (D24). |
| 8 | Ubicación | `frontend/` en la raíz, como en `InsightFlow.md` §14 | Recomendado. |

---

## 5. Cómo se trabaja en este proyecto

Para cualquier persona o agente que retome el trabajo:

- **Unidades pequeñas con TDD:** primero un test que falle, después el código.
- **No se inventan reglas de negocio que cambien resultados** (`InsightFlow.md` §15.4): se pregunta y se registra en `DECISIONS.md` (D para negocio, T para técnicas).
- **Al terminar cada bloque se actualiza `PROGRESS.md`:** el estado actual y una entrada nueva al principio del historial. Al cerrar la sesión se reescribe este archivo.
- **Commits en `master` sin push,** salvo que se pida. Los mensajes van en español y describen qué cambia y por qué.
- **Los indicadores oficiales se calculan en el backend.** El frontend no recalcula ni duplica reglas (`InsightFlow.md` §12).
- **Nada privado en Git:** ni `.env`, ni contraseñas, ni datos personales reales. Solo datos públicos o sintéticos (§12 y §13).
