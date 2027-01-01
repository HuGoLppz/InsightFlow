# La API, el trabajador, las migraciones y las copias: la misma imagen con distinta orden.
# Se construye desde la raíz: docker build -f docker/produccion/api.Dockerfile .
# Funciona en procesadores x86 y ARM.
FROM python:3.14-slim

# pg_dump tiene que ser de la versión de PostgreSQL (18) o posterior: del repositorio oficial.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates postgresql-common \
 && /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y \
 && apt-get install -y --no-install-recommends postgresql-client-18 \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/insightflow/backend

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/alembic.ini ./
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/scripts ./scripts

# Sin permisos de administrador. Las dos carpetas son volúmenes y heredan este propietario.
RUN useradd --system --uid 10001 insightflow \
 && mkdir -p /datos/archivos /datos/copias \
 && chown -R insightflow /datos
USER insightflow

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
