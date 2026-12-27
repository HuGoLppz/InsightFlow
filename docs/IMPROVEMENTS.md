# Mejoras propuestas

**Fecha:** 22 de diciembre de 2026. El apartado E, del 27 de diciembre
**Estado:** hechas las 49. Las 28 primeras, el 27/12/2026 (entrada 107 de `PROGRESS.md`); las 21 del apartado F, también el 27/12/2026 (D99 a D119). Los números y detalles que solo aparecen en «Instrucciones» los propuso el asistente: lo que se hizo de verdad está en la decisión D de cada una.

Qué añadiría a InsightFlow para que sea más completa, y cómo hacerlo. La especificación (`InsightFlow.md`) ya está cumplida, salvo publicar la demo; esto va más allá.

## Cómo usar este documento

1. Se elige la siguiente mejora, según el orden de abajo.
2. Al empezarla, su decisión pasa a `DECISIONS.md` con su número D (el siguiente libre es D120), y aquí se anota.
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
| 4 | Márgenes (**hecha**, D79) | Saber qué deja dinero, no solo qué se vende | L | Que haya datos de coste |
| 5 | Objetivos de ventas (**hecha**, D89) | Saber si se va bien | M | — |
| 6 | Avisos (**hecha**, D111) | Enterarse sin entrar a mirar | M | Correo, si se envían |
| 7 | Informe mensual (**hecha**, D90) | Compartir los resultados | M | — |
| 8 | Retención por cohortes (**hecha**, D77) | Ver si los clientes vuelven | M | — |
| 9 | Clientes que se están perdiendo (**hecha**, D76) | Saber a quién recuperar | M | Mejor tras la 2 |
| 10 | Productos que se compran juntos (**hecha**, D84) | Ideas de packs y de colocación | M | — |
| 11 | Devoluciones y descuentos (**hecha**, D78) | Ver dónde se pierde venta | M | — |
| 12 | Previsión de ventas (**hecha**, D112) | Anticipar los próximos meses | L | 24 meses de historia |
| 13 | Importación automática (**hecha**, D93) | No subir el archivo a mano | L | — |
| 14 | Verificación en dos pasos (**hecha**, D95) | Proteger las cuentas | M | — |
| 15 | Registro de actividad (**hecha**, D116) | Saber quién hizo qué | M | — |
| 16 | Tema oscuro (**hecha**, T51; sin el botón para fijarlo) | Comodidad | S | — |
| 17 | Tienda, canal y vendedor (**hecha**, D80) | Comparar tiendas, y la web con el mostrador | L | Que el archivo lo traiga |
| 18 | Días y horas de venta (**hecha**, D81) | Decidir horarios y turnos | M | Que el archivo traiga la hora |
| 19 | Resumen de varias empresas (**hecha**, D110) | Que una gestoría vea todos sus clientes juntos | M | — |
| 20 | Plantillas para programas conocidos (**hecha**, D97) | Importar a la primera | M | Archivos de muestra |
| 21 | Empresa de ejemplo y primeros pasos (**hecha**, D92) | Entender la aplicación sin tener un archivo a mano | S | — |
| 22 | Registro abierto con periodo de prueba (**hecha**, D94) | Que alguien empiece sin pedir la cuenta | L | Publicar la aplicación; revisar D33 |
| 23 | Notas en los gráficos (**hecha**, D104) | Recordar por qué subió o bajó un día | S | — |
| 24 | Otros idiomas (**hecha**, D119) | Usarla fuera de España | L | — |
| 25 | Informe por correo (**hecha**, D90) | Recibirlo sin entrar | M | La 7 y el correo |
| 26 | Buscador (**hecha**, D87) | Encontrar un cliente, un producto o un pedido | S | — |
| 27 | Cuadrar con tu programa (**hecha**, D91) | Fiarse de las cifras | M | — |
| 28 | Productos que se están parando (**hecha**, D83) | Ver qué ha dejado de venderse | M | — |
| 29 | Productos A, B y C (**hecha**, D82) | Saber qué productos sostienen el negocio | S | — |
| 30 | Valor de un cliente con el tiempo (**hecha**, D85) | Saber cuánto vale conseguir uno | M | — |
| 31 | Vistas guardadas (**hecha**, D103) | No repetir los mismos filtros | S | — |
| 32 | Más periodos y comparación libre (**hecha**, D86) | Este mes, el pasado, o una campaña con otra | S | — |
| 33 | Unir clientes o productos repetidos (**hecha**, D118) | Que el mismo no salga dos veces | L | — |
| 34 | Llevarse todos los datos (**hecha**, D96) | Poder irse sin perder nada | M | — |
| 35 | Ordenar las tablas por cualquier columna (**hecha**, T55) | Mirarlas como cada uno quiera | S | — |
| 36 | Ayuda y contacto (**hecha**, D98) | Resolver dudas sin salir | S | — |

