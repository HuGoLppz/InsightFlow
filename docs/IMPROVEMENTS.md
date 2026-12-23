# Mejoras propuestas

**Fecha:** 22 de diciembre de 2026
**Estado:** decidida. Hechas: la 1, la 2, la 3, la 8, la 9 y la 11. Las demás, sin implementar. El usuario respondió a la decisión principal de cada mejora el 22/12/2026: 15 se harán y la 12 queda aplazada. Los números y detalles que solo aparecen en «Instrucciones» los propone el asistente y se pueden revisar.

Qué añadiría a InsightFlow para que sea más completa, y cómo hacerlo. La especificación (`InsightFlow.md`) ya está cumplida, salvo publicar la demo; esto va más allá.

## Cómo usar este documento

1. Se elige la siguiente mejora, según el orden de abajo.
2. Al empezarla, su decisión pasa a `DECISIONS.md` con su número D (el siguiente libre es D79), y aquí se anota.
3. Se implementa según sus instrucciones y las convenciones de `AGENTS.md`: los tests primero y los documentos en el mismo commit.

**Vale para todas:**
- El cálculo va en el backend, en `app/services/`; el frontend solo lo muestra.
- Un análisis nuevo acepta periodo, país y región (D67), separa las monedas (D24) y guarda su resultado (D68).
- Una ruta nueva se clasifica en `tests/api/test_isolation.py`. Una tabla nueva con `company_id` lleva la política `company_isolation`.
- Si cambia la API: `python scripts/export_openapi.py` y `npm run api:types`.
- Tamaño: **S**, un endpoint o una pantalla pequeña; **M**, API y pantalla; **L**, varias piezas o cambios en la importación.

## Resumen

| # | Mejora | Para qué | Tamaño | Depende de |
|---|---|---|---|---|
| 1 | Exportar a Excel y CSV (**hecha**, D72) | Llevarse los datos a otra herramienta | M | — |
| 2 | Ficha de cliente (**hecha**, D73) | Ver qué compra un cliente y cuándo | M | — |
| 3 | Comparar con el mismo periodo del año anterior (**hecha**, D74) | Quitar el efecto de la temporada | S | — |
| 4 | Márgenes | Saber qué deja dinero, no solo qué se vende | L | Que haya datos de coste |
| 5 | Objetivos de ventas | Saber si se va bien | M | — |
| 6 | Avisos | Enterarse sin entrar a mirar | M | Correo, si se envían |
| 7 | Informe mensual | Compartir los resultados | M | — |
| 8 | Retención por cohortes (**hecha**, D77) | Ver si los clientes vuelven | M | — |
| 9 | Clientes que se están perdiendo (**hecha**, D76) | Saber a quién recuperar | M | Mejor tras la 2 |
| 10 | Productos que se compran juntos | Ideas de packs y de colocación | M | — |
| 11 | Devoluciones y descuentos (**hecha**, D78) | Ver dónde se pierde venta | M | — |
| 12 | Previsión de ventas | Anticipar los próximos meses | L | 24 meses de historia |
| 13 | Importación automática | No subir el archivo a mano | L | — |
| 14 | Verificación en dos pasos | Proteger las cuentas | M | — |
| 15 | Registro de actividad | Saber quién hizo qué | M | — |
| 16 | Tema oscuro | Comodidad | S | — |

**Orden:** primero 1, 2, 3 y 9 (elegido por el usuario). Después, como propuesta, 8, 11, 5 y 15, y luego el resto, sin la 12.

---

## A. Uso diario

### 1. Exportar a Excel y CSV

**Hecha** el 22/12/2026 (D72, entrada 91 de `PROGRESS.md`).

**Qué:** un botón «Exportar» en las tablas de productos, categorías, países, regiones y clientes. Lleva todas las filas del filtro puesto, no solo la página visible.

**Decisión (elegida por el usuario):** exportan el propietario, los administradores y los analistas; los lectores no. La tabla de clientes incluye sus identificadores, y un archivo descargado ya no se controla.

**Instrucciones**
1. Permiso nuevo `EXPORT` en `app/services/access.py`, y su función en `frontend/src/permissions.ts`.
2. `app/services/export.py`: recibe las filas del servicio que ya las calcula y escribe CSV (UTF-8 con BOM y `;`, para que Excel lo abra bien en español) o `.xlsx`.
3. `GET …/products/export?format=csv|xlsx`, y lo mismo en las demás tablas, con los parámetros de la lista.
4. Los textos que empiezan por `=`, `+`, `-` o `@` se escriben como texto: si no, Excel los ejecuta como fórmulas.
5. Una cabecera con la empresa, el periodo, el lugar y la moneda.

