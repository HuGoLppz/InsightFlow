# InsightFlow

Aplicación de análisis de ventas y clientes para varias empresas. Cada empresa importa sus propios archivos de ventas, que se transforman a un **modelo de datos canónico** común. Así, los mismos análisis sirven para archivos de origen distintos.

> Distintos archivos de origen, un mismo modelo interno de datos y los mismos criterios de análisis.

## Estado

| Etapa | Estado |
|---|---|
| 0. Comprender los datos y cerrar el contrato | Terminada |
| 1. Prototipo de importación en Python | Terminada: dos orígenes muy distintos (Online Retail y un TPV ficticio) con el mismo motor |
| 2–6. Base de datos, API, dashboard, RFM y ML, demo | Pendientes |

## Documentación

- [`docs/InsightFlow.md`](docs/InsightFlow.md): visión del producto, alcance y plan por etapas.
- [`docs/IMPORT_FORMAT.md`](docs/IMPORT_FORMAT.md): modelo canónico, reglas de importación y perfiles de Online Retail y del TPV de ejemplo.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): registro de decisiones.
- [`docs/PROGRESS.md`](docs/PROGRESS.md): registro de avances, con el estado actual y la bitácora de cada bloque de trabajo.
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
backend/
├── app/services/imports/   # pipeline de importación
│   ├── parsing.py          #   interpretación de valores (texto, números, fechas, horas)
│   ├── canonical.py        #   modelo canónico, tipos de línea y estados
│   ├── profile.py          #   perfil de importación (Pydantic) y carga desde JSON
│   ├── classification.py   #   reglas de clasificación
│   ├── countries.py        #   catálogo común de países ISO 3166
│   ├── pipeline.py         #   archivo -> líneas canónicas + incidencias
│   ├── report.py           #   informe legible
│   └── profiles/           #   perfiles incluidos en JSON (Online Retail, TPV de ejemplo)
├── scripts/                # inspección e importación desde la terminal
├── sample-data/            # ejemplos versionados; datos reales fuera de Git
└── tests/
docs/                       # producto, formato de importación y decisiones
```