**Orden:** ya no queda ninguna por hacer. Las mejoras 37 a 49 están en el apartado F.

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

**Hecha** el 27/12/2026 (D79, entrada 107 de `PROGRESS.md`).

**Qué:** coste, margen y margen en % por producto, categoría y en el panel.

**Decisión (elegida por el usuario):** el coste llega como una columna más del archivo de ventas, opcional. Así cada venta guarda el coste que tenía ese día.

**Instrucciones**
1. Campo canónico `cost_amount` (coste total de la línea, sin impuestos) en `canonical.py`, el perfil, el asistente e `IMPORT_FORMAT.md`; el asistente pregunta si el coste es por unidad o por línea.
2. Columna `cost_amount` en `sales_lines`, con su migración.
3. Margen = ventas netas − coste, solo con las líneas que lo tienen. Se enseña siempre la cobertura: «el 82 % de las ventas tiene coste».
4. Decidir el mínimo de cobertura para dar la cifra (propuesta: 50 %, como D29) y cómo cuentan las devoluciones (propuesta: devuelven también su coste).

**Hecho cuando:** sin costes la aplicación se ve igual que ahora, y con costes parciales se dice qué falta. Pasar `pytest -m dataset`.

### 5. Objetivos de ventas

**Hecha** el 27/12/2026 (D89, entrada 107 de `PROGRESS.md`).

**Qué:** un objetivo de ventas netas por mes, y en el panel cuánto se lleva.

**Decisión (elegida por el usuario):** uno por mes y moneda para toda la empresa. Los fijan el propietario y los administradores.

**Instrucciones**
1. Tabla `sales_targets` (`company_id`, `month`, `currency`, `amount`), única por los tres primeros.
2. `GET` y `PUT …/targets`, con el permiso `MANAGE_COMPANY` para escribir.
3. Una tarjeta en «Ajustes» para editar el año y otra en el panel con el mes en curso.
4. Comparar con el último día con ventas, no con hoy: los datos llegan por archivos. Sin filtro de lugar.

**Hecho cuando:** un mes sin objetivo no enseña nada, y no un 0 %.

### 6. Avisos

**Hecha** el 27/12/2026 (D111).

**Qué:** avisar de algo que merece atención al confirmar una carga: caída de ventas, subida de devoluciones o ningún dato nuevo en muchos días.

**Decisión (elegida por el usuario):** solo dentro de la aplicación, con umbrales fijos: ventas netas un 20 % por debajo del mes anterior, devoluciones al doble de lo habitual o 35 días sin datos. El correo se puede añadir después.

**Instrucciones**
1. `app/services/alerts.py`: el trabajador los calcula tras una confirmación, y una vez al día para el de «sin datos nuevos».
2. Tabla `alerts` (tipo, datos, fecha) y `alert_reads` (quién la ha visto).
3. Solo se comparan meses completos. Con menos de 3 meses de historia, no hay avisos.
4. Un icono con el número de avisos en la barra lateral, y cada uno enlaza con la pantalla que lo explica.

**Hecho cuando:** la misma situación no avisa dos veces, y revertir la carga retira sus avisos.

