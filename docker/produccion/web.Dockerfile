# La web ya compilada y Caddy, que la sirve con HTTPS y pasa /api a la API.
# Se construye desde la raíz: docker build -f docker/produccion/web.Dockerfile .
FROM node:24-alpine AS web
WORKDIR /srv/insightflow/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
# Quedan escritas en la página, a la vista de cualquiera: nunca un secreto.
ARG VITE_CONTACT_EMAIL= VITE_LEGAL_NAME= VITE_LEGAL_ID= VITE_LEGAL_ADDRESS= VITE_LEGAL_HOSTING=
ENV VITE_CONTACT_EMAIL=$VITE_CONTACT_EMAIL VITE_LEGAL_NAME=$VITE_LEGAL_NAME VITE_LEGAL_ID=$VITE_LEGAL_ID \
    VITE_LEGAL_ADDRESS=$VITE_LEGAL_ADDRESS VITE_LEGAL_HOSTING=$VITE_LEGAL_HOSTING
# Sin comprobar los tipos: también miran las pruebas, que aquí no están. Se comprueban antes de publicar.
RUN npx vite build

FROM caddy:2-alpine
COPY docker/produccion/Caddyfile /etc/caddy/Caddyfile
COPY --from=web /srv/insightflow/frontend/dist /srv/web