**Hecho cuando:** el total del archivo coincide con el de la pantalla, un lector recibe 403 y hay un test con un producto llamado `=1+1`.

### 2. Ficha de cliente

**Hecha** el 22/12/2026 (D73, entrada 92 de `PROGRESS.md`). Sin índice nuevo: no hizo falta.

**Qué:** al pulsar un cliente de la lista se abre su página, con sus ventas netas, pedidos, última compra, segmento, evolución, productos más comprados y pedidos.

**Decisión (elegida por el usuario):** enseña toda su historia al abrirla, y se puede acotar a un periodo. El segmento es el del periodo elegido en «Clientes», y se dice cuál es.

**Instrucciones**
1. `app/services/customer_detail.py`, con las reglas de ventas netas de D1 y los pedidos contados como en `indicators.py`.
2. `GET …/customers/detail?customer=…&currency=…`. El identificador va como parámetro, porque puede contener `/`.
3. Pantalla `/empresas/<id>/clientes/ficha?cliente=…`. Reutiliza `EvolutionChart` y la tabla de productos.
4. Comprobar con Online Retail si hace falta un índice por empresa y cliente en `sales_lines`.

**Hecho cuando:** las cifras de un cliente coinciden con su fila en la lista para el mismo periodo.

### 3. Comparar con el mismo periodo del año anterior

**Hecha** el 22/12/2026 (D74, entrada 93 de `PROGRESS.md`).

**Qué:** un selector en el panel: «periodo anterior» (como ahora, D26) o «mismo periodo del año anterior».

**Decisión (elegida por el usuario):** se abre con el periodo anterior y se puede cambiar. La elección va en la dirección de la página.

**Instrucciones**
1. Parámetro `compare=previous|year` en `GET …/indicators`.
2. Las mismas fechas un año antes; el 29 de febrero pasa al 28.
3. Se mantiene la regla de D26: si los datos no cubren entero el otro periodo, no hay comparación y se dice por qué.

**Hecho cuando:** hay tests de un año bisiesto y de la historia incompleta.

### 4. Márgenes

**Qué:** coste, margen y margen en % por producto, categoría y en el panel.

**Decisión (elegida por el usuario):** el coste llega como una columna más del archivo de ventas, opcional. Así cada venta guarda el coste que tenía ese día.

**Instrucciones**
1. Campo canónico `cost_amount` (coste total de la línea, sin impuestos) en `canonical.py`, el perfil, el asistente e `IMPORT_FORMAT.md`; el asistente pregunta si el coste es por unidad o por línea.
2. Columna `cost_amount` en `sales_lines`, con su migración.
3. Margen = ventas netas − coste, solo con las líneas que lo tienen. Se enseña siempre la cobertura: «el 82 % de las ventas tiene coste».
4. Decidir el mínimo de cobertura para dar la cifra (propuesta: 50 %, como D29) y cómo cuentan las devoluciones (propuesta: devuelven también su coste).

**Hecho cuando:** sin costes la aplicación se ve igual que ahora, y con costes parciales se dice qué falta. Pasar `pytest -m dataset`.

### 5. Objetivos de ventas

**Qué:** un objetivo de ventas netas por mes, y en el panel cuánto se lleva.

**Decisión (elegida por el usuario):** uno por mes y moneda para toda la empresa. Los fijan el propietario y los administradores.

**Instrucciones**
1. Tabla `sales_targets` (`company_id`, `month`, `currency`, `amount`), única por los tres primeros.
2. `GET` y `PUT …/targets`, con el permiso `MANAGE_COMPANY` para escribir.
3. Una tarjeta en «Ajustes» para editar el año y otra en el panel con el mes en curso.
4. Comparar con el último día con ventas, no con hoy: los datos llegan por archivos. Sin filtro de lugar.

**Hecho cuando:** un mes sin objetivo no enseña nada, y no un 0 %.

### 6. Avisos

**Qué:** avisar de algo que merece atención al confirmar una carga: caída de ventas, subida de devoluciones o ningún dato nuevo en muchos días.

**Decisión (elegida por el usuario):** solo dentro de la aplicación, con umbrales fijos: ventas netas un 20 % por debajo del mes anterior, devoluciones al doble de lo habitual o 35 días sin datos. El correo se puede añadir después.

**Instrucciones**
1. `app/services/alerts.py`: el trabajador los calcula tras una confirmación, y una vez al día para el de «sin datos nuevos».
2. Tabla `alerts` (tipo, datos, fecha) y `alert_reads` (quién la ha visto).
3. Solo se comparan meses completos. Con menos de 3 meses de historia, no hay avisos.
4. Un icono con el número de avisos en la barra lateral, y cada uno enlaza con la pantalla que lo explica.

