# InsightFlow

Aplicación de análisis de ventas y clientes para varias empresas. Cada empresa importa sus propios archivos de ventas, que se transforman a un **modelo de datos canónico** común. Así, los mismos análisis sirven para archivos de origen distintos.

> Distintos archivos de origen, un mismo modelo interno de datos y los mismos criterios de análisis.

## Estado

| Etapa | Estado |
|---|---|
| 0. Comprender los datos y cerrar el contrato | Terminada |
| 1. Prototipo de importación en Python | En curso: pipeline y pruebas sobre Online Retail |
| 2–6. Base de datos, API, dashboard, RFM y ML, demo | Pendientes |

## Documentación

- [`docs/InsightFlow.md`](docs/InsightFlow.md): visión del producto, alcance y plan por etapas.
- [`docs/IMPORT_FORMAT.md`](docs/IMPORT_FORMAT.md): modelo canónico, reglas de importación y perfil de Online Retail.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): registro de decisiones.
- [`docs/inspection/online_retail.md`](docs/inspection/online_retail.md): informe generado sobre el dataset Online Retail.

## Puesta en marcha (Windows, PowerShell)

Requisitos: Python 3.14 (la versión con la que se ha probado) y Git.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Si PowerShell bloquea `Activate.ps1`, ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Para trabajar con el dataset real, descárgalo siguiendo [`backend/sample-data/README.md`](backend/sample-data/README.md).

## Pruebas

Desde `backend/`, con el entorno activado:

```powershell
pytest              # pruebas rápidas (menos de un segundo)
pytest -m dataset   # aceptación sobre el Excel completo (unos 30 s; necesita el archivo descargado)
```

## Scripts

Desde `backend/`, con el entorno activado:

```powershell
# Inspección exploratoria: regenera docs/inspection/online_retail.md
python scripts/inspect_online_retail.py

# Importación: muestra el informe de calidad de la carga
python scripts/run_import.py                                            # Excel completo
python scripts/run_import.py sample-data/examples/online_retail_cases.csv
python scripts/run_import.py --report informe.md --export-csv sample-data/processed/lineas.csv
```

El CSV exportado contiene identificadores de cliente y Git lo ignora: no lo subas al repositorio.

## Estructura

```text
backend/
├── app/services/imports/   # pipeline de importación
│   ├── parsing.py          #   interpretación de valores (texto, números, fechas)
│   ├── canonical.py        #   modelo canónico y tipos de línea
│   ├── profile.py          #   perfil de importación (Pydantic)
│   ├── classification.py   #   reglas de clasificación
│   ├── pipeline.py         #   archivo -> líneas canónicas + incidencias
│   ├── report.py           #   informe legible
│   └── profiles/           #   perfiles concretos (Online Retail)
├── scripts/                # inspección e importación desde la terminal
├── sample-data/            # ejemplos versionados; datos reales fuera de Git
└── tests/
docs/                       # producto, formato de importación y decisiones
```