### 7. Informe mensual

**Hecha** el 27/12/2026 (D90, entrada 107 de `PROGRESS.md`).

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

**Hecha** el 27/12/2026 (D84, entrada 107 de `PROGRESS.md`).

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

**Hecha** el 27/12/2026 (D112).

**Qué:** una estimación de los próximos 3 meses, con su margen de error.

**Decisión (elegida por el usuario el 27/12/2026):** hacerla, con 24 meses completos o más. Antes estaba aplazada.

**Instrucciones**
1. Solo con 24 meses completos o más; si no, se dice por qué no hay.
2. Empezar por la referencia simple: el mismo mes del año anterior, corregido por el crecimiento reciente. Un modelo más complejo solo entra si la mejora con datos que no ha visto.
3. Enseñar siempre un intervalo y el error medido, nunca un número suelto.

**Hecho cuando:** hay un documento de evaluación como `SEGMENTATION.md`: [`FORECASTING.md`](FORECASTING.md).

---

## C. Entrada de datos

### 13. Importación automática

**Hecha** el 27/12/2026 (D93, entrada 107 de `PROGRESS.md`).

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

**Hecha** el 27/12/2026 (D95, entrada 107 de `PROGRESS.md`).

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

**Hecha** el 27/12/2026 (D116).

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

**Hecha** el 24/12/2026 (T51, entrada 101 de `PROGRESS.md`), siguiendo al sistema. Falta el botón para fijarlo: ese día el usuario eligió hacerla sin él.

**Qué:** colores oscuros para toda la aplicación.

**Decisión (elegida por el usuario):** sigue el tema del sistema, con un botón para fijarlo.

**Instrucciones**
1. Segundo juego de tokens en `src/app.css`; ningún color suelto en las pantallas.
2. Los colores de los gráficos se eligen y se comprueban aparte sobre fondo oscuro.
3. La elección se guarda en `localStorage`. El informe (7) se imprime siempre en claro.

**Hecho cuando:** los textos cumplen un contraste de 4,5:1 y hay capturas de los dos temas.

---

## E. Para que la usen más clases de usuario

**Propuestas del 27/12/2026, sin decidir.** Las 25 a 36 salen de comparar InsightFlow con aplicaciones parecidas y leer a sus usuarios: ver [`MARKET_RESEARCH.md`](MARKET_RESEARCH.md). Al elegir una, primero se resuelve su decisión principal y se le da su número D. Hay más ideas, sin número todavía y ordenadas por importancia, en [`MARKET_RESEARCH_2.md`](MARKET_RESEARCH_2.md); la siguiente que se elija será la 37.

### 17. Tienda, canal y vendedor

**Hecha** el 27/12/2026 (D80, entrada 107 de `PROGRESS.md`).

**Para quién:** cadenas con varias tiendas, negocios que venden en la web y en el mostrador, y equipos comerciales.

**Qué:** tres datos opcionales más en cada venta. Con ellos se filtra cualquier análisis, como ya se hace con el país, y se comparan entre sí.

**Decisión que estaba pendiente (resuelta en D80):** qué pasa si una empresa sube un archivo con tienda y otro sin ella.

**Dónde toca:** el modelo canónico y los perfiles, los totales precalculados, el filtro de lugar (D67) y una pantalla para compararlos.

### 18. Días y horas de venta

**Hecha** el 27/12/2026 (D81, entrada 107 de `PROGRESS.md`).

**Para quién:** tiendas físicas y hostelería.

**Qué:** una tabla de color con las ventas por día de la semana y hora, en la zona horaria de la empresa.

**Decisión que estaba pendiente (resuelta en D81):** qué se muestra si el archivo solo trae la fecha. Propongo dejar solo los días de la semana y decir por qué.

### 19. Resumen de varias empresas

**Hecha** el 27/12/2026 (D110).

**Para quién:** gestorías, consultores y dueños de varios negocios.