**Hecho cuando:** la misma situación no avisa dos veces, y revertir la carga retira sus avisos.

### 7. Informe mensual

**Qué:** un resumen de una o dos páginas para guardar o compartir: indicadores, evolución, mejores productos, países y clientes.

**Decisión (elegida por el usuario):** una página preparada para imprimir, que el navegador guarda como PDF. No necesita bibliotecas nuevas ni otro proceso.

**Instrucciones**
1. Pantalla `/empresas/<id>/informe?mes=2026-11` con los endpoints que ya hay.
2. Hoja de estilos `@media print`: sin barra lateral, en A4, sin cortar tablas ni gráficos.
3. Los clientes, por segmentos y sin sus identificadores: el informe se comparte.

**Hecho cuando:** una prueba de punta a punta genera el PDF con Playwright y contiene las ventas del mes.

---

## B. Entender mejor el negocio

### 8. Retención por cohortes

**Hecha** el 22/12/2026 (D77, entrada 96 de `PROGRESS.md`).

**Qué:** una tabla con los clientes agrupados por el mes de su primera compra y qué porcentaje vuelve cada mes siguiente.

**Decisión (elegida por el usuario):** por meses y según la primera compra que hay en los datos, con el mismo aviso de D37: al principio de la historia, muchos «nuevos» ya eran clientes.

**Instrucciones**
1. `app/services/cohorts.py`, partiendo de la primera compra de `new_customers.py`.
2. `GET …/cohorts?currency=…`: por cohorte, su tamaño y los clientes activos en cada mes.
3. Mapa de calor de un solo color con el número en cada celda. Los meses que aún no han terminado se marcan.
4. No enseñar porcentajes de cohortes de menos de 10 clientes.

**Hecho cuando:** el tamaño de cada cohorte coincide con los clientes nuevos de ese mes.

### 9. Clientes que se están perdiendo

**Hecha** el 22/12/2026 (D76, entrada 95 de `PROGRESS.md`). D76 concreta la regla: cuentan los días de compra, no los pedidos.

**Qué:** la lista de clientes que compraban con regularidad y han dejado de hacerlo, ordenada por lo que gastaban.

**Decisión (elegida por el usuario):** una regla que se puede explicar, sin aprendizaje automático: con 3 pedidos o más, lleva sin comprar más del doble de su intervalo habitual (la mediana de los días entre sus pedidos).

**Instrucciones**
1. `app/services/lapsing.py`. Los días se cuentan hasta el último día con ventas de la empresa, no hasta hoy.
2. `GET …/customers/lapsing?currency=…`, por páginas.
3. En «Clientes», una sección con cada cuánto compraba, cuánto lleva sin comprar y su gasto de los 12 meses anteriores.
4. Un mínimo de 30 días sin comprar, para no avisar de quien compra a diario y se va de vacaciones.

**Hecho cuando:** cada cliente de la lista enseña los números que explican por qué está.

### 10. Productos que se compran juntos

**Qué:** para un producto, con cuáles se vende más a menudo en el mismo pedido.

**Decisión (elegida por el usuario):** solo parejas que coinciden en 20 pedidos o más, ordenadas por cuánto más se dan juntas de lo esperable (*lift*).

**Instrucciones**
1. `app/services/baskets.py`: solo ventas con número de pedido. Con Online Retail hay pedidos de cientos de líneas: limitar a los productos con 20 pedidos o más antes de formar parejas.
2. `GET …/products/together?product=…&currency=…`.
3. En «Productos», una tarjeta al elegir uno: «En 1 de cada 4 pedidos con X también va Y». No decir que uno causa el otro.

**Hecho cuando:** los números de una pareja se comprueban a mano con un archivo pequeño. Medir el tiempo con Online Retail.

### 11. Devoluciones y descuentos

**Hecha** el 22/12/2026 (D78, entrada 97 de `PROGRESS.md`). Al hacerla, el usuario eligió enseñar también los productos con menos de 10 ventas, sin tasa.

**Qué:** cuánto se devuelve, se anula y se descuenta, por producto, categoría y mes.

**Decisión (elegida por el usuario):** la tasa es el importe devuelto o anulado entre el importe vendido del mismo periodo. No se empareja cada devolución con su venta (D3), así que puede pasar del 100 %, y se explica.

**Instrucciones**
1. `app/services/returns.py`, con los tipos `return`, `cancellation` y `discount`, y `discount_amount`.
2. `GET …/returns` y `GET …/returns/products`.
3. Pantalla «Devoluciones». Devoluciones y anulaciones, por separado: significan cosas distintas.
4. En la lista por producto, un mínimo de 10 ventas: con una venta y una devolución, el 100 % no dice nada.

