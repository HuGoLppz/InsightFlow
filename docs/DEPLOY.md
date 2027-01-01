# Publicar InsightFlow en internet

Todo en un servidor, con Docker Compose y HTTPS automático (T59). Sirve cualquier Linux con Docker, de procesador x86 o ARM y con 4 GB de memoria o más.

## 1. Dónde, sin pagar

**La opción recomendada es una máquina «Always Free» de Oracle Cloud** (Ampere A1, ARM). InsightFlow necesita la web, la API, un trabajador que no se pare nunca, una base de datos y sitio para los archivos, y es la única de las miradas que admite todo eso.

| Opción | Sirve | Por qué |
|---|---|---|
| [Oracle Cloud Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm) | **Sí** | Una máquina completa, también en Europa |
| [Render, gratis](https://render.com/docs/free) | No | La web se duerme a los 15 minutos, la base de datos caduca a los 30 días y no hay trabajadores |
| [Google Cloud e2-micro](https://docs.cloud.google.com/free) | No | Poca memoria y solo en Estados Unidos: mal sitio para datos de clientes europeos |

**Lo que hay que saber antes:**

- **El tamaño gratuito ha cambiado.** Varias publicaciones de 2026 dicen que ha bajado de 4 procesadores y 24 GB a 2 y 12 GB. Compruébalo en la página de Oracle al crear la cuenta. Con 2 y 12 GB sobra.
- **Piden una tarjeta** para comprobar la identidad. No pases la cuenta a «Pay As You Go» sin querer.
- **Pueden reclamar una máquina casi parada** durante 7 días. Para clientes que pagan, un servidor europeo de pago, de unos pocos euros al mes, es más seguro. Esta guía sirve igual.
- **A veces no quedan máquinas libres** en una región. La región principal no se puede cambiar después: elige una europea, como Madrid, París o Fráncfort.

## 2. Crear el servidor

1. Crea la cuenta y, en «Compute › Instances», una instancia con la imagen **Ubuntu 24.04** y la forma **VM.Standard.A1.Flex**, marcada como «Always Free-eligible». Guarda la clave SSH.
2. Reserva su dirección IP pública, para que no cambie.
3. En la red de la instancia («Security List»), abre la entrada a los puertos **80** y **443** (TCP). El 22 ya está abierto. No abras ninguno más.
4. Entra por SSH (`ssh ubuntu@LA-IP`) y abre también los puertos en la propia máquina:
   ```sh
   sudo iptables -I INPUT 5 -p tcp -m multiport --dports 80,443 -j ACCEPT
   sudo netfilter-persistent save
   ```
5. Instala Docker con [su guía para Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Después, para usarlo sin `sudo`: `sudo usermod -aG docker $USER`, y vuelve a entrar.

## 3. Un nombre para la web

El HTTPS necesita un nombre que apunte a la IP del servidor.

- **Gratis:** un subdominio de [DuckDNS](https://www.duckdns.org), como `mi-negocio.duckdns.org`.
- **Para clientes,** mejor un dominio propio: cuesta unos euros al año, y el correo lo necesita para no acabar en spam.

## 4. Ponerlo en marcha

Lleva el proyecto al servidor, con `git clone` o copiando la carpeta, **sin tu `.env`**. Dentro:

```sh
cp .env.produccion.example .env.produccion
chmod 600 .env.produccion
nano .env.produccion
```

Rellena al menos `SITE_ADDRESS`, `POSTGRES_PASSWORD`, `TWO_FACTOR_KEY` y `CONNECTIONS_KEY`; el archivo dice cómo hacer cada una. Después:

```sh
docker compose -f compose.produccion.yml --env-file .env.produccion up -d --build
docker compose -f compose.produccion.yml --env-file .env.produccion ps
```

La primera vez tarda varios minutos. Cuando `api` esté «healthy», abre `https://TU-NOMBRE`.

**Guarda `.env.produccion` en un sitio seguro, fuera del servidor.** Sin esas claves, una copia de seguridad no basta para recuperar la verificación en dos pasos ni las tiendas conectadas.

### La primera cuenta

El registro está cerrado. Crea la tuya; la contraseña se pide sin enseñarla:

```sh
docker compose -f compose.produccion.yml --env-file .env.produccion exec api python scripts/users.py crear TU-CORREO --nombre "Tu nombre"
```

Entra con ella, crea la empresa e invita desde «Miembros».

## 5. El correo

Sin correo no salen invitaciones, informes, avisos ni «He olvidado mi contraseña». Pon los datos de tu proveedor en `SMTP_*` y `MAIL_FROM`, y repite la orden `up -d`. Oracle bloquea el puerto 25: usa el 587, que es el que viene puesto. Qué pedir al proveedor: [`MAIL_AND_BACKUPS.md`](MAIL_AND_BACKUPS.md).

- `ERRORS_TO`: a quién se escribe si la aplicación falla.
- `VITE_CONTACT_EMAIL`: el correo de «Ayuda» y de la presentación. **Queda a la vista de cualquiera.**

## 6. Antes de meter datos de clientes

- [ ] **Textos legales revisados** por quien sepa de leyes (`/privacidad` y `/condiciones` son un borrador), y los `VITE_LEGAL_*` rellenos. Al cambiarlos hay que repetir `up -d --build`.
- [ ] **Contrato de encargo de tratamiento** con el alojamiento y con el proveedor de correo.
- [ ] **Una copia de seguridad restaurada de prueba,** no solo hecha.
- [ ] **Las copias, también en otro sitio** (apartado 7).
- [ ] **Verificación en dos pasos** en tu cuenta.
- [ ] `SIGNUP_ENABLED=true` solo después de lo anterior, si quieres que cualquiera se registre.

## 7. El día a día

Para no repetirlo: `alias ifl='docker compose -f compose.produccion.yml --env-file .env.produccion'`

| Qué | Cómo |
|---|---|
| Actualizar | `git pull` y `ifl up -d --build`. Las migraciones se aplican solas |
| Ver qué pasa | `ifl logs -f --tail 100 api trabajador` |
| Comprobar que responde | `curl https://TU-NOMBRE/api/health` |
| Ver las copias | `ifl exec copias python scripts/backup.py listar` |
| Hacer una copia ahora | `ifl exec copias python scripts/backup.py crear`. Hazla antes de actualizar |

**Las copias** se hacen cada día y se conservan 7 diarias y 4 semanales, pero **en el mismo servidor**. Si se pierde, se pierden. Tráelas a tu equipo de vez en cuando; contienen datos de clientes:

```sh
ifl cp copias:/datos/copias ./copias-del-servidor
```

**Nunca uses `down -v`:** la `-v` borra la base de datos y las copias.
