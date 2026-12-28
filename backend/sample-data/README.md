# Datos de prueba

## `examples/`

Archivos pequeños e **inventados**, versionados en Git. Son los casos de prueba de los tests.

- `online_retail_cases.csv`: los 16 casos de `docs/IMPORT_FORMAT.md` §5, con la forma de Online Retail y un cliente ficticio (`12345`).
- `tpv_tienda_cases.csv`: exportación ficticia del TPV de una tienda (`docs/IMPORT_FORMAT.md` §4). Está en codificación **cp1252**, con `;` como separador y una fila de título: no lo guardes desde un editor que lo convierta a UTF-8, o los tests fallarán (y deben fallar).
- `tienda_online_cases.csv`: pedidos de una tienda online ficticia, con columnas en inglés, fechas ISO, moneda, estado, categoría y región en columnas y devoluciones en negativo. No tiene perfil incluido: las pruebas de punta a punta (`frontend/e2e/wizard.spec.ts`) se lo crean con el asistente y comprueban sus cifras, calculadas a mano. También sale en la captura `docs/screenshots/asistente.png`.
- `tienda_costes_cases.csv`: ventas de una tienda ficticia con el coste de cada unidad (D79): uno vacío, uno que no es un número, un regalo, un vale y dos devoluciones, una de ellas con el coste ya en negativo. También trae tienda, canal y vendedor (D80), con la misma tienda escrita de tres formas y ventas sin tienda. Su perfil, solo para los tests, es `backend/tests/fixtures/tienda_costes_profile.json`.
- `tienda_impuestos_cases.csv`: ventas de una tienda ficticia con proveedor, marca, forma de pago, tipo de impuesto y correo del cliente (D101 y D105 a D107). Hay ventas sin cada dato, un correo mal escrito y un cliente con dos correos. Los correos son inventados, de `example.com`. Su perfil, solo para los tests, es `backend/tests/fixtures/tienda_impuestos_profile.json`.

## `demo/` (fuera de Git)

Las ventas inventadas de «Lindera Moda», para una demostración. Las escribe `python scripts/seed_demo.py`, con sus perfiles; qué hay en cada archivo está en [`docs/DEMO.md`](../../docs/DEMO.md).

## `raw/` (fuera de Git)

Archivos reales descargados. **No se suben al repositorio**: `.gitignore` excluye toda la carpeta.

### Online Retail (UCI)

- Origen: <https://archive.ics.uci.edu/dataset/352/online+retail>
- Cita: Chen, D. (2015). *Online Retail* [Conjunto de datos]. UCI Machine Learning Repository. <https://doi.org/10.24432/C5BW33>
- Licencia: CC BY 4.0. Se puede usar y mostrar (capturas, demostración) citando la fuente.
- Descarga: <https://archive.ics.uci.edu/static/public/352/online+retail.zip>
- Archivo esperado: `raw/Online Retail.xlsx` (dentro del zip)
- SHA-256: `43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d`

Para comprobar que tienes el mismo archivo, en PowerShell:

```powershell
Get-FileHash "sample-data\raw\Online Retail.xlsx" -Algorithm SHA256
```

Los tests de aceptación (`pytest -m dataset`) comprueban también esta huella.
