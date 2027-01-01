# Importación automática

Para que el archivo de ventas llegue a InsightFlow sin subirlo a mano. La carga queda **pendiente de revisar** hasta que alguien la confirma en «Cargas», salvo que su perfil tenga marcado «Confirmar solas» y no haya nada raro en ella (D138).

Con WooCommerce o Shopify no hace falta nada de esto: se conectan en **Ajustes → Tienda de internet** (D141).

## 1. Crear la clave

En **Ajustes → Subida automática** (propietario o administrador): un nombre, el perfil con el que se leerán los archivos y «Crear la clave». Se enseña **una sola vez**, junto con la dirección de subida.

- **Para las existencias,** elige «Existencias» en «Qué sube». No lleva perfil: usa las columnas del último archivo que subiste a mano (D140). Su dirección de subida es otra.
- La clave solo sirve para subir archivos con ese perfil. No permite ver datos, confirmar ni borrar nada.
- Vale mientras quien la creó sea propietario o administrador de la empresa. Si deja de serlo o borra su cuenta, hay que crear otra.
- Si la pierdes o sospechas que la tiene otra persona, pulsa «Revocar» y crea otra.
- Con la prueba terminada no se puede subir.

## 2. El script

`backend/scripts/upload_folder.py` solo necesita Python 3.9 o posterior. Cópialo al equipo que tiene los archivos.

```
python upload_folder.py CARPETA --url DIRECCIÓN-DE-SUBIDA
```

La clave va en la variable de entorno `INSIGHTFLOW_API_KEY`, nunca en la orden. La dirección tiene que ser `https://` (`http://` solo vale en el propio equipo).

Envía cada `.csv` y `.xlsx` una sola vez: apunta los enviados en `.insightflow_enviados.json`, dentro de la carpeta. Un archivo cambiado hace menos de un minuto espera a la próxima vez.

## 3. Programarlo a diario

### Windows

1. Guarda la clave solo para tu usuario, en PowerShell (así no queda en el historial):
   ```powershell
   $clave = Read-Host "Pega la clave" -AsSecureString
   [Environment]::SetEnvironmentVariable("INSIGHTFLOW_API_KEY", (New-Object Net.NetworkCredential("", $clave)).Password, "User")
   ```
2. Crea la tarea, cambiando las rutas, la dirección y la hora:
   ```powershell
   schtasks /Create /TN "InsightFlow subida" /SC DAILY /ST 22:00 /TR "pythonw C:\InsightFlow\upload_folder.py C:\Ventas --url https://ejemplo.com/api/companies/ID/imports"
   ```

La tarea corre con tu sesión iniciada. Para ver los mensajes, ejecuta la orden a mano con `python` en lugar de `pythonw`.

### Linux

1. Guarda la clave en un archivo que solo tú puedas leer:
   ```sh
   umask 077
   read -rs -p "Pega la clave: " K && printf 'INSIGHTFLOW_API_KEY=%s\n' "$K" > ~/.insightflow.env; unset K
   ```
2. `crontab -e` y añade una línea (cada día a las 22:00):
   ```
   0 22 * * * set -a; . "$HOME/.insightflow.env"; python3 "$HOME/upload_folder.py" /ruta/ventas --url https://ejemplo.com/api/companies/ID/imports >> "$HOME/insightflow.log" 2>&1
   ```

## 4. Qué dice el script

| Mensaje | Qué pasa |
|---|---|
| enviado | Está en «Cargas», pendiente de revisar. |
| ya estaba importado | La empresa ya tenía ese archivo: no se repite. |
| no se ha enviado | Demasiadas cargas en cola, archivo demasiado grande, formato no válido o sin conexión. Se reintenta la próxima vez. |
| La clave no es válida | Está revocada o mal copiada. No se envía nada. |

Sin el script, cualquier programa puede hacerlo: un `POST` a la dirección de subida, con la cabecera `Authorization: Bearer <clave>` y el archivo en el campo `file` de un formulario multipart.