**Hecho cuando:** ventas menos devoluciones, anulaciones y descuentos da las ventas netas del panel.

### 12. Previsión de ventas

**Qué:** una estimación de los próximos 3 meses, con su margen de error.

**Decisión (aplazada por el usuario):** no hacerla por ahora. `InsightFlow.md` §4 la deja fuera, y con menos de 24 meses no se puede separar la temporada de la tendencia: Online Retail solo tiene 12.

**Instrucciones, si se aprueba**
1. Solo con 24 meses completos o más; si no, se dice por qué no hay.
2. Empezar por la referencia simple: el mismo mes del año anterior, corregido por el crecimiento reciente. Un modelo más complejo solo entra si la mejora con datos que no ha visto.
3. Enseñar siempre un intervalo y el error medido, nunca un número suelto.

**Hecho cuando:** hay un documento de evaluación como `SEGMENTATION.md`.

---

## C. Entrada de datos

### 13. Importación automática

**Qué:** que el archivo llegue sin subirlo a mano.

**Decisión (elegida por el usuario):** una clave de acceso por empresa para enviar archivos a la API desde otro programa o un script. La carga queda pendiente de revisar: nadie se salta la confirmación.

**Instrucciones**
1. Tabla `api_keys`: nombre, SHA-256 de la clave, perfil, quién la creó, último uso y revocación. La clave se enseña una sola vez, como las invitaciones.
2. La clave solo sirve para `POST …/imports` con su perfil: no lee datos, ni confirma.
3. En «Ajustes», crear y revocar claves; solo el propietario y los administradores.
4. Un script de ejemplo que sube los archivos nuevos de una carpeta.
5. Se aplican los límites de siempre: tamaño, cola por empresa (D25) y archivo repetido.

**Hecho cuando:** una clave revocada o de otra empresa recibe 401, y con ella no se puede leer nada.

---

## D. Seguridad y comodidad

### 14. Verificación en dos pasos

**Qué:** además de la contraseña, un código de una aplicación como Google Authenticator.

**Decisión (elegida por el usuario):** opcional para cada usuario.

**Instrucciones**
1. TOTP (RFC 6238), con `pyotp` o implementado con la biblioteca estándar; justificarlo en `PROGRESS.md`.
2. El secreto se guarda cifrado con una clave de `.env`, no con un hash: hace falta para comprobar el código.
3. 10 códigos de recuperación de un solo uso, guardados con hash.
4. El login pasa a dos pasos; los fallos del código cuentan para el límite de D33. Un código usado no vale otra vez.
5. `scripts/users.py` puede desactivarla a quien pierda el móvil y los códigos.

**Hecho cuando:** hay tests de código repetido, caducado y de recuperación. La cuenta compartida (D66) no puede activarla.

### 15. Registro de actividad

**Qué:** quién importó, confirmó, revirtió, cambió un perfil, un rol o un ajuste, y cuándo.

**Decisión (elegida por el usuario):** lo ven el propietario y los administradores, y se conserva 12 meses.

**Instrucciones**
1. Tabla `activity_log`: empresa, usuario, acción, sobre qué y fecha. Sin contraseñas, tokens ni datos de clientes.
2. Se escribe en la misma transacción que la acción: si una falla, la otra tampoco queda.
3. La aplicación solo añade y lee. El trabajador borra lo de más de 12 meses.
4. Si se borra el usuario, queda «usuario eliminado» (D61 borra el registro con la empresa).
5. En «Ajustes», una lista con filtro por tipo de acción y paginación por cursor.

**Hecho cuando:** un test recorre todas las rutas que escriben y exige que cada una deje registro o diga por qué no.

### 16. Tema oscuro

**Qué:** colores oscuros para toda la aplicación.

**Decisión (elegida por el usuario):** sigue el tema del sistema, con un botón para fijarlo.

**Instrucciones**
1. Segundo juego de tokens en `src/app.css`; ningún color suelto en las pantallas.
2. Los colores de los gráficos se eligen y se comprueban aparte sobre fondo oscuro.
3. La elección se guarda en `localStorage`. El informe (7) se imprime siempre en claro.

**Hecho cuando:** los textos cumplen un contraste de 4,5:1 y hay capturas de los dos temas.

---

## Lo que no añadiría

- **Un chatbot sobre los datos:** fuera del alcance (§4), y podría dar cifras que no coincidan con las oficiales.
- **Conversión automática de monedas:** depende de un servicio externo y mezclaría importes que D24 mantiene separados.
- **Conectores con cada TPV o tienda online:** cada uno pide mantenimiento propio. La mejora 13 cubre el caso general.
- **Pagos, facturación, inventario o campañas:** son otros productos (§4).