**Qué:** en «Elige una empresa», las ventas del mes de cada una, su variación y la fecha de su última carga. Nunca un total entre empresas, y cada moneda aparte (D24).

**Decisión (D110):** lo ve cualquier miembro de cada empresa.

### 20. Plantillas para programas conocidos

**Hecha** el 27/12/2026 (D97, entrada 107 de `PROGRESS.md`).

**Para quién:** quien no quiere asignar columnas la primera vez.

**Qué:** perfiles ya hechos para lo que exportan los programas más usados, como Shopify, WooCommerce o PrestaShop. No son conectores: se sigue subiendo el archivo.

**Decisión que estaba pendiente (resuelta en D97):** con cuáles se empieza. Hace falta un archivo de muestra de cada uno, sin datos reales de clientes.

### 21. Empresa de ejemplo y primeros pasos

**Hecha** el 27/12/2026 (D92, entrada 107 de `PROGRESS.md`).

**Para quién:** quien acaba de entrar y todavía no tiene su archivo.

**Qué:** un botón que crea una empresa con ventas inventadas, marcada como ejemplo y fácil de borrar, y una lista de tres pasos hasta el primer panel propio.

**Decisión que estaba pendiente (resuelta en D92):** si se borra sola al confirmar el primer archivo propio o la borra quien la creó.

### 22. Registro abierto con periodo de prueba

**Hecha** el 27/12/2026 (D94, entrada 107 de `PROGRESS.md`).

**Para quién:** quien llega a la página de presentación y quiere probarla sin escribir a nadie.

**Qué:** crear la cuenta con el correo verificado y probarla durante un tiempo.

**Decisión que estaba pendiente (resuelta en D94):** cambia D33, que lo descartó para que nadie se abra una cuenta y suba archivos en una demo pública. Necesita la aplicación publicada, límites por cuenta, y condiciones y privacidad revisadas por alguien que sepa.

### 23. Notas en los gráficos

**Hecha** el 27/12/2026 (D104).

**Para quién:** cualquiera que mire la evolución meses después.

**Qué:** un texto corto en un día o un periodo («obras en la calle», «campaña de enero»), que se ve en los gráficos.

**Decisión (D104):** las escriben el propietario, los administradores y los analistas.

### 24. Otros idiomas

**Hecha** el 27/12/2026 (D119).

**Para quién:** negocios de fuera de España.

**Qué:** la aplicación en inglés y francés, y el formato de números y fechas de cada idioma. El texto español es la clave y las traducciones van aparte (`I18N.md`).

**Decisión (D119):** lo elige cada persona.

### 25. Informe por correo

**Hecha** el 27/12/2026 (D90, entrada 107 de `PROGRESS.md`).

**Qué:** el informe mensual (7), enviado cada semana o cada mes a quien se elija. **Decisión que estaba pendiente (resuelta en D90):** si puede recibirlo alguien que no es miembro de la empresa.

### 26. Buscador

**Hecha** el 27/12/2026 (D87, entrada 107 de `PROGRESS.md`).

**Qué:** un campo, siempre a mano, que encuentra un cliente, un producto o un número de pedido y abre su página. Hoy hay que recorrer las listas. **Decisión que estaba pendiente (resuelta en D87):** si el pedido tiene página propia; no la tiene.

### 27. Cuadrar con tu programa

**Hecha** el 27/12/2026 (D91, entrada 107 de `PROGRESS.md`).

**Qué:** se escribe el total que da el programa de la tienda para un periodo, y se ve la diferencia con las ventas netas repartida por motivos: devoluciones, impuestos, envíos, filas con error y cargas sin confirmar. **Decisión que estaba pendiente (resuelta en D91):** qué partidas se enseñan y qué se dice cuando queda algo sin explicar.

### 28. Productos que se están parando

**Hecha** el 27/12/2026 (D83, entrada 107 de `PROGRESS.md`).

**Qué:** lo mismo que los clientes que se pierden (D76), con productos: los que se vendían con regularidad y llevan mucho sin venderse. No dice cuánto género queda, porque el archivo no lo trae. **Decisión que estaba pendiente (resuelta en D83):** la regla y sus mínimos.

