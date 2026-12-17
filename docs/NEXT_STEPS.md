# Próximos pasos

Hoja para retomar el trabajo: cómo arrancar el entorno, dónde quedó todo y qué decisiones hay que tomar antes de seguir. Se reescribe al cerrar cada sesión; el historial detallado está en [`PROGRESS.md`](PROGRESS.md).

**Actualizado:** 17 de diciembre de 2026, al terminar el diseño de la aplicación y la tarea 4.4.

---

## 1. Dónde quedó todo

- **Rama:** `master`. Las tareas 4.1 y 4.2 están en la entrada 36 de `PROGRESS.md`; el diseño y la 4.4, en la 37. **No hay nada subido** al repositorio remoto (sin push).
- **Terminado:**
  - Etapas 0 a 3 y la etapa E de escalabilidad;
  - de la Etapa 4: el proyecto `frontend/` con su sistema visual (T27) y sus direcciones (T28), la selección de empresa, el asistente de importación y el panel general.
- **Criterio de aceptación de la etapa:** cumplido. Online Retail completo, importado y confirmado desde el navegador, da en el panel las cifras que validan los tests.
- **Tests:**
  - **Backend:** 573 en verde (`pytest`, unos 35 s).
  - **Aceptación con Online Retail:** 14 en verde (`pytest -m dataset`, unos 4 min).
  - **Frontend:** 61 en verde (`npm test`).
- **Base de datos de trabajo:** migrada hasta `4de2bbca2c71`, con el usuario de desarrollo y la «Empresa de demostración», sin ventas. Para ver el panel con datos, importa Online Retail desde la aplicación (unos 50 s).
- **Siguiente:** tareas 4.3, 4.5 y 4.6 (apartado 3). La 4.5 necesita antes elegir la librería de gráficos (apartado 4).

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

### Etapa 4: dashboard con React (`InsightFlow.md` §11)

| Tarea | Contenido | Usa de la API | Estado |
|---|---|---|---|
| 4.1 | Proyecto con Vite, conexión con la API y selección de empresa | `GET/POST /companies` | Terminada, con diseño |
| 4.2 | Asistente de importación con las plantillas incluidas | `/profile-templates`, `/profiles`, `/imports`, `…/confirm`, `…/discard` | Terminada, con diseño |
| 4.3 | Historial de cargas e incidencias paginadas, y revertir | `GET …/imports`, `…/issues`, `…/revert` | Pendiente |
| 4.4 | Panel general: ventas netas, pedidos, unidades e importe medio, con la comparación con el periodo anterior | `GET …/indicators`, `…/indicators/coverage` | Terminada (D26, D27) |
| 4.5 | Evolución por día, semana o mes, debajo de las tarjetas del panel y con su mismo periodo | `GET …/indicators/evolution` | Pendiente |
| 4.6 | Calidad y procedencia: de qué cargas salen los datos, incidencias y por qué un indicador no está disponible | Resúmenes de carga y motivos de los indicadores | Pendiente |

**Recomendado a continuación: la 4.3** (historial de cargas y revertir). No necesita ninguna decisión nueva, usa endpoints que ya existen y completa el ciclo de una carga en la interfaz. Cada sección nueva lleva su ruta en `App.tsx` y su enlace en la barra lateral (`AGENTS.md` §4b).

**Criterio de aceptación de la etapa:** cumplido el 17/12/2026 (entrada 37). Online Retail importado y confirmado desde el navegador da en el panel 9.787.012,66 GBP de ventas netas, 19.776 pedidos, 5.318.951 unidades y 494,89 GBP de importe medio.

**Fuera del primer corte de la 4.2:** el asistente de §6.2 con vista previa del archivo y asignación de columnas a mano. Necesita antes un endpoint que lea las columnas y unas filas de muestra del archivo subido, que no existe.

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
| El resumen de una carga suma los importes por tipo sin separar monedas (contradice D24 con varias monedas). El frontend no los muestra en ese caso | PROGRESS, entrada 36 | Antes de importar archivos con varias monedas: corregirlo en `pipeline.py` |
| El resumen de una carga no tiene forma fija en OpenAPI; el frontend escribe su tipo a mano | PROGRESS, entrada 36 | Al tocar el resumen: publicarlo con un esquema de Pydantic |
| Los mensajes propios de Pydantic (422) salen en inglés; el prefijo «Value error, » ya se quita en el frontend | PROGRESS, entradas 15, 16 y 36 | Etapa 4 o 6 |
| Borrar perfiles: uno ya usado no se puede borrar; ¿archivarlo? | PROGRESS, entrada 16 | Cuando haya pantalla de perfiles |
| Archivos distintos que se solapan en el tiempo, sin identificador de línea | `IMPORT_FORMAT.md` §2.6 | Cuando haya un caso real |
| CORS para desplegar frontend y API en orígenes distintos | `DECISIONS.md`, T26 | Al desplegar |
| La rama `importador-multiorigen` ya está integrada en `master` | PROGRESS, «Estado actual» | Se puede borrar: `git branch -d importador-multiorigen` |

---

## 4. Decisiones abiertas

| # | Decisión | Opciones | Comentario |
|---|---|---|---|
| 1 | Librería de gráficos | Recharts (recomendada), Chart.js, ECharts, o SVG propio | Hace falta en la 4.5. Tiene que usar los tokens de `app.css` (acento azul, tintas de texto) y ofrecer la tabla con los mismos datos. |
| 2 | Granularidad por defecto de la evolución | Día, semana o mes según la duración del periodo, o la elige el usuario | Hace falta en la 4.5. |

Ya cerradas: estilos y aspecto (T27), navegación con React Router (T28), variación (D26) y periodo del panel (D27). Las demás de la Etapa 4 están en T24 a T26.

---

## 5. Cómo se trabaja en este proyecto

Las convenciones de trabajo están en [`AGENTS.md`](AGENTS.md):
- las reglas que no se saltan;
- cómo se documenta y se hacen los commits;
- los comandos, también los del frontend;
- las convenciones del código, del backend y del frontend, y el entorno local.
