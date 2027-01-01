# Correo y copias de seguridad

Guía para activar las dos cosas que InsightFlow no puede configurar solo. Las decisiones están en `DECISIONS.md` (D59, D60, D65 y D71).

## Correo

Sin correo, la aplicación funciona, pero el enlace de cada invitación se entrega a mano y «He olvidado mi contraseña» no está disponible.

### Qué hay que pedir al proveedor

Sirve cualquier proveedor con SMTP: el de tu dominio, el de tu buzón o un servicio de envío. En su ayuda, busca «SMTP» y apunta estos datos:

| Dato del proveedor | Variable en `.env` | Notas |
|---|---|---|
| Servidor de salida | `SMTP_HOST` | Por ejemplo, `smtp.tu-proveedor.example` |
| Puerto | `SMTP_PORT` | 587 si no dice otra cosa |
| Seguridad | `SMTP_SECURITY` | `starttls` con el puerto 587; `ssl` con el 465 |
| Usuario | `SMTP_USER` | Casi siempre, la dirección completa |
| Contraseña | `SMTP_PASSWORD` | Si la cuenta tiene verificación en dos pasos, suele hacer falta una **contraseña de aplicación** |
| Remitente | `MAIL_FROM` | `InsightFlow <tu-direccion@tu-dominio.example>`. Debe ser una dirección que el proveedor te deje usar |

Además, `APP_URL` es la dirección de la web a la que llevan los enlaces. En este equipo, `http://localhost:5173`: esos enlaces solo se abren aquí.

### Activarlo

1. Escribe los datos en `.env`, en la raíz del proyecto. Ese archivo no se sube a Git; no pongas la contraseña en ningún otro sitio.
2. Desde `backend/`, envía un correo de prueba a tu propia dirección:

   ```powershell
   .venv\Scripts\python.exe scripts\send_test_mail.py tu-direccion@example.com
   ```

3. Si falla, el mensaje dice qué dato revisar. Si el servidor lo acepta y no llega, mira la carpeta de spam.
4. Reinicia la API para que use la configuración nueva.

Para probar sin proveedor, pon `MAIL_DIR=C:/ruta/a/una/carpeta` y deja `SMTP_HOST` vacío: cada correo se escribe en un archivo y no sale nada del equipo.

## Copia de seguridad diaria

### En Windows

Desde la raíz del proyecto:

```powershell
powershell -ExecutionPolicy Bypass -File backend\scripts\schedule_backup.ps1
```

Crea la tarea «InsightFlow - copia de seguridad», cada día a las 14:00. Con `-Hora 22:00` cambia la hora y con `-Quitar` se quita.

- Si el equipo está apagado a esa hora, la copia se hace al encenderlo. Solo se ejecuta con tu sesión de Windows iniciada.
- **Si Docker está cerrado, la copia lo abre** y espera hasta 4 minutos (D149). Si no lo consigue, ese día no hay copia y queda apuntado.
- Cada resultado se añade a `backups/registro.log`: conviene mirarlo de vez en cuando. Las líneas con `ERROR` son días sin copia.
- Se conservan 7 copias diarias y 4 semanales; las demás se borran solas. De un mismo día queda la última.

### En Linux

Con cron, por ejemplo: `0 14 * * * cd /ruta/InsightFlow/backend && .venv/bin/python scripts/backup.py crear --registro`.

### Otro disco

Una copia en el mismo disco que los datos sirve si se borra o se estropea algo en la aplicación, pero **no si falla el disco o se pierde el equipo**. Para eso, pon en `BACKUP_DIR` una carpeta de otro disco o de otra máquina. Contiene datos de clientes: que solo pueda leerla quien deba.

### Comprobar y restaurar

`python scripts/backup.py comprobar <copia>` dice si está completa. Un archivo original dañado lo repone la copia siguiente, si el de la aplicación está bien; y una copia que no se puede leer no impide usar las demás (T48). Para restaurarla en una base de datos vacía, sin tocar la actual, mira «Copias de seguridad» en `README.md`.