### 29. Productos A, B y C

**Hecha** el 27/12/2026 (D82, entrada 107 de `PROGRESS.md`).

**Qué:** qué productos reúnen el 80 % de las ventas netas, cuáles el 15 % siguiente y cuáles el resto. **Decisión que estaba pendiente (resuelta en D82):** los cortes. Propongo los habituales, 80 y 95 %.

### 30. Valor de un cliente con el tiempo

**Hecha** el 27/12/2026 (D85, entrada 107 de `PROGRESS.md`).

**Qué:** cuánto ha gastado de media un cliente 3, 6 y 12 meses después de su primera compra, por mes de llegada. Amplía la retención (D77). **Decisión que estaba pendiente (resuelta en D85):** si cuentan solo los grupos con los meses completos, como en D77.

### 31. Vistas guardadas

**Hecha** el 27/12/2026 (D103).

**Qué:** guardar con un nombre una pantalla con sus filtros («Francia, últimos 3 meses»). **Decisión (D103):** de cada persona, que puede compartirlas.

### 32. Más periodos y comparación libre

**Hecha** el 27/12/2026 (D86, entrada 107 de `PROGRESS.md`).

**Qué:** atajos para este mes, el mes pasado y este año, y comparar con dos fechas cualesquiera. **Decisión que estaba pendiente (resuelta en D86):** cómo se avisa si los dos periodos no duran lo mismo.

### 33. Unir clientes o productos repetidos

**Hecha** el 27/12/2026 (D118).

**Qué:** decir que dos códigos son el mismo, sin tocar los datos originales y pudiendo deshacerlo. **Decisión (D118):** sugiere parecidos y decide una persona. Los totales precalculados no cambian.

### 34. Llevarse todos los datos

**Hecha** el 27/12/2026 (D96, entrada 107 de `PROGRESS.md`).

**Qué:** el propietario descarga las ventas normalizadas, los perfiles y los archivos originales de su empresa. **Decisión que estaba pendiente (resuelta en D96):** cuánto tiempo se guarda la descarga preparada.

### 35. Ordenar las tablas por cualquier columna

**Hecha** el 27/12/2026 (T55, entrada 107 de `PROGRESS.md`).

**Qué:** pulsar la cabecera de una columna para ordenar. Hoy, «Productos» ordena por ventas o unidades, y «Clientes», por cuatro criterios. **Decisión que estaba pendiente (resuelta en T55):** ninguna. El orden lo da la API, porque las listas van por páginas.

### 36. Ayuda y contacto

**Hecha** el 27/12/2026 (D98, entrada 107 de `PROGRESS.md`).

**Qué:** una página con las dudas frecuentes y cómo escribir a quien lleva la aplicación. **Decisión que estaba pendiente (resuelta en D98):** a qué dirección; puede ser la de la presentación (T53).

---

**Orden:** las veinte que se propusieron primero están hechas. El resto (6, 15, 19, 23, 24, 31 y 33), cuando alguien lo pida. La 12 sigue aplazada.

---

## F. Las 21 de la segunda investigación

**El 27/12/2026 el usuario pidió hacer las 21 funciones** del glosario de [`MARKET_RESEARCH_2.md`](MARKET_RESEARCH_2.md) y respondió a sus dudas antes de empezar. Lo que eligió está aquí; el detalle de cada una está en `DECISIONS.md`. Con esto cambia el §4 de `InsightFlow.md` en tres puntos: existencias, previsión y consultas desde un asistente de IA.

**Las 21 están hechas** (27/12/2026).

