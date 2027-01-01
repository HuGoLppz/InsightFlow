# Datos para la demostración: «Lindera Moda»

Una marca de ropa **inventada**, con ventas suficientes para que todas las pantallas tengan algo que enseñar. Los nombres de clientes son inventados, y los correos son de `example.com`, que no existe.

- **30 meses de ventas hasta ayer:** unas 108.000 filas en tres archivos, en euros. La semilla es fija: el mismo último día da siempre las mismas ventas.
- **Cinco puntos de venta:** Madrid, Valencia, Barcelona, la tienda online y el mayorista.
- **28 modelos, 232 productos** con sus tallas y colores, y unos 4.700 clientes.

El generador es `backend/app/services/demo_data.py`; quien la crea en la base de datos, `demo_seed.py`.

## 1. Prepararla

Con los contenedores levantados y la base de datos al día (`alembic upgrade head`), desde `backend/` y con el entorno activado:

```powershell
python scripts/seed_demo.py --cargar
```

Tarda alrededor de un minuto. Escribe los archivos en `backend/sample-data/demo/` (fuera de Git) y crea la empresa «Lindera Moda (demo)». No toca ninguna otra. Sin `--cargar`, solo escribe los archivos; con `--hasta 2026-12-27`, las ventas acaban ese día.

La contraseña del equipo es `DEV_USER_PASSWORD`, de `.env`. Si no está, el script la pide. A una cuenta que ya exista no se la cambia.

**Prepárala el mismo día o el anterior:** las ventas llegan hasta ayer. Para rehacerla, borra antes la empresa en «Ajustes → Copia y borrado». **No la cargues en un servidor público:** sus cuentas comparten contraseña.

## 2. Las personas

| Cuenta | Rol | Para enseñar |
|---|---|---|
| `propiedad@lindera.example` | Propietario | Todo |
| `administracion@lindera.example` | Administrador | Importar, perfiles y miembros |
| `analisis@lindera.example` | Analista | Los análisis y los informes |
| `tienda@lindera.example` | Lector | Solo mirar: no le sale «Importar» |

La empresa también la ve el usuario de desarrollo, como propietario.

## 3. Los archivos y sus perfiles

Cada origen exporta a su manera, así que cada uno tiene su perfil. Los tres quedan creados en la empresa; en la carpeta están además en JSON.

| Perfil | Archivo | Qué tiene de particular |
|---|---|---|
| TPV de las tiendas | `…-tpv-tiendas.csv` | CSV en cp1252 con `;`, coma decimal y un título encima. IVA incluido, promociones, coste, y devoluciones y anulaciones según el estado |
| Tienda online | `…-tienda-online.csv` | En inglés, con los datos del pedido solo en su primera fila. Cupones, envíos y cinco países. **Sin coste** |
| Facturas a mayoristas | `…-facturas-mayoristas.xlsx` | Excel sin IVA, con portes y abonos |

Las existencias (`…-existencias.csv`) no llevan perfil: se suben en «Existencias».

- **`1-historico-…`:** ya importado y confirmado.
- **`2-esta-semana-…`:** los siete últimos días, **sin importar**, para hacerlo delante del público.
- **`3-tpv-con-errores.csv`:** once filas, con cuatro errores y una repetida.

También quedan hechos los objetivos de la empresa, las tiendas y los vendedores, tres notas en los gráficos, cinco vistas guardadas y un cliente repetido ya unido (`T-0042`).

## 4. Qué enseñar, en orden

1. **Hoy:** los objetivos del mes, por qué han cambiado las ventas y la estimación.
2. **Importar los tres archivos de esta semana.** Cada uno encuentra solo su perfil. Al confirmarlos cambian el panel y los objetivos.
3. **Importar el archivo con errores:** dice qué fila falla y por qué. **Descártalo**: repite ventas que ya están.
4. **Avisos:** muchas devoluciones en el último mes completo. Es un pedido de abrigos defectuosos del cliente `M-035`. Lo calcula el trabajador, que tiene que estar en marcha.
5. **Productos → Modelos:** tallas y colores de cada uno. Comparado con el año anterior se ve lo que ya no se vende: la «Chaqueta de Punto» y la «Camiseta Edición Faro».
6. **Productos:** quien compra el cinturón (`ACC-CIN`) suele llevarse el kit de cuidado.
7. **Existencias:** agotadas la talla M de la Camiseta Básica blanca y la del Jersey Trenzado crudo; la Chaqueta de Punto, parada. Al subir `2-esta-semana-existencias.csv` ya las han repuesto.
8. **Devoluciones → Promociones:** rebajas, Black Friday y cupones. El Vestido Duna se devuelve en la web mucho más que el resto.
9. **Clientes:** `M-015` y `M-022` han dejado de comprar; `M-003` y `M-008` compran más o menos la mitad que hace un año; `M-005` y `M-011` han dejado de pedir algunos artículos.
10. **Tiendas:** Barcelona abrió hace 14 meses, y Valencia cerró por obras hace 9. Las notas lo explican en los gráficos.
11. **Ajustes → Archivos → repetidos:** el Bolso Tote está con dos códigos, dos tarjetas de cliente se teclearon de dos formas y cinco personas se registraron dos veces en la web.

**Si preguntan por el margen:** la web no trae coste, así que solo se calcula sobre unas tres cuartas partes de las ventas. La aplicación lo dice en cada cifra.