| Mejora | Función | Decisión | Lo que eligió el usuario |
|---|---|---|---|
| 37 | Informes a medida (**hecha**) | D99 | Cada informe es de quien lo crea, que puede compartirlo con la empresa |
| 38 | De la primera a la segunda compra (**hecha**) | D100 | La segunda es la primera compra en un día distinto. Porcentaje que vuelve a 30, 60, 90 y 365 días, solo con clientes que ya han tenido ese tiempo y en grupos de 10 o más |
| 39 | Resumen de impuestos para la gestoría (**hecha**) | D101 | El tipo se guarda desde ahora, si lo trae el archivo o lo dice el perfil. Lo ya importado sale como «Sin tipo». Nunca se deduce |
| 40 | Existencias (**hecha**) | D102 | Archivo aparte: producto, cantidad y, si lo hay, coste. Cada archivo sustituye al anterior como foto actual. Parado: hay existencias y lleva 90 días sin venderse. Cobertura: con el ritmo de venta de los últimos 90 días |
| 31 | Vistas guardadas (**hecha**) | D103 | De cada persona, con opción de compartirlas con la empresa |
| 23 | Notas en los gráficos (**hecha**) | D104 | Las ven todos; las escriben el propietario, los administradores y los analistas |
| 41 | Proveedor y marca (**hecha**) | D105 | Lo que falta va aparte («Sin proveedor», «Sin marca»); nunca se reparte |
| 42 | Forma de pago (**hecha**) | D106 | Igual («Sin forma de pago»). Un pedido pagado de varias formas no se divide: cada línea lleva la que diga el archivo |
| 43 | Listas para el programa de correo (**hecha**) | D107 | Se importa una columna de correo, que es un dato personal nuevo |
| 44 | Por qué han cambiado las ventas (**hecha**) | D108 | El cambio se reparte entre número de pedidos e importe medio y suma exactamente la diferencia. Después, qué productos, tiendas y países la explican |
| 45 | Preguntar desde un asistente de IA (**hecha**) | D109 | Solo lectura, apagado de serie, con una clave que crea el propietario. Cifras agrupadas; los clientes, solo si se activa un segundo interruptor. Las cifras las calcula InsightFlow |
| 19 | Resumen de varias empresas (**hecha**) | D110 | Cada persona ve todas las empresas a las que pertenece, sin sumar unas con otras |
| 6 | Avisos (**hecha**) | D111 | Lo ya elegido el 22/12/2026 |
| 12 | Previsión de ventas (**hecha**) | D112 | 3 meses, solo con 24 meses completos, a partir del mismo mes del año anterior y siempre con su margen de error |
| 46 | Descargas programadas (**hecha**) | D113 | Solo miembros, cada semana o cada mes. Dejan de enviarse a quien sale de la empresa |
| 47 | Semana y año de la empresa (**hecha**) | D114 | Los cambia un administrador en «Ajustes». Afectan a los gráficos semanales y a los atajos de año, no a los datos |
| 48 | Comparación con otras tiendas (**hecha**) | D115 | Solo entre empresas que acepten participar, anónima, por sector y con 10 empresas o más |
| 15 | Registro de actividad (**hecha**) | D116 | Lo ya elegido el 22/12/2026 |
| 49 | Instalable en el móvil (**hecha**) | D117 | Se instala como icono. Sin conexión no enseña cifras, para no dejarlas guardadas en el teléfono |
| 33 | Unir clientes o productos repetidos (**hecha**) | D118 | La aplicación sugiere y decide una persona; también a mano. Lo hacen el propietario y los administradores, y se puede deshacer |
| 24 | Otros idiomas (**hecha**) | D119 | Inglés y francés. Lo elige cada persona; la primera vez, el del navegador |

---

## Lo que no añadiría

- **Un chatbot dentro de la aplicación:** podría dar cifras que no coincidan con las oficiales. Lo que hay es distinto: un asistente de fuera consulta las cifras que calcula InsightFlow (D109).
- **Conversión automática de monedas:** depende de un servicio externo y mezclaría importes que D24 mantiene separados.
- **Conectores con cada TPV o tienda online:** cada uno pide mantenimiento propio. La mejora 13 cubre el caso general.
- **Pagos, facturación, campañas o inventario al día:** son otros productos (§4). Las existencias son una foto por archivo (D102), no un inventario.
