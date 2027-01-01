# Registro de avances

Bitácora del proyecto: qué se ha hecho, cómo se ha comprobado, qué problemas aparecieron y qué queda pendiente. Complementa a los otros documentos:

- `docs/InsightFlow.md`: qué se quiere construir y en qué orden.
- `docs/IMPORT_FORMAT.md`: las reglas vigentes de importación.
- `docs/DECISIONS.md`: por qué se decidió cada regla.
- **Este archivo:** cómo ha avanzado el trabajo.
- `docs/NEXT_STEPS.md`: para retomar el trabajo en la siguiente sesión.
- `docs/AGENTS.md`: las convenciones de trabajo.

**Cómo se mantiene:**
- Al terminar cada bloque de trabajo se actualiza «Estado actual» y se añade una entrada al principio del «Historial», la más reciente primero.
- Las entradas no se reescriben después. Si algo cambia, se explica en una entrada nueva.

---

## Estado actual

**Actualizado:** 1 de enero de 2027

| Etapa (`InsightFlow.md` §11) | Estado |
|---|---|
| 0. Comprender los datos y cerrar el contrato | Terminada |
| 1. Prototipo de importación en Python | Terminada: hito de §17 cumplido |
| 2. Persistencia y multiempresa | Terminada |
| 3. API de importación y consulta | Terminada |
| E. Escalabilidad (añadida) | Terminada: las 12 mejoras de la revisión (entradas 21 a 32) |
| 4. Dashboard con React | Terminada: las tareas 4.1 a 4.6, con el diseño de la aplicación (entradas 36 a 38) |
| 5. RFM y Machine Learning | Terminada: cálculo RFM, cobertura de los identificadores, K-Means con 4 grupos descritos y la pantalla «Clientes» (entradas 39 a 43) |
| 6. Endurecimiento y demostración | En curso: login (entrada 44), pruebas de punta a punta (45), linter (46), revisión de la experiencia (47), documento de arquitectura (48), limpieza de sesiones (49) y demostración con capturas (50). Falta publicar la demo |
| Productos y países (añadido) | Terminado: API (entradas 51 y 52), pantallas «Países» y «Productos» (53 y 54), pruebas, capturas y documentos (55); D34 a D36 |
| Clientes nuevos y recurrentes (añadido) | Terminado: la API (entrada 56), la sección en «Clientes» (57), y las pruebas, la captura y los documentos (58); D37 |
| Comparación, categorías y regiones (`InsightFlow.md` §7.2 y §7.3) | Terminado: comparar de 2 a 5 productos o categorías, y ventas por categoría y por región (entrada 81); D54 a D57 |
| Cuentas, correo, borrados y copias (`InsightFlow.md` §13) | Terminado: contraseña mínima, recuperarla por correo, invitaciones por correo, borrar cuentas y empresas, archivar perfiles, reglas avanzadas y copias de seguridad (entrada 82); D58 a D65 y T38 |
| Distribución y orden de los clientes (`InsightFlow.md` §7.4) | Terminado: valor por décimas partes, actividad por pedidos y última compra, y la lista por ventas netas (entrada 79); D50 a D52 |
| Filtro por país y región (`InsightFlow.md` §7.3) y mejoras aplazadas | Terminado: el filtro en tres pantallas, resultados guardados, líneas repetidas entre archivos, opciones avanzadas de perfiles ya creados, copia diaria y guía de correo (entrada 88); D67 a D71 |
| Diseño en móvil, tablet y ordenador, y modo oscuro (añadido) | Terminado: toda la aplicación (entrada 101); T51 |
| Logo nuevo, «Confluencia» (añadido) | Terminado: en toda la aplicación y en los iconos del navegador y del móvil (entradas 103 y 104); T52 |
| Página de presentación (añadido) | Terminado: en la dirección principal, para quien no ha entrado; el formulario pasa a `/entrar` (entrada 105). Falta poner el correo de contacto; T53 |
| Veinte mejoras del documento de mejoras (añadido) | Terminado: márgenes, tiendas y vendedores, horarios, informe mensual, objetivos, buscador, importación automática, plantillas, empresa de ejemplo, registro con prueba, verificación en dos pasos y las demás (entrada 107); D79 a D98, T54 y T55. Falta probarlas con un correo de verdad y con archivos reales de Shopify, WooCommerce y PrestaShop |
| Manual de uso y documentación del código, en PDF (añadido) | Terminado: los dos PDFs de `docs/manuals/`, que solo se actualizan si el usuario lo pide (entradas 100, 108 y 110). Recogen hasta la entrada 110 |
| Las 21 mejoras de la segunda investigación (añadido) | Terminado (entrada 110); D99 a D119 y T56. Faltan las pruebas con servicios de verdad |
| Comparar cada fila y qué deja de comprar cada cliente (añadido) | Terminado: las propuestas 3 y 4 de la tercera investigación (entrada 112); D120 y D121 |
| Objetivos por tienda y vendedor, descuentos con motivo, y tallas y colores (añadido) | Terminado: las propuestas 5, 6 y 7 de la tercera investigación (entrada 115); D122 a D124 |
| Datos para la demostración (añadido) | Terminado: «Lindera Moda», inventada, con tres perfiles y una persona de cada rol (entrada 116); guía en `DEMO.md` |
| Rediseño de la aplicación (añadido) | Terminado y unido a `master`: hechas la fase 0, las decisiones y el aspecto (entrada 118), y la 1, la base común (entrada 119), la 2, «Hoy» (entrada 120), la 3, «Productos» y «Clientes» (entrada 121), la 4, «Importar» y «Datos» (entrada 122), la 5, «Ventas», «Informes», «Ajustes» y lo demás (entrada 123), y la 6, el repaso (entrada 124). La nota de diseño se queda en 27 de 40, y el encargo pedía 32; D125 a D135, T57 y T58 |
| Página de presentación con el aspecto de la aplicación (añadido) | Terminado (entrada 125); D136 |
| Datos que llegan solos, qué hacer con ellos y preparar la publicación (añadido) | Terminado, sin publicar (entrada 126); D137 a D149, T59 y T60 |
| Exportar a Excel y CSV (mejora 1) | Terminado: las cinco tablas, para todos menos los lectores (entrada 91); D72 |
| Retención por cohortes (mejora 8) | Terminado: sección «Cuántos clientes vuelven» en «Clientes» (entrada 96); D77 |
| Devoluciones y descuentos (mejora 11) | Terminado: pantalla «Devoluciones», por producto, categoría y mes (entrada 97); D78 |
| Clientes que se están perdiendo (mejora 9) | Terminado: sección en «Clientes» (entrada 95); D76 |
| Comparar con el año anterior (mejora 3) | Terminado: selector en el panel (entradas 93 y 94); D74 y D75 |
| Ficha de cliente (mejora 2) | Terminado: cifras, segmento, evolución, productos y documentos de un cliente (entrada 92); D73 |
| Ajustes de la empresa (`InsightFlow.md` §5) | Terminado: la pantalla «Ajustes», para el nombre y la zona horaria (entrada 80); D53 |
| Asistente de importación completo (`InsightFlow.md` §6.2) | Terminado: leer el archivo, probar un perfil sin guardar nada, empezar por el archivo, corregir un perfil, crear uno nuevo, y las pruebas, la captura y los documentos (entradas 59 a 64); D38 a D42 y T36 |
| Analistas que importan (`InsightFlow.md` §5) | Terminado: el ajuste y los permisos en la API (entrada 75), la interfaz (77) y las pruebas de punta a punta (78); D47 a D49 |
| Gestión de miembros (`InsightFlow.md` §5) | Terminada: la API de miembros (entrada 69), la de invitaciones (70), la pantalla «Miembros» (71), invitar y aceptar (72) y las pruebas de punta a punta (73); D44 a D46 |

**Indicadores**

| Indicador | Valor |
|---|---|
| Tests de la suite habitual (`pytest`) | 3411, unos 25 min seguidos o entre 7 y 15 repartidos en cuatro, con el linter (Ruff) |
| Tests de aceptación (`pytest -m dataset`) | 15, entre 6 y 9 min |
| Tests del frontend (`npm test`, desde `frontend/`) | 849, entre 1 y 2 min |
| Pruebas de punta a punta (`npm run e2e`, desde `frontend/`) | 61, unos 5 min, con Chrome |
| Orígenes de datos de ejemplo | 3: Online Retail (UCI) y un TPV ficticio, con perfil incluido, y una tienda online ficticia, cuyo perfil se crea con el asistente |
| Importación completa de Online Retail | 541.909 filas en unos 26 s, 0 errores |
| Guardado completo de Online Retail en PostgreSQL | Unos 40 s: 541.909 líneas y 6.668 incidencias |
| Decisiones registradas | D1–D149 de negocio (el D88 no se usó) y T1–T60 técnicas |
| Tablas en la base de datos | 38, con 49 migraciones (la última, `f3b9d6a1e482`: plazos de los proveedores y avisos por correo) |
| Endpoints de la API | 182, todos comprobados en `tests/api/test_isolation.py` |

**Para retomar:** `NEXT_STEPS.md` dice dónde quedó todo, cómo arrancar (también la contraseña del usuario de desarrollo) y qué hay que decidir para cerrar la Etapa 6. Las pruebas de punta a punta quedaron en la entrada 45; el análisis de productos y países, en las entradas 51 a 55.

**Rama de trabajo:** `master`, subida a GitHub (`origin/master`) hasta la entrada 115, el 28/12/2026, con permiso del usuario. El 16/12/2026 se integró en `master` todo lo hecho en la rama `importador-multiorigen` (Etapas 1 a 3); esa rama se borró el 17/12/2026 (entrada 49).

**Escalabilidad (etapa E, entre la 3 y la 4).** El 16/12/2026 se revisó qué problemas tendría el código al crecer (entrada 21) y el usuario pidió resolverlos todos antes de empezar la interfaz. El plan de la Etapa 3 está en las entradas 14 a 20 del historial.

| # | Problema | Cuándo se notaría | Solución | Tarea | Estado |
|---|---|---|---|---|---|
| 1 | Los indicadores recorren todas las líneas del periodo en cada consulta | Empresas con millones de líneas o muchos usuarios mirando el panel | Totales precalculados, actualizados al confirmar o revertir | E2 | Terminada |
| 2 | El trabajador carga el archivo entero en memoria | Varios trabajadores por máquina o archivos más grandes | Leer y procesar por bloques | E3 | Terminada |
| 3 | Revertir o descartar borra cientos de miles de líneas en la misma petición | Cargas grandes revertidas a menudo | Cambiar el estado al momento y borrar por bloques en segundo plano | E4 | Terminada |
| 4 | Toda la carga se escribe en una sola transacción larga | Muchas importaciones grandes a la vez | Escribir por bloques mientras la carga aún no cuenta (solo cuentan las confirmadas) | E3 | Terminada |
| 5 | Archivos originales en el disco local: API y trabajador en la misma máquina | Más de un servidor | Almacenamiento compatible con S3 (MinIO en local) | E10 | Terminada |
| 6 | Conexiones a la base de datos: 15 por proceso, PostgreSQL admite 100 | Más procesos de API y trabajadores | Pool configurable y compatibilidad con PgBouncer | E9 | Terminada |
| 7 | La API recibe la subida completa antes de validar su tamaño; unas 40 peticiones a la vez por proceso | Mucho tráfico o subidas abusivas | Cortar la subida al superar el límite y concurrencia configurable | E8 | Terminada |
| 8 | Una carga de más de 15 minutos se da por caída y se reintenta mientras sigue en marcha | Archivos muy grandes o máquina lenta | Latido periódico del trabajador | E5 | Terminada |
| 9 | Una empresa grande acapara los trabajadores | Clientes de tamaños muy distintos | Reparto por turnos y cuotas por empresa (D25) | E6 | Terminada |
| 10 | El aislamiento entre empresas depende solo del código | Equipo y código más grandes | Seguridad a nivel de fila (RLS) de PostgreSQL | E11 | Terminada |
| 11 | Paginación por desplazamiento, lenta en páginas lejanas | Historiales o incidencias muy largos | Paginación por cursor | E7 | Terminada |
| 12 | Sin registros estructurados ni métricas | Desde el primer despliegue | Registros estructurados, tiempos por petición y estado de la cola | E1 | Terminada |

Orden de trabajo: E1 (medir primero) → E2 → E3 → E4 → E5 → E6 → E7 → E8 → E9 → E10 → E11. Un commit en `master` por tarea, sin push (autorizado por el usuario).

**Pendientes conocidos** (anotados en las entradas que se indican):
- Borrar perfiles: un perfil ya usado no se puede borrar; habrá que decidir si se archivan (entrada 16).
- Archivos distintos que se solapan en el tiempo, sin identificador de línea (`IMPORT_FORMAT.md` §2.6). **Resuelto en la entrada 88.**
- El resumen de una carga suma los importes por tipo de línea sin separar monedas (entrada 36). El frontend no los muestra cuando hay varias.
- La API publica el resumen de una carga sin forma fija en OpenAPI; el frontend escribe su tipo a mano (entrada 36).
- Los permisos por rol están dos veces: en la API (D19) y, solo para ocultar botones, en `frontend/src/permissions.ts` (T29). Si la API los publicara con la empresa, el frontend no tendría que repetirlos (entrada 38). **Resuelto en la entrada 77.**

---

## Historial

### 126 · 01/01/2027 · Datos que llegan solos, qué hacer con ellos y preparar la publicación

**Pedido por el usuario:** completar lo que faltaba según el análisis del mismo día, decir cómo publicar gratis y hacer lo demás que hace falta para tener clientes.

**Commit:** en `master`, con permiso del usuario. Sin subir.

- **Importar:** confirmar solo las líneas nuevas (D137), perfiles que confirman solas sus cargas limpias (D138), varios archivos de una vez (D139), existencias con una clave (D140) y conexión con WooCommerce y Shopify (D141).
- **Qué hacer:** qué pedir y cuánto, con el plazo de cada proveedor (D143); nombres de clientes (D142); y avisos por correo (D144).
- **Informe del mes:** compara primero con el año anterior, como «Hoy», y también con el mes anterior (D145).
- **Clientes reales:** borrar los datos de un cliente (D146), textos legales en borrador (D147) y correo si la aplicación falla (D148).
- **Publicar:** `compose.produccion.yml`, `docker/produccion/` y [`DEPLOY.md`](DEPLOY.md), con la opción gratuita (T59).
- **Copia diaria:** abre Docker si está cerrado (D149). `alembic heads` y `alembic history` vuelven a funcionar.
- **Base de trabajo:** copia y migración a `f3b9d6a1e482`. Se ha añadido `CONNECTIONS_KEY` a `.env`.

**Problemas encontrados**
- `.env.produccion` no estaba en `.gitignore`: habría podido acabar en Git con sus contraseñas.
- Caddy devolvía la página de inicio, guardada un año, cuando faltaba un archivo compilado. Ahora es un 404.
- En el móvil, la variación de un mes del informe quedaba en la línea del otro.

**Verificación**
- Suite del servidor completa, repartida en seis: 3.398 pasaron y 6 fallaron. Cinco eran por las pruebas, que no conocían las tablas nuevas o tenían datos incompletos; la otra medía el tiempo con el equipo cargado. Corregidas y repetidas, pasan. La suite entera no se ha vuelto a pasar después.
- 849 pruebas de la web. Las 61 de punta a punta: 59 a la primera y dos de idiomas que tomaban por español unos datos; corregidas, pasan.
- **La instalación de producción, en este equipo:** construida, migrada y con HTTPS. Se importó un archivo, se hizo una copia y se restauró con sus líneas y su archivo.
- Las 15 de aceptación, con Online Retail.
- Pantallas a 320, 390, 1024 y 1200 px, en claro y oscuro.

**Sin comprobar:** tiendas de WooCommerce y Shopify de verdad, un archivo real de cada plataforma, un proveedor de correo real, un servidor en internet, un procesador ARM, la apertura automática de Docker con Docker cerrado (probada simulándola) y los textos legales por alguien que sepa. Los PDFs de `docs/manuals/` no se han tocado.

### 125 · 30/12/2026 · La página de presentación, con el aspecto de la aplicación

**Pedido por el usuario:** rediseñar la web de presentación con el mismo estilo que la aplicación.

**Commit:** en `master`, con permiso del usuario. Sin subir.

- **Aspecto:** los colores y la letra de la aplicación (D136). `landing-theme.css` y la fuente Inter desaparecen.
- **Portada:** un mapa de categorías por tiendas, con los doce meses para elegir y «Ver el año», en lugar de una captura.
- **Preguntas:** una más, «¿Cómo va el mes?», con la pantalla «Hoy». Las seis pantallas son nuevas.
- **Datos:** de «Lindera Moda», la marca inventada, y ya no de Online Retail. La página lo dice junto al mapa y en el pie.
- **`npm run demo:presentacion`:** rehace las pantallas y las cifras del mapa con la aplicación de verdad. `e2e_backend.py` tiene para eso la opción `--lindera`. `npm run demo:capturas` se queda solo con las del README.

**Problemas encontrados**
- A 320 px, los meses del mapa medían 22 px de ancho y una cifra se salía de su casilla. Ahora el año va en dos filas y se ve una tienda menos.
- La prueba del modo oscuro esperaba los colores de fondo de la presentación antigua. Ahora espera los nuevos; las otras 60 pasaron a la primera.
- En el móvil el mapa enseña menos tiendas, porque no caben las cinco. La columna «Todas» sí está siempre.

**Verificación**
- 828 pruebas del frontend; 61 de punta a punta; 21 del servidor, las de la demo y las del candado de la base de datos; linter, traducciones y compilación.
- La página en 20 combinaciones de tamaño (de 320 a 1440 px), modo e idioma: sin desplazamiento lateral, sin textos cortados, contraste mínimo de 4,67 y 0,05 de movimiento al cargar como mucho.
- El mapa, con el teclado, y sin animaciones si el dispositivo pide menos movimiento.

**Sin comprobar:** con un lector de pantalla de verdad, ni en Safari o Firefox. La batería completa del servidor no se ha repetido: de él solo cambia el guion de las pruebas.

### 124 · 30/12/2026 · Rediseño, fase 6: el repaso final

**Pedido por el usuario:** seguir con la fase 6 de [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md).

**Commit:** en la rama `rediseno`, con permiso del usuario. Sin subir.

- **[`DESIGN.md`](../DESIGN.md),** en la raíz: colores, letra, importes, tablas, errores y lo que se confirma.
- **Dos críticas de diseño independientes** y dos rondas de arreglos, una detrás de cada una. Las reglas nuevas están en D135, que es una propuesta por revisar.
- **Importes:** totales sin céntimos, con «€» y con el signo menos de verdad.
- **«Hoy»:** lo que falta por confirmar o importar va primero; la tabla de colores, en % o en dinero; y el gráfico ya no pone mal el año con «Últimos 12 meses».
- **Errores:** en palabras corrientes y con «Volver a intentarlo». Sin conexión, sale un aviso.
- **Antes de lo delicado se pregunta:** cambiar un papel, contar ventas dos veces o salir sin guardar.
- **Filtros y buscador:** se dice cuándo un filtro no se aplica, y se busca por otros nombres y por tienda.
- **Tablas:** el nombre se queda a la vista al desplazarlas, y una sombra dice que siguen.
- **Lector de pantalla y teclado:** al confirmar una carga, el foco pasa al resultado y se anuncia.
- **Backend:** el cambio en dinero de cada casilla de la tabla de colores, y «el panel» pasa a llamarse «Hoy» en las explicaciones.

**Lo que no se ha alcanzado:** la crítica debía llegar a 32 de 40 y se queda en 27 (antes del rediseño, 23). La segunda dio la misma nota que la primera, y los arreglos posteriores no se han vuelto a puntuar. Lo que más la baja son reglas o funciones nuevas, que tiene que decidir el usuario: están en [`NEXT_STEPS.md`](NEXT_STEPS.md).

**Problemas encontrados**
- Con «Últimos 12 meses», el gráfico de «Hoy» llamaba «2025» a unas ventas que casi todas eran de 2026. Lo encontró la segunda crítica.
- La primera pantalla de «borrar la cuenta» se carga aparte y, con el equipo ocupado, tardaba más del segundo que esperaba su prueba. Ahora espera más; comprueba lo mismo.

**Verificación**
- 3.260 pruebas del servidor; 825 del frontend; 61 de punta a punta; linter, traducciones y compilación.
- 12 pantallas a 320, 390, 834 y 1440 px, en claro o en oscuro, después de los últimos arreglos: sin desplazamiento lateral y con menos de 0,1 de movimiento al cargar. El contraste se midió en oscuro sin fallos; en claro, la herramienta no reconoce el fondo de la cabecera, y ahí se miró a la vista.

**Sin comprobar:** con un lector de pantalla de verdad; el aspecto de la página de invitación; y archivos reales de Shopify, WooCommerce y PrestaShop. Las capturas del README y los dos PDFs siguen enseñando el aspecto anterior.

### 123 · 29/12/2026 · Rediseño, fase 5: «Ventas», «Informes», «Ajustes» y lo demás

**Pedido por el usuario:** seguir con la fase 5 de [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md).

**Commit:** en la rama `rediseno`, con permiso del usuario. Sin subir.

- **«Tiendas, marcas y pagos» y «Países»:** la lista a un lado y lo elegido al otro, con su evolución y enlaces a sus productos y clientes, como en «Productos».
- **«Horarios»** empieza por cuándo se vende más. «Cuándo se vende menos» ya no cuenta las horas en las que la tienda suele estar cerrada.
- **«Devoluciones», «Existencias», «Impuestos» y el informe del mes** empiezan por una frase con la respuesta, tienen los filtros en una sola fila y listas más cortas. A 1440 px, «Impuestos» mide 2.129 px de alto; antes, 6.774. Y «Existencias», 2.544; antes, 4.042.
- **Informes a medida:** los ya hechos y los guardados, en dos listas. Un mes incompleto sale más claro en el gráfico, y se dice.
- **«Ajustes»** se reparte en seis páginas: Empresa, Objetivos, Archivos, Conexiones, Miembros, y Copia y borrado. Los enlaces antiguos siguen llevando a su sitio.
- **«Ayuda»** enseña el contacto arriba, y no al final. Fuera de la empresa, «Ayuda» y «Elige una empresa» llevan la misma cabecera que el resto.
- **En un móvil,** la segunda fila del menú se desplaza hasta la pantalla abierta, que antes podía quedar fuera de la vista.
- **Backend:** la regla del horario habitual, las vistas guardadas admiten lo elegido en «Ventas», y el aviso de una zona horaria desconocida ya no habla de «IANA». Las reglas nuevas están en D134, que es una propuesta por revisar.

**Problemas encontrados**
- Una prueba de punta a punta buscaba un título del diseño anterior de «Países». Al cortarse, la carga quedaba sin revertir y fallaban otras tres, una de ellas de permisos. Se comprobó que era solo la consecuencia, y pasan todas.
- «Miembros» daba un salto en el móvil al llegar la lista. Ahora lo de debajo espera a que llegue.

**Verificación**
- 3.260 pruebas del servidor, en cuatro partes con bases de datos temporales; 805 del frontend; 61 de punta a punta; linter, traducciones y compilación.
- 18 pantallas a 320, 390, 768, 1024, 1280 y 1440 px, en claro y en oscuro: sin desplazamiento lateral, con contraste suficiente, con menos de 0,1 de movimiento al cargar y con 44 px para el dedo. 14 de ellas, también en inglés y francés, a 390, 768 y 1440 px.
- Entrar, recuperar la contraseña, «Elige una empresa» y «Ayuda» sin sesión, a 390, 768 y 1440 px, en claro y en oscuro: sin desplazamiento lateral.
- «Impuestos», el informe del mes y un informe a medida, en papel (A4) y partiendo del modo oscuro.

**Sin comprobar:** con un lector de pantalla de verdad; y el aspecto de la página de invitación, que solo se ha pasado con las pruebas. Los guiones de `frontend/demo/` están adaptados, pero no se han ejecutado: las capturas del README y los dos PDFs siguen enseñando el aspecto anterior.

**Para el repaso:** «Tiendas», «Países» y «Productos» aún dan sus totales con céntimos y repiten «en EUR» aunque haya una sola moneda; y en francés, a 768 px, «Vistas guardadas» queda cortado en la fila de filtros.

### 122 · 29/12/2026 · Rediseño, fase 4: «Importar» y «Datos»

**Pedido por el usuario:** seguir con la fase 4 de [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md).

**Commit:** en la rama `rediseno`, con permiso del usuario. Sin subir.

- **«Importar»:** una zona grande para soltar el archivo, con lo que tiene que traer y uno de muestra para descargar.
- **Si el archivo se reconoce,** dice cuánto se vendió, qué días y cuántas ventas trae, y se importa con un botón.
- **Si no,** pregunta de qué programa viene, o enseña sus columnas con ejemplos y lo que se ha entendido de cada una. Un archivo de 8 columnas son 8 filas; antes salía una por cada dato posible. Los decimales y las fechas se deducen, y se preguntan solo si hay duda.
- **La página de una carga:** los pasos siguen hasta confirmar; primero el importe y los días; descartar pide confirmación; al confirmar, enlaza con lo que ha cambiado. Ya no hay órdenes de consola: dice cuánto suele tardar y a quién avisar.
- **«Cargas»:** cada una con sus ventas netas y sus fechas, y un aviso si queda alguna por confirmar.
- **«Cuadrar con tu programa»:** primero lo que queda sin explicar, y después la cuenta.
- **Los plegables** llevan una flecha.
- **Backend:** una ruta nueva, `/imports/overview`, que no guarda nada; cómo están escritos los números y las fechas de cada columna, al inspeccionar; y las ventas netas de cada carga. Las reglas nuevas están en D133, que es una propuesta por revisar.
- **«RFM» ya no sale en las incidencias,** tampoco en las cargas hechas antes: `RENAMED`, en `app/i18n`, dice con el texto de ahora lo que se guardó con el de antes.

**Problemas encontrados**
- Las ventas netas de una carga no podían ir en su resumen, porque una prueba exige que sea igual que el que guarda el importador. Van en la carga.
- Una sola fecha imposible en el archivo impedía deducir el formato, y se preguntaba sin necesidad. Lo encontró una prueba de punta a punta; ya no cuenta para deducirlo.

**Verificación**
- 3.259 pruebas del servidor, en cuatro partes con bases de datos temporales; 795 del frontend; 61 de punta a punta; linter, traducciones y compilación.
- «Importar», «Cargas», una carga y «Cuadrar» a 320, 390, 768, 1024, 1280 y 1440 px, en claro y en oscuro: sin desplazamiento lateral, con contraste suficiente, con menos de 0,1 de movimiento al cargar y con 44 px para el dedo. En inglés y francés, a 320, 768 y 1440 px. Los pasos de dentro de «Importar», en los seis tamaños, y los estados de una carga, en cinco (sin 1024), unos en claro y otros en oscuro.
- Los estados de una carga (en cola, con error y por confirmar) se han visto con respuestas simuladas, para no dejar cargas de prueba en la empresa de demostración.

**Sin comprobar:** con un lector de pantalla de verdad, y con archivos reales de Shopify, WooCommerce y PrestaShop. Los guiones de `frontend/demo/` están adaptados, pero no se han ejecutado: las capturas del README y los dos PDFs siguen enseñando el aspecto anterior.

### 121 · 29/12/2026 · Rediseño, fase 3: «Productos» y «Clientes»

**Pedido por el usuario:** seguir con la fase 3 de [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md).

**Commit:** en la rama `rediseno`, con permiso del usuario. Sin subir.

- **«Productos»:** la lista a un lado y lo elegido al otro; en la tableta y el móvil, en su propia página. Se empieza por modelos, si los hay. Lo elegido va en la dirección.
- **«Clientes»,** en tres vistas: *Lista*, *A recuperar* y *Comportamiento*. Los grupos son un filtro y se llaman por lo que los distingue (D128). Las puntuaciones, K-Means y la silueta quedan en «¿Cómo se calculan los grupos?».
- **La ficha de un cliente** empieza por cada cuánto compra, cuánto lleva sin hacerlo y si es normal en él. Después, sus pedidos, lo que suele llevarse y lo que ha dejado de pedir, con enlaces a cada pedido y producto.
- **En las dos:** subidas y bajadas en cálido y frío; barras a la escala de la mayor de su columna; notas de los gráficos plegadas, también en las demás pantallas.
- **«Existencias»** enlaza cada producto con su ficha. El informe del mes y la ayuda dicen «grupos», con sus nombres nuevos.
- **Backend:** dos rutas nuevas de lectura, `/customers/rhythm` y `/models/together`; los nombres de los grupos; y las vistas guardadas admiten la vista y lo elegido. En la descarga de clientes, «Segmento» se llama ahora «Grupo». Ningún cálculo anterior cambia. Las reglas nuevas están en D132, que es una propuesta por revisar.

**Problemas encontrados**
- «Productos» ya no tiene cabecera de tabla con lo elegido al lado, y una prueba de punta a punta la usaba para ordenar. Al cortarse esa serie, la carga quedaba sin revertir y fallaban otras tres. Ahora ordena con el selector.
- «Nuevos y recurrentes» se pide solo al abrir *Comportamiento*: la prueba del filtro por lugar lo comprueba allí.
- Las fichas de producto y la lista de un grupo se movían al cargar (hasta 0,247). Ahora guardan el sitio de las cifras.

**Verificación**
- 3.226 pruebas del servidor, en cuatro partes con bases de datos temporales; 779 del frontend; 61 de punta a punta; linter, traducciones y compilación.
- Las vistas de las dos pantallas y las fichas a 320, 390, 768, 1024, 1280 y 1440 px, y varias en oscuro: sin desplazamiento lateral, con menos de 0,1 de movimiento al cargar y con 44 px para el dedo.
- «Clientes» abre con 2,6 pantallas de alto a 1440 × 900 (antes, unas 16,5).

**Sin comprobar:** con un lector de pantalla de verdad. Los guiones de `frontend/demo/` están adaptados, pero no se han ejecutado: las capturas del README y los dos PDFs siguen enseñando el aspecto anterior.

### 120 · 29/12/2026 · Rediseño, fase 2: «Hoy»

**Pedido por el usuario:** seguir con la fase 2 de [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md).

**Commit:** en la rama `rediseno`, con permiso del usuario. Sin subir.

- **Arriba, la respuesta en una frase:** cuánto se ha vendido, cuánto cambia y qué sube y baja más. Al lado, el objetivo del mes, con una marca donde tocaría ir hoy (D127).
- **«Qué sube y qué baja»:** la tabla de colores por categoría y tienda. En el móvil se elige la tienda y salen también las ventas.
- **«Qué mirar esta semana» (D126):** cada asunto lleva a su lista.
- **«El mes, frente al año anterior y al objetivo»:** las ventas sumadas día a día. Sustituye a las tarjetas de objetivos; los de cada tienda y vendedor siguen debajo.
- **«Por qué han cambiado las ventas»** se lee de un vistazo, con sus barras, y el detalle se abre aparte. Lo que llamaba «importe medio por pedido» dice ahora que es antes de devoluciones (D129).
- **Subidas y bajadas en cálido y frío** en «Hoy». Las demás pantallas, en sus fases.
- **Backend:** tres rutas nuevas de lectura, `/today/movers`, `/today/pace` y `/today/attention`. Ningún cálculo anterior cambia. Las reglas de la pantalla están en D131, que es una propuesta por revisar.

**Problemas encontrados**
- `test_every_route_that_reads_is_listed_here` falló porque las tres rutas no estaban en la lista de D118. Se añadieron, con una prueba más para la tabla por productos: tratan los códigos unidos como uno solo.
- «Ver quiénes son» no acababa en su lista, porque lo de encima cargaba después. Ahora la pantalla vuelve a colocarse mientras nadie la toque (`useArrival`).
- En una tableta, los filtros medían 38 px y los enlaces de «Qué mirar», 27. Con el dedo miden ya 44.

**Verificación**
- 3.193 pruebas del servidor, en cuatro partes con bases de datos temporales (la de la lista de rutas falló en esa pasada; ya corregida, pasa con las otras de su archivo que recorren las rutas); 758 del frontend; 61 de punta a punta; linter, traducciones y compilación.
- «Hoy» a 320, 390, 768, 1024, 1280 y 1440 px, en claro y en oscuro, con el mes en curso, un mes acabado y sin comparar; y en inglés y francés a cuatro anchos: sin desplazamiento lateral y sin errores.
- También con respuestas cambiadas en el navegador: sin tiendas, categorías ni objetivo, y con dos monedas.
- La primera cifra de ventas sale sin bajar; los filtros ocupan 62 px, y 56 en el móvil; y al cargar el contenido se mueve 0,016 como mucho en el móvil.

**Sin comprobar:** con un lector de pantalla de verdad. Las capturas del README y los dos PDFs siguen enseñando el aspecto anterior.

**Pendiente para las fases siguientes:** lo que ya decía la entrada 119 de «Clientes», «Informe del mes» y la barra del navegador. Los textos de los avisos llevan aún céntimos y el código de la moneda, como en «Avisos».

### 119 · 29/12/2026 · Rediseño, fase 1: la base común

**Pedido por el usuario:** seguir con la fase 1 de [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md).

**Commit:** en la rama `rediseno`, con permiso del usuario. Sin subir.

- **Aspecto «Frío y calor» (T58)** en toda la aplicación: colores en claro y en oscuro, letra Sofia Sans, cabecera de color petróleo y menos recuadros. La página de presentación conserva el suyo, en `landing-theme.css`.
- **Menú de cinco secciones (T57),** con «Datos», «Ajustes» y «Ayuda» aparte. Las pantallas de una sección salen en una segunda fila. Las direcciones de antes redirigen.
- **Filtros en una fila** que se queda arriba al bajar: 62 px, y 56 en el móvil. Los filtros puestos se quitan de uno en uno.
- **El periodo, la comparación y el lugar** están en la dirección y pasan de una pantalla a otra (D125). Con qué se compara si no se elige nada está en D130.
- **Buscador:** encuentra también pantallas y vistas guardadas.
- **Cada pantalla** pone su título en la pestaña y recibe el foco. Lo que se carga ocupa ya su sitio.
- **Backend:** las vistas guardadas admiten `comparar=nada` y `auto`. Ningún cálculo cambia.

**Dependencia nueva:** `@fontsource-variable/sofia-sans`, la letra elegida en T58. Se sirve desde el proyecto, sin pedir nada a otro servidor. Inter sigue solo para la presentación.

**Problemas encontrados**
- La compilación fallaba por una regla de CSS mal cerrada que ni las pruebas ni el servidor de desarrollo detectan. Se corrigió: hay que compilar antes de cerrar una fase.
- `test_every_analysis_has_something_to_show` fallaba según el día. La empresa de ejemplo tiene tres productos parados a propósito, pero algunos días otro que se vende poco lleva también un mes sin venderse. Ahora la prueba pide esos tres por su código.

**Verificación**
- 3.158 pruebas del servidor, en cuatro partes con bases de datos temporales (la de la empresa de ejemplo falló en esa pasada y, ya corregida, pasa con las otras 12 de su archivo); 729 del frontend; 61 de punta a punta; linter, traducciones y compilación.
- 18 pantallas a 320, 390, 768, 1024, 1280 y 1440 px, en claro y en oscuro: sin desplazamiento lateral, un solo título por pantalla y texto a 4,5:1.
- En inglés y francés, cinco pantallas a 320, 768 y 1440 px. El informe del mes, también impreso.
- La página de presentación, igual píxel a píxel que antes en cinco capturas.

**Sin comprobar:** los guiones que hacen las capturas del README y del manual (`frontend/demo/`) están adaptados al menú nuevo, pero no se han ejecutado, porque cambian archivos de `docs/`. Esas capturas y los dos PDFs siguen enseñando el aspecto anterior.

**Pendiente para las fases siguientes**
- «Hoy» conserva su contenido: la tabla de colores, «Qué mirar esta semana» y el ritmo del objetivo son de la fase 2. Hasta entonces, la primera cifra de ventas de la pantalla es la del objetivo.
- Las variaciones siguen en verde y rojo: pasan a cálido y frío con las tablas de las fases 2 y 3.
- Al cargar, el contenido aún se mueve algo más de 0,1 en «Clientes» a 768 px (0,107) y en «Informe del mes» en el móvil (0,128): fases 3 y 5.
- El color de la barra del navegador en el móvil sigue siendo blanco: fase 6.

### 118 · 28/12/2026 · Rediseño, fase 0: decisiones y aspecto

**Pedido por el usuario:** rediseñar la aplicación siguiendo [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md). La fase 0 no toca ninguna pantalla.

**Commit:** pendiente de permiso.

- **`PRODUCT.md`,** en la raíz: para quién es la aplicación y qué no cambia. Si dos necesidades chocan, manda quien tiene una tienda.
- **Decisiones del usuario:** el periodo inicial (D125), el orden de «Qué mirar esta semana» (D126), el ritmo del objetivo (D127), los grupos de clientes descritos (D128), el importe medio que se renombra (D129) y el menú de cinco secciones (T57).
- **Aspecto:** «Frío y calor» (T58), elegido entre seis propuestas en dos tandas.
- **Boceto de «Hoy»** con las cifras de «Lindera Moda», en `.impeccable/mocks/frio-y-calor/`. Git no lo guarda. El contrato del diseño sí, en `.impeccable/surfaces/`.

**Comprobado, solo en el boceto:** sin desplazamiento lateral a 320, 390, 768, 1024 y 1440 px en claro, y a 390 y 1440 en oscuro. El texto llega a 4,5:1 en los dos modos. No se han pasado las pruebas, porque no ha cambiado código de la aplicación.

**Pendiente de resolver en las fases siguientes:**
- Qué ocupa el sitio de la tabla de colores sin otro periodo, sin tiendas o sin categorías.
- Los colores de las tiendas en los gráficos: no pueden confundirse con el cálido y el frío.
- Tres datos que tiene que dar el backend: las categorías por tienda comparadas, el ritmo del objetivo y la frase que resume qué sube y qué baja.

### 117 · 28/12/2026 · Crítica del diseño de la aplicación y encargo de rediseño

**Pedido por el usuario:** estudiar a fondo la aplicación, no la página de presentación, con `/impeccable critique`, decir qué rediseño haría falta y dejar escrito el prompt.

**Commit:** pendiente.

- **Crítica:** 23 de 40, con 51 problemas (13 graves), en `.impeccable/critique/`.
- **Prompt:** [`REDESIGN_PROMPT.md`](REDESIGN_PROMPT.md). Propone cambiar la estructura y el aspecto, con seis decisiones que tiene que tomar el usuario antes.
- **No se ha cambiado código.**

**Cómo se hizo:** dos revisiones independientes sobre «Lindera Moda», con capturas de 20 pantallas en ordenador y móvil, y mediciones en el navegador. Solo se consultó. Sin probar: lector de pantalla, otros roles y la versión compilada.

**Problema encontrado:** desde los objetivos por tienda y vendedor (entrada 115), la primera cifra de ventas del panel en el móvil está a 2.111 px; T51 la había dejado a 393.

### 116 · 28/12/2026 · Datos completos para una demostración

**Pedido por el usuario:** una red de datos completa para una demo, con todos los perfiles necesarios. El asistente entendió «perfiles» en los dos sentidos, los de importación y las personas, e hizo ambos.

**Commit:** el de esta entrada.

- **«Lindera Moda»** (`demo_data.py`): marca de ropa inventada, con 30 meses de ventas hasta ayer en tres tiendas, web y mayorista. Semilla fija.
- **Tres perfiles** para tres formatos distintos: TPV, tienda online y facturas en Excel. Más las existencias.
- **`scripts/seed_demo.py --cargar`** (`demo_seed.py`) crea la empresa por los servicios de la aplicación: cuatro personas, una de cada rol, histórico confirmado, existencias, objetivos, notas, vistas y un cliente unido. Si falla a medias, borra lo que había creado.
- **Para importar en directo:** los siete últimos días y un archivo con cuatro errores.
- **Guía** de qué enseñar y en qué orden: [`DEMO.md`](DEMO.md).

**Por qué no se amplió la empresa de ejemplo (D92):** la crea cualquier usuario desde la aplicación y tiene que ser ligera. Con 14 meses no llega a la previsión por temporada ni a «compran menos».

**Verificación:** 20 pruebas nuevas. Cargada en una base de datos temporal, recorridas 14 pantallas en el navegador e importados allí los archivos de la semana y el de los errores. Lo que afirma la guía se comprobó con consultas. Suite del servidor completa, en cuatro partes: 3.156 pasan. Las 15 de Online Retail y las del frontend no se han repetido: no cambia nada de lo que comprueban.

**En la base de datos de trabajo,** a petición del usuario: copia de seguridad, las dos migraciones de la entrada 115 y la demo cargada. Las cuatro cuentas entran. Su contraseña, generada al azar, está solo en `credenciales-demo.txt`, que Git ignora.

### 115 · 28/12/2026 · Objetivos por tienda y vendedor, descuentos con motivo, y tallas y colores

**Pedido por el usuario:** hacer las propuestas 5, 6 y 7 de `MARKET_RESEARCH_3.md`. Eligió las cuatro reglas principales; los detalles «del asistente, revisables» están en D122 a D124.

**Commit:** el de esta entrada.

- **Objetivos (D122):** en «Ajustes» se elige de quién es cada objetivo, y se dice cuánto suman los de las tiendas y los vendedores en el año. En el panel salen debajo del de la empresa, primero a quien más le falta.
- **Promociones (D123):** columna «Cupón o promoción» en los perfiles, que ya leen las plantillas de Shopify y WooCommerce, y vista «Promociones» en «Devoluciones».
- **Modelos (D124):** columnas de modelo, talla y color, y vista «Modelos» en «Productos», con las existencias de cada talla y color, y su descarga.
- También en el asistente de IA, la descarga de todos los datos, la empresa de ejemplo (dos modelos y tres promociones) y la ayuda, en los tres idiomas.
- **Dos migraciones:** `a7d3e1f94c26` y `f1b6c8d2a745`. No se han aplicado a la base de trabajo.

**Problema:** las promociones tardaban 12,6 s con 541.909 líneas, porque PostgreSQL unía los pedidos fila a fila. Ahora se calculan en una pasada con una ventana.

**Tiempos** en una copia de la base de trabajo, con las columnas nuevas rellenadas para la prueba: promociones, 1,1 s; modelos, 0,9 s (1,1 s comparados); un modelo, 0,3 s.

**Verificación:** toda la suite, la del archivo Online Retail completo, la del frontend y la de punta a punta, con la empresa de ejemplo recorriendo lo nuevo. Las migraciones, sobre la copia. El total de una promoción, igual con una consulta aparte. Las pantallas, de 320 a 1280 px sin salirse; miradas en claro y oscuro.

**Pendiente:** el cupón de Shopify y WooCommerce no se ha probado con un archivo real. Los dos PDFs no recogen esto.

### 114 · 28/12/2026 · Los dos PDFs, con la comparación por filas y lo que se deja de comprar

**Pedido por el usuario:** actualizar los dos PDFs con D120 y D121.

**Commit:** el de esta entrada.

**Qué se hizo**
- **Manual de uso** (36 páginas): apartados nuevos «Comparar cada fila con otro periodo», «Clientes que compran menos» y «Productos que han dejado de pedir», y la comparación en «Informes a medida».
- **Documentación del código** (203 páginas), desde `cd4049c`: las reglas de D120 y D121, `features/compare` y el borrado sin interbloqueo.
- Capturas rehechas, con tres nuevas. «Compran menos» sale de la empresa con 28 meses inventados: la de ejemplo tiene 14 y no llega.

**Verificación:** miradas todas las páginas del manual y, de la documentación, las primeras que cambian. Índices, enlaces e imágenes, comprobados al generar. No cambia el código de la aplicación, así que no se ha repetido la suite.

### 113 · 28/12/2026 · Borrar la empresa de ejemplo ya no da error 500

**Objetivo:** arreglar el interbloqueo anotado en la entrada 112.

**Commit:** el de esta entrada.

**Causa:** al borrar la empresa de ejemplo, la petición la marca como vencida y empieza a borrarla. Desde ese momento el trabajador también puede tomarla. Él bloqueaba la fila de la empresa, pero la petición no: ella borraba las cargas y esperaba por la empresa, y él esperaba por las cargas.

**Qué se hizo**
- `company_deletion.purge_company` bloquea la fila de la empresa en cada bloque del borrado, como ya hacía el trabajador. Si la tiene él, la petición espera; si la tiene la petición, él pasa a otra cosa.
- Si otro ya la ha borrado, la petición acaba bien (204). También en `example_company.delete`, que daba otro error 500 si la empresa desaparecía justo después de comprobar el permiso.
- Sin migraciones ni cambios en la API.

**Verificación**
- `tests/db/test_deletion_concurrency.py`, tres pruebas con dos conexiones reales. Antes del arreglo fallaban las tres, la primera con el mismo «deadlock detected»; después pasan, también repetidas cinco veces.
- `pytest`: las 3079 pasan, con Ruff. `npx playwright test languages`, tres veces seguidas: 9 de 9.
- No se han repetido las demás pruebas de punta a punta ni `pytest -m dataset`: no se ha tocado el frontend, la importación ni los indicadores.

### 112 · 28/12/2026 · Comparar cada fila y qué deja de comprar cada cliente

**Pedido por el usuario:** empezar por las propuestas 3 y 4 de `MARKET_RESEARCH_3.md`. Antes de programar eligió las cuatro reglas que cambian cifras.

**Commit:** el de esta entrada.

**Qué se hizo**
- **D120, comparar cada fila:** «Comparar con» en productos, categorías, clientes, países, regiones y tiendas, y en los informes a medida, con sus descargas, correos programados y vistas guardadas. Lo que ya no se vende sale con 0. Se ordena por la diferencia.
- **D121, en «Clientes»:** «Clientes que compran menos» y «Productos que han dejado de pedir»; esta, también en la ficha de cada uno. Dos rutas: `customers/declining` y `customers/dropped-products`.
- Código: `services/compare.py`, `services/buying_less.py` (con la regla de `lapsing.stopped`, ahora también por cliente y producto) y `features/compare/`. Sin migraciones.
- Cambiar de vista en «Países» o «Tiendas» ya no borra el periodo ni la comparación de la dirección.

**Verificación**
- `pytest`, por partes: las 3076 pasan. `pytest -m dataset`: 15. `npm test`: 691. `npm run e2e`: 61. Ruff, `npm run build`, `npm run lint` y las traducciones, sin errores.
- Dos pruebas fallaron con el equipo cargado y pasaron al repetirlas: «30 empresas en menos de un segundo» y la portada en francés (abajo).
- En el navegador, con la empresa de ejemplo: 7 pantallas a 320, 390, 768, 1024 y 1280 px, sin que la página se desborde; el informe, también en oscuro. Las tablas anchas se desplazan dentro de su marco.
- Tiempos con Online Retail (541.909 filas), mientras corrían otras pruebas: productos comparados, 0,9 s; clientes comparados, 2,2 s; informe comparado, 1,7 s; compran menos, 0,8 s (con otras fechas, porque a Online Retail le faltan meses); productos dejados de todos los clientes, 5,7 s la primera vez, y de uno, 0,4 s.

**Problemas encontrados**
- Los productos dejados de un solo cliente tardaban 21 s: PostgreSQL repetía la misma consulta por cada fila. Ahora cada parte se calcula una vez.
- **Sin arreglar, y no viene de estos cambios:** borrar una empresa de ejemplo puede dar error 500. La API y el trabajador la borran a la vez (`_purge_step`, en `company_deletion.py`) y PostgreSQL corta a uno de los dos por interbloqueo. Por eso falló la prueba de la portada en francés.
- La empresa de ejemplo tiene 14 meses y «Compran menos» necesita 15: en ella solo dice por qué no se puede saber.

### 111 · 28/12/2026 · Tercera investigación de aplicaciones parecidas

**Pedido por el usuario:** analizar el repositorio, compararlo a fondo con otras aplicaciones, sus reseñas y foros, y decir qué más añadir para que sea bastante más completa.

**Commit:** junto con la entrada 112.

**Qué se hizo**
- **`docs/MARKET_RESEARCH_3.md`:** 13 propuestas que InsightFlow no tiene, ordenadas, con su porqué y sus fuentes, por dónde empezar y qué no añadir.
- **Las cuatro primeras:** que los datos lleguen solos, qué pedir y cuánto, comparar en listas e informes, y qué ha dejado de comprar cada cliente.
- Enlaces desde `README.md`, `AGENTS.md` y `NEXT_STEPS.md`.

**Verificación:** cada hueco se ha buscado en el código antes de proponerlo. No cambia el código, así que no se han pasado las pruebas.

**Problemas encontrados:** Reddit, Capterra y Trustpilot rechazan la lectura automática, y no hay opiniones de comercios españoles.

**Sin decidir:** qué se hace. La confirmación automática cambia D93.

### 110 · 28/12/2026 · Las 21 mejoras de la segunda investigación, con subagentes

**Pedido por el usuario:** hacer las 21 mejoras de `MARKET_RESEARCH_2.md` con subagentes, preguntar antes todas las dudas, seguir después sin preguntar, poner al día la aplicación y los PDFs, y subirlo a `master`.

**Commits:** de `8136b13` al de esta entrada.

**Qué se hizo**

| Mejora | Decisión |
|---|---|
| Informes a medida y descargas programadas | D99, D113 |
| De la primera a la segunda compra | D100 |
| Resumen de impuestos para la gestoría | D101 |
| Existencias, desde un archivo aparte | D102 |
| Vistas guardadas y notas en los gráficos | D103, D104 |
| Ventas por proveedor, marca y forma de pago | D105, D106 |
| Listas de correos para Mailchimp y Klaviyo | D107 |
| Por qué han cambiado las ventas | D108 |
| Preguntar desde un asistente de IA (MCP, solo lectura) | D109, T56 |
| Resumen de varias empresas, avisos, y semana y año propios | D110, D111, D114 |
| Previsión y comparación con otras tiendas | D112, D115 |
| Registro de actividad | D116 |
| Instalable en el móvil | D117 |
| Unir clientes o productos repetidos | D118 |
| Español, inglés y francés, por persona | D119 |

- **Dos PDFs al día:** el manual, 35 páginas; la documentación del código, 200. Capturas del README y de la presentación, rehechas.
- **Consumo:** en `AGENT_RUN_2026-12-28.md`.

**Problemas encontrados al juntar y revisar**
- Las vistas guardadas perdían los filtros de proveedor, marca y forma de pago. Corregido, con test.
- Los informes a medida tardaban de 3,7 a 6,3 s con 560.000 líneas; los ya preparados, ahora, de 0,2 a 1 s. Los más complejos llegan a 3,7 s.
- 51 textos de «¿Cómo se calcula?» enseñaban códigos internos, como «(D34)». Se han quitado de lo que ve una persona; siguen en el código y en los documentos.
- «Productos que se están parando» decía que el archivo no trae existencias. Ahora envía a «Existencias».
- El botón de entrar de la presentación se partía en dos líneas en inglés a 320 px.

**Cómo se ha comprobado**
- `pytest`: 2981, con Ruff. `pytest -m dataset`: 15, con las cifras de referencia de Online Retail. `alembic check`: sin diferencias.
- `npm test`: 684. `npm run e2e`: 61, con uno nuevo que recorre todas las secciones en inglés y francés a 320 px y falla si queda español o algo se sale. Build, lint y los dos comprobadores de idiomas, sin avisos.
- Mirado en el navegador en móvil, tablet y ordenador.

**Sin comprobar:** un asistente de IA real, un móvil de verdad, Safari, correo real, Mailchimp y Klaviyo, y la impresión del informe del mes. Las traducciones no las ha revisado un nativo. La previsión solo se ha evaluado con datos sintéticos.

**Límites**
- ChatGPT en la web no se puede conectar: pide OAuth.
- La previsión parte del mismo mes del año anterior, como eligió el usuario. Con datos sintéticos, Holt-Winters acertó más (`FORECASTING.md`).
- Las tablas del informe del mes van justas a 320 px, y el menú lateral necesita desplazarse en pantallas de 700 px de alto.

### 109 · 27/12/2026 · Segunda investigación de aplicaciones parecidas

**Pedido por el usuario:** seguir investigando otras aplicaciones, sus reseñas y opiniones, y registrar en un documento qué convendría añadir, de más a menos importante.

**Qué se hizo**
- **`docs/MARKET_RESEARCH_2.md`:** glosario de 21 funciones que InsightFlow no tiene, ordenadas por importancia, con el porqué y sus fuentes. También qué ofrecen 13 aplicaciones y 5 programas usados en España, qué valoran sus usuarios, 69 reseñas bajas agrupadas por tema y lo que se pide en los foros.
- **Las cuatro primeras:** informes a medida, el paso de la primera a la segunda compra, un resumen de impuestos para la gestoría y las existencias.
- Enlaces desde `README.md`, `AGENTS.md`, `IMPROVEMENTS.md` y `MARKET_RESEARCH.md`.

**Sin decidir:** qué se hace. Las existencias y la conexión con un asistente de IA tocan el §4 de `InsightFlow.md`.

**Límites:** Capterra, G2 y TrustRadius rechazan la lectura automática, y no se han encontrado opiniones sobre los informes de los programas españoles. No cambia el código.

### 108 · 27/12/2026 · Los dos PDFs, al día

**Pedido por el usuario:** actualizar el manual de uso y la documentación del código, que se habían quedado en la entrada 98.

**Qué se hizo**
- **`InsightFlow - Manual de uso.pdf`,** 27 páginas (antes, 18): el diseño y el logo nuevos, el móvil y la tablet, y las mejoras de la entrada 107. Dos capítulos nuevos: «Tiendas, vendedores y horarios» e «Informe, objetivos y cuadrar cifras».
- **`InsightFlow - Documentacion del codigo.pdf`,** 150 páginas (antes, 108): reglas de cálculo de D79 a D97, permisos, verificación en dos pasos, claves de subida, registro con prueba, empresa de ejemplo, presentación y las 11 carpetas nuevas del frontend. Tiene los 109 endpoints y las 21 tablas. Describe el commit `8967125`.
- **Capturas** del manual, rehechas con `demo/manual.config.ts`, con 12 nuevas. Las de margen, tiendas, horarios, objetivos e informe usan la empresa de ejemplo.
- `referencia.py` conoce los permisos de las rutas nuevas y lee `frontend/src/landing`.

**Cómo se ha comprobado:** vistas todas las páginas del manual y, del otro PDF, las escritas a mano, la base de datos y la API hasta la página 40, y una muestra del resto. `tsc` y el linter pasan. No cambia el código de la aplicación, así que no se han repetido sus tests.

**Límites:** los pasos de la verificación en dos pasos, el correo y el registro abierto se explican sin captura, porque dependen de la configuración.

### 107 · 27/12/2026 · Veinte mejoras, hechas con varios agentes

**Commits:** de `9d71af7` a `acf5530`, y este. Uno por mejora, más los de juntarlas.

**Pedido por el usuario:** hacer todas las mejoras de la lista propuesta (`IMPROVEMENTS.md`), con un agente principal que reparte el trabajo, el modelo más económico para cada parte y un registro escrito del consumo. Aprobó antes las reglas que cambian cifras, la prueba de 30 días, que el informe solo llegue a miembros y los commits en `master`, sin push.

**Qué se hizo**

| Mejora | Qué hace | Decisión |
|---|---|---|
| 4 · Márgenes | Coste al importar; margen en el panel, productos, categorías y tiendas, si al menos el 50 % de las ventas trae coste | D79 |
| 17 · Tiendas, canales y vendedores | Pantalla propia y filtro en los análisis | D80 |
| 18 · Horarios | Días y horas de venta | D81 |
| 29, 28 y 10 · Productos | Los que sostienen el negocio, los que se están parando y los que se compran juntos | D82 a D84 |
| 30 · Gasto de un cliente | A 3, 6 y 12 meses de su primera compra | D85 |
| 32, 26 y 35 · Uso diario | Más periodos y otras fechas para comparar, buscador con página de cada pedido, y ordenar tablas | D86, D87, T55 |
| 5 · Objetivos | Por mes y moneda, con lo que se lleva | D89 |
| 7 y 25 · Informe | Mensual para imprimir, y por correo cada semana o mes, solo a miembros | D90 |
| 27 · Cuadrar | Por qué no coincide el total con el del programa de la tienda | D91 |
| 21 · Empresa de ejemplo | Con ventas inventadas, y los primeros pasos | D92 |
| 13 · Importación automática | Subir archivos desde otro programa con una clave (`AUTOMATIC_IMPORT.md`) | D93 |
| 22 · Registro abierto | Cuenta de prueba de 30 días y después solo consulta. Apagado | D94 |
| 14 · Dos pasos | Código del móvil al entrar, opcional para cada usuario | D95 |
| 34 · Descargar todo | Un ZIP con las ventas, los archivos y los perfiles | D96 |
| 20 · Plantillas | Shopify, WooCommerce y PrestaShop | D97 |
| 36 · Ayuda | Dudas frecuentes y correo de contacto | D98 |

- **Dependencias nuevas** (T54): `cryptography`, para cifrar el secreto de los dos pasos, y `segno`, para su código QR.
- **Base de datos de trabajo:** migrada a `f2a9c6d4e1b7`, con copia de seguridad comprobada antes (`20261227T050558Z`) y un ensayo previo sobre otra copia. Las 541.909 líneas y su total no cambian.
- **Capturas** del README y de la presentación, rehechas, con cuatro nuevas.
- **Cómo se repartió, tokens y tiempo:** [`AGENT_RUN_2026-12-27.md`](AGENT_RUN_2026-12-27.md).

**Cómo se ha comprobado**
- Backend, 2279 tests; aceptación con Online Retail, 15, con las cifras de referencia sin cambios; frontend, 516; punta a punta, 58.
- Los análisis nuevos, con 541.909 líneas: menos de 1,4 s la primera vez y unos 0,02 s después.
- Las pantallas nuevas, en Chrome a 320, 390, 768, 1024 y 1280 px, en claro y en oscuro: ninguna se sale. Con pantalla táctil, todo lo que se pulsa mide 44 px, salvo los enlaces dentro de un texto. El informe, también en papel (A4, dos páginas).

**Problemas encontrados al juntar y revisar**
- «Productos que se están parando» y el gasto por cliente no hacían caso del filtro de tienda: cada parte estaba bien por separado. Corregido, con test.
- Un pedido de Shopify devuelto entero restaba también el envío y dejaba ventas negativas. Corregido, con test.
- El margen quedaba fuera de la vista en la tabla de tiendas, y la última columna de otras tablas, cortada. Ahora los títulos largos van en dos líneas.
- Cinco pruebas de punta a punta fallaban por esperar las pantallas de antes. Actualizadas.

**Sin comprobar**
- El envío con un servidor de correo de verdad (informes, confirmar una cuenta).
- Las plantillas con archivos reales de Shopify, WooCommerce y PrestaShop: se hicieron con su documentación.
- Un móvil de verdad y Safari. El ZIP de todos los datos con el almacén S3.

**Pendiente**
- Para activar los dos pasos, el registro o el correo de contacto hay que añadir sus líneas a `.env` (`NEXT_STEPS.md`, apartado 2).
- Antes de abrir el registro: condiciones de uso, política de privacidad, HTTPS y correo. La prueba se puede repetir con otro email (D94).
- Los dos PDFs de `docs/manuals/` no recogen nada de esto.

### 106 · 27/12/2026 · Qué ofrecen las aplicaciones parecidas, y doce mejoras más

**Commit:** este.

**Pedido por el usuario:** una lista de funcionalidades basada en aplicaciones parecidas y en las opiniones de sus usuarios.

**Qué se hizo**
- `docs/MARKET_RESEARCH.md`: comparación con Metorik y Putler, y las quejas que se repiten en reseñas y foros de Lifetimely, Shopify, Square y otras, con sus enlaces.
- Doce mejoras nuevas en `IMPROVEMENTS.md`, de la 25 a la 36, y un orden propuesto con todas. Sin decidir.

**Verificación:** se buscó en el código que ninguna estuviera ya hecha. No cambia nada de la aplicación.

**Límites:** Capterra y GetApp no se pudieron abrir, las reseñas son pocas, y de los programas usados en España hay muy poca información.

### 105 · 27/12/2026 · Página de presentación, y mejoras para más clases de usuario

**Commit:** este.

**Decidido por el usuario:** una página para enseñar el producto a futuros clientes, con los colores y la letra de la aplicación y fácil de rediseñar. Va en la dirección principal, y su botón pide una demo por correo (T53).

**Qué se hizo**
- **La página** (`src/landing/`): qué es, con el panel de verdad; cómo encajan las columnas de tres archivos distintos en los mismos campos; cinco preguntas con la pantalla que contesta cada una; los cuatro roles; dudas, y cómo pedir una demo. Sin dependencias nuevas.
- **Direcciones:** `/` es la presentación para quien no ha entrado, y `/entrar`, el formulario. Quien ha entrado va a sus empresas, como antes.
- **Para cambiarla después:** los textos están en `content.ts`, cada sección en su archivo y las medidas en variables. La guía es `docs/LANDING.md`.
- **Sus imágenes** las hace `npm run demo:capturas`: seis pantallas, para ordenador y móvil, en claro y en oscuro (24 archivos, unos 2 MB; cada visita descarga solo las que ve).
- **La aplicación se carga aparte** de la presentación. Antes iba todo en un paquete.
- **Contacto:** `VITE_CONTACT_EMAIL`. Vite lee ahora el `.env` de la raíz, y a la página solo pasan las variables que empiezan por `VITE_`.
- **Mejoras propuestas:** ocho nuevas, de la 17 a la 24, en el apartado E de `IMPROVEMENTS.md`. Sin decidir.

**Verificación**
- 22 tests nuevos del frontend: 375 en verde, con build y lint sin avisos.
- Cuatro pruebas de punta a punta nuevas: 47 en verde.
- La página, a 320, 390, 768, 1024, 1280 y 1440 px, en claro y en oscuro: nada se sale, y en el móvil y la tablet todo lo que se pulsa mide 44 px o más. También con el teclado, y con y sin correo de contacto.

**Problemas encontrados**
- La prueba de recuperar la contraseña comprobaba que una sesión se cierra recargando `/`, que ahora enseña la presentación. Lo comprueba en `/entrar`.

**Sin comprobar:** un móvil de verdad y Safari.

### 104 · 24/12/2026 · El logo «Confluencia», en toda la aplicación

**Commit:** este.

**Decidido por el usuario:** de las cuatro propuestas (entrada 103), la B, puesta en toda la web (T52).

**Qué se hizo**
- **En la aplicación:** barra lateral, columna de iconos de la tablet, cabecera del móvil, entrada, recuperar la contraseña, invitación y elegir empresa. Todas usan `BrandMark` y la clase `.brand`; antes había tres versiones del nombre, cada una con su espaciado.
- **Entrada:** el panel azul lleva el logo en grande, en lugar de las barras del anterior.
- **Iconos:** `favicon.svg` (claro y oscuro), `favicon.ico` para los navegadores que no admiten SVG, y `apple-touch-icon.png` para la pantalla de inicio del móvil.
- **Dibujo para tamaños pequeños:** con los canales más anchos. Con el original se cerraban a 16 px.

**Verificación**
- Cuatro tests nuevos: 353 en verde, con build y lint sin avisos. Uno falla si el icono de la pestaña y el logo de la aplicación dejan de ser iguales.
- Las 43 pruebas de punta a punta, en verde.
- La entrada, elegir empresa y el panel, a 320, 390, 820, 1024, 1280 y 1440 px, en claro y en oscuro: nada se sale de la pantalla.
- Las 18 capturas del README, rehechas de una vez con `npm run demo:capturas`.

**Sin comprobar:** el icono en un móvil de verdad y en Safari, y si el logo se parece a una marca registrada.

### 103 · 24/12/2026 · Cuatro propuestas de logo

**Commit:** este.

**Objetivo:** el usuario pidió varios logos distintos para la aplicación, hechos con la skill `logo-design`.

- Cuatro propuestas en `docs/logos/`, cada una con su símbolo y su logotipo en SVG, y una lámina con todas (`propuestas.png`): «Puente», «Confluencia» (la recomendada), «Monograma iF» y «Garza».
- Van en negro a propósito: primero se elige la forma y después el color.
- El nombre está dibujado con las letras de Inter convertidas en trazos. Su licencia (OFL) permite usarla en un logo.
- **Verificación:** vistas a 16, 24, 32 y 48 px, en blanco sobre azul, desenfocadas, del revés y junto a logos de otras aplicaciones de análisis. No se ha comprobado si alguna se parece a una marca registrada.
- **Pendiente:** que el usuario elija una. La aplicación sigue con su icono de siempre.

### 102 · 24/12/2026 · Usuarios de la base de datos de trabajo, desde cero

**Commit:** este.

**Decidido por el usuario:** borrar los dos usuarios que había (`dev@insightflow.local` y `propietario@insightflow.local`), crear de nuevo `dev@insightflow.local` y que se quede con las dos empresas.

- Hecho en una sola transacción, después de una copia de seguridad comprobada (`20261224T122232Z`). Las empresas y las ventas no cambian.
- La carga de Online Retail ya no guarda quién la subió: ese dato se vacía al borrar el usuario.
- La contraseña la pone el usuario con `python scripts/users.py clave dev@insightflow.local`. Sin cambios en el código.

### 101 · 24/12/2026 · Diseño en móvil, tablet y ordenador, y modo oscuro

**Commit:** este.

**Objetivo:** el usuario pidió mejorar el diseño de la aplicación con las nociones de la skill `design-taste-frontend`, y que quede bien en cualquier tamaño de pantalla.

**Decidido por el usuario**
- Mantener el azul y la letra Inter, más cuidados.
- En el móvil, una barra inferior con cuatro secciones y «Más».
- Modo oscuro según el sistema, sin botón.
- Toda la aplicación, sin una portada pública.

**Qué se hizo** (decisión T51)
- **Navegación:** barra lateral en un ordenador, de iconos en una tablet y abajo en un móvil. La lista de secciones está en un solo archivo.
- **Filtros:** una sola barra, `FilterBar`, que en el móvil pliega lo menos usado. Sustituye a `PeriodBar` y `ViewSwitch`.
- **Tablas:** en estrecho, cada fila es una ficha; las de meses se desplazan con la primera columna fija.
- **Modo oscuro:** todos los tokens tienen su valor oscuro. El mapa de color de la retención llega hasta el 50 % del acento, no al 55 %: en oscuro, su texto se quedaba en 4,47:1.
- **Pantallas:** el panel junta sus cifras en un solo bloque; «Clientes» tiene un índice; «Ajustes» y «Miembros» ponen la explicación a un lado y el formulario al otro; la entrada lleva un panel de la marca donde sobra sitio.
- **Detalles:** enlace «Saltar al contenido», icono de la pestaña, y todo lo que se pulsa mide 44 px con el dedo.
- Sin dependencias nuevas. No cambian la API ni ningún indicador.

| Primer dato, en px desde arriba | Antes (móvil / tablet / portátil) | Ahora |
|---|---|---|
| Panel | 1.200 / 781 / 507 | 393 / 480 / 358 |
| Productos | 1.316 / 832 / 538 | 525 / 556 / 412 |

**Verificación**
- `npm test` (349), `npm run build`, `npm run lint` y `npm run e2e` (43), en verde. Nuevo: `e2e/screens.spec.ts`, con un móvil, una tablet y el modo oscuro.
- Capturas de las 13 pantallas revisadas a la vista, con Online Retail. Un script mide en cada una que nada se salga y que lo táctil llegue a 44 px; otro, qué tablas no caben.
- No se pasó `pytest`: no cambia el backend. Solo se ha probado con Chrome, simulando los tamaños: falta mirarlo en un móvil de verdad y en Safari.

**Problemas encontrados**
- Tras recargar una página, el primer filtro que se guarda en la dirección la subía al principio. Lo introdujo este mismo cambio; corregido, con su test.
- Recharts escribe el color de los ejes en el propio elemento, así que las clases no servían: ahora van en `chartFrame.ts`.
- Una captura del modo oscuro salió con el gráfico vacío, a media animación. No es un fallo de la aplicación: se cambió el ancho de la ventana sin parar en seis páginas a la vez y las barras siempre terminan bien. El recorrido de las capturas ya va sin animaciones. Ese cambio no se ha probado con el recorrido entero: `oscuro.png` se rehízo aparte.

**Documentación:** `DECISIONS.md` (T51), `AGENTS.md` (apartado 4b), `README.md` y `NEXT_STEPS.md`. Capturas de `docs/screenshots/` rehechas, con dos nuevas: `tablet.png` y `oscuro.png`. Los PDFs de `docs/manuals/` no se han tocado: sus capturas y lo que dicen del menú son de antes.

### 100 · 23/12/2026 · Manual de uso y documentación del código, en PDF

**Commit:** este.

**Objetivo:** dos PDFs pedidos por el usuario: un manual para quien usa la aplicación, de unas 15 páginas, y una documentación de todo el código donde cualquier desarrollador pueda buscar.

**Decidido por el usuario**
- La documentación del código va módulo a módulo, no función a función.
- Un solo manual para todos los roles, sin instalación ni comandos.
- La regla de los PDFs va solo en `AGENTS.md`, sin crear un `CLAUDE.md`. «Sustancial» es lo que deje incorrecto alguno de los dos.

**Qué se hizo**
- **`InsightFlow - Manual de uso.pdf`:** 18 páginas, con capturas y quién puede hacer cada cosa.
- **`InsightFlow - Documentacion del codigo.pdf`:** 108 páginas, con índice, marcadores e índice alfabético de archivos, tablas y endpoints. Describe el commit `1760ef7` (entrada 98).
- **Fuentes, en `docs/manuals/fuentes/`:**
  - los textos y los estilos;
  - `referencia.py`, que saca del último commit los endpoints, las tablas, los módulos, la configuración y los tests;
  - `generar.mjs`, que hace los PDFs con el Chrome de Playwright. Sin dependencias nuevas.
- **Capturas:** `frontend/demo/manual.spec.ts`, con Online Retail y personas inventadas. No toca `docs/screenshots/`.
- **La regla,** en `AGENTS.md`, apartado 2: no se actualizan sin que el usuario lo diga, y se pregunta tras un cambio sustancial.

**Verificación**
- En el PDF técnico están los 78 endpoints, las 13 tablas, los 102 archivos de tests y todos los archivos de código, salvo siete `__init__.py` vacíos.
- Las páginas se revisaron a la vista: todas las del manual y una muestra de las del técnico.
- El recorrido de las capturas, `npm run build`, `npm run lint` y Ruff sobre `referencia.py`, bien. No se pasaron `pytest`, `npm test` ni `npm run e2e`: no cambia el código de la aplicación.

**Problemas encontrados**
- `manual.spec.ts` rompía `npm run build`, porque `demo/` se compila sin los tipos del navegador. Se corrigió. Las capturas son de antes de ese arreglo, que solo cambia cómo se dibujan los números rojos; se probó aparte, sin repetir el recorrido entero.
- Otra sesión cambiaba el backend a la vez (entrada 99). Por eso la referencia se lee del último commit y no de la carpeta de trabajo. Los PDFs no recogen esos cambios.

**Documentación:** `AGENTS.md`, `README.md` y `NEXT_STEPS.md`.

### 99 · 23/12/2026 · Los dieciocho errores de la tercera revisión del código

**Objetivo:** corregir los dieciocho errores que encontró otra revisión completa del código, pedida por el usuario. Los detalles (T50) los eligió el asistente y se pueden revisar.

**Qué se hizo**
- **Importar:**
  - Gana el prefijo de pedido más largo, sea cual sea el orden guardado (D64). PostgreSQL los reordena, y con «D» y «DEV» en el mismo perfil una devolución «DEV1» se importaba como pendiente.
  - Una columna de hora con su propia zona la conserva; si contradice a la de la fecha, la fila da error.
  - «10_250» y «1.234,567.890» dan error en vez de leerse como números.
  - Un Excel con cabeceras numéricas, como «2024», se puede importar.
  - Un CSV con los saltos de línea de los Mac antiguos ya no da un error 500.
  - Si el almacén de archivos no responde, la carga espera en la cola (T50).
- **Clientes:**
  - Con clientes que compran casi igual, la pantalla dice por qué no hay segmentos. Antes daba un error en inglés.
  - Los segmentos calculados mientras se confirma una carga ya no se guardan como si fueran los actuales.
  - El filtro por segmento deja de aplicarse donde no hay segmentos.
- **Sesión y errores de la API:**
  - Confirmar con la contraseña tiene el mismo límite de intentos que el login (T50).
  - Cerrar la sesión con otra petición en marcha ya no da un error 500.
  - Un carácter nulo en cualquier texto da un 422 explicado.
  - Un perfil antiguo que ya no es válido se puede archivar y recuperar, y al abrirlo se dice qué pasa.
- **Pantallas:**
  - Un fallo al refrescar en segundo plano no quita lo que se está viendo, como un perfil a medio escribir.
  - Con la sesión caducada, «Miembros» lleva al login.
  - Si el perfil se crea pero falla la lectura del archivo, al reintentar solo se repite la lectura.
  - Los gráficos no enseñan los datos de otro país, región o producto bajo el nombre nuevo, ni etiquetan los días como meses mientras llega la respuesta.
  - El archivo no se vuelve a subir cada vez que la ventana recupera el foco.

**Verificación**
- Backend 1749, aceptación 15, frontend 335 y punta a punta 39, con el build y los linters sin avisos.
- Cada error tiene al menos una prueba que falla con el código anterior y pasa con el arreglo.
- **Sin prueba propia:** el mismo cambio en `AuthGate`, que ya no se refresca en segundo plano, y la agrupación del gráfico en «Categorías».

**Problemas encontrados**
- El error de «Miembros» solo aparece si `/auth/me` es la última respuesta en llegar. El primer test pasaba con el código anterior; se cambió para fijar ese orden.
- El test del carácter nulo hacía cuatro peticiones con una misma sesión de base de datos, que se quedaba rota tras la primera. En la aplicación cada petición tiene la suya. El test va ahora por casos.

**Datos ya guardados:** en la base de datos de trabajo no hay ninguna carga afectada por los errores de los prefijos o de la hora, según una consulta de solo lectura. El único perfil con prefijos de pedido tiene uno solo, y ninguna carga usa una columna de hora.

No se ha comprobado si hay importes con guiones bajos o separadores mal puestos.

**PDFs de `docs/manuals/` (entrada 100):** no recogen estos cambios, pero nada de lo que dicen queda incorrecto.

**No incluido:** ninguna pantalla ni endpoint nuevos. Archivar y recuperar un perfil responden ahora sin su definición; el frontend no la usaba.

### 98 · 23/12/2026 · Los once errores de la segunda revisión del código

**Objetivo:** corregir los once errores que encontró una revisión completa del código, pedida por el usuario. Los detalles (T47 a T49) los eligió el asistente y se pueden revisar.

**Qué se hizo**
- **Importar (T47):**
  - «1.234» con coma decimal ya no se lee como 1,234: da error si el perfil no declara el punto como separador de miles.
  - Un identificador de línea repetido en todo el archivo ya no genera mensajes que crecen con el cuadrado de las filas.
  - Un Excel dañado se explica (422) en vez de dar un error 500, y no deja el archivo en la carpeta temporal.
  - El número de fila de un CSV cuenta las líneas en blanco.
- **Copias y borrados (T48):**
  - Un archivo original dañado en las copias se repone, y no se da por bueno.
  - Una copia ilegible no impide usar las demás.
  - Un borrado que S3 no completa es un error y se reintenta.
- **Pantallas (T49):**
  - Una pantalla que falla se explica, sin dejar la página en blanco.
  - Si no se puede cerrar la sesión, se dice.
  - Los errores 4xx no se reintentan.
  - Tras un error se puede volver a elegir el mismo archivo.

**Verificación**
- Una prueba o más por error, y todas fallaban antes del arreglo.
- Backend 1706, aceptación 15, frontend 323 y punta a punta 39.
- Veintiún errores provocados en una copia. Las pruebas detectaron veinte a la primera; para el otro, el mensaje con seis filas repetidas, faltaba un caso, que se añadió.
- Leer un CSV de 500.000 filas tarda lo mismo que antes (0,84 s).

**Problemas encontrados**
- La primera versión del número de fila contaba el doble en `tpv_tienda_cases.csv`, que acaba sus líneas en `\r\r\n`. Se detecta y se lee como antes (T47).
- La revisión daba también por mal el número de fila tras un texto entre comillas con saltos de línea. Es el que enseña una hoja de cálculo, lo que promete `IMPORT_FORMAT.md`: se deja y se documenta.
- Al releer el cambio apareció otro caso: en un archivo separado por tabuladores, las filas finales de solo separadores se tomaban por líneas en blanco. Corregido, con su prueba.
- En una captura se vio que el aviso de «No se ha podido cerrar la sesión» quedaba por debajo del borde de la ventana. Ahora va encima de los botones.

**Para revisar:** las cargas hechas con coma decimal y sin separador de miles en el perfil pueden tener importes o unidades divididos entre 1.000, si el archivo traía puntos de miles. No se corrigen solas: hay que revertirlas y volver a importarlas con el perfil corregido.

**No incluido:** los errores menores, los cambios de estructura y las malas prácticas de la misma revisión.

### 97 · 22/12/2026 · Devoluciones y descuentos

**Objetivo:** la mejora 11 de `IMPROVEMENTS.md`, pedida por el usuario.

**Qué se hizo**
- **Regla (D78):** el usuario decidió dos detalles que faltaban. Los productos con menos de 10 ventas salen con sus importes, pero sin tasa. Los descuentos ya restados en el precio se enseñan aparte y solo los de las ventas.
- **API:** `GET …/returns`, con el total de cada moneda, y `/evolution`, `/products` (por páginas) y `/categories`. Todos aceptan el filtro por país y región.
- **Pantalla:** «Devoluciones», en el menú tras «Países»: la tasa, lo devuelto, lo anulado y lo descontado; la cuenta desde lo vendido hasta las ventas netas; el reparto en el tiempo, y la lista por producto o por categoría.
- El cursor de las listas ordenadas por una cifra y el nombre más frecuente de un producto (D35) se comparten ahora entre los análisis que los usan, en vez de repetirse.

**Verificación**
- Backend 1647, aceptación 15, frontend 306 y punta a punta 39. Veintitrés errores provocados, 13 en la API y 10 en la pantalla, todos detectados.
- Con Online Retail, coincide con un cálculo aparte, en Python, desde todas las líneas: el total, los 13 meses y los 1.938 productos en los dos órdenes; y lo mismo con el filtro de Francia (111 productos). Se vendió por 10.271.433,06 GBP, se anularon 478.724,18 y se descontaron 5.696,22: quedan 9.787.012,66, las ventas netas del panel. La tasa es del 4,7 %.
- Los productos tardan unos 2,6 s la primera vez, y lo demás menos de 1 s.
- Captura nueva, `devoluciones.png`, y rehechas las que enseñan el menú, que tiene un enlace más.

**Problemas encontrados**
- El descuento en el precio se guarda como viene en el archivo, con impuestos si sus precios los llevan, mientras que las ventas se cuentan sin ellos. No se convierte ni se da como porcentaje, y la pantalla lo dice.
- **Pruebas de pantallas que fallaban a veces.** Con 16 procesos a la vez, cargar Recharts tardaba unos 5 s y paraba la página hasta 3 s, lo máximo que espera `findBy…`. Fallaban unas u otras; es la causa probable de los dos fallos sueltos de la entrada 96, que no se pudieron reproducir. Los tests de pantallas con gráficos importan ahora `src/test/charts.ts`, que la carga antes de empezar. Antes fallaban dos de cada tres pasadas; después, ninguna de cuatro.
- En la captura se vieron dos detalles: el selector «Ordenar por» se estiraba a todo el ancho, y el gráfico no avisaba de los meses incompletos. Corregidos.
- El equipo se suspendió con las pruebas en marcha y el recorrido de las capturas se cortó. Se repitió entero.

**No incluido:** las listas no se pueden exportar (D72 no las nombra).

### 96 · 22/12/2026 · Retención: cuántos clientes vuelven

**Objetivo:** la mejora 8 de `IMPROVEMENTS.md`, pedida por el usuario.

**Qué se hizo**
- **API:** `GET …/cohorts` (D77): los clientes por mes de su primera compra, cuántos son y qué parte compra en cada uno de los 12 meses siguientes.
- **Pantalla:** la sección «Cuántos clientes vuelven» en «Clientes», debajo de los nuevos y recurrentes. Un mapa de calor de un solo color con la cifra en cada celda. Marca los meses sin terminar y los grupos del principio de la historia.

**Verificación**
- Backend 1617, aceptación 15, frontend 296 y punta a punta 38. Doce errores provocados en la consulta, todos detectados.
- Con Online Retail, los 13 grupos coinciden con un cálculo aparte, en Python, desde las 396.374 ventas con cliente: tamaños, recuentos y porcentajes. Los tamaños son los clientes nuevos de cada mes (D37) y suman los 4.335. Tarda 0,3 s la primera vez.
- Captura nueva, `retencion.png`, y `clientes.png` rehecha.

**Problemas encontrados**
- La primera versión de la tabla se cortaba en una ventana de 1280 px: se vio en la captura y se estrecharon las celdas.
- El recorrido de las capturas daba 5 segundos a los segmentos y falló con el equipo cargado: ahora espera hasta un minuto, como con los demás cálculos.

**No incluido:** la tabla no se puede exportar (D72 no la nombra).

### 95 · 22/12/2026 · Clientes que se están perdiendo

**Objetivo:** la mejora 9 de `IMPROVEMENTS.md`, pedida por el usuario. Con ella termina el grupo de uso diario (1, 2, 3 y 9).

**Qué se hizo**
- **Regla (D76):** el usuario decidió tres detalles que faltaban, con su efecto medido en Online Retail: contar días de compra, el gasto de los 12 meses hasta la última compra y dejar de avisar a los 12 meses.
- **API:** `GET …/customers/lapsing`, por páginas y con el total.
- **Pantalla:** una sección en «Clientes», antes de la lista, con cada cuánto compraba cada uno, cuánto lleva sin comprar y su gasto. Enlaza con la ficha.

**Verificación**
- Backend 1603, aceptación 15, frontend 293 y punta a punta 38. Nueve errores provocados: los tests detectaron ocho, y el noveno era un `DISTINCT` que sobraba en la consulta y se quitó.
- Con Online Retail, la lista entera (219 clientes de 4.335) coincide con un cálculo aparte, en Python, desde las 404.990 líneas: clientes, días de compra, intervalo, última compra y gasto. Tarda 0,4 s la primera vez.
- Captura nueva, `perdidos.png`.

**No incluido:** la lista no se puede exportar (D72 no la nombra).

### 94 · 22/12/2026 · También se compara si los datos empiezan el primer día del otro periodo

**Objetivo:** resolver lo que quedó pendiente en la entrada 93. El usuario aprobó cambiar la regla 6 de D24 (D75).

**Qué se hizo:** `indicators.summary` compara el día en que empiezan los datos, en la zona de la empresa, y no la hora de la primera venta.

**Verificación**
- Seis tests nuevos; cuatro fallaban antes del cambio y los otros dos vigilan que un día de retraso siga sin comparación.
- Backend 1582, aceptación 15, frontend 291 y punta a punta 38.
- Con Online Retail, del 1 al 9 de diciembre de 2011 frente a 2010, que antes no se podía comparar: 441.337,83 GBP frente a 401.758,60 (+9,9 %). Coincide con pedir 2010 directamente.
- Las capturas no cambian de contenido y se dejaron como estaban.

### 93 · 22/12/2026 · Comparar con el mismo periodo del año anterior

**Objetivo:** la mejora 3 de `IMPROVEMENTS.md`, pedida por el usuario (D74).

**Qué se hizo**
- **API:** `compare=previous|year` en `GET …/indicators`. Los motivos de «sin comparación» y «sin variación» nombran el periodo elegido.
- **Panel:** selector «Comparar con». La elección va en la dirección (`comparar=anual`).

**Verificación**
- Backend 1576, aceptación 15, frontend 291 y punta a punta 38. Hay tests de año bisiesto y de historia incompleta. Cinco errores provocados, todos detectados.
- Con Online Retail, del 2 al 9 de diciembre de 2011 frente a 2010: 391.390,36 GBP frente a 344.457,50 (+13,6 %). El periodo comparado es idéntico al que da la API al pedirlo directamente, también filtrando por Francia.
- Capturas rehechas.

**Pendiente de decidir:** la comparación exige que los datos empiecen antes del otro periodo (D24, regla 6). Si empiezan ese mismo día, después de medianoche, no se compara, y el mensaje («los datos empiezan el 01/12/2010 y no cubren entero… (01/12/2010 – 09/12/2010)») confunde. Ya pasaba con el periodo anterior. No se cambia sin el usuario, porque altera resultados.

### 92 · 22/12/2026 · Ficha de cliente

**Objetivo:** la mejora 2 de `IMPROVEMENTS.md`, pedida por el usuario (D73).

**Qué se hizo**
- **API:** `…/customers/detail`, `documents`, `products` y `segment`. Los indicadores y los productos salen de las funciones del panel y de «Productos», con las líneas de ese cliente.
- **Pantalla:** cada cliente de la lista enlaza con su ficha: cifras, última compra, segmento, evolución, productos y documentos. Se abre con toda su historia; el segmento es el del periodo de «Clientes», que va en la dirección. Al volver, «Clientes» conserva el periodo y el lugar.
- **Sin migración:** el cliente con más líneas de Online Retail (7.983) se consulta en unos 50 ms sin un índice propio.

**Verificación**
- Backend 1566, aceptación 15, frontend 290 y punta a punta 38. Siete errores provocados en la API: los tests detectaron seis, y se añadió uno para el séptimo.
- Con Online Retail, la ficha de 55 clientes coincide con su fila en la lista en ventas netas, pedidos, última compra y días. Los documentos del primero suman sus ventas netas. La ficha tarda unos 0,3 s, y el segmento, alrededor de 1 s la primera vez.
- Captura nueva, `cliente.png`.

**Problemas encontrados:** la primera pasada de punta a punta dio 4 fallos. La prueba nueva esperaba dos pedidos donde hay un solo tique; al pararse dejó una carga sin revertir, y eso hizo fallar las otras tres. Corregida la prueba, pasan las 38.

### 91 · 22/12/2026 · Exportar a Excel y CSV

**Objetivo:** la mejora 1 de `IMPROVEMENTS.md`, pedida por el usuario (D72).

**Qué se hizo**
- **API:** `…/export` en productos, categorías, países, regiones y clientes, en CSV o Excel, con los mismos filtros que su tabla y todas las filas. Permiso nuevo `export`: todos menos los lectores.
- **Pantallas:** botones «Excel» y «CSV» sobre cada una de las cinco tablas. Un lector no los ve.
- **Seguridad:** un texto que parece una fórmula («=1+1») se guarda como texto.

**Verificación**
- Backend 1540, aceptación 15, frontend 283 y punta a punta 37, que incluye descargar un CSV de verdad y que un lector recibe un 403.
- Con un año de Online Retail, los totales de productos (3.771 filas) y de países coinciden con los de pantalla. Los archivos tardan entre 0,4 y 2,3 s.
- Capturas rehechas.

**Problemas encontrados:** en la batería completa falló un test que aún esperaba los permisos antiguos del analista. Se actualizó y se repitió su archivo, no la batería entera.

**Sin comprobar:** los archivos se han leído con programas, no abriéndolos en Excel.

### 90 · 22/12/2026 · Las pruebas de punta a punta esperan a la sección nueva

**Problema:** al subir las entradas 87 a 89 (`dd15247`), GitHub pasó el backend y el frontend, y falló la punta a punta. Reproducido en un contenedor Linux: 4 fallos. La prueba de «Clientes» elegía el país cuando «Productos» seguía en pantalla, y eso anulaba el cambio de sección. Los otros tres desaparecieron al corregirlo.

**Arreglo:** al ir a una sección, las pruebas esperan a que el menú la marque como la actual, y no solo a hacer clic. Es la misma clase de fallo de la entrada 86, ahora resuelta para todas. La aplicación no cambia.

**Verificación:** las 36 pasan cuatro veces en Linux y una en Windows.

### 89 · 22/12/2026 · Documento de mejoras y migración de la base de datos de trabajo

**Qué se hizo**
- **Mejoras:** [`IMPROVEMENTS.md`](IMPROVEMENTS.md), con 16 mejoras más allá de la especificación, sus instrucciones y la decisión del usuario en cada una. 15 se harán, empezando por exportar, la ficha de cliente, la comparación con el año anterior y los clientes que se pierden; la previsión queda aplazada. Ninguna está implementada.
- **Migración `9c2e7b41d8a5`** aplicada a la base de datos de trabajo, con permiso del usuario y una copia comprobada antes (`20261222T132045Z`).

**Verificación:** antes y después de migrar hay lo mismo: 2 empresas, 2 usuarios, 2 perfiles, 1 carga y 541.909 líneas con el mismo importe.

### 88 · 22/12/2026 · Filtro por país y región, y las mejoras aplazadas

**Objetivo:** hacer todo lo que quedaba según los documentos, salvo el despliegue, que el usuario ha dejado para más adelante. Las dudas se le preguntaron antes (D67 a D71).

**Qué se hizo**
- **Filtro por lugar (D67):** país y región en el panel, «Clientes» y «Productos». Desde «Países», cada región enlaza con sus productos.
- **Resultados guardados (D68):** tabla `analysis_results`, migración `9c2e7b41d8a5`.
- **Líneas repetidas entre archivos (D69):** `GET …/imports/{id}/overlaps` y el aviso en la revisión.
- **Opciones avanzadas de un perfil ya creado (D70):** en «Corregir el perfil».
- **Copia diaria (D71):** tarea de Windows a las 14:00, creada con permiso del usuario y ejecutada una vez: la copia se hizo bien. Al ser del mismo día, sustituyó a la de antes de migrar (`20261222T095918Z`), como manda D65.
- **Correo (D71):** comando de prueba y guía. Sigue sin configurar.
- **Punta a punta:** descartar una carga repetida, el filtro por país y que un lector no puede importar.
- **Al confirmar o revertir una carga** se vuelven a pedir todos los análisis; antes, solo los del panel.
- Las capturas del README, rehechas.

**Tiempos** con Online Retail, un año, la primera vez y repetido: segmentos 1,4 s y 0,02 s; distribución 1,0 s y 0,02 s; países 0,95 s y 0,02 s; panel del Reino Unido 0,5 s y 0,02 s.

**Verificación**
- `pytest`: 1484, con Ruff. `pytest -m dataset`: 15. `npm test`: 280, con lint y build. `npm run e2e`: 36. `alembic check`, sin diferencias.
- Los tests del filtro, los resultados guardados y las líneas repetidas se escribieron junto al código. Para comprobar que vigilan algo, se estropeó el código a propósito y fallaron.

**Problemas encontrados**
- La prueba de restaurar una copia no se puede pasar contra un segundo PostgreSQL: `pg_dump` se ejecuta siempre en el contenedor del proyecto. Se pasa aparte, con el principal.

**Pendiente:** aplicar la migración `9c2e7b41d8a5` a la base de datos de trabajo. Hasta entonces, los análisis fallan en local con el código nuevo. Configurar un proveedor de correo y, si hay otro disco, `BACKUP_DIR`.

### 87 · 22/12/2026 · Los cinco fallos menores de la revisión del código

**Objetivo:** corregir lo que quedaba de la revisión de la entrada 83. Los detalles (T45 y T46) los eligió el asistente y se pueden revisar.

**Qué se hizo**
- **Fechas:** un periodo en los años 1 o 9999 responde 422 con el motivo, en todos los análisis. Antes, error 500.
- **Perfiles:** una codificación o un separador con los que no se puede leer ningún archivo se rechazan al guardar y al inspeccionar. Un perfil así ya guardado no rompe el asistente.
- **Borrado de empresas:** si los archivos de una no se pueden borrar, se reintenta a los 5 minutos y mientras se borran las demás.
- **S3:** el archivo se sube sin transacción abierta (T45).
- **Cookie:** aviso al arrancar la API si `COOKIE_SECURE` está desactivado.

**Verificación**
- Los tests se escribieron antes: 48 de los 50 nuevos se vieron fallar; los otros dos comprueban lo que ya iba bien.
- `pytest`: 1365, con Ruff. `pytest -m dataset`: 15. `npm test`: 255, con lint. `npm run e2e`: 34.

**Pendiente:** nada de la revisión. No hay migraciones nuevas ni cambia la API.

### 86 · 22/12/2026 · Integración continua con GitHub Actions

**Qué se hizo:** `.github/workflows/pruebas.yml` (T44): backend, frontend y punta a punta con cada subida a `master` y en cada pull request. El README enseña si pasan.

**Verificación, antes de subirlo:** el flujo es válido según `actionlint`. En contenedores Linux limpios, con el código del último commit: `pytest`, todo menos la copia y restauración reales, que necesitan Docker; y lint, build, tests y tipos del frontend. Esa prueba de las copias y las de punta a punta se estrenaron en Linux en la primera ejecución en GitHub.

**Primera ejecución en GitHub:** backend (con la restauración real) y frontend, bien; punta a punta, 4 fallos. Reproducidos en un contenedor Linux: el fallo estaba en la prueba de «Productos», no en la aplicación. `getByLabel('País')` también encuentra etiquetas que contienen ese texto, como las de «Países», y fallaba si la página anterior seguía en pantalla. Con `exact: true` pasan las 34, dos veces seguidas; los otros tres fallos eran consecuencia del primero.

### 85 · 22/12/2026 · Tres arreglos antes de publicar la demo

**Objetivo:** lo imprescindible en el código antes de una demo pública: proteger la cuenta compartida, que el trabajador aguante una caída de PostgreSQL y la consulta que tardaba minutos tras una carga grande. D66, T42 y T43 las tomó el asistente y se pueden revisar.

**Qué se hizo**
- **Cuenta compartida (D66):** `SHARED_ACCOUNT_EMAIL`. Solo consulta, y nadie puede cerrarla a los demás.
- **Trabajador (T42):** espera a PostgreSQL y sigue; la carga que tenía a medias se retoma sola.
- **Consulta lenta (T43):** `ANALYZE sales_lines` al guardar cada carga.

**Verificación**
- **Consulta, reproducida antes de arreglarla:** con las líneas de Online Retail recién copiadas a la base de datos de tests, la evolución de clientes nuevos y recurrentes no terminó en 25 s; tras `ANALYZE` (0,25 s), 0,3 s. Los demás análisis también mejoran, pero ya tardaban 1 s.
- **Trabajador:** un test corta de verdad la conexión a mitad de una importación. Sin el arreglo, la carga queda fallida; con él, pendiente de revisar en el segundo intento.
- Los tests se escribieron antes y se vieron fallar. `pytest`: 1315 (16 nuevos), con Ruff. `pytest -m dataset`: 15. `npm test`: 255 (2 nuevos), con lint y build sin avisos. `npm run e2e`: 34.

**Pendiente:** decidir dónde se aloja la demo. No hay migraciones nuevas.

### 84 · 22/12/2026 · Cuatro migraciones aplicadas a la base de datos de trabajo

- **Con permiso del usuario,** `alembic upgrade head` llevó la base de datos de trabajo de `8b90f164643d` a `e83c51d0f6ba`: la categoría y la región (entrada 81), los enlaces para restablecer la contraseña, el borrado de empresas y los perfiles archivados (entrada 82).
- **Copia antes de migrar:** `20261222T095918Z`, en `backups/`, de 13,6 MB y comprobada con `scripts/backup.py comprobar`. Es la primera copia de esta base de datos.
- **Comprobado:** `alembic check` no encuentra diferencias. Hay los mismos datos que antes: 2 empresas, 2 usuarios, 2 perfiles, 1 carga, 541.909 líneas que suman lo mismo y 6.668 incidencias. `/health` responde, y el panel, los productos, las categorías, los países y las regiones se calculan; las ventas netas por país y por región coinciden con las del panel.
- **Sin categoría ni región:** ninguna línea las tiene, porque Online Retail no las trae.
- **Pruebas antes del commit de las entradas 83 y 84:** `pytest` 1299, `pytest -m dataset` 15, `npm test` 253 y `npm run e2e` 34. Con otro programa ocupando unos 6 núcleos, fallaron 4 del frontend y 4 de punta a punta; repetidas sin cambiar el código (las del frontend con `--maxWorkers=3`), pasan todas.

### 83 · 22/12/2026 · Los cuatro fallos críticos de la revisión del código

**Objetivo:** corregir los cuatro fallos que una revisión del código encontró y reprodujo. El usuario pidió corregirlos. Los detalles de T39 a T41 los eligió el asistente y se pueden revisar.

**Qué se hizo**
- **Importación (T39):** una celda que no se puede guardar (número demasiado grande, carácter nulo, identificador de más de 500 caracteres, fecha del año 1 o 9999) es un error de su fila. Antes fallaba la carga entera con «error inesperado».
- **Excel (T39):** se comprueba el tamaño descomprimido antes de abrirlo, y las filas al leerlo.
- **Login (T40):** el intento se cuenta con un solo `UPDATE` antes de mirar la contraseña. Además, 30 fallos por dirección IP cada 15 minutos.
- **Borrado (T41):** el archivo original se borra antes de marcar `purged_at`; si falla, se reintenta a los 5 minutos sin frenar a las demás cargas.

**Verificación**
- Los tests se escribieron antes y se vieron fallar, salvo los del login y el borrado, que se ejecutaron ya con el arreglo porque Docker estaba parado; esos dos fallos se habían reproducido antes con pruebas aparte.
- `pytest`: 1299 (47 nuevos), con Ruff. `pytest -m dataset`: 15. `npm test`: 253, con lint y tipos sin avisos. `npm run e2e`: 34.
- Un Excel de 175 KB que ocupaba la API 28 s se rechaza al instante.

**Problemas encontrados**
- openpyxl rellena los huecos entre filas: una hoja con una fila número 2.000.000.000 no terminaba nunca. Su test se quedaba colgado con el código anterior.
- Dos tests del frontend fallaron con varias suites a la vez y pasaron las dos veces siguientes, en solitario. Es el mismo síntoma ya anotado en `NEXT_STEPS.md`.

**Pendiente:** el resto de la revisión, en «Pendientes conocidos» de `NEXT_STEPS.md`. No cambia la base de datos: no hay migraciones nuevas.

### 82 · 22/12/2026 · Cuentas, correo, borrados, reglas avanzadas y copias de seguridad

**Objetivo:** ocho pendientes que eligió el usuario: contraseña mínima, «He olvidado mi contraseña», invitaciones por correo, copias de seguridad, borrar cuentas y empresas, borrar o archivar perfiles, reglas avanzadas en el asistente y un esquema fijo para el resumen de cada carga.

**Decisiones del usuario:** D58, D59, D61, D63, D64 y D65. D60, D62 y T38 las tomó el asistente y se pueden revisar.

**Qué se hizo**
- **Contraseñas:** 12 caracteres como mínimo en todas las formas de ponerla. Las páginas `/olvide` y `/restablecer#token`, con un enlace de un solo uso (tabla `password_resets`, migración `6a1f0c3b7d24`).
- **Correo:** por SMTP o a una carpeta. La invitación dice si el correo ha salido.
- **Borrar:** la empresa, desde «Ajustes», con 7 días para recuperarla desde «Elige una empresa» (migración `b2d94e7a5f18`); la cuenta, desde el menú de la sesión.
- **Perfiles:** la lista en «Ajustes», para borrarlos, archivarlos o recuperarlos (migración `e83c51d0f6ba`).
- **Asistente:** «Opciones avanzadas» al crear un perfil. La API rechaza además un código de país que no tenga dos letras mayúsculas.
- **Resumen de una carga:** `BatchSummaryOut` en OpenAPI; el frontend ya no escribe su tipo a mano.
- **Copias:** `scripts/backup.py` crea, lista, comprueba y restaura.

**Verificación**
- `pytest`: 1252 (101 nuevos), con Ruff. `npm test`: 253 (21 nuevos), con lint y build sin avisos. `npm run e2e`: 34 (4 nuevas). `pytest -m dataset`: 15.
- **Copias:** un test vuelca una base de datos de verdad, la restaura en otra vacía y comprueba los datos, los archivos y el aislamiento por empresa. No se ha hecho ninguna copia de la base de datos de trabajo.
- **Reglas avanzadas:** el mismo JSON se comprueba en los dos lados: el frontend lo genera y el importador clasifica un archivo con él.
- **Correo:** no se ha enviado ninguno de verdad. Las pruebas de punta a punta los escriben en archivos y abren su enlace; SMTP se prueba con un servidor simulado.

**Problemas encontrados**
- El volcado de PostgreSQL no incluye ni los roles ni la zona horaria de la base de datos: la restauración los pone.
- El cliente de la API esperaba un JSON en toda respuesta que no fuera 204: ahora acepta respuestas sin cuerpo, como el 202 de pedir el enlace.

**Pendiente:** aplicar las cuatro migraciones a la base de datos de trabajo, con permiso; programar las copias y configurar el correo al desplegar.

### 81 · 21/12/2026 · Comparar productos, categorías y ventas por región

**Objetivo:** cerrar lo que faltaba de `InsightFlow.md` §7.2 (comparar productos o categorías) y §7.3 (ventas por región).

**Decisiones del usuario:** D54 (de 2 a 5 productos), D55 (la categoría de cada línea) y D56 (la región dentro de su país). D57 la tomó el asistente y se puede revisar.

**Qué se hizo**
- **Modelo e importación:** `product_category` y `region`, opcionales, en el modelo canónico, los perfiles, las sugerencias por nombre, la prueba del perfil y `sales_lines` (migración `4f7a1c2e9d53`, dos columnas nulas).
- **API:** `GET …/products/comparison`, `…/categories`, `…/categories/comparison`, `…/regions` y `…/regions/evolution`.
- **«Productos»:** casillas «Comparar», el gráfico de líneas con su tabla y el selector «Ver por» productos o categorías. Cada serie conserva su color aunque se quiten otras; los colores se comprobaron con daltonismo y van siempre con leyenda y tabla.
- **«Países»:** el selector «Ver por» países o regiones.
- **Sin datos:** si ninguna venta del periodo trae categoría o región, la pantalla dice cómo tenerla.
- **Asistente:** «Cambiar sus columnas» en un perfil que encaja (D57).
- **Archivo de ejemplo:** `tienda_online_cases.csv` tiene ahora las columnas `Category` y `Region`.

**Verificación**
- `pytest`: 1151 (42 nuevos), con Ruff. `npm test`: 232 (8 nuevos), con lint y build sin avisos. `npm run e2e`: 30 (2 nuevas), con las cifras calculadas a mano.
- `pytest -m dataset`: 15.
- `npm run demo:capturas`: todas las capturas rehechas (ya muestran «Ajustes») y una nueva, `comparacion.png`. Con Online Retail, los análisis nuevos responden en 0,2 a 0,8 s.
- La migración no se ha aplicado a la base de datos de trabajo: necesita permiso del usuario.

**Problemas encontrados**
- En el móvil, la tabla de la comparación ensanchaba la página entera: el título oculto de la columna «Quitar» se salía del recuadro desplazable. Corregido en `.table-wrap`, para todas las tablas, con una prueba de punta a punta que fallaba antes.
- Los puntos del gráfico salían negros: Recharts los dibuja fuera del grupo de su línea. Se vio en la captura, no en los tests.
- **Una consulta se quedó colgada al regenerar las capturas:** la evolución de clientes nuevos y recurrentes (D37, no cambiada aquí), pedida segundos después de confirmar 541.909 líneas, seguía en marcha 4 minutos después. PostgreSQL aún no tenía estadísticas de la tabla recién llena, que calculó 3 s más tarde. Es probable que explique también el fallo suelto de `demo:capturas` de la entrada 78. Queda pendiente (`NEXT_STEPS.md`).

### 80 · 21/12/2026 · Pantalla «Ajustes»: nombre y zona horaria de la empresa

**Objetivo:** que el propietario y los administradores puedan cambiar los datos de la empresa (`InsightFlow.md` §5). La API lo permitía desde la tarea 3.6, pero no había pantalla.

**Qué se hizo**
- **`/empresas/<id>/ajustes`** (`features/settings/`), con su enlace en la barra lateral solo para quien tiene el permiso `manage_company`; a los demás, la dirección les explica quién puede (D53).
- **La zona horaria** se escribe con sugerencias del navegador; la comprueba la API. La pantalla explica qué cambia: las ventas cercanas a medianoche pueden pasar a otro día.
- **Solo se envía lo que cambia.** Al cambiar la zona se olvida lo ya consultado de esa empresa, para no enseñar ni un momento cifras de la zona anterior.
- **La barra lateral se desplaza si no cabe:** con un enlace más, en ventanas de unos 720 px de alto «Cerrar sesión» quedaba cortado.
- La API no cambia. Tampoco hay que recalcular los totales precalculados: van en tramos de 15 minutos, que valen para cualquier zona (`tests/db/test_sales_aggregates.py`).

**Verificación**
- `npm test`: 224 (6 nuevos, que se vieron fallar antes de escribir la pantalla), con lint y build sin avisos. El de la caché se comprobó quitando el borrado: falla.
- `npm run e2e`: 28 (1 nueva, `settings.spec.ts`): una zona que no existe no cambia nada, el cambio sigue al recargar y la empresa queda como estaba.
- El backend no se ha tocado, así que no se ha repetido `pytest`.

**Problema encontrado:** en la prueba de punta a punta, la etiqueta «Nombre» también casaba con «Zona horaria (nombre IANA)»; ahora se busca exacta.

### 79 · 21/12/2026 · Distribución de valor y actividad de los clientes, y orden de la lista

**Objetivo:** completar `InsightFlow.md` §7.4. Faltaban la «distribución de valor y actividad» y los «clientes con mayor importe acumulado»: la lista existía, pero solo por identificador.

**Decisiones del usuario:** D50 (valor por décimas partes), D51 (actividad por pedidos y última compra) y D52 (la lista abre por ventas netas).

**Qué se hizo**
- **API:**
  - `GET …/rfm/distribution`, nuevo, en `app/services/customer_distribution.py`. Usa los clientes y las medidas del RFM, así que las cifras cuadran con él; sin RFM, da su mismo motivo;
  - `GET …/segments/customers` acepta `order` (`net_sales`, por defecto; `orders`, `last_purchase` o `customer`). El cursor guarda la clave de orden y solo vale con el mismo orden y filtro. `GET …/rfm/customers` no cambia: sigue por identificador.
- **Pantalla «Clientes»:** la sección «Distribución de valor y actividad», con una barra en cada porcentaje, y «Ordenar por» encima de la lista, cuyo título dice en qué orden está.
- **Riesgo evitado de paso:** la lista venía ordenada por PostgreSQL y las páginas se cortaban comparando en Python. En esta instalación los dos ordenan igual, así que no fallaba; con un PostgreSQL que ordene mayúsculas y minúsculas de otra forma se habrían podido saltar clientes. Ahora la misma clave ordena y corta.

**Verificación**
- `pytest`: 1109 (38 nuevos), con Ruff. `npm test`: 218 (4 nuevos), con lint y build sin avisos. `npm run e2e`: 27, con las cifras del TPV calculadas a mano.
- `npm run demo:capturas`: captura nueva, `distribucion.png`, y `clientes.png` al día; las demás no cambian de contenido y se dejaron como estaban. La captura enseñó que, a 1.280 px, las tablas de actividad cortaban su última columna, y que a las cabeceras de fila les faltaba la línea separadora: corregido.
- **Con Online Retail** (12 meses, GBP, base de datos de trabajo en solo lectura), 1,1 s: 4.245 clientes. Los 425 con más ventas netas reúnen el 59,8 %; la mitad con más ventas, el 91,8 %. 1.499 clientes (35,3 %) hicieron un solo pedido y suman el 6,8 % de las ventas; los 86 con más de 20 pedidos, el 30,2 %. Los tramos suman 4.245 clientes, y 1.499 con un pedido es la misma cifra que da la puntuación F del RFM.
- La suite de aceptación (`pytest -m dataset`) no se ha repetido: no cambian la importación ni los indicadores.

### 78 · 20/12/2026 · Analistas que importan, tarea 3: pruebas de punta a punta, captura y documentos

**Qué se hizo**
- **`e2e/members-analysts.spec.ts`, 5 pruebas en orden:**
  - Bruno entra en la empresa de Ana como analista; de entrada no ve «Importar», y la dirección de importar le dice que el propietario puede permitirlo;
  - Ana marca «Los analistas pueden importar» en «Miembros»;
  - Bruno importa el archivo del TPV con el perfil que ya hay, sin opciones de crear ni corregir perfiles;
  - confirma la carga, no ve «Revertir», y la API le responde 403 si lo intenta;
  - Ana la revierte, desmarca el ajuste y Bruno deja de ver «Importar»; al final, Ana quita a Bruno.
- **Orden de las pruebas.** Comparten la base de datos y Playwright ejecuta los archivos de uno en uno, por orden alfabético. Esta va después de `import.spec.ts`, que crea el perfil del TPV, y deja la empresa como la encontró, porque `members.spec.ts` y `wizard.spec.ts` cuentan con ello. Está explicado en su comentario y en `AGENTS.md`.
- **`freshPage` e `invite`** pasan de `members.spec.ts` a `e2e/helpers.ts`, para usarlos en las dos.
- **Captura `miembros.png`** rehecha, con la tarjeta «Importar datos». Las demás capturas solo cambiaban en detalles como la hora de subida, y se dejaron como estaban.

**Problema encontrado y corregido: la casilla volvía atrás un instante.** La primera ejecución falló: Playwright vio que la casilla no cambiaba al marcarla. Pasaba dos veces:
- **En el mismo clic.** La casilla está controlada por React y mostraba el estado de la mutación, que llega un poco después: mientras tanto, React la devolvía a su valor anterior.
- **Al terminar de guardar.** Hasta que llegaba la empresa vuelta a pedir, la casilla mostraba el valor antiguo.

Ahora la casilla guarda lo elegido en el mismo clic; al guardar, la respuesta (la empresa con el ajuste nuevo) se pone en la caché antes de volver a pedir la lista; y si no se puede guardar, vuelve a como estaba. Tres tests nuevos reproducían cada caso antes de corregirlo, y cada uno falla si se quita su parte de la corrección.

**Verificación**
- **Suites:** frontend 214, con build y lint sin avisos; punta a punta 27, en tres ejecuciones seguidas tras la corrección. El backend no cambia desde la entrada 75 (1071).
- **Recorrido de las capturas** (`npm run demo:capturas`): de cuatro ejecuciones, una falló y no guardó el motivo; las otras tres pasaron. No se ha podido reproducir: queda anotado.

### 77 · 20/12/2026 · Analistas que importan, tarea 2: la interfaz

**Qué se hizo**
- **Los botones salen de la API.** `src/permissions.ts` ya no repite la tabla de D19 (resuelve lo anotado en T29). Consulta `company.permissions`, que la API calcula con el rol y el ajuste de la empresa: `canImport`, `canRevert`, `canManageProfiles` y `canManageMembers`.
- **El analista al que la empresa deja importar:**
  - ve «Importar» en el menú, el asistente, y «Confirmar la carga», «Descartar la carga» e «Importar otro archivo»;
  - no ve «Revertir la carga»;
  - en el asistente elige entre los perfiles que encajan. De los que no encajan ve el motivo, pero no «Corregir el perfil», ni «Crear un perfil nuevo», ni las plantillas (que ni siquiera se piden a la API). Si ninguno encaja, o la empresa no tiene perfiles, le dice que lo pida al propietario o a un administrador.
- **Un analista sin el ajuste** que abre la dirección de importar lee que el propietario puede permitirlo en «Miembros».
- **En «Miembros», el propietario** tiene una tarjeta «Importar datos» con la casilla «Los analistas pueden importar» y lo que permite y lo que no. Al cambiarla, se guarda (`PATCH /companies/{id}`), se avisa y se vuelve a pedir la empresa. Si la API lo rechaza, se muestra su error.
- **Cliente de la API:** `updateCompany`.

**Verificación**
- **Tests nuevos, que fallaban antes:** 12 (cargas: 4; asistente: 3; «Miembros»: 4; el aviso al analista: 1). Se completaron los datos de prueba antiguos con los dos campos nuevos.
- **Ocho errores introducidos a propósito, todos detectados:** revertir con el permiso de importar; perfiles con el de importar; importar según el rol en vez de los permisos; ofrecer siempre «Corregir el perfil»; ofrecer siempre crear perfiles; no volver a pedir la empresa tras cambiar el ajuste; activar siempre el ajuste; quitar el aviso al analista.
- **En el navegador, con la API y la base de datos de pruebas** (puertos 8001 y 5174; la de trabajo no se tocó):
  - Ana, propietaria, activó la casilla y vio el aviso;
  - Bruno aceptó una invitación como analista, importó el archivo de ejemplo del TPV con el perfil que ya existía (sin opciones de crear o corregir perfiles) y confirmó la carga; no apareció «Revertir»;
  - la API respondió 403 a Bruno al intentar revertir.
- **Suites:** frontend 211, con build y lint sin avisos; punta a punta 22. El backend no cambia en esta tarea; pasaba sus 1071 tests en la entrada 75.

### 76 · 20/12/2026 · Migración 8b90f164643d aplicada a la base de datos de trabajo

**Commit:** este.

- **Con permiso del usuario,** `alembic upgrade head` llevó la base de datos de trabajo de `31c5d39ad299` a `8b90f164643d`: la columna `companies.analysts_can_import` de la entrada 75.
- **Comprobado:** `alembic check` no encuentra diferencias; las dos empresas («Empresa de demostración» y «Prueba») tienen el ajuste desactivado, como antes de la migración; la API de desarrollo, que ya tenía el código nuevo, vuelve a responder.

### 75 · 20/12/2026 · Analistas que importan, tarea 1: el ajuste y los permisos en la API

**Objetivo:** `InsightFlow.md` §5 deja que el analista pueda importar, si se configura. El usuario decidió el 20/12/2026, con las opciones recomendadas:
- **D47:** es un ajuste de cada empresa, para todos sus analistas, y empieza desactivado;
- **D48:** con él, el analista importa, confirma y descarta con los perfiles que ya hay; no revierte ni crea o corrige perfiles;
- **D49:** solo el propietario lo cambia.

**Plan del bloque, en tres tareas:**
1. Backend: el ajuste, el permiso de revertir aparte y los permisos de cada empresa en la API. **Esta entrada.**
2. Frontend: mostrar lo que permite la API en vez de repetir la tabla de permisos (T29), y la casilla del ajuste en «Miembros».
3. Prueba de punta a punta y documentos.

**Qué se hizo**
- **`companies.analysts_can_import`,** `false` por defecto (migración `8b90f164643d`). Las empresas que ya existen no cambian.
- **El permiso `import` se separa en dos:** `import` (importar, confirmar y descartar) y `revert` (revertir una carga confirmada). Dueño y administrador tienen los dos, como antes.
- **`permissions_for(role, analysts_can_import=…)`** en `access.py`: con el ajuste, el analista recibe solo `import`. `require_access` lee el rol y el ajuste en la misma consulta, y `CompanyAccess` los guarda.
- **API de empresas:** cada empresa trae `analysts_can_import` y `permissions`, lo que el usuario puede hacer en ella. Así el frontend podrá dejar de repetir la tabla de D19 (T29). `PATCH /companies/{id}` acepta `analysts_can_import`, solo del propietario (usa `manage_members`); si la petición pide también el nombre y no puede todo, no cambia nada.
- **Frontend:** solo los datos de prueba, con los dos campos nuevos. La pantalla es la tarea 2.

**Verificación**
- **Tests nuevos o ampliados, que fallaban antes:**
  - la tabla de permisos de cada rol, ahora con y sin el ajuste;
  - una empresa nueva empieza sin el ajuste;
  - el ajuste de otra empresa no cuenta;
  - en la API: el analista con el ajuste importa, confirma y descarta, pero no revierte ni crea o corrige perfiles; cada empresa dice qué puede hacer el usuario; solo el propietario cambia el ajuste; el administrador sigue cambiando el nombre.
- **Siete errores introducidos a propósito, todos detectados:** ignorar el ajuste, dar también revertir o perfiles al analista, dárselo también al lector, revertir con el permiso de importar, dejar que el administrador cambie el ajuste y leer el ajuste de otra empresa.
- **Dos tests antiguos esperaban lo que cambia a propósito,** y se actualizaron: la respuesta de una empresa (ahora con los dos campos nuevos) y el mensaje al revertir sin permiso (ahora «revertir cargas», no «importar»).
- **Suites:** backend 1071; frontend 200, con build y lint sin avisos. El test que compara modelos y migraciones, como `alembic check`, pasa en la base de datos de tests. Sin pruebas de punta a punta: no cambia ninguna pantalla.
- **Base de datos de trabajo:** sin la migración `8b90f164643d`, a la espera del permiso del usuario. Hasta aplicarla, la API de desarrollo falla al leer las empresas.

### 74 · 20/12/2026 · Migración 31c5d39ad299 aplicada a la base de datos de trabajo

**Commit:** este.

- **Con permiso del usuario,** `alembic upgrade head` llevó la base de datos de trabajo de `c526ddfa23c4` a `31c5d39ad299`: la tabla `invitations` de la entrada 70. No cambia ningún dato existente.
- **Comprobado:** `alembic check` no encuentra diferencias con los modelos; la tabla está vacía, con la seguridad a nivel de fila activa, su política `company_isolation` y los permisos del rol `insightflow_app`.
- **Desde aquí,** invitar funciona también en la aplicación de desarrollo.
- **Subido a GitHub** con permiso del usuario, junto con las entradas 69 a 73.

### 73 · 20/12/2026 · Gestión de miembros, tarea 5: pruebas de punta a punta, captura y documentos

**Commit:** este. Cierra el bloque (plan en la entrada 69).

**Qué se hizo**
- **`e2e/members.spec.ts`, 5 pruebas en orden.** Cada persona usa su propio navegador, sin la sesión de nadie:
  - la propietaria invita a una persona nueva como Analista; el enlace lleva el token tras «#» y queda pendiente;
  - esa persona crea su cuenta con el enlace y entra: ve «Cargas» pero no «Importar», y en «Miembros» solo el aviso con su rol;
  - el mismo enlace ya no sirve;
  - Bruno, que ya tiene cuenta, entra con su contraseña y queda como Lector; para la propietaria deja de estar pendiente;
  - al quitar a los dos, la API deja de darles nada de la empresa (404) y, al recargar, la aplicación dice que no existe o no tienen acceso.

  Al terminar, la empresa de Ana solo tiene a Ana: las pruebas de aislamiento cuentan con eso.
- **Captura `miembros.png`:** una invitación recién creada, con su enlace, y la lista de pendientes. El email es inventado. Las demás capturas de una empresa cambian porque la barra lateral tiene «Miembros»; la del login no cambió y se dejó la anterior.
- **Documentos:** el bloque, terminado en el README, `NEXT_STEPS.md` y aquí. `ARCHITECTURE.md` y `AGENTS.md` cuentan las pruebas nuevas. En «Pendientes conocidos», que el analista pueda importar y enviar las invitaciones por correo.

**Verificación**
- **Las 5 pruebas pasaron a la primera,** así que se rompió la aplicación a propósito dos veces, y las dos se detectaron:
  - quitar a alguien sin borrarlo de verdad en la API;
  - poner la página para aceptar detrás del login.
- **Suites:** punta a punta 22; frontend 200, con build y lint sin avisos; el guion de capturas pasa. El backend no ha cambiado desde la entrada 72 (1034).

### 72 · 20/12/2026 · Gestión de miembros, tarea 4: invitar y aceptar

**Commit:** este. Plan del bloque en la entrada 69.

**Qué se hizo**
- **Invitar, en «Miembros»** (solo el propietario): email y rol, que por defecto es Lector, el de menos permisos. Al crearla se ve el enlace con «Copiar enlace», a quién va, con qué rol y cuándo caduca, y el aviso de que solo se muestra ahora. Si la persona ya es miembro, se ve la explicación de la API.
- **Invitaciones pendientes:** email, rol, quién invitó y cuándo caduca, con «Caducada» si ya no sirve, y «Revocar» en cada una.
- **La página para aceptar, `/invitacion#token`.** Es la única que no pide sesión: `Root.tsx` la deja fuera de `AuthGate`.
  - Enseña la empresa, el rol, el email y la caducidad.
  - Ofrece «No tengo cuenta» (nombre y contraseña) o «Ya tengo cuenta» (contraseña). No puede saber cuál es, a propósito (D44).
  - Si al crear la cuenta resulta que el email ya tiene una, pasa a «Ya tengo cuenta» y lo explica.
  - Con la contraseña equivocada lo dice y la borra.
  - Al terminar, la sesión es la de esa cuenta (se olvida lo cargado con la anterior) y se entra en la empresa.
  - Un enlace usado, caducado o revocado lo dice, sin formularios; uno sin token ni llama a la API.
- **El token, detrás de «#».** Esa parte de la dirección no sale del navegador: no llega ni al servidor del frontend. Lo añade D44.
- **API:** `POST /invitations/info` devuelve también el id de la empresa, para entrar en ella al aceptar. Quien tiene el enlace va a ser miembro, así que no revela nada nuevo.

**Verificación**
- **Tests nuevos, que fallaban antes:** 4 de invitar y revocar, 8 de la página para aceptar y el de la API con el id de la empresa.
- **Errores introducidos a propósito, detectados:** el token en la ruta en vez de tras «#», el rol por defecto más alto, no vaciar el formulario, no cambiar de sesión al aceptar, no borrar la contraseña equivocada, no pasar a «Ya tengo cuenta» con el 409 y poner la página detrás del login.
  - Uno sobrevivió y quité el código: guardar la empresa elegida al aceptar. Ya lo hace la página de la empresa al abrirla.
- **En el navegador, con la API y la base de datos de pruebas** (puertos 8001 y 5174; la de trabajo no se tocó):
  - la propietaria invita a una persona nueva como Analista y a otra que ya tiene cuenta como Lector; las dos aparecen pendientes;
  - la nueva crea su cuenta con el enlace y entra en la empresa como Analista, sin «Importar»;
  - el mismo enlace, otra vez, ya no sirve;
  - la que ya tenía cuenta prueba primero a crearla, la página pasa a «Ya tengo cuenta», entra con su contraseña y queda como Lector.

  De ahí salió un cambio de texto: «Soy nuevo» tenía género; ahora es «No tengo cuenta».
- **Suites:** backend 1034; frontend 200, con build y lint sin avisos; punta a punta 17.

### 71 · 20/12/2026 · Gestión de miembros, tarea 3: la pantalla «Miembros»

**Commit:** este. Plan del bloque en la entrada 69.

**Qué se hizo**
- **«Miembros» en el menú, para todos los roles.** La lista solo la ve el propietario (D45); los demás ven un aviso con su rol. Salir de la empresa puede cualquiera, así que la pantalla es de todos.
- **La lista del propietario:** nombre, email, rol y desde cuándo. La fila propia se marca «(tú)» y no tiene «Quitar»: para eso está «Salir de la empresa».
- **Cambiar el rol** con un desplegable por persona. Al terminar, «Ana ahora es Administrador.». Si la API lo rechaza, por ejemplo al último propietario, se ve su explicación y el rol no cambia. Si el propietario cambia su propio rol, se vuelven a pedir sus empresas: lo que puede hacer cambia en toda la aplicación.
- **Quitar a alguien** tras confirmarlo en una ventana, que explica que su cuenta no se borra.
- **Salir de la empresa,** también con confirmación. Después se vuelve a elegir empresa, y la que dejó ya no se recuerda. Si es el último propietario, la ventana enseña el 409 de la API.
- **Frontend:** `canManageMembers` en `permissions.ts`, cuatro llamadas en el cliente de la API y el icono del menú.
- **Pruebas de punta a punta con los servidores de desarrollo abiertos:** el Vite de las pruebas no arrancaba si ya estaba el de desarrollo (5173), porque Vite lo impide desde una versión reciente. `playwright.config.ts` le pasa ahora `--bypass-lock`, como ya prometía su comentario: los dos pueden estar abiertos a la vez.

**Verificación**
- **Tests nuevos, que fallaban antes:** 8 de la pantalla. Cinco errores introducidos a propósito, todos detectados: dejar quitarse a uno mismo, no volver a pedir las empresas tras cambiar el propio rol, recordar la empresa que se dejó, enseñar la lista a todos los roles y cambiar el texto del aviso.
- **En el navegador, con la API y la base de datos de pruebas** (puertos 8001 y 5174; la de trabajo no se tocó). Como propietaria de una empresa con otro miembro:
  - quitarse el rol siendo la única propietaria da el aviso de la API y no cambia nada;
  - cambiar el rol del otro funciona;
  - quitarlo, tras la ventana, también.

  De ahí salió un arreglo: las dos tarjetas estaban pegadas.
- **Suites:** frontend 188, con build y lint sin avisos; punta a punta 17, con los servidores de desarrollo abiertos. El backend no ha cambiado.

### 70 · 20/12/2026 · Gestión de miembros, tarea 2: la API de invitaciones

**Commit:** este. Plan del bloque en la entrada 69.

**Qué se hizo**
- **Tabla `invitations`,** migración `31c5d39ad299`: empresa, email normalizado, rol, quién invitó, caducidad y el SHA-256 del enlace. Una por persona y empresa; lleva la política de seguridad a nivel de fila, como las demás tablas de una empresa. **No está aplicada a la base de datos de trabajo:** se pedirá permiso.
- **Servicio `app/services/invitations.py` (D44):**
  - el propietario invita con un email y un rol, y recibe el token del enlace una sola vez; invitar otra vez al mismo email sustituye el enlace;
  - invitar a quien ya es miembro da 409; al invitar no se dice si el email tiene cuenta;
  - el propietario lista las invitaciones, también las caducadas (marcadas), y las revoca;
  - quien abre el enlace ve la empresa y el rol; un enlace desconocido, usado o caducado da siempre el mismo 404;
  - **sin cuenta:** pone su nombre y su contraseña, se crea la cuenta y entra en la empresa. Si el email ya tiene cuenta, 409;
  - **con cuenta:** entra con su contraseña. Si es incorrecta, falla como el login (401, mismo mensaje) y cuenta para la espera de 15 minutos;
  - en los dos casos queda con la sesión iniciada y la invitación se borra. Si ya era miembro, conserva su rol.
- **Un solo uso de verdad:** aceptar bloquea la invitación antes de nada. Una segunda petición con el mismo enlace espera y después ya no lo encuentra.
- **Endpoints:**
  - del propietario: `POST` y `GET /companies/{id}/invitations`, `DELETE …/invitations/{invitation_id}`;
  - públicos: `POST /invitations/info`, `/invitations/register` y `/invitations/accept`. El token va en el cuerpo, no en la ruta, porque el registro de peticiones guarda las rutas.
- **`auth.py`:** `hash_password`, `digest` y `open_session` pasan a ser públicas para reutilizarlas; el login funciona igual. La cookie de sesión se pone con la misma función que en el login.
- **Esquema OpenAPI y tipos del frontend** regenerados.
- **Documentos:** `DATA_MODEL.md` (versión 1.16, con la tabla nueva y el permiso `manage_members`), D44 con su límite conocido, `ARCHITECTURE.md` y el README.

**Límite conocido (D44):** sin correo no se comprueba que quien abre el enlace es el dueño del email. Quien tenga el enlace puede aceptarlo, y al intentar crear la cuenta sabe si el email ya tiene una. Por eso es de un solo uso, caduca y se puede revocar.

**Verificación**
- **Tests nuevos, que fallaban antes:** 24 del servicio, 22 de la API, 5 de las reglas de la tabla y la tabla en los tests de seguridad a nivel de fila y de migraciones. Uno comprueba que el enlace no aparece en los registros; otro, que solo se guarda su SHA-256.
- **Aislamiento:** las seis rutas, en `tests/api/test_isolation.py`. Las tres públicas responden sin sesión; las del propietario, sin sesión dan 401 y con una empresa ajena 404, sin tocar sus invitaciones. Por las rutas de A no se revoca una invitación de B, y la lista de A no la nombra.
- **Errores introducidos a propósito:** se detectan caducar un instante tarde, pisar el rol de quien ya era miembro, aceptar sin mirar la contraseña, invitar a un miembro, revocar de otra empresa y quitar el bloqueo. Para este último hubo que afinar el test: sin bloqueo, la segunda petición también esperaba, pero al borrar la invitación; ahora se comprueba que espera al leerla. Quitar la comprobación de que la cuenta ya existe no cambia nada visible, porque la restricción única del email da el mismo 409: es una doble protección.
- **Suites:** backend 1034, con Ruff; frontend, build y lint sin avisos. Sin pruebas de punta a punta ni aceptación: no cambia ninguna pantalla ni la importación.

### 69 · 20/12/2026 · Gestión de miembros, tarea 1: la API de miembros

**Commit:** este. Primer bloque de la lista «qué falta» del 20/12/2026: §5 pide que el propietario administre los miembros de su empresa, y hasta ahora solo se podía con `scripts/users.py`.

**Decisiones:** D44 a D46, del usuario: las personas nuevas entran con un enlace de invitación; solo el propietario gestiona los miembros; puede haber varios propietarios, pero nunca ninguno. D44 se aplica en la tarea 2.

**Plan del bloque**
1. **Esta:** la API de miembros: listarlos, cambiar el rol, quitar y salir de la empresa.
2. La API de invitaciones: tabla nueva con su migración; crear, listar y revocar; aceptar sin cuenta o con ella (D44).
3. La pantalla «Miembros», solo para el propietario.
4. Invitar desde la pantalla y la página pública para aceptar.
5. Las pruebas de punta a punta y los documentos.

**Qué se hizo**
- **Permiso nuevo `manage_members`,** solo del propietario (D45, ampliación de D19).
- **Servicio `app/services/members.py`:** listar los miembros por email, cambiar el rol, quitar a alguien y salir uno mismo. El último propietario no puede dejar de serlo, ni ser quitado, ni salir: 409 con «la empresa se quedaría sin propietario…» (D46). Una persona que no es miembro de la empresa da 404. Quitar a alguien no borra su cuenta.
- **Cambios de uno en uno:** cada cambio bloquea antes la fila de la empresa (`SELECT … FOR UPDATE`). Si no, dos propietarios que se quitan el rol el uno al otro a la vez dejarían la empresa sin ninguno.
- **Endpoints:**
  - `GET /companies/{id}/members`;
  - `PATCH /companies/{id}/members/{user_id}` con el rol nuevo;
  - `DELETE /companies/{id}/members/{user_id}`;
  - `DELETE /companies/{id}/membership`, para salir de la empresa.
- **Esquema OpenAPI y tipos del frontend** regenerados. El frontend todavía no los usa.
- **Documentos:** D44 a D46 en `DECISIONS.md`, `ARCHITECTURE.md` y el README.

**Verificación**
- **Tests nuevos, que fallaban antes:** 21 del servicio, 11 de la API y 4 de permisos por rol. Tres de ellos comprueban el bloqueo: con la empresa bloqueada por otra sesión, cambiar un rol, quitar a alguien o salir esperan, y con un tiempo de espera de 200 ms fallan.
- **Aislamiento:** las cuatro rutas están en `tests/api/test_isolation.py`. Sin sesión dan 401; con una empresa ajena, 404, y no cambian sus miembros. Siendo propietario de A y de B, por las rutas de A no se puede cambiar ni quitar a una persona que solo es miembro de B. La lista de miembros de A no nombra a nadie de B.
- **Errores introducidos a propósito,** todos detectados: quitar el bloqueo, permitir dejar la empresa sin propietario, no aplicar esa regla al cambiar el rol y dar el permiso al administrador.
- **Suites:** backend 973, con Ruff; frontend, build y lint sin avisos. No he pasado las pruebas de punta a punta ni la aceptación con Online Retail: no cambia ninguna pantalla ni la importación.

### 68 · 19/12/2026 · Una cobertura de clientes por encima del 100 %, con una nota

**Commit:** este. Pendiente anotado en la entrada 47: con el archivo del TPV, «Clientes» decía «102,6 % de las ventas netas tiene cliente identificado».

**Decisión:** D43, del usuario: la fórmula de D29 no cambia; se explica con una nota.

**Qué se hizo**
- **API** (`GET …/rfm`): cada moneda trae `coverage_note`, que solo tiene texto cuando las ventas netas del periodo son positivas y las de las líneas sin cliente, negativas. Es justo cuando la cobertura pasa del 100 %. Esquema OpenAPI y tipos del frontend regenerados.
- **«Clientes»:** la tarjeta de cobertura enseña la nota debajo de la cifra: «Pasa del 100 % porque las líneas sin cliente restan más de lo que suman…».
- **Documentos:** D43 en `DECISIONS.md` y `NEXT_STEPS.md`, que ya no tiene el pendiente ni la decisión abierta.

**Verificación**
- **Tests que fallaban antes:** con 110 de 100 la cobertura es el 110,0 %, sin aviso y con la nota; sin nota si lo que no tiene cliente es positivo o cero; la API devuelve el campo; la tarjeta enseña la nota cuando llega.
- **Punta a punta con el archivo del TPV,** cifras a mano: con cliente, 1.196,94 + 30,74 = 1.227,68 de 1.196,94, el 102,6 %, y la nota visible. Pasó a la primera; quitando la nota de la pantalla, falla.
- **Suites:** backend 926; aceptación con Online Retail 15 (su cobertura, el 85,0 %, no lleva nota); frontend 180, con build y lint sin avisos; punta a punta 17.

### 67 · 19/12/2026 · Migración `c526ddfa23c4` aplicada a la base de datos de trabajo

**Commit:** este (solo documentos). Con permiso del usuario, la migración de la entrada 66 que quedó sin ejecutar.

- **Antes,** solo leyendo: una única carga, Online Retail en la «Empresa de demostración», confirmada y solo en GBP. «Prueba» no tiene cargas, así que no le afecta.
- **`alembic upgrade head`:** de `174259237041` a `c526ddfa23c4`. `alembic check`, sin diferencias.
- **Después:** el resumen tiene `amount_by_currency` con GBP y ya no `amount_by_line_type`. Sus importes suman 9.747.747,93, el total de la inspección que comprueba la aceptación.

### 66 · 19/12/2026 · Los importes del resumen de una carga, por moneda

**Commit:** este. Pendiente anotado en la entrada 36: el resumen sumaba los importes por tipo sin separar monedas, contra D24.

**Decisión:** T37.

**Qué se hizo**
- **Motor** (`pipeline.py`): el resumen guarda `amount_by_currency` (moneda → tipo → importe) en lugar de `amount_by_line_type`. El informe de `scripts/run_import.py` da una columna por moneda.
- **Migración de datos** `c526ddfa23c4`, sin cambios de esquema: el resumen de las cargas ya guardadas pasa al formato nuevo. Con una moneda, los importes se guardan bajo ella; con varias, la suma no se puede separar y se queda vacío. Tiene vuelta atrás.
- **Revisión de una carga:** una columna de importe por moneda («Importe en EUR», «Importe en GBP»); «—» si un tipo no tiene líneas en esa moneda. Antes, con varias monedas no se mostraba ningún importe. Una carga antigua con varias monedas lo explica: «Esta carga es anterior a separar los importes por moneda…».
- **Documentos:** T37 en `DECISIONS.md`, `DATA_MODEL.md` (versión 1.15), `IMPORT_FORMAT.md` §2.7 y `NEXT_STEPS.md`.

**Verificación**
- **Tests que fallaban antes del cambio:**
  - el motor separa EUR y USD por tipo de línea;
  - el resumen se guarda así, con los importes como texto;
  - la migración convierte una carga antigua con una moneda y deja vacía la de varias, sin tocar lo demás;
  - la revisión da un importe por moneda, «—» donde no hay líneas, y el aviso en una carga antigua.
- **Suites:** backend 923; aceptación con Online Retail 15 (ahora comprueba que todo va en GBP); frontend 178, con build y lint sin avisos; punta a punta 17.
- **Informe de la línea de comandos,** a mano con el archivo del TPV: «Importe en EUR», con las cifras de siempre.
- **Sin ejecutar:** la migración en la base de datos de trabajo. Cambia el resumen de las cargas de todas las empresas, también «Prueba», así que se deja para que lo decida el usuario. Hasta entonces, el código nuevo no lee bien las cargas que ya hay ahí.

### 65 · 18/12/2026 · Mensajes de las incidencias sin términos internos

**Commit:** este. Pendiente anotado en la entrada 47; el asistente lo hacía más visible, porque enseña las incidencias antes de guardar un perfil (entrada 64).

**Qué se hizo**
- **Tres mensajes del motor** (`pipeline.py`) usaban nombres del perfil por dentro. Ahora usan los de la pantalla:

  | Código | Antes | Ahora |
  |---|---|---|
  | `unknown_status` | el estado «X» no está en el perfil; añádelo a status_values | el perfil no dice qué significa el estado «X»; si es un estado nuevo del programa de origen, hay que añadirlo al perfil |
  | `unclassified_line` | la línea no encaja en ninguna regla de clasificación del perfil; se importa como «other» | la línea no encaja en ninguna regla del perfil: se importa en «Otras», que no cuentan en las ventas |
  | `other_line_type` | línea clasificada como «other»: *descripción* | se importa en «Otras», que no cuentan en las ventas (*descripción*) |

  Los códigos no cambian, así que los recuentos y los tests de aceptación siguen igual. Las cargas ya guardadas conservan sus mensajes antiguos.
- **Plantilla de Online Retail:** las descripciones de sus reglas llevaban la decisión entre paréntesis («Muestras (D8)»), que ahora sale dentro del mensaje. Se quitan; las decisiones siguen explicadas en `IMPORT_FORMAT.md` §3.3. Los perfiles ya creados desde la plantilla conservan las descripciones antiguas.
- **Revisión de una carga:** la columna «Campo» enseñaba el nombre interno (`transaction_date`, `line_type`). Ahora usa los nombres de la pantalla («Fecha», «Tipo de línea»), los mismos que la prueba del asistente, con una función común (`fieldLabel`, en `features/imports/fields.ts`).
- **`IMPORT_FORMAT.md` §1.3:** las líneas `other` se muestran como «Otras», no «Sin clasificar», como ya hacía la pantalla.

**Verificación**
- **Tests nuevos o cambiados que fallaban antes:** el texto exacto de los tres mensajes; ningún mensaje del TPV usa `status_values`, `«other»`, `line_type` ni `classification_rules`; las descripciones de las plantillas no llevan paréntesis; la tabla de incidencias de la revisión dice «Fecha».
- **Suites:** backend 921; aceptación con Online Retail 15 (`pytest -m dataset`); frontend 177, con build y lint sin avisos; punta a punta 17.
- **Capturas:** solo `asistente.png` cambia de verdad (enseña el mensaje nuevo); las demás solo cambiaban en fechas y horas y se dejaron las anteriores.
- **Sin cambiar:** los mensajes con «ISO 4217» y «ISO 3166-1» (moneda y país), que nombran un estándar y no el perfil por dentro.

### 64 · 18/12/2026 · Asistente de importación, tarea 6: pruebas de punta a punta, captura y documentos

**Commit:** este. Cierra el bloque del asistente (entradas 59 a 64).

**Qué se hizo**
- **Tercer archivo de ejemplo:** `backend/sample-data/examples/tienda_online_cases.csv`, una tienda online inventada con otra estructura: columnas en inglés, fechas ISO, coma como separador, moneda y estado en columnas, devoluciones en negativo. Tiene 7 filas: 3 ventas, 1 devolución, 1 pedido pendiente, 1 anulación y 1 fecha imposible (30/02). No tiene perfil incluido.
- **Prueba de punta a punta** (`frontend/e2e/wizard.spec.ts`, 5 pasos): lee el archivo, crea un perfil desde cero con las columnas sugeridas, lo prueba, lo guarda, importa, confirma, comprueba el panel y revierte. Las cifras están calculadas a mano en el propio archivo de la prueba:
  - 7 filas leídas, 6 importadas, 1 con error y 1 con advertencia;
  - ventas netas 17 + 20 + 15 − 8,50 − 5 = **38,50 EUR**; 3 pedidos; 2 + 1 + 3 − 1 − 1 = 4 unidades; importe medio 38,50 / 3 = **12,83 EUR**. El pedido pendiente (40 EUR) no cuenta (D41).
- **Captura** `docs/screenshots/asistente.png` en el guion `npm run demo:capturas`, y en el README. Es el editor de un perfil nuevo ya probado; no se guarda.
- **Corrección:** la prueba con el archivo mostraba «Fila 6 · line_type: …», con el nombre interno del campo. Ahora dice «Tipo de línea» (una comprobación nueva en un test del editor, que fallaba antes).
- **Documentos:** `IMPORT_FORMAT.md` §2.10 (cómo salen las reglas de un perfil creado con el asistente), `sample-data/README.md`, `ARCHITECTURE.md`, README y `NEXT_STEPS.md`.

**Verificación**
- **Antes de escribir la prueba,** el motor de verdad con el perfil que genera el asistente dio exactamente las cifras calculadas a mano.
- **La prueba nueva pasó a la primera,** así que se rompió a propósito:
  - quitar solo la regla «pendiente no es venta» no la hizo fallar, porque la regla de venta ya exige «completado» y el pendiente acaba igualmente como `other`, con aviso;
  - quitar las dos protecciones (esa regla y el «completado» de la venta) sí: el pedido pendiente pasa a venta y la prueba falla con «Ventas: 4» y «0 con advertencias».
- **Suites:** backend 918; frontend 177, con build y lint sin avisos; punta a punta 17; el guion de capturas pasa. Las demás capturas solo cambiaban en fechas y horas, así que se dejaron las anteriores.
- **Problema:** en la primera captura la barra lateral salía a media altura, porque la página quedaba desplazada hasta el botón de probar; el guion sube al principio antes de capturar.
- **Sin ejecutar:** la aceptación con Online Retail (`pytest -m dataset`); el backend no ha cambiado en las tareas 3 a 6.
- **Lo que queda fuera** del bloque, como se acordó en la entrada 59: las reglas avanzadas en el asistente (prefijos de documento, referencias especiales, países propios, envíos y comisiones, clave de duplicados con varios campos), una pantalla de «Perfiles» y borrar o archivar perfiles.

### 63 · 18/12/2026 · Asistente de importación, tarea 5: crear un perfil nuevo, probarlo y guardarlo

**Commit:** este.

**Decisiones:** D41 (un pedido pendiente no cuenta como venta) y D42 (una línea negativa en un archivo «sin devoluciones» es `other`, con aviso), aprobadas por el usuario. D38 queda completada.

**Qué se hizo**
- **«Crear un perfil nuevo»** en el paso «Perfil». Abre un editor con:
  - el nombre del perfil;
  - la lectura del archivo y las columnas, como al corregir (tarea 4). Parte de la lectura detectada y de todas las sugerencias de D39, marcadas;
  - fechas, números y moneda: formato de fecha, zona horaria (la de la empresa de entrada), separadores decimal y de miles, moneda fija si no hay columna, y referencias de producto en mayúsculas;
  - qué significa cada valor de la columna de estado, si hay una (los valores salen de la inspección);
  - cómo indica el archivo las devoluciones, sin nada marcado (D38);
  - si los importes incluyen impuestos (y el tipo predeterminado si hace falta) y, con columna de descuento, si ya está restado.
- **Reglas:** salen de las respuestas, en `newProfile.ts` (D38, D41 y D42); el usuario no las escribe.
- **Lo que falta** se lista antes de probar («Ponle un nombre al perfil.», «Indica qué significa el estado «Devuelto».»...). La API valida el resto.
- **Probar con el archivo:** `POST …/imports/preview` (entrada 60) con las primeras 50 filas: recuento, tipos de línea, las 10 primeras líneas y las incidencias. Solo se puede guardar lo que se ha probado tal cual: si se cambia algo después, hay que volver a probarlo. Al corregir un perfil, la prueba es opcional.
- **Guardar** crea el perfil (`POST …/profiles`), vuelve a leer el archivo y lo marca para importar.
- **Código:** `NewProfileEditor.tsx`, `newProfile.ts`, `PreviewPanel.tsx`, `useFileColumns.ts` y `editorParts.tsx` nuevos; el editor de corrección usa ahora el mismo hook y las mismas piezas. `previewImport` en el cliente de la API. Sin cambios en el backend.
- **Documentos:** D41 y D42 en `DECISIONS.md`, `ARCHITECTURE.md`, README y `NEXT_STEPS.md`.

**Verificación**
- **Tests del frontend:** 25 nuevos: 15 de las reglas y la definición, 9 del editor nuevo y 1 de la prueba al corregir. Los del editor fallaban antes de escribirlo.
- **Mutaciones:** cada una de estas hace fallar al menos un test:
  - guardar algo distinto de lo probado;
  - guardar sin probar;
  - no marcar las sugerencias;
  - no comprobar lo que falta;
  - marcar de entrada cómo vienen las devoluciones;
  - guardar otra definición;
  - contar lo pendiente como venta;
  - tratar la línea negativa sin devoluciones como devolución;
  - no exigir un estado de devolución;
  - vender sin el estado «completado».
- **Suites:** frontend 177, con build y lint sin avisos. Backend sin cambios.
- **En el navegador**, con la API de verdad y la base de datos de pruebas: un CSV de otra estructura (columnas en inglés, fechas ISO, moneda en columna, una línea de −1 taza). Todas las columnas se sugirieron bien. La prueba dio 3 ventas y 1 devolución; al guardar, el perfil quedó marcado, y la carga dio 4 filas importadas, ventas 52,00 EUR (2 × 8,50 + 20 + 3 × 5) y la devolución de −8,50 EUR.
- **Sin ejecutar:** las pruebas de punta a punta con un perfil creado así; son la tarea 6, con ese archivo como tercer ejemplo.

### 62 · 18/12/2026 · Asistente de importación, tarea 4: corregir un perfil que no encaja

**Commit:** este.

**Qué se hizo**
- **«Corregir el perfil»** en cada perfil que no encaja con el archivo (D40). Abre un editor con dos partes:
  - **Cómo leer el archivo:** codificación, separador y filas antes de la cabecera en un CSV; hoja y filas en un Excel (§6.1). Cada cambio vuelve a leer el archivo (T36), así que las columnas y los ejemplos son siempre los de esa lectura. Se parte de la lectura del perfil si podía leer el archivo; si no, de la detectada.
  - **Qué columna es cada dato:** los 16 campos que puede leer un perfil, en dos tablas, con ejemplos de las primeras filas. Se parte de las columnas del perfil. Si una ya no está, lo dice («El perfil usaba «Cliente», que no está en este archivo.») y propone la sugerida por su nombre, marcada «Sugerida» (D39).
- **Antes de guardar:** hace falta la fecha y el importe, o la cantidad y el precio; y la moneda, si el perfil no tiene una fija. Una columna asignada que ya no está en el archivo hay que cambiarla o dejarla sin asignar. Las sugerencias se revisan cambiándolas o marcando «He revisado las columnas sugeridas».
- **Guardar** sustituye el perfil (`PUT …/profiles/{id}`, que ya existía) con las columnas y la lectura nuevas; el resto (formatos, reglas, moneda...) no cambia. Después vuelve a leer el archivo y marca el perfil si ya encaja. «Volver a los perfiles» no guarda nada.
- **Código:** `ProfileEditor.tsx` y `fields.ts` nuevos; `getProfile` y `updateProfile` en el cliente de la API. Sin cambios en el backend.
- **Queda para la tarea 5:** «Crear un perfil nuevo», que además necesita las reglas (qué es una devolución, D38), y la vista previa con `POST …/imports/preview` antes de guardar.
- **Documentos:** README y `NEXT_STEPS.md`.

**Verificación**
- **Tests del frontend:** 11 nuevos en `ProfileEditor.test.tsx`; fallaban todos antes del cambio.
- **Mutaciones:** cada una de estas hace fallar al menos un test:
  - guardar con columnas que ya no están;
  - guardar sin revisar las sugerencias;
  - elegir una columna a mano sin darla por revisada;
  - perder el resto del perfil al guardar;
  - partir siempre de la lectura del perfil;
  - no sugerir columnas.
- **Suites:** frontend 152, con build y lint sin avisos; punta a punta, 12 de 12. Backend sin cambios.
- **En el navegador**, con la API de verdad y la base de datos de pruebas: el TPV de ejemplo con la columna «Cliente» renombrada a «Código cliente». El perfil del TPV no encaja; el editor sugiere «Código cliente»; al guardar, encaja. La carga da las mismas cifras que el archivo original (16 leídas, 9 importadas, ventas 1.240,41 EUR): la API acepta de vuelta el perfil tal como lo devuelve.

### 61 · 18/12/2026 · Asistente de importación, tarea 3: primero el archivo, después el perfil

**Commit:** este.

**Qué se hizo**
- **Nuevo orden del asistente:** Archivo → Perfil → Revisión. Al elegir el archivo, el frontend llama a `POST …/imports/inspect` (entrada 59) y muestra qué ha visto: «CSV · 13 columnas · 16 filas», o «Excel, hoja «…» · 8 columnas · más de 10.000 filas» si no ha recorrido el archivo entero. Si no lo puede leer, lo dice y deja elegir otro.
- **Paso «Perfil»:**
  - solo se pueden elegir los perfiles que encajan con el archivo. Se marca el que pide «Importar otro archivo» si encaja; si no, el único que encaja; con varios, ninguno;
  - los que no encajan aparecen aparte con el motivo: «Le faltan las columnas «Socio» y «Tienda».» o «No puede leer el archivo: …»;
  - crear un perfil desde una plantilla vuelve a leer el archivo y marca el perfil nuevo si encaja;
  - «Importar con este perfil» sube el archivo y lleva a la página de la carga, como antes. El aviso de archivo ya importado (D4) se mantiene.
- **Código:** `FileStep.tsx` y `describe.ts` nuevos; `ProfileStep.tsx` reescrito con la subida dentro; `UploadStep.tsx` eliminado. `inspectImport` en el cliente de la API. `renderWithApi` admite `state` para probar «Importar otro archivo».
- **Pasa a la tarea 4:** «Corregir el perfil» (D40), «Crear un perfil nuevo» y elegir la hoja de un Excel. Las tres necesitan el editor de columnas y opciones de lectura, que es esa tarea; un botón sin editor no llevaría a ninguna parte.
- **Pruebas de punta a punta y capturas:** `e2e/import.spec.ts` y `demo/capturas.spec.ts` siguen el orden nuevo.
- **Documentos:** README y `NEXT_STEPS.md`.

**Verificación**
- **Tests del frontend:** los 25 del asistente reescritos para el orden nuevo (8 nuevos). Fallaban todos antes del cambio.
- **Mutaciones:** cada una de estas hace fallar al menos un test:
  - no marcar el único perfil que encaja;
  - no marcar el perfil de «Importar otro archivo»;
  - no volver a leer el archivo tras crear un perfil;
  - el singular de «Le falta la columna».
- **Suites:** frontend 141, con build y lint sin avisos; punta a punta, 12 de 12 con la API, el trabajador y la base de datos de verdad. Backend sin cambios (918 en la entrada 60).
- **En el navegador**, con la base de datos de pruebas: el TPV de ejemplo; el perfil de Online Retail aparece como que no encaja, por la codificación, y el del TPV queda marcado.
- **Guion de capturas:** pasa con el orden nuevo e importa Online Retail entero (1,7 min). Ninguna captura muestra el asistente, así que se conservan las anteriores. La inspección de Online Retail tarda 0,8 s.

### 60 · 18/12/2026 · Asistente de importación, tarea 2: probar un perfil sin guardarlo

**Commit:** este.

**Qué se hizo**
- **`app/services/imports/preview.py`:** transforma las primeras 50 filas del archivo con un perfil que todavía no se ha guardado. Devuelve las líneas, sus incidencias, el recuento y si el archivo sigue después de esas filas.
- **`stream_import` admite `stop_after`:** el motor trata el archivo como si terminara tras esas filas. Así, la vista previa usa exactamente el mismo código que la importación. Lo que depende de todo el archivo solo mira esas filas: los identificadores de línea repetidos, los posibles duplicados y las cancelaciones sin venta previa. Sin `stop_after`, la importación no cambia.
- **Endpoint `POST /companies/{id}/imports/preview`:**
  - recibe el archivo y el campo `profile` con la definición del perfil en JSON;
  - mismo permiso (`import`) y límite de tamaño que la subida; no guarda el archivo, ni el perfil, ni crea ninguna carga;
  - FastAPI no valida un modelo dentro de un campo de formulario, así que el perfil se valida en la ruta. Sus errores salen igual que en `POST …/profiles` y en español;
  - el recuento no lleva importes: sumaría monedas distintas (D24), el mismo fallo que tiene el resumen de una carga (pendiente de la entrada 36);
  - clasificado en `tests/api/test_isolation.py`. OpenAPI y tipos del frontend regenerados.
- **Documentos:** `ARCHITECTURE.md` §3, el README y `NEXT_STEPS.md`.

**Verificación**
- **Tests:** 18 nuevos: 6 de la vista previa, 10 del endpoint y 2 casos del inventario de aislamiento (sin sesión y desde fuera de la empresa). Con el TPV de ejemplo, la vista previa da las mismas líneas e incidencias que importarlo entero. Las cifras del test de la API salen del archivo: 16 filas = 9 importadas + 6 con error + 1 vacía, y la primera línea vale (2 × 12,40 − 1,00) / 1,21 = 19,6694.
- **Mutaciones:** cada una de estas hace fallar al menos un test:
  - no limitar la primera pasada de los identificadores de línea;
  - no limitar las filas procesadas;
  - el «completo» con `<`;
  - quitar el permiso.
- **Suites:** backend 918 y frontend 133, con build y lint sin avisos.
- **Sin ejecutar:** las pruebas de punta a punta, porque no cambia ninguna pantalla, y la aceptación con Online Retail, porque sin `stop_after` el motor no cambia.

### 59 · 18/12/2026 · Asistente de importación, tarea 1: leer el archivo sin guardarlo

**Commit:** este.

**Objetivo:** el asistente completo de `InsightFlow.md` §6.2, con vista previa del archivo, columnas asignadas a mano, opciones de interpretación, prueba y guardado del perfil. Plan en seis tareas, una por commit:
1. la API que lee el archivo sin guardarlo;
2. la API que prueba un perfil sin guardarlo;
3. el asistente empieza por el archivo y después elige el perfil;
4. columnas y lectura;
5. reglas, prueba y guardado;
6. pruebas de punta a punta con un tercer archivo de ejemplo, capturas y documentos.

**Decisiones:** el usuario eligió las opciones recomendadas:
- **D38:** las devoluciones se eligen explícitamente, sin opción marcada de entrada;
- **D39:** se sugieren columnas por su nombre;
- **D40:** un perfil que ya no encaja se corrige;
- **T36:** el archivo se reenvía para inspeccionarlo, en vez de guardarlo como borrador.

**Qué se hizo**
- **`app/services/imports/inspection.py`:** lee el archivo y no guarda nada. Detecta lo que el usuario no indica:
  - la codificación (UTF-8 o cp1252, comprobada en todo el archivo);
  - el separador;
  - las filas de título antes de la cabecera;
  - la hoja: la primera del Excel.

  Devuelve las columnas, 20 filas como texto y los valores distintos de las columnas que tienen como mucho 20, en las primeras 10.000 filas. Comprueba cada perfil de la empresa con sus propias opciones de lectura: si encaja, qué columnas le faltan o por qué no puede ni leer el archivo.
- **`app/services/imports/suggestions.py` (D39):** columna sugerida para cada campo según su nombre, sin mayúsculas, acentos ni signos. Ante dos candidatas, ninguna.
- **`app/services/imports/source.py`:** las opciones de lectura salen del perfil a `ReadOptions`, para leer un archivo antes de que exista un perfil. Un Excel dañado o un CSV mal formado dan un mensaje en español, en vez de «error inesperado».
- **Fallo corregido en el lector de CSV:** si la primera fila de datos tenía más campos que la cabecera, pandas tomaba los de más como índice y desplazaba los valores de columna sin avisar. Por ejemplo, «Precio» recibía el valor de la columna siguiente. Ahora la importación se detiene y dice en qué línea (`IMPORT_FORMAT.md` §2.1). Si era una fila posterior, pandas ya daba error, pero salía como «error inesperado»; ahora también se explica.
- **Endpoint `POST /companies/{id}/imports/inspect`:**
  - opciones de formulario, todas opcionales: `sheet_name`, `encoding`, `csv_delimiter` y `skip_rows`;
  - mismo permiso (`import`) y límite de tamaño que la subida;
  - un archivo ilegible responde 422 con el motivo (`SourceFormatError`, traducido en `app/main.py`);
  - los nombres en pantalla de las opciones están en `FIELD_LABELS`;
  - clasificado en `tests/api/test_isolation.py`, también entre los listados, porque nombra los perfiles de la empresa.

  OpenAPI y tipos del frontend regenerados.
- **Documentos:** D38 a D40 y T36 en `DECISIONS.md`, `IMPORT_FORMAT.md` §2.1, `ARCHITECTURE.md` §3 y el README.

**Verificación**
- **Tests:** 48 nuevos:
  - 24 de la inspección y 7 de las sugerencias;
  - 2 del lector de CSV, que fallaron antes del arreglo: uno no daba error y el otro daba el error de pandas sin traducir;
  - 12 del endpoint y 3 casos del inventario de aislamiento.
- **Mutaciones:** detectar mal la cabecera, no limitar los valores distintos y sugerir aunque haya dos candidatas hacen fallar al menos un test cada una. `index_col=False`, que se añadió al principio, no hacía falta: la comprobación de la primera fila ya evita el desplazamiento. Se quitó.
- **Suites:** backend 900 y frontend 133, con build y lint sin avisos.
- **Sin ejecutar:**
  - las pruebas de punta a punta, porque no cambia ninguna pantalla;
  - la aceptación con Online Retail, aunque se tocó el lector. Los CSV de ejemplo y los tests del lector pasan; Online Retail es un Excel, y su lectura no cambia.

### 58 · 17/12/2026 · Clientes nuevos y recurrentes, tarea 3: pruebas de punta a punta, capturas y documentos

**Commit:** este.

**Qué se hizo**
- **Datos que empiezan dentro del periodo:** «solo hay 0 días de historia» se leía mal. Ahora dice «Los datos empiezan el …, dentro del periodo: … todos los clientes cuentan como nuevos». Es cierto por construcción: si no hay datos anteriores, ninguna primera venta es anterior al periodo. Con su test.
- **Punta a punta:** en el paso de «Clientes» del recorrido del TPV, la sección dice que los datos empiezan el 14/06/2025. Hay 3 clientes nuevos (100,0 %) con 1.240,41 EUR y 0 recurrentes; las cuentas están en la cabecera de `e2e/import.spec.ts`. C-002 (solo una devolución) y C-003 (solo el vale y un pedido pendiente) no entran.
- **Captura de «Clientes»:** ahora llega hasta los segmentos (2.300 px), con la sección nueva.
- **Documentos:** el README (estado, captura, endpoints y estructura), `ARCHITECTURE.md` (pruebas y un apartado sobre el cálculo), `AGENTS.md` y `NEXT_STEPS.md`.

**Verificación**
- **Punta a punta:** 12 en verde. Al cambiar nuevo por recurrente en el backend falla el paso de «Clientes»; después se restauró el código.
- **Captura revisada con Online Retail:** 3.763 nuevos y 499 recurrentes, el aviso de 9 días, y diciembre de 2010 todo nuevos. Son las mismas cifras de la consulta de la entrada 56.
- **Suites:** backend 852, frontend 133 (con build y lint sin avisos) y punta a punta 12, en verde.
- **Sin ejecutar:** la suite de aceptación con Online Retail (`pytest -m dataset`), porque no se tocó la importación ni los indicadores.

### 57 · 17/12/2026 · Clientes nuevos y recurrentes, tarea 2: la sección en «Clientes»

**Commit:** este.

**Qué se hizo**
- **Sección «Clientes nuevos y recurrentes»** en cada moneda de «Clientes», debajo de la cobertura y encima de los segmentos, con el mismo periodo:
  - una frase con qué es nuevo y qué es recurrente, y desde qué día hay ventas confirmadas en la moneda;
  - con menos de 90 días de historia antes del periodo, el aviso de D37;
  - dos cifras, «Nuevos» y «Recurrentes»: clientes y su %, ventas netas y su peso;
  - la evolución en columnas apiladas, con leyenda en texto y su tabla; se agrupa por día, semana o mes, como en el panel.
- **Sin depender del RFM:** la sección se ve aunque el RFM no esté disponible por la cobertura, como dice D37.
- **Colores:** nuevos con el acento y recurrentes con `--ink-3`, tokens los dos. El color no va solo: hay leyenda y tabla.
- **Etiquetas de los periodos:** pasan a `panel/chartLabels.ts` para que las usen los dos gráficos. El linter avisaba de que `EvolutionChart.tsx` exportaba funciones además del componente.

**Verificación**
- **Tests:** 5 nuevos en `CustomersPage.test.tsx`, 132 en total, con build y lint sin avisos.
- **Mutaciones:** esconder el aviso y mostrar la sección solo con RFM hacen fallar un test cada una.
- **En el navegador:** pendiente de la tarea 3, con Online Retail.

### 56 · 17/12/2026 · Clientes nuevos y recurrentes, tarea 1: la API

**Objetivo:** el análisis de clientes nuevos frente a recurrentes de `InsightFlow.md` §7.4. Plan en tres tareas, una por commit: la API, la sección en «Clientes» y las pruebas de punta a punta con las capturas y los documentos.

**Decisión:** D37. El usuario eligió las opciones recomendadas:
- **nuevo:** su primera venta de toda la historia confirmada cae en el periodo;
- **recurrente:** ya había comprado antes;
- **historia anterior:** siempre se dice desde cuándo hay datos, y se avisa si hay menos de 90 días;
- **contenido:** resumen y evolución, en una sección de «Clientes».

No se preguntaron, y están marcadas así en D37: cómo cuentan las semanas y los meses cortados en la evolución (desde su inicio de calendario, como el panel), y que la sección no se bloquee por la cobertura (D29).

**Qué se hizo**
- **`app/services/new_customers.py`:**
  - **`summary`:** por moneda, clientes nuevos y recurrentes (cuántos y su %), sus ventas netas (D1) y su peso. También el primer día con datos de la moneda, los días de historia antes del periodo y si son menos de 90;
  - **`evolution`:** cuántos nuevos y recurrentes hay en cada día, semana o mes.
  - **Cálculo:** la primera venta de cada cliente se busca en todas las cargas confirmadas, sin límite de fechas, en una subconsulta que se une a los clientes del periodo.
- **Endpoints:** `GET /companies/{id}/new-customers` y `GET …/new-customers/evolution`, clasificados en `tests/api/test_isolation.py`. OpenAPI y tipos del frontend regenerados.

**Verificación**
- **Tests:** 16 nuevos, 13 del cálculo y 3 de la API, más los casos del inventario de aislamiento para las dos rutas: 852 en total, en verde.
- **Mutaciones:** pasaron a la primera, así que se rompió el código siete veces, y cada una hizo fallar al menos un test. Las siete:
  - `>` en vez de `>=`;
  - no exigir una venta en el periodo;
  - comparar la evolución con el inicio del periodo;
  - la historia solo con ventas;
  - días en UTC;
  - el aviso con `<=`;
  - no separar monedas en la primera venta.
- **Con Online Retail** (base de datos de trabajo, solo lectura):
  - **últimos 12 meses:** 3.763 nuevos y 499 recurrentes, con solo 9 días de historia, así que salta el aviso;
  - **desde el 01/06/2011:** 1.619 nuevos y 1.923 recurrentes, con 182 días de historia;
  - **cuadre con el RFM:** 3.763 + 499 = 4.262, los 4.245 clientes del RFM más los 17 que excluye por valor 0 o negativo;
  - **tiempos:** cada consulta tarda unos 0,25 s.

### 55 · 17/12/2026 · Productos y países, tarea 5: pruebas de punta a punta, capturas y documentos

**Commit:** este.

**Qué se hizo**
- **Pruebas de punta a punta:** dos pasos nuevos en el recorrido del TPV, entre «Clientes» y revertir. Las cifras esperadas se calcularon a mano desde el archivo y están en la cabecera de `e2e/import.spec.ts`:
  - **«Países»:** el orden (Francia, España, Reino Unido, Narnia «sin código ISO», Portugal), 1.187,02 y 99,2 % de Francia, 20,17 de España y −30,74 de Portugal, la anulación. Reino Unido y Narnia empatan en 10,25 y van por su clave (D36);
  - **«Productos»:** desde el enlace de España, Taza y Camiseta básica (9,42). Con todos los países, el orden por ventas netas y por unidades, y la frase «3 productos con 1.199,42 EUR… descuentos (−2,48 EUR)». 1.199,42 − 2,48 = 1.196,94, las ventas netas del panel.
- **Capturas:** `productos.png` y `paises.png`, con Online Retail, en `npm run demo:capturas` y en el README.
- **Error visual corregido:** las barras de peso de «Países» salían vacías. Son `span` dentro de una celda y, sin `display: block`, no tenían ni ancho ni alto. Ningún test lo veía: se encontró al revisar la captura, y se comprobó en la captura nueva.
- **Documentos:** `ARCHITECTURE.md` (pantallas, direcciones, pruebas y un apartado «Productos y países»), README (estado, capturas, endpoints, estructura y pruebas), `AGENTS.md` (recorridos de punta a punta) y `NEXT_STEPS.md`, reescrito.

**Verificación**
- **Punta a punta:** 12 en verde. Con los descuentos contados por producto a propósito (`PRODUCT_TYPES = NET_SALES_TYPES`), falla el paso de «Productos», porque el vale sale como un producto; después se restauró el código.
- **Capturas:** el recorrido pasó dos veces, antes y después de corregir las barras, y se revisaron las dos imágenes. Con Online Retail en GBP, los últimos 12 meses: 37 países, 9.385.254,06 GBP, Reino Unido 84,5 %; 3.771 productos, 9.390.345,37 GBP, y descuentos −5.091,31 GBP. 9.390.345,37 − 5.091,31 = 9.385.254,06: cuadran entre sí.
- **Suites:** backend 829 (unos 2 min), aceptación con Online Retail 15 (unos 6 min), frontend 127 con build y lint sin avisos, y punta a punta 12; todas en verde con el código de este commit.

### 54 · 17/12/2026 · Análisis de productos, tarea 4: pantalla «Productos»

**Commit:** este.

**Qué se hizo**
- **Pantalla «Productos»** (`/empresas/:id/productos`, en la barra lateral), con los datos de la tarea 2:
  - abre con los últimos 12 meses;
  - por moneda, una frase con lo que suman los productos y lo que la lista no incluye: los descuentos y, si las hay, las líneas sin código de producto (D34);
  - la evolución del producto elegido (el primero, al abrir) y la lista, ordenada por ventas netas o por unidades, de 50 en 50 con «Ver más productos»;
  - cada producto se ve con su nombre (D35), su código y cuántas descripciones tiene si son varias; las unidades salen «—» si alguna línea no las trae.
- **Filtro por país:** va en la dirección (`?pais=<clave>`), así que el enlace «Productos» de cada país en la pantalla «Países» llega ya filtrado. El desplegable lista los países con ventas en el periodo, por nombre, y conserva el de la dirección aunque no tenga ventas en el periodo elegido. `countryFromKey` da el nombre de una clave sin pedirlo a la API.
- **Enlace desde «Países»:** solo lleva el país. La moneda no hacía falta: «Productos» enseña todas las monedas.

**Verificación**
- **Tests:** 8 nuevos (7 de la pantalla y 1 del formato), 127 en total, con build y lint sin avisos.
- **Mutaciones:** quitar el país de la petición de la lista y quitar la frase de las líneas sin producto hacen fallar un test cada una.
- **En el navegador:** pendiente de la tarea 5.

### 53 · 17/12/2026 · Análisis geográfico, tarea 3: pantalla «Países»

**Commit:** este.

**Qué se hizo**
- **Pantalla «Países»** (`/empresas/:id/paises`, en la barra lateral), con los datos de la tarea 1:
  - abre con los últimos 12 meses, como «Clientes»;
  - por moneda, la evolución del país elegido (el primero, al abrir) y la tabla de países: ventas netas, peso con una barra, pedidos y clientes;
  - cada país es un botón que elige su evolución, y tiene un enlace a sus productos (`…/productos?pais=…&moneda=…`), que la pantalla de la tarea 4 recibirá;
  - los grupos sin código ISO llevan la etiqueta «sin código ISO»;
  - las definiciones de la API, plegadas al final.
- **Nombre de cada país:** `formatCountry` lo da en español con `Intl.DisplayNames` («Irlanda», «Reino Unido»); sin código ISO, el texto original; sin ninguno, «Sin país». Solo es formato: la agrupación la decide el backend (D36).
- **Gráfico:** el de la evolución del panel admite un título, y se reutiliza.
- **Tests del frontend:** `findBy…` espera ahora hasta 3 s (`src/test/setup.ts`). El primer test de esta pantalla fallaba en la suite completa y pasaba solo. El gráfico se carga aparte y, con otros tests en paralelo, tardaba algo más de 1 s, lo que `findBy…` espera por defecto. Es la explicación más probable del test del panel que falló una vez en la entrada 47. Esperar más no frena los tests que pasan.

**Verificación**
- **Tests:** 7 nuevos: 6 de la pantalla y 1 del formato. La suite pasó tres veces seguidas (119), con build y lint sin avisos.
- **En el navegador:** pendiente de la tarea 5, con Online Retail.

### 52 · 17/12/2026 · Análisis de productos, tarea 2: productos en la API

**Commit:** este.

**Qué se hizo**
- **`app/services/products.py`:**
  - **`summary`:** por moneda, cuántos productos hay y cuánto suman. También lo que queda fuera de la lista: los descuentos (D34) y las ventas sin código de producto.
  - **`ranking`:** los productos de una moneda, de más a menos ventas netas o unidades, por páginas con cursor. Los empates van por código y los productos sin unidades, al final.
  - **`product_evolution`:** la serie de un producto.
- **Filtro por país:** los tres admiten `country`, la clave de un país de la tarea 1.
- **Nombre de cada producto (D35):** la descripción más frecuente, después la más reciente y después la alfabética, con cuántas descripciones distintas tiene.
- **Cursor:** solo vale para su listado. La moneda, el orden y el país van dentro, así que un cursor de «por ventas» no sirve para «por unidades».
- **API:**
  - `GET /companies/{id}/products`, `…/products/summary` y `…/products/evolution`;
  - en el inventario de aislamiento;
  - OpenAPI y tipos regenerados.

**Cifras con Online Retail** (consultas de solo lectura sobre la base de datos de trabajo, del 01/12/2010 al 09/12/2011):
- **Los países suman 9.787.012,66 GBP:** las ventas netas del panel (D1).
- **Productos y descuentos dan la misma cifra:** 3.813 productos suman 9.792.708,88, y los descuentos, −5.696,22.
- **Los primeros productos:** «REGENCY CAKESTAND 3 TIER» (164.762,19) y «WHITE HANGING HEART T-LIGHT HOLDER» (99.846,98, con 2 descripciones).
- **Tiempos:**
  - la lista de países, 1,3 s;
  - el resumen de productos, 0,7 s;
  - una página de productos, 0,4 s;
  - una serie, 0,1 a 0,2 s.

  Si se vuelve lento, se puede precalcular, como los totales del panel.

**Verificación**
- **Tests:** 11 del cálculo y 8 de la API, nuevos, más 9 casos del inventario de aislamiento. Suite habitual: 829 en verde.
- **Mutaciones:** 8, todas detectadas al final:
  - contar los descuentos en los productos;
  - quitar cualquiera de los desempates del nombre;
  - dar unidades con cantidades vacías;
  - repetir el último producto al pasar de página;
  - aceptar un cursor de otro listado;
  - olvidar el filtro por país;
  - contar los descuentos sin código entre las ventas sin producto.

  Dos no las detectaba ningún test a la primera, porque los tests estaban mal planteados:
  - en el desempate del nombre, la descripción más reciente también era la primera alfabética;
  - las líneas sin código del test eran todas ventas.

  Se corrigieron los dos tests.

### 51 · 17/12/2026 · Análisis geográfico y de productos, tarea 1: ventas por país en la API

**Commit:** este.

**Objetivo.** Empezar los análisis de `InsightFlow.md` §7.2 y §7.3, que el plan por etapas no recogía y el usuario pidió al terminar la Etapa 6. Antes de escribir código se le preguntó lo que cambia cifras. Eligió las opciones recomendadas: D34 (productos sin descuentos), D35 (nombre de un producto) y D36 (países por código ISO y, si no, por el texto). Plan en cinco tareas, un commit cada una:
1. países en la API (esta);
2. productos en la API, con el filtro por país;
3. pantalla «Países»;
4. pantalla «Productos»;
5. pruebas de punta a punta, capturas y documentación.

**Qué se hizo**
- **`app/services/geography.py`:**
  - **`countries`:** ventas netas (D1), peso sobre el total, pedidos y clientes identificados de cada país, por moneda, de más a menos ventas;
  - **`country_evolution`:** la serie de un país por día, semana o mes;
  - **la clave de cada país:** el código ISO; `label:<texto>` sin código; `none` sin país. La usan la evolución y, en la tarea 2, el filtro de productos.
- **`app/services/analysis.py`:** lo que compartirán países y productos: las líneas confirmadas del periodo en la zona de la empresa, el inicio de cada día, semana o mes, la serie con ceros y el porcentaje.
- **API:**
  - `GET /companies/{id}/countries` y `GET …/countries/evolution`;
  - en el inventario de aislamiento (`test_isolation.py`): sin sesión, con otra empresa y sin filtrar datos ajenos;
  - nombres en español de los campos nuevos en los 422: País, Producto y Orden;
  - esquema OpenAPI y tipos del frontend regenerados;
  - `check_points` y `or_422` de `api/indicators.py` pasan a ser públicos para reutilizarlos.

**A diferencia del panel,** no hay totales precalculados por país: la consulta agrupa las líneas del periodo, como el RFM. Si se vuelve lenta, se puede precalcular.

**Verificación**
- **Tests:** 9 del cálculo y 5 de la API, nuevos, más 6 casos del inventario de aislamiento. Suite habitual: 801 en verde.
- **Mutaciones:** 5, todas detectadas:
  - contar envíos como ventas;
  - contar clientes que solo anularon;
  - juntar los países sin código ISO;
  - dar pedidos sin documento;
  - no ordenar.

  La última no la detectaba ningún test: el orden en que PostgreSQL devolvía los grupos coincidía por casualidad con el esperado. Se añadió un test con un orden por ventas distinto del alfabético.

### 50 · 17/12/2026 · Etapa 6, tarea 5: datos de demostración y capturas

**Commit:** este.

**Objetivo.** Que el proyecto se entienda en GitHub sin arrancarlo (`InsightFlow.md` §11, Etapa 6): datos de demostración y capturas, sin información privada. Publicar una demo en internet queda para el usuario (`NEXT_STEPS.md`, apartado 4).

**Qué se hizo (T35)**
- **Datos:** Online Retail completo, un conjunto de datos público (UCI, CC BY 4.0), importado en una empresa de demostración, «Tienda de regalos (demo)», en `Europe/London` como el perfil. El usuario `demo@insightflow.example` sale de `frontend/demo/seed.json`. Va a la base de datos de tests, que se reconstruye en cada ejecución. Nunca toca la de trabajo.
- **Cómo se monta:** con el mismo lanzador que las pruebas de punta a punta. `scripts/e2e_backend.py` admite ahora `--seed` para elegir otro archivo de datos.
- **Capturas:**
  - `npm run demo:capturas` (`frontend/demo/`) importa el Excel desde el asistente, lo confirma y guarda en `docs/screenshots/` seis capturas: login, revisión, panel, «Clientes», cargas y móvil;
  - tarda unos 2 minutos;
  - si falta el Excel, se salta con un mensaje;
  - las capturas de páginas muy largas se recortan, para no publicar la tabla de clientes entera.
- **README:** un apartado «Capturas» con cuatro de ellas y la cita del conjunto de datos, comprobada en la página de UCI. La cita también está en `backend/sample-data/README.md`.

**Problemas que enseñaron las capturas, corregidos**
- **Panel:** con una cifra grande, como 9.385.254,06 GBP, el número se partía en dos líneas en su tarjeta a 1280 px. Ahora el tamaño de la cifra sigue al ancho de la tarjeta (`clamp` con unidades de contenedor), igual en las cuatro y nunca mayor que antes. No hay test automático: jsdom no calcula el diseño. Se comprobó en las capturas a 1280 y a 390 px.
- **Mensajes de las incidencias:** decían «135080 líneas» y «1031 cancelaciones», mientras el resto de la pantalla agrupa los miles. Ahora «135.080» y «1.031», como `formatInteger`. Tiene un test nuevo, que fallaba antes del cambio.
- **Revisión de la carga:** la primera captura se hizo mientras ponía «Cargando incidencias…». Ahora el recorrido espera a que no quede ningún «Cargando».

**Verificación**
- **Suite habitual:** 781 en verde.
- **Aceptación con Online Retail:** 15 en verde.
- **Frontend:** 112 en verde, con build y lint sin avisos.
- **Punta a punta:** 10 en verde.
- **El recorrido de las capturas:** tres veces en verde; se revisaron las seis imágenes.

**Privacidad.** Solo hay datos públicos (Online Retail) y la cuenta inventada de la demostración, cuya contraseña solo vale en la base de datos de tests. Ni `.env` ni la base de datos de trabajo intervienen.

**Documentación:** README (capturas y cómo regenerarlas; además, la duración real de la suite de aceptación, unos 6 min, y el candado de la base de datos de tests), `AGENTS.md` (duraciones), `DECISIONS.md` (T35) y `NEXT_STEPS.md`, reescrito al cerrar la sesión.

### 49 · 17/12/2026 · Etapa 6: el trabajador limpia las sesiones caducadas

**Commit:** este.

**Objetivo.** Cerrar un pendiente de la entrada 44 que no necesitaba decisión. Una sesión caducada se borra cuando alguien intenta usarla, pero la que nadie vuelve a usar se quedaba para siempre en `user_sessions`.

**Qué se hizo**
- `auth.purge_expired_sessions` borra las sesiones que `resolve` ya no abriría, con las mismas reglas: 7 días desde el login, o más de 8 horas sin uso.
- El trabajador lo llama como mucho una vez por hora (`SessionSweeper`, `SESSION_SWEEP_EVERY`), y solo cuando no hay importaciones, que van primero. Con varios trabajadores cada uno lo hace por su cuenta: borrar dos veces lo mismo no hace daño.
- Se borró la rama local `importador-multiorigen`, ya integrada en `master` (con `git branch -d`, que se niega si no lo está).

**Verificación**
- **Tests:** 3 nuevos:
  - qué sesiones se borran y cuáles no;
  - el límite exacto, igual que `resolve`;
  - la espera de una hora.

  La suite habitual: 780 en verde.
- **Mutaciones:** quitar cualquiera de las dos condiciones, o cambiar `<` por `<=` en la de 8 horas, hace fallar un test.

**Problema encontrado.** El primer test estaba mal planteado. Para tener una sesión de más de 7 días «usada hace poco» llamaba a `resolve`, pero esa llamada ya la borraba por llevar más de 8 horas sin uso. Ahora la última actividad se escribe directamente en la base de datos.

### 48 · 17/12/2026 · Etapa 6, tarea 4: documento de arquitectura

**Commit:** este.

**Objetivo.** Una vista de conjunto para quien llega al proyecto (`InsightFlow.md` §11, Etapa 6). El detalle ya estaba repartido: tablas en `DATA_MODEL.md`, reglas en `IMPORT_FORMAT.md` y motivos en `DECISIONS.md`. Faltaba cómo encajan las piezas.

**Qué se hizo.** `docs/ARCHITECTURE.md`, con cuatro diagramas en Mermaid, que GitHub muestra sin instalar nada:
1. las piezas: frontend, API, trabajador, PostgreSQL y almacenamiento;
2. las capas del backend;
3. la secuencia de una importación, del archivo al panel;
4. el camino de una petición hasta las políticas de seguridad a nivel de fila.

Añade también las pruebas por niveles y lo necesario para desplegar, con lo que queda por decidir: CORS si el frontend y la API van en orígenes distintos, y la limpieza de sesiones caducadas.

**Verificación.**
- Cada dato del documento se comprobó con el código: las rutas de `App.tsx`, los límites de la cola en `queue.py` y los números de pruebas de la entrada 47. También cada referencia (D14, D19, D20, D24 a D26, D29, D32, D33, T9, T26, T33, T34 y las tareas E2, E3, E5, E9 y E11).
- Un dato estaba mal en el primer borrador y se corrigió: los totales precalculados van por tramos de 15 minutos en UTC, no por hora.
- No cambia código.

**Documentación:** enlaces en el README y en `AGENTS.md`, con la regla de mantenerlo al día.

### 47 · 17/12/2026 · Etapa 6, tarea 3: revisión de la experiencia de usuario

**Commit:** este.

**Objetivo.** Recorrer la aplicación como la usaría alguien y corregir lo que confunde, sin cambiar ninguna cifra ni regla (`AGENTS.md`, apartado 1). El usuario dejó elegir el alcance; se recorrió cada pantalla en tres situaciones:
- una empresa vacía;
- con el archivo del TPV;
- con Online Retail completo.

**Cómo se revisó.** Un recorrido de Playwright, fuera de Git, contra el backend de las pruebas de punta a punta. Hace capturas de cada pantalla, también con errores provocados: zona horaria mala, nombre en blanco, archivo que no es del perfil y el mismo archivo dos veces. Se revisaron las capturas una a una.

**Qué se encontró y qué se hizo**

| # | Problema | Arreglo |
|---|---|---|
| 1 | Los errores de validación (422) salían en inglés («String should have at least 1 character») y sin decir qué campo | `app/api/validation.py` los reescribe en español: «Nombre: no puede estar en blanco.», «Falta «Nombre».» y quita «Value error, » de los propios. Mantiene la forma de FastAPI (`loc`, `type`, `msg`): el contrato OpenAPI no cambia. Un tipo de error desconocido da «campo: el valor no es válido.», nunca inglés. |
| 2 | En «Clientes», una puntuación sin clientes mostraba «NaN días», «NaN pedidos», «NaN – NaN EUR» | Muestra solo el 0: la API da `min` y `max` vacíos y el frontend los formateaba igual. |
| 3 | La tabla «Filas del archivo» no cabía a 1280 px: la última columna y su cifra quedaban cortadas | Una fila por concepto, en la columna izquierda del resumen. |
| 4 | El aviso de archivo repetido daba la hora en UTC y el identificador interno de la carga | La hora de la empresa, sin identificador, y un enlace «Ver la carga anterior». |
| 5 | Las notas de la carga decían «1 filas», «1 líneas», «1 códigos» y citaban decisiones internas («(D13)», «(D5)») | Singular y plural, terminadas en punto y sin referencias internas. |
| 6 | Muchos mensajes de la API empiezan en minúscula, porque también se usan detrás de dos puntos | El frontend pone la primera letra en mayúscula al mostrarlos (`asSentence`), en los errores y en las incidencias. Solo cambia esa letra. |
| 7 | Una carga fallida por columnas que faltan no orientaba, y solo ofrecía descartarla | El mensaje pregunta si el archivo es del tipo que espera el perfil, y se ofrece «Importar otro archivo». |
| 8 | «Procesando» no decía nada durante minutos con un archivo grande | Avisa de que puede tardar y de que se puede salir: la carga sigue en segundo plano. |
| 9 | «Importar» en el menú, estando ya en el asistente, no volvía al primer paso | Cada llegada a la dirección empieza de cero. |
| 10 | «Sin comparación: los datos empiezan el X: no cubren el periodo anterior (…) completo», con dos veces dos puntos | «…los datos empiezan el X y no cubren entero el periodo anterior (…)». |
| 11 | El estado vacío de «Clientes» decía «El panel se llena…» | «Las cifras aparecen cuando…», que vale para las dos pantallas. |

**Problema encontrado al revisar: pytest y las pruebas de punta a punta a la vez.** Lancé `pytest` mientras el recorrido importaba Online Retail. `pytest` reconstruyó `insightflow_test` debajo de la API y el trabajador, el trabajador perdió las tablas y el script lo paró todo. Era el límite apuntado en T34, pero dependía de acordarse. Ahora hay un candado de PostgreSQL (`pg_try_advisory_lock`), `claim_test_database` en `app/db/migrations.py`:
- `pytest` lo toma toda la sesión y `scripts/e2e_backend.py` mientras está en marcha;
- el segundo en llegar se para con un mensaje que lo explica, sin tocar la base de datos;
- si el proceso muere, PostgreSQL suelta el candado solo.

**Lo que no se cambió**
- **«102,6 % de las ventas netas tiene cliente identificado»** con el archivo del TPV. Es correcto según D29: la única línea sin cliente es una anulación, que resta, así que las ventas con cliente superan el total. Pero confunde. Cambiar cómo se calcula o se presenta la cobertura es una regla de negocio: queda como pregunta para el usuario (`NEXT_STEPS.md`).
- **Mensajes técnicos de algunas incidencias,** como «línea clasificada como «other»» o «añádelo a status_values». Hablan del perfil por dentro, útiles para quien lo configura. Tendría sentido cambiarlos cuando haya una pantalla para editar perfiles.
- **Las incidencias ya guardadas** conservan el texto con el que se crearon: los cambios 5 y 7 valen para las cargas nuevas.

**Verificación**
- **Tests:**
  - **Backend:** 22 nuevos: los mensajes 422, las notas, las columnas que faltan, el archivo repetido, la comparación y el candado. Suite habitual: 777 en verde.
  - **Aceptación con Online Retail:** las 15 en verde.
  - **Frontend:** 5 nuevos y 6 cambiados, por los textos que cambian a propósito; 112 en verde, con build y lint sin avisos.
  - **Punta a punta:** 10 en verde, con la tabla del resumen en vertical.
- **El candado,** comprobado en los dos sentidos con los procesos de verdad. Con el backend de las pruebas en marcha, `pytest` se para y la API sigue respondiendo. Con `pytest` en marcha, el script no arranca.
- **Un test intermitente:** «muestra la variación con signo frente al periodo anterior» del panel falló una vez mientras Online Retail se importaba en segundo plano, con la máquina cargada. Solo pasó tres veces de tres, y la suite entera, dos veces. Parece un tiempo de espera; si vuelve a fallar, habrá que mirarlo.
- **El recorrido de capturas, repetido después de los arreglos** (ver «Problemas encontrados»).

**Documentación:** `AGENTS.md` (nombres de campo en español y candado de la base de datos de tests) y `NEXT_STEPS.md`.

### 46 · 17/12/2026 · Etapa 6: linter de Python (Ruff)

**Commit:** este.

**Objetivo.** Que un nombre sin definir no vuelva a llegar a `master`, como el de la entrada 45. El usuario dejó elegir la mejor opción para el resto de la Etapa 6; era la recomendada en `NEXT_STEPS.md`.

**Qué se hizo**
- **Configuración** (`backend/pyproject.toml`): Ruff solo con las reglas que detectan errores, no el estilo:
  - `F` (Pyflakes): nombres sin definir, importaciones y variables sin usar…
  - `E9`: errores de sintaxis.

  Las migraciones ya aplicadas quedan fuera: no se modifican (`DATA_MODEL.md` §5).
- **Parte de la suite habitual:** `tests/test_lint.py` ejecuta Ruff, así que `pytest` falla si encuentra algo y no hay que acordarse de lanzarlo.
- **Encontró 4 importaciones sin usar,** quitadas: `shutil` en `app/api/imports.py` y tres en los tests. Ningún error más.
- **Dependencia nueva:** `ruff` 0.17.8, en `requirements-dev.txt`. Es un único ejecutable, rápido (0,2 s en todo el backend) y sin configuración que mantener. La alternativa, `pyflakes`, detecta lo mismo pero es más lenta y no corrige nada.

**Verificación**
- **Mutación:** con el fallo de `deps.py` de vuelta, `tests/test_lint.py` falla con `F821 Undefined name get_settings`.
- **Suite habitual:** 755 en verde.

**Documentación:** `AGENTS.md` (comandos y dependencias).

### 45 · 17/12/2026 · Etapa 6, tarea 2: pruebas de punta a punta con Playwright

**Commit:** este.

**Objetivo.** Probar la aplicación montada, en un navegador real, segunda tarea de la Etapa 6. El usuario eligió las opciones recomendadas (T34):
- Playwright;
- la API y el trabajador de verdad sobre la base de datos de tests, arrancados desde la propia prueba;
- cuatro recorridos: login, importar y confirmar, revertir y aislamiento entre empresas.

**Qué se hizo**
- **Fallo encontrado y corregido:** el commit del login (`11106dd`) quitó `from app.core.config import get_settings` de `app/api/deps.py`, pero `get_storage()` lo seguía usando.
  - **Consecuencia:** con la API arrancada, subir un archivo respondía 500 (`NameError`).
  - **Por qué no se vio:** los tests de la API sustituyen `get_storage` por una carpeta temporal.
  - **Ahora lo detectan:** `tests/api/test_deps.py`, que usa la versión real, y la prueba de importación de Playwright.
- **Backend:**
  - **Configuración:** opción `USE_TEST_DATABASE`, para que la aplicación trabaje sobre `POSTGRES_TEST_DB`.
  - **Migraciones:** `app/db/migrations.rebuild()` borra y vuelve a crear el esquema con las migraciones. Lo usan pytest (antes estaba en `tests/conftest.py`) y las pruebas de punta a punta.
  - **Datos de las pruebas:** `app/services/e2e_seed.py` crea los usuarios y las empresas de `frontend/e2e/seed.json`. Son dos cuentas inventadas, cada una propietaria de su empresa y con identificadores fijos.
  - **Arranque:** `scripts/e2e_backend.py` reconstruye la base de datos de tests y crea esos datos. Después arranca `uvicorn` (puerto 8001) y el trabajador con `USE_TEST_DATABASE=true` y los archivos en `storage/e2e/`. Si uno de los dos se cae, para el otro.
- **Frontend:**
  - **Configuración:** `playwright.config.ts` arranca ese script y un Vite en el puerto 5174, con `API_PROXY_TARGET` apuntando a la API de pruebas. Las pruebas van una detrás de otra, porque comparten la base de datos. Usa el Chrome instalado (T34).
  - **Pruebas,** en `e2e/`:
    - `auth.spec.ts`: contraseña equivocada; entrar, ver la empresa, cookie `HttpOnly` y cerrar la sesión, que no vuelve al recargar.
    - `import.spec.ts`: el panel vacío; importar `tpv_tienda_cases.csv` creando el perfil desde la plantilla; el resumen de la carga (16 leídas, 9 importadas, 2 con advertencias, 6 con errores, 1 copia); confirmar; las cifras del panel; «Clientes»; revertir, y el panel vuelve a estar vacío.
    - `isolation.spec.ts`: el otro usuario no ve la empresa en su lista, no puede abrirla por su dirección y la API le responde 404.
  - **Cambios para que convivan con Vitest:** `npm run e2e` nuevo; Vitest solo busca tests en `src/`; los archivos de Playwright están en `tsconfig.node.json`; `e2e-results/` y `e2e-report/`, fuera de Git.
- **Cifras esperadas del panel,** calculadas a mano desde el archivo y D1, no copiadas de la API:
  - ventas netas: 1.196,94 EUR;
  - pedidos: 4;
  - unidades: 3;
  - importe medio por pedido: 299,23 EUR.

  El cálculo está en la cabecera de `import.spec.ts`.
- **`npm run build` volvía a fallar:** el último test de `Auth.test.tsx` de la entrada 44 devolvía una promesa donde el tipo solo admitía una respuesta. Lo comprobé en una copia limpia del commit `e38df00`. Corregido el tipo del test.
- **Dependencia nueva:** `@playwright/test` 1.66, en las de desarrollo del frontend. Maneja un navegador real, espera solo a que aparezcan los elementos y arranca los servidores que necesita la prueba. La alternativa, Cypress, pesa más y maneja peor las cookies y las varias pestañas (T34).

**Verificación**
- **Tests:**
  - **Backend:** 6 nuevos: el almacenamiento real, la opción de la base de datos y los datos de las pruebas. Suite habitual: 754 en verde.
  - **Frontend:** 107 en verde, sin avisos de lint, y el build vuelve a funcionar.
  - **Punta a punta:** 10 en verde en unos 30 s, ejecutadas tres veces seguidas desde cero. Al terminar no queda ningún proceso en marcha.
- **Mutaciones:**
  - **El fallo de `deps.py`:** con él de vuelta, la prueba de importación falla al subir el archivo, con el `NameError` en el registro de la API.
  - **Ventas netas:** sin las devoluciones en los totales precalculados (migración `c62714b8d6fa`), la prueba del panel falla, porque no encuentra 1.196,94. Las pruebas reconstruyen la base de datos desde las migraciones, así que lo ven.
  - **Una mutación que no se detecta, y no es un fallo:** quitar del frontend la actualización del panel al confirmar. Al volver al panel, TanStack Query pide de nuevo los datos porque los considera antiguos (`staleTime` 0). Solo se notaría con el panel abierto en otra pestaña.

**Problemas encontrados**
- **La descarga del navegador de Playwright no avanzaba:** se quedó en 0 bytes durante 9 minutos. Se usa el Chrome instalado. En otra máquina sin Chrome: `E2E_BROWSER_CHANNEL=msedge`, o descargar el Chromium de Playwright.
- **Pytest y las pruebas de punta a punta comparten `insightflow_test`,** y las dos la reconstruyen al empezar: no se ejecutan a la vez.

**Pendiente**
- Ejecutarlas en integración continua, cuando la haya.
- Más recorridos, si se necesitan: cambiar la contraseña, descartar una carga y los roles sin permiso para importar.

**Documentación:** `DECISIONS.md` (T34), `AGENTS.md`, `NEXT_STEPS.md` y `README.md`.

### 44 · 17/12/2026 · Etapa 6: login con usuario y contraseña

**Commit:** este.

**Objetivo.** Sustituir el usuario de desarrollo fijo (D21) por un login real, primera tarea de la Etapa 6. El usuario eligió empezar por aquí y con usuario y contraseña propios, y decidió las reglas (D33). Las decisiones técnicas están en T33.

**Qué se hizo**
- **Base de datos:** migración `174259237041`. El usuario guarda el hash de su contraseña, los intentos fallidos seguidos y hasta cuándo espera. La tabla `user_sessions` guarda las sesiones: el SHA-256 del token, la última actividad y la caducidad.
- **Servicio `auth`:**
  - contraseñas con Argon2id;
  - sesiones de 8 h sin uso y 7 días como máximo; la última actividad se escribe como mucho una vez por minuto;
  - espera de 15 minutos tras 5 fallos, con el mismo error falle lo que falle;
  - cerrar solo la sesión actual; cambiar la contraseña cierra las demás.
- **API:** `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` y `POST /auth/password`. La sesión va en la cookie `insightflow_session` (`HttpOnly`, `SameSite=Lax` y `Secure` con `COOKIE_SECURE`). `get_current_user` lee la sesión: sin ella, todo endpoint de datos responde 401.
- **Cuentas:** `scripts/users.py` crea cuentas (`crear`), restablece la contraseña cerrando sus sesiones (`clave`) y da acceso a una empresa (`acceso`). Pide la contraseña dos veces sin mostrarla. `scripts/seed_dev.py` pone `DEV_USER_PASSWORD` de `.env` al usuario de desarrollo si no tiene contraseña; si ya la tiene, no la cambia.
- **Frontend:**
  - `AuthGate` pregunta al abrir quién ha entrado y, sin sesión, muestra el login.
  - Si cualquier petición responde 401 (la sesión caducó), se olvida todo lo cargado y se vuelve al login.
  - La barra lateral muestra quién ha entrado y permite cambiar la contraseña (en una ventana) y cerrar la sesión. La pantalla de elegir empresa también permite cerrarla.
  - Al cerrar sesión se olvida la empresa recordada.
- **Tests de la API:** la fixture `dev_user` entra de verdad, por `POST /auth/login`. La prueba de aislamiento comprueba además que, sin sesión, las 25 rutas que lo requieren responden 401 y no cambian nada.
- **Dependencia nueva:** `argon2-cffi` 25.1, para cifrar las contraseñas con Argon2id, lo que recomienda OWASP. La biblioteca estándar de Python no lo incluye, y escribirlo a mano no es seguro.

**Verificación**
- **Tests:**
  - **Backend:** 84 nuevos: el servicio, la API, el script de usuarios, el usuario de desarrollo y la prueba de aislamiento sin sesión. Suite habitual: 748 en verde.
  - **Frontend:** 11 nuevos; 107 en verde, sin avisos de lint, y el build funciona.
- **Mutaciones:**
  - **Backend:** rompí a propósito 29 partes. Al principio pasaban desapercibidas 4:
    - el recuento de fallos que no vuelve a cero al acabar la espera;
    - restablecer la contraseña sin quitar la espera;
    - la segunda pregunta de la contraseña al restablecerla;
    - el cálculo de un hash falso con la cuenta en espera.

    Añadí tests para las tres primeras. La cuarta solo cambia el tiempo de respuesta, no el resultado, así que un test de comportamiento no puede verla.
  - **Frontend:** rompí a propósito 9 partes. Pasaba desapercibida una, olvidar la caché al cerrar sesión; reforcé el test y ahora la detecta.
- **Aceptación con Online Retail:** las 15 en verde (`pytest -m dataset`, unos 5 min), con el usuario de los tests entrando por el login.
- **Base de datos de trabajo:** migrada a `174259237041` y la API reiniciada. Sin sesión, responde 401. La pantalla de login revisada en el navegador.

**Pendiente**
- **Contraseña del usuario de desarrollo:** falta poner `DEV_USER_PASSWORD` en `.env` y ejecutar `python scripts/seed_dev.py` para poder entrar en local.
- **Sesiones caducadas:** se borran cuando alguien intenta usarlas; las que nadie vuelve a usar se quedan en la tabla. Habrá que limpiarlas periódicamente, por ejemplo desde el trabajador.
- **Requisitos de la contraseña:** sin requisitos de momento (riesgo aceptado en D33); antes de un uso real, al menos una longitud mínima.

**Documentación:** `DECISIONS.md` (D33 y T33), `NEXT_STEPS.md`, `README.md`, `AGENTS.md` y `.env.example`.

### 43 · 17/12/2026 · Etapa 5, tarea 5.5: pantalla «Clientes» con el RFM y los segmentos

**Commit:** este.

**Objetivo.** Mostrar en el dashboard el RFM y los segmentos (`InsightFlow.md` §7.5), última tarea de la Etapa 5. El usuario decidió (D32): una pantalla con los segmentos primero, y la segmentación calculada al pedirla.

**Qué se hizo**
- **API:**
  - `GET /companies/{id}/segments?currency=…&date_from=…&date_to=…` da los segmentos de una moneda y un periodo: cada grupo con sus medianas, mínimos y máximos, su parte de los clientes y de las ventas netas y su silueta; las mismas cifras de todos los clientes; la silueta y la estabilidad del conjunto; las limitaciones y las definiciones.
  - `GET …/segments/customers` da los clientes con sus medidas, sus puntuaciones y su segmento, por páginas y filtrable por segmento.
  - Sin RFM disponible (D29) o con menos de 5 clientes no hay segmentos, y se dice por qué. Con menos de 5 clientes la lista se muestra igual, sin segmento.
  - Las limitaciones se escriben en `segmentation.limitations` a partir de los datos. Las usan la API y `scripts/segment_experiment.py`, así que la pantalla y `docs/SEGMENTATION.md` dicen lo mismo.
  - `load_customers` lee ahora los clientes en una sola consulta, en vez de página a página.
- **Pantalla «Clientes»** (`/empresas/<id>/clientes`, en la barra lateral, para todos los roles). Usa el mismo selector de periodo que el panel, sacado a `PeriodBar` y `usePeriod`, y abre con los 12 meses que terminan en la última venta (D28). En cada moneda, de arriba abajo:
  1. la cobertura de los identificadores, con su aviso;
  2. los 4 segmentos, cada uno en una tarjeta frente a la mediana de todos y con una barra de su parte de las ventas netas;
  3. «Cómo leer los segmentos», con las limitaciones;
  4. el reparto de las puntuaciones R, F y M, con su rango;
  5. la lista de clientes con su segmento, filtrable y por páginas.

**Con Online Retail** (12 meses): los 4 segmentos y las limitaciones salen iguales que en `docs/SEGMENTATION.md`. La primera consulta de segmentos tarda unos 4 s: unos 2 s en leer los clientes y el resto en K-Means. La lista de clientes vuelve a calcular los segmentos.

**Verificación**
- **Tests:**
  - **Backend:** 24 nuevos: 11 del servicio, 9 de la API y 4 casos de la prueba de aislamiento para las 2 rutas nuevas. Suite habitual: 664 en verde.
  - **Frontend:** 15 nuevos (12 de la pantalla, 2 de formatos y 1 de la barra lateral). 96 en verde; lint y build sin avisos.
- **Mutaciones:**
  - **Servicio:** rompí a propósito 10 partes. Al principio 2 pasaban desapercibidas: el final exacto de una página y que la cobertura sea la de las ventas netas y no la de las líneas. Añadí un test para cada una y ahora todas las detecta alguno.
  - **Pantalla:** rompí a propósito 13 partes y los tests detectan 12. La otra es equivalente: recorre las puntuaciones en el mismo orden.
- **Informe:** `docs/SEGMENTATION.md` regenerado sale idéntico salvo la fecha.
- **Navegador:** revisada con los datos reales. Se corrigieron dos detalles: los rangos de un solo valor («1 pedido» en vez de «1 – 1 pedidos») y el fondo de la columna de puntuación.

**Pendiente**
- **Rendimiento:** si la segmentación se vuelve lenta con más datos, se guarda (D32). Ahora la lista de clientes la calcula otra vez; un primer paso sería compartir el cálculo entre las dos peticiones.

**Documentación:** `DECISIONS.md` (D32), `NEXT_STEPS.md` y `README.md`.

### 42 · 17/12/2026 · Etapa 5, tarea 5.4: 4 grupos, descritos y evaluados

**Commit:** este.

**Objetivo.** El usuario aceptó la recomendación de 4 grupos (D31) y pidió seguir: describir y evaluar los segmentos (`InsightFlow.md` §7.5).

**Qué se hizo**
- **`segmentation.describe`** (4 grupos por defecto) da:
  - de cada grupo, la mediana, el mínimo y el máximo de cada medida, sus ventas netas, qué parte de las ventas netas suponen y su silueta media;
  - las mismas cifras de todos los clientes juntos, para comparar;
  - la silueta y la estabilidad del conjunto;
  - el grupo de cada cliente, para poder consultar las medidas que lo explican.
- **Una sola silueta:** la silueta de cada cliente se calcula una vez, con la misma muestra que toma `silhouette_score` de scikit-learn. De ahí salen la media del conjunto y la de cada grupo.
- **`docs/SEGMENTATION.md`** tiene una sección nueva, «Segmentos elegidos». Cada grupo aparece frente a todos los clientes, con el rango de cada medida, y hay unas limitaciones que se escriben a partir de los datos: la lectura de la silueta, los clientes que quedan fuera, que los grupos dependen del periodo y de la moneda, y lo que los grupos no dicen.

**Los 4 grupos con Online Retail** (12 meses; medianas, y entre paréntesis las de todos los clientes):

| Grupo | Clientes | Parte de las ventas netas | Última compra | Pedidos | Ventas netas por cliente | Silueta |
|---:|---:|---:|---|---|---|---:|
| 1 | 36,1 % | 6,6 % | hace 172 días (49) | 1 (2) | 286,79 (651,47) GBP | 0,404 |
| 2 | 17,5 % | 4,0 % | hace 18 días (49) | 2 (2) | 375,42 GBP | 0,246 |
| 3 | 29,4 % | 24,9 % | hace 50 días (49) | 4 (2) | 1.241,27 GBP | 0,319 |
| 4 | 17,0 % | 64,5 % | hace 7 días (49) | 9 (2) | 3.348,48 GBP | 0,301 |

- El grupo 4 reúne al 17 % de los clientes y al 64,5 % de las ventas netas.
- El grupo 2 es el más difuso: sus clientes están cerca de los grupos vecinos.

**Verificación**
- **Tests:** 7 nuevos. La silueta de cada grupo y la muestra se comparan con scikit-learn calculado aparte; se comprueba que cada cliente está en un solo grupo y que los grupos claros de los datos de prueba no se parten. Suite habitual: 640 en verde.
- **Mutaciones:** 12 en el código nuevo. Sobrevivieron 2, las dos sobre qué clientes entran en la muestra de la silueta; se añadió la comparación con `silhouette_score` y ahora todas las detecta algún test.
- **Las cifras de antes no cambian:** la evaluación de 2 a 8 grupos y sus tablas salen idénticas a las de la entrada 41 después de reorganizar el código.

**Sin hacer:** mostrarlo en el dashboard (tarea 5.5), con una API para la segmentación.

**Documentación:** `DECISIONS.md` (D31), `docs/SEGMENTATION.md` (regenerado) y `NEXT_STEPS.md`.

### 41 · 17/12/2026 · Etapa 5, tarea 5.3: experimento de K-Means

**Commit:** este.

**Objetivo.** El usuario pidió probar K-Means con variables preparadas y escaladas. Antes eligió (D30 y T32):
- un experimento reproducible, sin API ni pantalla todavía;
- logaritmo y estandarización de las tres medidas del RFM;
- evaluar de 2 a 8 grupos con inercia, silueta y estabilidad, y elegir él el número a la vista de los resultados;
- scikit-learn.

**Qué se hizo**
- **`app/services/segmentation.py`:**
  - `prepare`: log(1 + recencia), log(pedidos) y log(ventas netas), estandarizadas;
  - `evaluate`: para cada número de grupos, la inercia, la silueta y la estabilidad. La estabilidad es el índice de Rand ajustado medio entre la semilla 0 y las semillas 1 a 4;
  - `segment`: los grupos de un número dado, numerados por su valor mediano y descritos con la mediana, el mínimo y el máximo de cada medida;
  - `load_customers`: todos los clientes del RFM, recorriendo sus páginas.
- **`scripts/segment_experiment.py`:** lee la base de datos sin escribir nada y deja el informe en `docs/SEGMENTATION.md`. El informe no lleva identificadores de cliente.
- **Dependencia nueva:** `scikit-learn` 1.10.0, en `requirements.txt` (T32). Trae scipy, joblib y threadpoolctl; numpy ya llegaba con pandas.

**Resultados con Online Retail** (`docs/SEGMENTATION.md`): 4.245 clientes, en los 12 meses que terminan en la última venta.

| Grupos | Silueta | Estabilidad |
|---:|---:|---:|
| 2 | 0,431 | 1,000 |
| 3 | 0,340 | 0,995 |
| 4 | 0,334 | 0,998 |
| 5 | 0,307 | 0,847 |
| 6 | 0,311 | 0,989 |
| 7 | 0,309 | 0,991 |
| 8 | 0,290 | 0,785 |

- **Inercia:** baja 1.498 de 2 a 3 grupos, 902 de 3 a 4 y menos de 570 en cada paso siguiente. El codo está entre 3 y 4.
- **Silueta:** la mejor es la de 2 grupos, pero 2 grupos solo separan a los clientes de una compra de los demás.
- **Estabilidad:** 5 y 8 grupos cambian según la semilla; los demás números se repiten casi igual.
- **Lectura:** las siluetas de 0,29 a 0,43 indican una estructura moderada. Los clientes forman un continuo, y los grupos son una partición razonable de ese continuo, no grupos naturales bien separados. Hay que decirlo así cuando se muestren.
- **Pendiente:** el usuario elige el número de grupos, que quedará registrado como decisión.

**Verificación**
- **Tests:** 11 sin base de datos (preparación, evaluación, grupos, reproducibilidad) y 1 con base de datos (leer todas las páginas). Suite habitual: 633 en verde.
- **Comprobaciones de los tests:**
  - con tres grupos claros, la mejor silueta es la de 3 grupos, con estabilidad 1;
  - con datos sin estructura, la estabilidad coincide con el cálculo directo con scikit-learn y baja de 0,95.
- **Mutaciones:** 16 en el módulo. Sobrevivió 1, la que comparaba cada semilla también consigo misma; se añadió el test con datos sin estructura y ahora todas las detecta algún test.
- **Reproducible:** dos ejecuciones dan un informe idéntico, salvo la línea de la fecha.
- **Tiempo:** 6 s para los 4.245 clientes, con el RFM incluido.

**Problemas encontrados**
- El usuario de desarrollo tiene dos empresas en la base de datos de trabajo: la de demostración y «Prueba», que no creó este trabajo. El script pide `--company` cuando hay más de una.

**Documentación:** `DECISIONS.md` (D30 y T32), `docs/SEGMENTATION.md` (generado), `NEXT_STEPS.md` y `README.md`.

### 40 · 17/12/2026 · Etapa 5, tarea 5.2: cobertura de los identificadores de cliente

**Commit:** este.

**Objetivo.** El usuario pidió comprobaciones de calidad de los identificadores de cliente. De las propuestas (cobertura, variantes del mismo identificador, identificadores genéricos, clientes en varios países) eligió solo la cobertura, comprobada en el RFM y con un mínimo del 50 %. Queda registrado como D29.

**Antes de proponerlas** se miraron los identificadores de Online Retail en la base de datos de trabajo, solo leyendo:
- 4.372 clientes, todos de 5 cifras;
- sin espacios, sin valores de relleno y sin identificadores que solo se diferencien en mayúsculas o ceros a la izquierda;
- 8 clientes compran en dos países.

**Qué se hizo** (`app/services/rfm.py`)
- **Cobertura, por moneda:** qué parte de las ventas netas del periodo tiene cliente identificado y, solo como dato, qué parte de las líneas. Sale de la misma consulta del RFM, sin recorrer las líneas otra vez.
- **Por debajo del 50 %,** el RFM de esa moneda no está disponible, con el motivo. Si además hay ventas sin documento, se dan los dos motivos.
- **Del 50 % al 80 %,** el RFM se calcula y lleva un aviso con el porcentaje.
- **Con ventas netas 0 o negativas,** la cobertura no se puede medir y no hay RFM.
- **La lista de clientes** sale vacía cuando el RFM no está disponible, también por cobertura.
- **API:** el resumen trae `net_sales_with_customer_pct`, `lines_with_customer_pct`, `coverage_warning` y la definición `coverage`. Tipos del frontend regenerados.

**Verificación**
- **Tests:** 12 nuevos del cálculo, más la cobertura en el test de la API. Un test anterior cambió: sin ningún cliente identificado, la cobertura es del 0 % y el RFM ya no está disponible. Suite habitual: 621 en verde.
- **Mutaciones:** 15 en el código nuevo. Sobrevivieron 2: unas ventas netas exactamente 0, y el redondeo de un porcentaje terminado en 5. Se añadieron los dos casos y ahora todas las detecta algún test.
- **Aceptación con Online Retail:** la cobertura esperada se calculó en Python puro con las líneas del importador. En los 12 meses que terminan en la última venta tienen cliente 7.978.691,59 de 9.385.254,06 GBP de ventas netas, el 85,0 %, y 390.248 de 514.326 líneas, el 75,9 %. Sin aviso. PostgreSQL da lo mismo.
- **En la base de datos de trabajo, solo leyendo:**
  - 12 meses: 85,0 %, sin aviso;
  - diciembre de 2011: 76,8 %, con aviso;
  - 1 de diciembre de 2010: 80,1 %, sin aviso.

**Sin hacer:** las otras comprobaciones propuestas (variantes, identificadores genéricos, varios países) quedan fuera por decisión del usuario.

**Documentación:** `DECISIONS.md` (D29), `NEXT_STEPS.md` y `README.md`.

### 39 · 17/12/2026 · Etapa 5, tarea 5.1: cálculo RFM

**Commit:** este.

**Objetivo.** El usuario pidió empezar a implementar el cálculo RFM. Antes eligió sus reglas, registradas como D28:
- periodo elegible, con la recencia contada hasta su último día;
- frecuencia y valor como en el panel: pedidos distintos y ventas netas (D1);
- solo clientes identificados con alguna venta y valor positivo; los demás, contados aparte;
- quintiles de 1 a 5 con los empates juntos;
- un RFM por moneda.

**Qué se hizo**
- **Servicio** (`app/services/rfm.py`):
  - `summary`: por moneda, cuántos clientes entran, cuántos quedan fuera y por qué, las líneas sin cliente y sus ventas netas, y cuántos clientes tienen cada puntuación en cada medida, con el rango de valores que la da;
  - `customers`: la lista de clientes de una moneda, con sus tres medidas y puntuaciones, por páginas ordenadas por identificador;
  - si alguna venta de un cliente identificado no tiene número de documento, el RFM de esa moneda no está disponible y se dice por qué, como «Pedidos» en el panel.
- **Todo en PostgreSQL y en una sola consulta.** Las líneas del periodo se recorren una vez: las medidas de cada cliente van en una CTE y las puntuaciones salen de `rank()`. `rank() − 1` es justo el número de clientes con un valor peor, la p de la fórmula de D28.
- **API:**
  - `GET /companies/{id}/rfm?date_from&date_to`: el resumen, con las definiciones;
  - `GET /companies/{id}/rfm/customers?currency&date_from&date_to&limit&cursor`: la lista de clientes.
  Basta con poder consultar (lector).
- **Aislamiento:** las dos rutas están en `tests/api/test_isolation.py`. La empresa B tiene ahora un cliente marcado que no puede aparecer en los listados de A.
- **Tipos del frontend** regenerados desde el OpenAPI.

**Verificación**
- **Tests nuevos:** 24 del cálculo, 8 de la API y 4 de aislamiento. Suite habitual: 609 en verde, 36 más.
- **Mutaciones:** 41 en el servicio, en sus dos versiones. Al principio sobrevivieron 5 (quintiles por moneda en el resumen, la forma del cursor, una devolución sin cliente, el tipo de los rangos de días y pedidos, y una venta sin documento ni cliente). Se añadieron los casos que faltaban y ahora todas las detecta algún test.
- **Aceptación con Online Retail completo** (`tests/db/test_rfm_online_retail.py`): las cifras esperadas se calcularon en Python puro con las líneas del importador, sin base de datos. PostgreSQL da exactamente lo mismo. En los 12 meses que terminan en la última venta (10/12/2010 a 09/12/2011):
  - 4.245 clientes; 24 sin ninguna venta y 17 con ventas netas 0 o negativas quedan fuera;
  - 124.078 líneas sin cliente, con 1.406.562,47 GBP de ventas netas;
  - frecuencia: grupos desiguales por los empates (1.499, 797, 504, 623 y 822 clientes de F = 1 a F = 5); los 1.499 de F = 1 son los de un solo pedido;
  - valor: 849 clientes en cada grupo, porque apenas hay empates.
- **Tiempo con Online Retail**, contra la base de datos de trabajo y solo leyendo: el resumen tardaba 2,4 s porque recorría las líneas cinco veces; con una sola consulta, 0,75 s. Una página de 100 clientes, 0,6 s.

**Problemas encontrados**
- **La primera versión hacía cinco consultas** sobre las mismas líneas. Ahora es una sola, con CTE.

**Sin hacer todavía**
- La pantalla del RFM en el dashboard (tarea 5.5).
- Las comprobaciones de calidad de los identificadores de cliente (5.2) y K-Means (5.3 y 5.4).

**Documentación:** `DECISIONS.md` (D28) y `NEXT_STEPS.md`.

### 38 · 17/12/2026 · Etapa 4, tareas 4.3, 4.5 y 4.6: cargas, evolución y procedencia. Etapa 4 terminada

**Commit:** este.

**Objetivo.** El usuario pidió terminar el diseño de la fase 4. Antes de empezar eligió:
- **4.3:** una sección «Cargas», revertir con una ventana de confirmación y ocultar lo que el rol no permite (T29);
- **4.5:** Recharts, columnas y agrupación automática con un selector (T30);
- **4.6:** un bloque de procedencia en el panel (T31).

**Qué se hizo**
- **Cargas, 4.3** (`features/batches/`):
  - `/empresas/:id/cargas`: el historial por páginas, con archivo, estado, fecha de subida, fechas de los datos y filas importadas;
  - `/empresas/:id/cargas/:carga`: la página de una carga, con su estado, su resumen y sus incidencias. Ahí se confirma, se descarta o se revierte;
  - **revertir** pide confirmación en una ventana (`components/ConfirmDialog.tsx`, sobre `<dialog>`). Dice cuántas líneas dejan de contar y que no se puede deshacer; si la API lo rechaza, el error sale dentro de la ventana;
  - al confirmar, descartar o revertir, el panel y el historial vuelven a pedir sus datos;
  - el asistente tiene ahora dos pasos y, al subir el archivo, lleva a la página de la carga. «Importar otro archivo» vuelve al asistente con el mismo perfil ya marcado;
  - `BatchReview`, `BatchSummary` e `IssueList` pasaron de `features/imports/` a `features/batches/`.
- **Permisos en la interfaz (T29):** `src/permissions.ts` repite la tabla de D19. Un lector o un analista no ve «Importar» en la barra lateral ni los botones de confirmar, descartar o revertir. Si abre la dirección de importar, se le explica que su rol no lo permite.
- **Evolución, 4.5** (`features/panel/EvolutionChart.tsx`):
  - columnas de ventas netas debajo de las tarjetas de cada moneda, con el periodo del panel;
  - agrupación automática (hasta 31 días por día, hasta 183 por semana, más por mes) y selector «Día / Semana / Mes». Al elegir otro periodo se vuelve a la automática;
  - la primera y la última columna, si solo cubren parte de su semana o su mes, se dibujan más claras y lo explica una nota;
  - tooltip con el periodo y el importe; tabla con los mismos datos («Ver los datos en una tabla»);
  - colores de los tokens de `app.css` mediante clases; sin animación si el usuario lo pide.
  - Recharts se descarga aparte, al abrir el panel: el paquete principal sigue en 334 kB (104 kB comprimido).
- **Procedencia, 4.6** (`features/panel/Provenance.tsx`): «De dónde salen estos datos» lista las cargas confirmadas cuyas fechas se solapan con el periodo:
  - con enlace a cada una, cuándo se confirmó, de qué fechas tiene datos y cuántas filas importó;
  - con sus avisos distintos de cero (líneas sin cliente, posibles duplicados, anulaciones sin venta previa);
  - si hay cargas pendientes de revisar, recuerda que no cuentan.

**Dependencias nuevas** (fijadas en `frontend/package-lock.json`): `recharts` 3 (T30).

**Verificación**
- **Frontend:** 81 tests en verde, 20 más:
  - 9 de cargas, revertir y permisos;
  - 5 de la evolución;
  - 3 de la procedencia;
  - 3 de la agrupación automática y los periodos incompletos.
- **Mutaciones:** 19 en el código nuevo, y cada una la detectó algún test. Entre ellas: lo que puede hacer un lector, revertir sin ventana o al cancelar, la paginación del historial y de la procedencia, ir a la carga al subir, el perfil ya marcado, los límites de 31 y 183 días, los periodos incompletos, volver a la agrupación automática, el filtro por periodo y por estado de la procedencia, y ocultar los avisos a cero.
- **`npm run build` y `npm run lint`:** sin errores ni avisos.
- **Backend:** 573 tests en verde, sin cambios en esta entrada.
- **En Chrome real, contra el servidor del usuario y solo para leer** (base de datos de trabajo, con Online Retail confirmado; no se confirmó, descartó ni revirtió nada):
  - el panel con su gráfico: 26 columnas en los últimos 30 días, porque los días sin ventas valen 0 y no dibujan columna;
  - el tooltip: 04/12/2011, 24.333,03 GBP;
  - con «Todo», 13 meses, de los que solo diciembre de 2011 es incompleto;
  - el historial, la página de la carga y la ventana de revertir, cerrada con «Cancelar»;
  - sin desbordamiento horizontal a 1024, 820 y 390 px, y sin errores ni avisos en la consola.

**Problemas encontrados**
- **Recharts duplicaba el tamaño del JavaScript** (755 kB) y Vite avisaba. Se carga aparte con `lazy`.
- **jsdom no tiene `ResizeObserver` ni `showModal`.** Los tests usan un `ResizeObserver` vacío (`src/test/setup.ts`). La ventana se abre con el atributo `open` si `showModal` no existe.
- **A 390 px, «Panel general» se partía en dos líneas** en la barra superior. Los enlaces ya no se parten y, si no caben, se desplazan en horizontal.

**Sin probar**
- Revertir en el navegador real: probado con los tests. En la base de datos de trabajo habría quitado los datos del usuario.
- Otros navegadores además de Chrome, y lectores de pantalla reales.

**Documentación:**
- `DECISIONS.md`: T29 a T31;
- `README.md`: pantallas y estructura;
- `AGENTS.md`: permisos y gráficos;
- `NEXT_STEPS.md`: reescrito, con la Etapa 4 terminada.

### 37 · 17/12/2026 · Etapa 4: diseño de la aplicación y tarea 4.4, panel general

**Commit:** este.

**Objetivo.** El usuario pidió el diseño del dashboard y que se le preguntara cada duda. Eligió:
- **alcance:** el sistema visual y la estructura, aplicados a las pantallas que ya había, y el panel general (4.4) ya diseñado;
- **aspecto:** sobrio y claro, acento azul, tipografía Inter, CSS propio y barra lateral (T27);
- **direcciones propias** con React Router (T28);
- **reglas del panel:** la variación en % calculada en la API (D26) y el periodo inicial de los 30 días que terminan en la última venta, con atajos y fechas a medida (D27).

El skill de diseño invocado (`design-taste-frontend`) está pensado para webs de empresa (portada, fotografías, efectos). Solo se tomaron sus ideas de sistema: tokens, respuesta al puntero, foco visible, contraste y sin violeta. Para las tarjetas de indicadores se siguió la guía de `dataviz` (cifra, variación frente a un periodo con nombre, color según si subir es bueno, nunca solo color).

**Qué se hizo**
- **Backend:**
  - `summary` devuelve `changes`: por moneda, la variación de los cuatro indicadores según D26, sin redondear, o el motivo de que no esté disponible;
  - `GET /companies/{id}/indicators/coverage` (nuevo): primer y último día con ventas confirmadas, en la zona de la empresa. Cuentan las líneas de ventas netas de `sales_buckets`;
  - el endpoint nuevo está en las dos listas de `test_isolation.py`; esquema OpenAPI y tipos regenerados.
- **Sistema visual** (`src/app.css`, T27): tokens de color, tipografía, espacios y radios; botones principal, secundario, de peligro y discreto; campos; tarjetas; tablas; avisos; etiquetas de estado. Foco visible, 44 px en pantallas táctiles y sin movimiento si se pide.
- **Estructura** (`features/layout/`): barra lateral con la marca, la empresa (nombre, rol, zona y «Cambiar de empresa») y las secciones «Panel general» e «Importar». Por debajo de 900 px pasa arriba.
- **Direcciones** (`App.tsx`, T28): `/`, `/empresas/:id` y `/empresas/:id/importar`. Una empresa ajena muestra un aviso; la recordada lleva directamente a su panel.
- **Panel general, 4.4** (`features/panel/`):
  - atajos «Últimos 30 días», «Últimos 3 meses», «Últimos 12 meses» y «Todo», y dos fechas a medida (`period.ts`, D27);
  - el periodo y el que se compara, o el motivo de que no haya comparación;
  - por moneda, un bloque con cuatro tarjetas: cifra, variación con flecha y texto («Sube», «Baja»), la cifra anterior y «¿Cómo se calcula?» con la definición de la API. Un indicador no disponible muestra el motivo;
  - con varias monedas, un bloque por moneda y un aviso de que no se suman (D24);
  - sin ventas confirmadas, invita a importar;
  - al cambiar de periodo, las cifras anteriores siguen a la vista, atenuadas, hasta que llegan las nuevas.
- **Pantallas anteriores con el diseño:** la lista de empresas como filas con inicial y rol; el asistente con indicador de pasos, perfiles como opciones que se pulsan enteras, la etiqueta de estado de la carga en color y con su nombre, y tablas con las cifras alineadas.
- **Formatos nuevos** (`format.ts`): `formatPercentChange` (+12,3 %, un decimal, sin signo si se redondea a cero), `formatQuantity` y `formatDate` (`dd/mm/aaaa` sin pasar por zonas horarias).

**Dependencias nuevas** (fijadas en `frontend/package-lock.json`):
- `react-router` 8 (T28);
- `@fontsource-variable/inter`: la fuente Inter servida desde el proyecto (T27).

**Verificación**
- **Backend:** 573 tests en verde, 15 más:
  - 10 del servicio: las variaciones, cada caso sin variación y `coverage`;
  - 3 de la API;
  - las 2 entradas nuevas de aislamiento.
  Cuatro mutaciones (los casos del anterior negativo y cero, el filtro de ventas netas y la conversión a la zona de la empresa) las detectó cada una un test.
- **Aceptación:** `test_indicators_online_retail.py` (`pytest -m dataset`) en verde.
- **Frontend:** 61 tests en verde, 22 más (periodos, formatos, panel, direcciones y barra lateral). Diez mutaciones del código nuevo las detectó cada una algún test: el periodo inicial, el panel sin ventas, el periodo a medida, las variaciones por moneda, el texto de la dirección, el motivo de un indicador no disponible, la moneda junto a la cifra, la sección activa, olvidar la empresa ajena y recordar la abierta.
- **`npm run build` y `npm run lint`:** sin errores ni avisos.
- **Criterio de aceptación de la etapa, cumplido en Chrome real** (sin ventana, con `playwright-core` fuera del proyecto), contra la API, el trabajador y Vite sobre `insightflow_test`, que la suite reconstruye después:
  - se subió `Online Retail.xlsx` completo desde el navegador; el trabajador lo procesó en 50 s (541.909 filas, 6.668 incidencias) y se confirmó;
  - con «Todo», el panel muestra **9.787.012,66 GBP de ventas netas, 19.776 pedidos, 5.318.951 unidades y 494,89 GBP de importe medio**, las cifras de la entrada 19;
  - al abrir, el panel usa del 10/11/2011 al 09/12/2011 frente al 11/10/2011–09/11/2011: ventas netas +26,2 %, importe medio −2,4 %;
  - el botón «atrás» vuelve del asistente al panel;
  - capturas a 1440, 1024, 820 y 390 px: sin desbordamiento horizontal y sin errores ni avisos en la consola.

**Problemas encontrados**
- **En tablet, la barra superior quedaba con un hueco grande:** la fila de la rejilla se estiraba hasta el alto de la ventana. Se fijaron las filas a «lo que ocupe la barra» y «el resto».
- **Una cifra anterior larga bajaba de línea solo en algunas tarjetas.** Ahora va siempre debajo de la variación.

**Sin probar**
- Otros navegadores además de Chrome.
- Lectores de pantalla reales: la estructura se comprobó con los tests, que buscan por papel y nombre.

**Documentación:**
- `DECISIONS.md`: D26, D27, T27 y T28; T24 remite a T27;
- `README.md`: pantallas, el endpoint nuevo y la estructura del frontend;
- `AGENTS.md`: reglas de estilos y de pantallas nuevas;
- `NEXT_STEPS.md`: reescrito.

### 36 · 17/12/2026 · Etapa 4, tareas 4.1 y 4.2: frontend, selección de empresa y asistente de importación, sin diseño

**Commit:** este.

**Objetivo.** Las dos primeras tareas del desglose de `NEXT_STEPS.md`, sin nada de diseño de la interfaz, por petición del usuario:
- **4.1:** proyecto con Vite, conexión con la API y selección de empresa.
- **4.2:** asistente de importación: elegir o crear un perfil, subir el archivo, seguir el estado, revisar y confirmar o descartar.

Las decisiones de `NEXT_STEPS.md` §4 se aplicaron tal como se recomendaron, salvo las de estilos y aspecto, que siguen abiertas (T24).

**Qué se hizo**
- **`frontend/`:** React 19, Vite 8 y TypeScript 7, desde la plantilla oficial sin su demo.
  - El navegador habla con la API a través de un proxy de Vite (`/api`), así que la API sigue sin CORS (T26).
  - La interfaz es HTML semántico sin ninguna hoja de estilos.
- **Tipos desde el contrato de la API (T25):**
  - `backend/scripts/export_openapi.py` guarda el esquema en `frontend/src/api/openapi.json`;
  - `npm run api:types` genera `schema.d.ts`;
  - un test del backend falla si la copia se desfasa.
- **Cliente de la API** (`src/api/client.ts`): una función por endpoint sobre `fetch`. Los errores se convierten en un `ApiError` con el mensaje de la API:
  - de los 422 de validación, quita el prefijo «Value error, »;
  - sin conexión o con la API apagada, explica cómo arrancarla.
- **4.1** (`App.tsx`, `features/companies/`):
  - la lista de empresas con el rol;
  - crear una empresa con su zona horaria (Europe/Madrid por defecto);
  - entrar en una y cambiar de empresa.

  La empresa elegida se recuerda en el navegador. Si ya no está entre las del usuario, se olvida y se vuelve a la lista.
- **4.2** (`features/imports/`):
  - **Perfil:** se elige uno de la empresa o se crea desde una plantilla incluida. Solo se ofrecen las plantillas que aún no son perfil de la empresa.
  - **Subida:** si el archivo ya está en otra carga (D4), se avisa y se puede subir de todas formas.
  - **Seguimiento:** el estado se consulta cada 1,5 s mientras está en cola o en proceso. En cola, recuerda arrancar el trabajador.
  - **Revisión:** el resumen (filas, periodo en la hora de la empresa, monedas, líneas e importe por tipo, avisos) y las incidencias por páginas y filtradas por nivel.
  - **Decisión:** confirmar o descartar, con los estados de D23 (en cola y fallida también se pueden descartar). Al terminar, se puede importar otro archivo con el mismo perfil.
- **Formatos de España** (`src/format.ts`): `1.234` también con cuatro cifras, importes con dos decimales y código de moneda formateados desde el texto exacto, y fechas `dd/mm/aaaa, hh:mm` en la zona de la empresa.

**Dependencias nuevas** (fijadas en `frontend/package-lock.json`):
- `@tanstack/react-query` (T24);
- para desarrollo: `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event` y `@testing-library/jest-dom`.

`openapi-typescript` no es dependencia: se ejecuta con `npx` en la versión 7.13.0, porque pide TypeScript 5 (T25).

**Verificación**
- **39 tests del frontend** (Vitest con un `fetch` falso). Los de pantalla siguen el recorrido del usuario y buscan por papel y texto.
- **Los tests que pasaron a la primera se comprobaron rompiendo el código,** y cada fallo lo detectó un test:
  - formato: el agrupado de miles;
  - cliente: el prefijo de Pydantic y el permiso para repetir un archivo;
  - pantallas: los importes con varias monedas, la consulta periódica, olvidar una empresa que ya no está y ofrecer solo las plantillas no usadas.
- **`npm run build`** (compilación con TypeScript) **y `npm run lint`:** sin errores ni avisos.
- **Backend:** 558 tests en verde, 557 más el del contrato OpenAPI. Antes de crear la copia, ese test falló por el motivo esperado.
- **Recorrido completo en Chrome real** (sin ventana, con `playwright-core` instalado fuera del proyecto), contra la API, el trabajador y Vite. Para no dejar datos en la base de datos de trabajo, usó `insightflow_test`, que la suite reconstruye después.
  - Se recorrió entero:
    - elegir la empresa y crear el perfil Online Retail;
    - subir `online_retail_cases.csv`, que el trabajador procesó: 16 filas leídas, 13 importadas, 10 incidencias;
    - filtrar por nivel (3 errores, 4 advertencias, 3 notas), confirmar, subir el mismo archivo (aviso de D4), subirlo de todas formas y descartarlo;
    - recargar y seguir en la empresa;
    - zona horaria no válida, con su mensaje; crear una empresa y ver que no tiene los perfiles de la otra.
  - En la consola del navegador solo quedan los 409 y 422 provocados a propósito.

**Problemas encontrados**
- **`openapi-typescript` y TypeScript 7 no son compatibles:** se resolvió con `npx` y la versión fijada.
- **jsdom no envía un formulario con un `input type=file` obligatorio,** aunque tenga archivo. Se quitó `required`; el botón ya está desactivado sin archivo.
- **El resumen de una carga suma los importes por tipo sin separar monedas.** Pasa ya en el backend (`pipeline.py`, `amount_by_line_type`) y contradice D24 en archivos con varias monedas. El frontend no muestra esos importes si hay más de una moneda y lo explica. Corregirlo en el backend queda pendiente.
- **Vite escucha en `localhost` por IPv6:** `127.0.0.1:5173` no responde; hay que abrir `http://localhost:5173`.

**Sin probar**
- La suite de aceptación con Online Retail completo: no cambia la importación ni los indicadores.
- Subir el Excel completo de Online Retail desde el navegador.
- Otros navegadores además de Chrome.

**Documentación:**
- `DECISIONS.md`: T24 a T26;
- `README.md`: cómo arrancar y probar el frontend;
- `AGENTS.md`: comandos y convenciones del frontend;
- `NEXT_STEPS.md`: reescrito.

### 35 · 17/12/2026 · Revisión de la tarea E11: el commit real y la salida de la empresa

**Commit:** este.

**Qué se encontró al revisar la entrada 32**
- **El caso de producción tras un commit no estaba probado.** La sesión de los tests trabaja dentro de una transacción exterior: su `commit()` solo libera un SAVEPOINT, y PostgreSQL conserva lo hecho con `SET LOCAL`. Por eso «la empresa sigue tras un commit» pasaba aunque se quitara el evento que vuelve a entrar en la empresa. Si ese evento fallara en producción, las consultas tras un commit irían con el rol propietario y sin políticas: no fallaría cerrado.
- **Salir de la empresa al final de la petición podía tapar el error original.** `get_company_access` ejecutaba `RESET ROLE` en un `finally`. Si la petición dejaba la transacción abortada (por ejemplo, una escritura rechazada por la política), esa orden fallaba y su error sustituía al original. Además era trabajo inútil: `get_session` cierra la sesión justo después, y el rollback ya acaba con el rol y la empresa.

**Qué se hizo**
- **Test nuevo `test_the_company_survives_a_real_commit`,** con una sesión propia sobre el motor y un COMMIT real. No escribe datos.
- **`get_company_access` ya no sale de la empresa:** entra y devuelve el acceso.
- **`leave_company` queda para los tests,** que comparten la sesión con las peticiones y la siguen usando: el cliente de `tests/api/conftest.py` sale de la empresa al terminar cada petición, también si termina en error.

**Verificación**
- **El test nuevo falla sin el evento `after_begin`** (el rol vuelve a ser el propietario) y pasa con él; el test antiguo pasaba en los dos casos.
- **Suite habitual: 557 tests en verde.**
- **Los tests de seguridad a nivel de fila y de aislamiento (53) pasan también a través de PgBouncer en modo transacción.**

### 34 · 17/12/2026 · Convenciones de trabajo en AGENTS.md

**Commit:** este.

**Qué se hizo.** `docs/AGENTS.md`, que estaba vacío desde el primer commit, recoge ahora las convenciones con las que se ha trabajado hasta aquí:
- **las reglas que no se saltan:** no inventar reglas de negocio, TDD, nada privado en Git, indicadores en el backend, aislamiento e informar con honestidad;
- **la forma de trabajar:** qué documento se actualiza en cada caso, Git sin push y qué comprobar antes de dar algo por terminado;
- **los comandos;**
- **las convenciones del backend:** capas, `CompanyAccess`, la protección de rutas y tablas nuevas, los errores de dominio y su código HTTP, `Decimal` y monedas, `Storage` y migraciones;
- **el entorno local.**

Salen de `InsightFlow.md` §12, §13 y §15, de las decisiones registradas y de cómo está hecho el código. El apartado 5 de `NEXT_STEPS.md` ahora remite a este documento, y el README lo enlaza.

Solo cambia documentación.

### 33 · 17/12/2026 · Hoja para retomar el trabajo

**Commit:** este.

**Qué se hizo.** Nuevo `docs/NEXT_STEPS.md`, para empezar la siguiente sesión sin releer el historial:
- dónde quedó todo;
- cómo arrancar el entorno, y qué hacer si algo falla al arrancar;
- qué queda de las Etapas 4 a 6, con un desglose propuesto de la Etapa 4 (tareas 4.1 a 4.6) y su criterio de aceptación;
- los pendientes conocidos;
- las ocho decisiones que hacen falta antes de escribir el frontend;
- las convenciones de trabajo del proyecto.

El README enlaza el documento y recoge la etapa E en su tabla de estado.

**Detectado al prepararlo**
- **La API no tiene CORS configurado.** El frontend lo necesitará; anotado para la tarea 4.1.
- **`docs/AGENTS.md` está vacío desde el primer commit.** No lo he tocado.

Solo cambia documentación: ni código ni tests.

### 32 · 17/12/2026 · Etapa E, tarea E11: seguridad a nivel de fila en PostgreSQL. Fin de la etapa E

**Commit:** este. La tarea E10 quedó en `d361eef` y `53cfb38`.

**Objetivo.** Que el aislamiento entre empresas no dependa solo de que cada consulta filtre por empresa (punto 10). Hasta ahora estaba probado ruta a ruta, pero un filtro olvidado en código nuevo habría filtrado datos de otra empresa.

**Qué se hizo**
- **Migración `4de2bbca2c71`.**
  - **Un rol sin login, `insightflow_app`,** con permisos sobre todas las tablas salvo la de versiones de Alembic, también para las tablas futuras.
  - **La política `company_isolation`** en las 8 tablas con datos de una empresa: ese rol solo ve y escribe filas cuya empresa es `app.company_id`. Sin empresa, `NULLIF(…)` da NULL y no ve nada, así que falla cerrado.
  - **El rol es de todo el servidor,** compartido por la base de datos de trabajo y la de tests, así que se crea solo si no existe y la vuelta atrás no lo borra.
- **`app/db/tenancy.py`.** `enter_company` y `leave_company` adoptan y dejan el rol y la empresa con órdenes locales a la transacción. Un evento las repite al empezar cada transacción, porque los servicios hacen commit a mitad de la petición. Son compatibles con PgBouncer en modo transacción.
- **La API entra en la empresa** en la dependencia que comprueba el acceso, justo después de comprobarlo, y sale al terminar la petición.
- **El trabajador y los scripts no entran en ninguna empresa:** atienden a todas, con el rol propietario de las tablas, al que las políticas no se aplican. Por eso no se usa `FORCE ROW LEVEL SECURITY`; además, PostgreSQL no admite `COPY` en tablas cuyas políticas se aplican a quien lo ejecuta, y el guardado de líneas lo usa.

**Verificación**
- **21 tests nuevos en `tests/db/test_row_level_security.py`,** que fallaron antes de implementar:
  - dentro de una empresa, una consulta sin filtro solo ve esa empresa, en cada una de las 8 tablas;
  - fuera, el propietario lo ve todo;
  - el rol sin empresa no ve nada;
  - no se pueden insertar, cambiar ni borrar filas de otra empresa;
  - la empresa sigue tras un commit y termina al salir;
  - el ORM también queda filtrado;
  - toda tabla con `company_id` tiene su política.
- **2 tests de la API que simulan el fallo que esta barrera evita.** Sustituyen la consulta de una carga y la del historial por versiones que olvidan el filtro por empresa.
  - Con RLS, la carga de otra empresa da 404 y el historial sale vacío.
  - Sin entrar en la empresa (test de control), el mismo fallo devuelve la carga ajena: la barrera es la que la detiene.
- **La suite habitual entera (556 tests) pasa con RLS activa** en todas las peticiones de la API.
- **La suite de aceptación con Online Retail completo pasa:** 14 tests en unos 4 min, con las mismas cifras de siempre.
- **Toda la suite a través de PgBouncer en modo transacción:** 556 tests pasan, con las órdenes `SET LOCAL` de cada transacción.
- **La API real contra la base de datos de trabajo,** solo con consultas: las rutas de la empresa de demostración responden 200 y una empresa inexistente, 404.
- `alembic check` sin diferencias; migración aplicada a la base de datos de trabajo.

**Etapa E terminada.** Las 12 mejoras de la revisión de escalabilidad (entrada 21) están hechas, una por commit, sin push.

### 31 · 17/12/2026 · Etapa E, tarea E10: archivos originales en S3

**Commits:** `d361eef` (código) y este (documentación: el script que la escribía falló y el commit se hizo sin ella). La tarea E9 quedó en `401bb43`.

**Objetivo.** Que la API y los trabajadores puedan estar en máquinas distintas (punto 5). Hasta ahora, los archivos originales estaban en una carpeta del disco que los dos tenían que ver.

**Cambio respecto a lo que aprobaste: SeaweedFS en vez de MinIO.**
- Elegiste MinIO en Docker, pero MinIO ya no publica imágenes de su edición comunitaria: `minio/minio` no existe en Docker Hub, y `quay.io/minio/minio` pide autenticación.
- Usé **SeaweedFS 3.97**: compatible con S3 y con licencia Apache 2.0. Ya estaba descargado en este equipo y la imagen queda fijada por su huella.
- **El código de la aplicación no depende del servidor:** habla S3 con `boto3`, así que sirve igual con AWS S3, MinIO u otro compatible.

**Qué se hizo**
- **`app/services/storage.py`:** una interfaz con dos implementaciones.
  - **Operaciones:** guardar, listar, obtener una copia local para leer y borrar un prefijo.
  - **`LocalStorage`:** la carpeta de siempre; es la opción por defecto.
  - **`S3Storage`:** un bucket, con direcciones del tipo `endpoint/bucket/clave`. Para leer, el trabajador descarga el archivo a una carpeta temporal que se borra al terminar, porque pandas y openpyxl necesitan un archivo.
- **`STORAGE_BACKEND=local|s3`** y las variables `S3_*` en `.env`.
- **La API y el trabajador construyen el almacenamiento a partir de la configuración,** uno por proceso.
- **Las funciones que recibían `storage_dir` ahora reciben `storage`.** Una ruta sigue valiendo, como carpeta local.
- **Servicio `s3` en `docker-compose.yml`.** Pide la clave de `.env`; un test comprueba que rechaza una clave incorrecta, para no probar sin autenticación sin darme cuenta.
- **En tu `.env` añadí** `S3_ENDPOINT_URL`, `S3_ACCESS_KEY` y una `S3_SECRET_KEY` aleatoria generada aquí. No toqué nada de lo que ya había. Sin esas variables, `docker compose up` avisa de que faltan.
- **Si falta el archivo original de una carga,** esta queda fallida con un motivo claro. Antes salía «error inesperado».
- `boto3==1.45.2` en `requirements.txt`.

**Verificación**
- **6 tests de contrato que se ejecutan contra los dos almacenamientos (12 casos),** y fallaron antes de implementar:
  - guardar y volver a leer;
  - listar un prefijo;
  - borrar solo una carga;
  - un archivo que falta;
  - dónde está una carga;
  - una ruta equivale al disco local.
- **El bucket de los tests es propio de cada sesión** y se borra al terminar.
- **Un recorrido completo con S3:** subir, procesar, confirmar (9 líneas), revertir y borrar. El archivo va y vuelve del servidor, y al final el bucket queda vacío.
- **El test del archivo que falta** pasaba sin cambios, pero con el motivo genérico. Le exigí un motivo claro, falló, y después lo implementé.
- **La suite habitual se adaptó con un cambio mecánico de nombre** (`storage_dir=` → `storage=`). Ese cambio tocó por error un test de configuración, donde `storage_dir` sí es el nombre del ajuste; lo deshice.
- Suite habitual: 533 tests.
- **Lo que no probé:** la API con `STORAGE_BACKEND=s3` contra tu base de datos de trabajo, para no dejar cargas de prueba en ella. La API usa las mismas funciones del servicio que el recorrido probado.

### 30 · 17/12/2026 · Etapa E, tarea E9: pool de conexiones configurable y PgBouncer

**Commit:** este. La tarea E8 quedó en `f6993f1`.

**Objetivo.** Poder repartir las 100 conexiones de PostgreSQL entre muchos procesos de API y trabajadores (punto 6).

**Qué se hizo**
- **`DB_POOL_SIZE`, `DB_MAX_OVERFLOW` y `DB_POOL_TIMEOUT` en `.env`.** Por defecto, 5, 10 y 30 s, los mismos valores que antes. Cada proceso abre como mucho tamaño + desbordamiento.
- **`DB_PGBOUNCER=true`** para ir detrás de PgBouncer en modo transacción. En ese modo:
  - no se usan sentencias preparadas en el servidor (`prepare_threshold=None` de psycopg);
  - no se envía el parámetro de arranque `options`.
- **Migración `615319379bb8`:** la propia base de datos trabaja en UTC (`ALTER DATABASE … SET TimeZone`), para que no dependa de que cada conexión lo pida.
- **Servicio `pgbouncer` en `docker-compose.yml`** (PgBouncer 1.26.1, imagen fijada por su huella). Es opcional: solo arranca con `docker compose --profile pgbouncer up -d`.
- **Nada del código depende de la sesión de la conexión,** lo que exige el modo transacción. Lo revisé: no hay `SET` de sesión, y los bloqueos consultivos de la tarea E6 son de transacción (`pg_advisory_xact_lock`).

**Verificación**
- 4 tests nuevos de la configuración del motor, sin base de datos, que fallaron antes de implementar: los valores por defecto, el tamaño del pool, UTC al conectar y el modo PgBouncer. Un test de base de datos comprueba que la base de datos fija UTC, y que una conexión en modo PgBouncer lo recibe.
- **La suite habitual entera (519 tests) pasa a través de PgBouncer** en modo transacción. El registro de PgBouncer muestra las conexiones a `insightflow_test`.
- **Resultado que no esperaba:** la suite también pasa por PgBouncer 1.26 sin el modo PgBouncer.
  - Esta versión acepta `options` y gestiona ella misma las sentencias preparadas (`max_prepared_statements`).
  - En los tests no falla ni siquiera con un PgBouncer sin ese soporte, porque casi siempre hay una sola conexión a la vez y PgBouncer le da siempre la misma del servidor.
- **Para comprobar que el modo hace falta,** provoqué el caso: dos conexiones intercaladas a través de un PgBouncer temporal con `MAX_PREPARED_STATEMENTS=0`, como uno anterior a la 1.21.
  - Con la configuración por defecto de psycopg falla con `prepared statement "_pg3_0" does not exist`.
  - Con el modo PgBouncer funciona.
  - Un primer intento se quedó bloqueado por un error mío en el comando (un `cat >` sin datos esperando la entrada); lo paré y lo repetí bien.
- Los contenedores de PgBouncer que arranqué para probar están parados y borrados; solo sigue la base de datos.
- `alembic check` sin diferencias; migración aplicada a la base de datos de trabajo.

**Cálculo para desplegar:**
- **Sin PgBouncer:** con 100 conexiones caben unos 6 procesos con los valores por defecto (6 × 15 = 90).
- **Con PgBouncer:** los procesos se conectan a él (hasta 500 clientes en el ejemplo), y él usa como mucho 20 conexiones del servidor por base de datos y usuario.

### 29 · 17/12/2026 · Etapa E, tarea E8: cortar las subidas demasiado grandes y concurrencia configurable

**Commit:** este. La tarea E7 quedó en `609af56`.

**Objetivo.** Que nadie pueda ocupar el servidor enviando un archivo enorme (punto 7). Antes, FastAPI recibía el formulario entero, a un archivo temporal, antes de que el endpoint comprobara el tamaño. También, que el número de peticiones a la vez por proceso se pueda ajustar.

**Qué se hizo**
- **`app/api/limits.py`:** un middleware ASGI limita cada petición al tamaño máximo de un archivo (50 MB, D16) más 1 MB de margen para el resto del formulario.
  - Si `Content-Length` ya lo supera, responde 413 sin leer nada.
  - Si no lo trae (envío por trozos), cuenta lo recibido y corta en cuanto se pasa.
  - Un `Content-Length` que no es un número da 400.
- **El endpoint de subida sigue comprobando el tamaño exacto del archivo,** con su mensaje de siempre.
- **El corte es una `HTTPException`.** Así FastAPI no la convierte en «error al leer el formulario» (400) mientras lee el formulario.
- **`API_THREADS` en `.env`:** cuántas peticiones atiende a la vez cada proceso de la API (los endpoints son síncronos, T10). Por defecto, 40, como antes. Para más, varios procesos con `uvicorn --workers N`.

**Verificación**
- 6 tests nuevos en `tests/api/test_body_limit.py`, que fallaron antes de implementar:
  - un cuerpo dentro del límite pasa;
  - uno que declara más se rechaza sin llegar al endpoint;
  - un `Content-Length` inválido da 400;
  - la aplicación usa el límite de archivo más el margen;
  - el número de hilos se aplica al arrancar.
- **El corte de un envío sin tamaño declarado se prueba llamando al middleware por ASGI.** El cliente de pruebas lee la petición entera antes de pasarla a la aplicación, así que no habría demostrado cuánto se lee. Con 10 KB enviados en trozos de 100 bytes y un límite de 1.000, la aplicación deja de pedir trozos al pasar el límite y responde 413.
- **Con el servidor real** (uvicorn):
  - una subida que anuncia 2 GB recibe 413 en 1 ms, tras 1 KB;
  - una de 60 MB por trozos recibe 413. El cliente llegó a escribir los 60 MB porque por la red local va muy rápido, pero la aplicación deja de leer y de guardar al pasar el límite.
  - Mi primer intento envió un formulario mal formado y recibió 400; lo repetí con uno válido.
- Suite habitual: 514 tests.

### 28 · 17/12/2026 · Etapa E, tarea E7: paginación por cursor

**Commit:** este. La tarea E6 quedó en `a7570bc`.

**Objetivo.** Que pedir una página lejana del historial o de las incidencias cueste lo mismo que pedir la primera (punto 11).

**Qué se hizo**
- **`app/services/pagination.py`:** un cursor opaco, base64 de un JSON con el tipo de listado y la clave del último elemento. Un cursor dañado o de otro listado lanza `InvalidCursor`, y la API responde 422 explicando que hay que empezar sin cursor. Manipular un cursor solo cambia dónde empieza la página, siempre dentro de la empresa del acceso.
- **Historial de cargas:** se ordena por `(created_at, id)`, de la más reciente a la más antigua. `list_batches` devuelve una página con `next_cursor`.
- **Incidencias:** primero las de toda la carga y después por fila, con el mismo orden que antes. La clave es `(coalesce(fila, 0), id)`, y `page_batch_issues` devuelve una página. `load_batch_issues` sigue devolviendo todas, para los usos internos.
- **API:** `GET …/imports` y `GET …/issues` aceptan `cursor` en vez de `offset`, y devuelven `items` y `next_cursor`. El historial antes devolvía una lista y ahora devuelve un objeto; aún no hay frontend que dependa del formato anterior.
- **Dos índices nuevos,** que sustituyen a los de orden anteriores: `import_batches (company_id, created_at, id)` e `import_issues (import_batch_id, coalesce(source_row_number, 0), id)`.
- **Una carga nueva no desplaza las páginas ya pedidas.** Con `offset`, la página 2 repetía un elemento de la 1 si entretanto llegaba otro.

**Resultado:**

| Medida | `offset` | Cursor |
|---|---|---|
| Última página de las 6.668 incidencias de Online Retail | 2,6 ms | 2,9 ms |
| Última página de 300.000 incidencias sintéticas | 23,2 ms | 1,4 ms |

- Con el tamaño actual no hay diferencia; la mejora aparece con listas grandes.
- `EXPLAIN` confirma que el cursor usa el índice nuevo con la comparación de fila como condición del índice.
- La medida sintética se hizo en la base de datos de tests, dentro de una transacción que se deshizo al terminar.

**Verificación**
- 9 tests nuevos en `tests/db/test_pagination.py`, que fallaron antes de implementar:
  - recorrer el historial por páginas;
  - la última página no trae cursor;
  - una carga nueva no desplaza la página siguiente;
  - el orden de las incidencias, con y sin filtro de nivel;
  - el cursor es opaco;
  - un cursor dañado, de otro listado o con valores inválidos se rechaza.
- 2 tests de la API (historial por cursor, cursor inválido es 422). Se adaptaron otros 3 al formato nuevo.
- **Dos expectativas mal calculadas en mis tests,** corregidas: el orden de los errores de prueba y el formato de la lista vacía.
- Suite habitual: 508 tests. `alembic check` sin diferencias; migración aplicada a la base de datos de trabajo.

### 27 · 17/12/2026 · Etapa E, tarea E6: turnos entre empresas y cuotas (D25)

**Commit:** este. La tarea E5 quedó en `b8149be`.

**Objetivo.** Que una empresa que sube muchos archivos no deje a las demás esperando (punto 9), con los límites aprobados en D25.

**Qué se hizo**
- **Turnos.** El trabajador toma la carga de la empresa con menos cargas procesándose y, a igualdad, la de la carga en cola más antigua. Ejemplo: si A sube 4 archivos y después B sube 2, el orden es A1, B1, A2, B2. A3 espera porque A ya tiene 2 en marcha.
- **Como mucho 2 procesándose por empresa.** Un bloqueo consultivo por empresa impide que dos trabajadores superen el límite a la vez. Si otro trabajador está tomando una carga de esa empresa, se pasa a la siguiente empresa, sin esperar.
- **Como mucho 10 sin terminar de procesar por empresa** (en cola o procesándose). La siguiente subida se rechaza con `TooManyImports`, que la API traduce a 429 con un mensaje que lo explica. Un bloqueo por empresa evita que dos subidas a la vez ocupen la misma última plaza. Las cargas pendientes de revisar no cuentan.
- **Configurables** en `.env` (`IMPORT_MAX_PROCESSING_PER_COMPANY`, `IMPORT_MAX_UNFINISHED_PER_COMPANY`), como decía D25. Por defecto, 2 y 10.
- Las cargas abandonadas (sin latido) se retoman antes que las nuevas, como hasta ahora.

**Fallo intermitente encontrado y corregido** (no venía de esta tarea):
- **Qué fallaba.** Un test de perfiles fallaba más o menos una de cada cuatro veces: el JSON de un perfil guardado y vuelto a leer no coincidía con el original.
- **Causa.** `product_refs` y `statuses` son conjuntos (`frozenset`), y su orden al pasarlos a JSON depende de la semilla de hash de Python.
- **Corrección.** Ahora se guardan siempre ordenados. Un test nuevo falla con el código anterior y pasa con el nuevo, y el test de perfiles pasó 12 de 12 veces.

**Verificación**
- 8 tests nuevos en `tests/db/test_fair_queue.py`, que fallaron antes de implementar:
  - los límites aprobados;
  - el límite de 2 y que una carga terminada libera plaza;
  - los turnos;
  - la empresa con menos trabajo va primero;
  - la cuota de 10, que también cuenta lo que se está procesando y deja volver a subir cuando una termina;
  - la cuota es por empresa;
  - el límite configurable.
- **Un test con dos conexiones reales:** mientras un trabajador tiene el bloqueo de la empresa A, otro atiende a la empresa B sin esperar. Sin el bloqueo, habría tomado la de A, que es más antigua.
- Un test de la API: la subida que supera la cuota responde 429.
- Suite habitual: 498 tests.

### 26 · 17/12/2026 · Etapa E, tarea E5: latido del trabajador

**Commit:** este. La tarea E4 quedó en `90967c7`.

**Objetivo.** Que una carga muy grande no se dé por abandonada solo porque tarda más de 15 minutos (punto 8). Antes, otro trabajador la habría retomado a mitad y las dos habrían competido.

**Qué se hizo**
- **Columna `heartbeat_at`** en `import_batches`, obligatoria mientras la carga se procesa. La migración toma como primer latido de las cargas en curso el momento en que empezaron.
- **`queue.beat`** renueva el latido solo si la carga sigue siendo del trabajador (mismo estado y mismo intento). Si otro la retomó, devuelve que no.
- **`queue.Heartbeat`** late cada 30 segundos en un hilo aparte, con su propia conexión. Va en un hilo, y no entre bloque y bloque, para no depender de cuánto tarde cada parte: abrir un Excel grande o recorrer filas sin líneas válidas también lleva tiempo. Si un latido falla, lo registra y sigue intentando.
- **Abandono:** una carga se retoma cuando lleva **2 minutos sin latido** (cuatro latidos perdidos), en vez de 15 minutos desde que empezó. `/health` cuenta como «atascadas» las cargas con el mismo criterio.
- **`work_once`** recibe el motor para el latido; el trabajador real lo pasa siempre.

**Verificación**
- 6 tests nuevos en `tests/db/test_heartbeat.py`, que fallaron antes de implementar:
  - al tomar una carga recibe su primer latido;
  - una carga de 3 horas con latido reciente no se retoma;
  - una sin latido durante 3 minutos se retoma como intento 2;
  - el latido se renueva solo mientras la carga es del trabajador;
  - el hilo late hasta que acaba el trabajo y se para;
  - un latido que falla se registra y se reintenta.
- **Prueba con conexiones reales,** en la base de datos de tests: una importación ralentizada a unos 4 s, con latido cada 0,5 s. Acabó en `pending_review`, y el último latido llegó 3,1 s después de empezar, así que el hilo latió durante todo el procesamiento.
- Se actualizaron los tests que simulaban una carga abandonada para que también envejezcan el latido.
- Suite habitual: 487 tests. `alembic check` sin diferencias; migración aplicada a la base de datos de trabajo.

### 25 · 17/12/2026 · Etapa E, tarea E4: borrar en segundo plano al revertir o descartar

**Commit:** este. La tarea E3 quedó en `5a5fde8`.

**Objetivo.** Que revertir o descartar una carga grande no sea una petición larga que borra cientos de miles de líneas en una sola transacción (punto 3).

**Qué se hizo**
- **`revert_batch` y `discard_batch` solo cambian el estado.** Ya no reciben la carpeta de archivos. Las líneas dejan de contar al momento, porque solo cuentan las cargas confirmadas, y con ellas los totales de los indicadores.
- **`cleanup.purge_next`** borra 50.000 líneas de la carga pendiente más antigua en cada transacción. Cuando no quedan, marca `purged_at` y borra el archivo original. Usa `SKIP LOCKED`, como la cola.
- **El trabajador** borra solo cuando no hay importaciones en cola: en una importación alguien espera el resultado.
- **Columna `purged_at`** en `import_batches`, con una regla (solo en cargas revertidas o descartadas) y un índice parcial para lo pendiente. La migración marca como terminadas las cargas revertidas o descartadas antes, que ya se borraban al momento.
- **La API** devuelve `purged_at` en cada carga, y `/health` informa de `pending_purge`.

**Cambio respecto a la propuesta inicial:** se propusieron particiones. Se cambió por el borrado en segundo plano, con el motivo explicado en la entrada 21.

**Resultado** (Online Retail, 541.909 líneas):

| Medida | Antes | Después |
|---|---|---|
| Petición de revertir | todo el borrado dentro de la petición, en una transacción; no se midió por separado | 8 ms |
| Borrado de las líneas | dentro de la petición | 2,0 s en segundo plano, en 11 bloques; el más largo, 0,42 s |

**Verificación**
- 7 tests nuevos en `tests/db/test_purge.py`, que fallaron antes de implementar:
  - revertir no borra, pero las líneas dejan de contar al momento, también en los indicadores;
  - borrado por bloques y después el archivo;
  - se conserva el historial;
  - las cargas descartadas también se borran;
  - otras cargas quedan intactas;
  - el aviso si no se puede borrar el archivo;
  - el trabajador importa antes de borrar.
- Se adaptaron los tests que esperaban el borrado inmediato: ahora ejecutan el borrado antes de comprobarlo. Se quitó el parámetro de carpeta de 22 llamadas. La prueba del archivo que no se puede borrar pasó a `test_purge.py`.
- **Un test que descarté:** quise probar que dos trabajadores no borran la misma carga bloqueándola desde otra conexión. Los datos del test están en una transacción que esa conexión no ve, así que la prueba no habría demostrado nada. El mecanismo es el mismo `SKIP LOCKED` que ya prueba `test_queue_concurrency.py` para la cola.
- Suite habitual: 481 tests. `alembic check` sin diferencias; migración aplicada a la base de datos de trabajo.

### 24 · 17/12/2026 · Etapa E, tarea E3: importar y guardar por bloques

**Commit:** este. La tarea E2 quedó en `84f3e50`.

**Objetivo.** Que la memoria del trabajador no crezca con el tamaño del archivo (punto 2) y que guardar una carga no sea una transacción de casi un minuto (punto 4).

**Qué se hizo**
- **`source.py`** lee el archivo fila a fila:
  - CSV: pandas por bloques, con las mismas opciones que antes.
  - Excel: openpyxl en modo de solo lectura, imitando lo que hacía `pandas.read_excel`: tipos de celda, textos que significan vacío («NA», «#N/A»…), celdas con error, filas cortas, filas vacías al final y nombres de columna repetidos o vacíos.
- **`pipeline.stream_import`** entrega líneas e incidencias en bloques de 10.000 a un destino. El resumen se calcula sobre la marcha. Lo que necesita todo el archivo ocupa poco:
  - una huella de 16 bytes por fila para los posibles duplicados, en lugar de la fila entera;
  - los identificadores de línea, con una primera pasada solo cuando el perfil los tiene;
  - la primera venta por cliente y producto, para las cancelaciones sin venta previa (D3).
- **`run_import`** junta los bloques en listas, como antes, para scripts, tests y la importación directa.
- **El trabajador escribe cada bloque en su propia transacción.** La carga sigue en `processing` y no cuenta hasta el final, así que el resultado sigue siendo todo o nada:
  - si algo falla, se borra lo escrito;
  - un reintento empieza borrando lo que dejó el intento anterior;
  - antes de cada bloque se comprueba que la carga sigue siendo de ese trabajador.
- **Con demasiadas filas,** se deja de procesar al pasar el límite y solo se cuentan las restantes, para dar la cifra exacta en el mensaje.

**Resultado** (mismo método que las entradas 22 y 23, 3 cargas de Online Retail):

| Medida | Antes | Después |
|---|---|---|
| Memoria máxima del trabajador | 740 MB | 336 MB, de los que unos 124 MB son las librerías cargadas antes de leer nada |
| Transacción más larga al guardar una carga | toda la carga, unos 15 s de escritura | un bloque de 10.000 líneas |
| Procesar una carga | 46-71 s | 56-61 s (dentro de la variación de este portátil) |

**Verificación**
- **Resultado idéntico:** antes de cambiar nada se guardó una huella SHA-256 de todas las líneas, incidencias y resúmenes que producía el importador con los dos archivos de ejemplo y con Online Retail completo. Después del cambio, las tres huellas son idénticas.
- **13 tests nuevos,** que fallaron antes de implementar:
  - lectura de Excel igual que pandas, en un libro con todos los casos raros;
  - el tamaño del bloque no cambia el resultado;
  - un Excel da lo mismo que su CSV;
  - bloques de como mucho el tamaño pedido;
  - el límite de filas;
  - en la cola: escribir en bloques de 2 da la misma carga, un reintento limpia lo anterior, un trabajador que pierde la carga a mitad deja de escribir, y un error a mitad o un exceso de filas no dejan nada.
- **Un fallo de mi test:** el archivo del TPV tiene una línea en blanco que `pandas.read_csv` se salta. Al pasarlo a Excel había que quitarla para que fueran equivalentes.
- **Suites:** habitual con 475 tests; aceptación con Online Retail, 14 de 14.

### 23 · 17/12/2026 · Etapa E, tarea E2: totales precalculados para los indicadores

**Commit:** este. La tarea E1 quedó en `2df89be`.

**Objetivo.** Que el panel no tarde más cuantas más líneas tenga la empresa (punto 1).

**Qué se hizo**
- **Dos tablas nuevas,** `sales_buckets` (totales por carga, moneda y tramo de 15 minutos UTC) y `sales_documents` (documentos con venta por tramo). Las mantienen disparadores de PostgreSQL al insertar o borrar líneas, con una migración que además calcula los totales de las líneas que ya existían. Detalle en `DATA_MODEL.md` v1.8.
- **`indicators.py` lee de esas tablas,** no de las líneas. Las cifras son exactamente las mismas:
  - un día local es una suma exacta de tramos de 15 minutos en cualquier zona horaria actual;
  - los pedidos se cuentan con documentos distintos;
  - los periodos sin ventas netas siguen sin aparecer en la evolución.
- **Las líneas ya no se pueden modificar** (un `UPDATE` da error). Ningún código lo hacía; dos tests que usaban `UPDATE` para probar las restricciones de valores ahora usan `INSERT`.

**Resultado** (mismo portátil y método que la entrada 22):

| Consulta, con 1.625.727 líneas | Antes | Después |
|---|---|---|
| Resumen del panel (año y periodo anterior) | 1.623 ms | 83 ms |
| Evolución mensual | 302 ms | 14 ms |
| Evolución diaria | 309 ms | 15 ms |

El coste está al importar: los disparadores añaden unos 2 s por cada 541.909 líneas (medido aparte: 13,5 s frente a 11,4 s insertando las mismas líneas). En el script de medición, procesar una carga varió entre 46 y 71 s según la ejecución, por la carga del portátil, así que esa medida no sirve para comparar diferencias de pocos segundos.

**Verificación**
- 10 tests nuevos, que fallaron antes de implementar. Comparan los totales con las líneas: cada tipo de línea suma donde dicen las listas de `indicators.py`, faltan documentos o cantidades, varias monedas, inserción masiva, borrado de una carga sin tocar otras, líneas inmutables, zona de Kolkata (UTC+5:30) y fechas no alineadas.
- Los 18 tests de indicadores calculados a mano, los de la API y los de aislamiento pasan sin cambios.
- Aceptación con Online Retail: mismas cifras que en la tarea 3.6 (9.787.012,66; 19.776 pedidos; 5.318.951 unidades).
- `alembic check` sin diferencias; migración aplicada también a la base de datos de trabajo.

### 22 · 17/12/2026 · Etapa E, tarea E1: registros estructurados y medición de partida

**Commit:** este. El plan de la etapa E quedó en `fd237e6`.

**Objetivo.** Poder ver qué pasa en la aplicación (punto 12) y medir antes de optimizar, para comparar cada mejora con cifras.

**Qué se hizo**
- **`app/core/logging.py`:** cada registro lleva su contexto en campos aparte (carga, duración, código…). Con `LOG_FORMAT=json` sale una línea JSON por registro, lista para un agregador de registros; con `text` (por defecto) sale legible, con el contexto al final. Sin dependencias nuevas.
- **Cada petición** recibe un `X-Request-ID` (se conserva el del proxy si es seguro) y queda registrada con método, ruta sin la consulta, código y duración. Los 5xx se registran como error. Todos los registros de esa petición llevan su `request_id`.
- **`/health`** informa además de la cola: cargas en cola, procesándose, atascadas y antigüedad de la más vieja en cola. Solo recuentos, sin datos de ninguna empresa.
- **El trabajador** registra cada carga con su identificador, intento, resultado y duración.
- **`scripts/benchmark.py`:** importa Online Retail (una o varias veces), confirma y mide la memoria máxima del proceso y la mediana de las consultas del panel. Usa la base de datos de tests y borra lo que crea.

**Medición de partida** (portátil de desarrollo, PostgreSQL en Docker):

| Medida | 1 carga (541.909 líneas) | 3 cargas (1.625.727 líneas) |
|---|---|---|
| Procesar una carga | 47 s | 46-47 s cada una |
| Memoria máxima del trabajador | no medida (fallo del script, corregido) | 740 MB |
| Resumen del panel (año y periodo anterior) | 522 ms | 1.623 ms |
| Evolución mensual / diaria | 675 / 679 ms | 302 / 309 ms |

El resumen crece en proporción a las líneas: con 10 millones de líneas tardaría unos 10 s por consulta. La evolución varía entre ejecuciones según el plan que elige PostgreSQL. Estas son las cifras con las que se compararán E2 (indicadores) y E3 (memoria).

**Verificación:** 12 tests nuevos (formato de registros, identificador de petición, registro de errores 500, estado de la cola, registro del trabajador). El del trabajador se escribió después del código y pasó a la primera; los demás fallaron antes de implementar. Suite habitual: 452.

### 21 · 16/12/2026 · Revisión de escalabilidad y plan de la etapa E

**Commit:** este. La tarea 3.7 quedó en el commit `848c704`, que además se llevó a `master` (avance directo, sin commit de fusión).

**Qué se hizo.** A petición del usuario se revisó qué partes del código darían problemas al crecer. Salieron los 12 puntos de la tabla de «Estado actual». El usuario pidió resolverlos todos antes de la Etapa 4 y decidió:
- **Cuotas por empresa (D25):** como mucho 2 importaciones procesándose a la vez y 10 sin terminar de procesar.
- **S3 en local:** con un contenedor MinIO.
- **Commits:** uno por tarea en `master`, sin preguntar y sin push.

**Cambio respecto a la propuesta inicial:** para el punto 3 se propusieron particiones de la tabla de líneas. Una partición por carga crearía miles de tablas, y una por empresa no acelera borrar una carga, así que se sustituye por borrar en segundo plano: la carga cambia de estado al momento (y deja de contar, porque solo cuentan las confirmadas) y el trabajador borra sus líneas por bloques.

### 20 · 16/12/2026 · Etapa 3, tarea 3.7: aislamiento en toda la API. Etapa 3 terminada

**Commit:** pendiente. La tarea 3.6 quedó en el commit `29838ca`.

**Objetivo.** Comprobar de forma sistemática que ningún endpoint devuelve ni modifica datos de otra empresa (`InsightFlow.md` §5, D14), y que un endpoint nuevo no pueda saltarse esa comprobación sin que se note.

**Qué se hizo.** `tests/api/test_isolation.py`, sin cambios en el código de la aplicación:
- **Inventario:** compara las rutas del esquema OpenAPI con las que el test sabe comprobar. Una ruta nueva sin clasificar hace fallar la suite con un mensaje que dice qué falta.
  - Se usa el OpenAPI y no `app.routes` porque la versión de FastAPI instalada (0.168) ya no expone ahí las rutas de los routers incluidos.
- **Usuario ajeno:** las 15 rutas de una empresa, llamadas con los identificadores reales de una empresa B de la que el usuario no es miembro, responden 404 «Empresa no encontrada». Tras cada una se comprueba que B sigue igual: nombre, zona, perfiles, cargas y estados, líneas y archivos.
- **Miembro de las dos empresas, como propietario:** las 8 rutas que apuntan a un perfil o a una carga responden 404 si el perfil o la carga son de B y se piden a través de A. Ni A ni B cambian.
- **Listados e indicadores de A:** no contienen ningún identificador, nombre ni importe de B.
- Los cuerpos de las peticiones son válidos, para que ningún rechazo se deba a un error de validación en lugar de al aislamiento.

**Verificación**
- 29 tests nuevos. Pasaron a la primera, como se esperaba, porque el aislamiento ya estaba implementado tarea a tarea.
- Para demostrar que el test vigila de verdad, se rompieron a propósito tres protecciones, una cada vez, y se restauraron con git:
  1. acceso a la empresa sin comprobar la pertenencia: fallan 15 tests;
  2. consulta de una carga sin filtrar por empresa: fallan 2;
  3. un endpoint nuevo sin clasificar: falla el inventario.
- Suite habitual: 440 tests.

**Resultado de la Etapa 3** (`InsightFlow.md` §11: «API utilizable por el frontend»):
- 19 endpoints, documentados en `/docs`;
- empresas y su zona horaria;
- perfiles a partir de plantillas;
- importación en cola con revisión antes de confirmar, y un trabajador independiente;
- historial, incidencias paginadas, confirmar, descartar y revertir;
- indicadores del panel general con sus definiciones;
- permisos por rol y aislamiento probado en todas las rutas.

**Documentación:** `DATA_MODEL.md` (referencia a los tests de aislamiento de la API), README, y en este archivo el estado actual con una lista nueva de pendientes conocidos.

### 19 · 16/12/2026 · Etapa 3, tarea 3.6: indicadores del panel general

**Commit:** pendiente. La tarea 3.5 quedó en el commit `8763186`.

**Objetivo.** Calcular los indicadores de `InsightFlow.md` §7.1 con las definiciones acordadas.

**Decisión previa.** D24, aprobada por el usuario: siete definiciones (ventas netas, pedidos, unidades, importe medio, evolución, comparación y monedas).

**Qué se hizo**
- `app/services/indicators.py`:
  - `summary`: indicadores de un periodo por moneda, con el periodo anterior si los datos lo cubren;
  - `evolution`: ventas netas por día, semana o mes, rellenando con 0 los periodos sin ventas.
  - Parten de `counted_sales_lines`, así que solo cuentan las cargas confirmadas.
  - Una sola consulta agregada con `FILTER` por periodo.
- **Zona horaria de cada empresa** (migración `9b85c6e0aafc`; Europe/Madrid por defecto). Las fechas del periodo se convierten a instantes en esa zona, y la evolución agrupa con `date_trunc` sobre la hora local.
- **Endpoints:**
  - `GET /companies/{id}/indicators` y `GET …/indicators/evolution`, con las definiciones de cada indicador;
  - `PATCH /companies/{id}` para el nombre y la zona horaria;
  - la zona se puede indicar también al crear la empresa.
- **Permiso nuevo `manage_company`** (owner y admin) para editar la empresa: ampliación de D19.
- **Límites:** como mucho 1.000 puntos por serie. Un periodo al revés responde 422 con el motivo.

**Verificación**
- TDD: 18 tests de cálculo en `tests/db/test_indicators.py`, con cifras calculadas a mano y escritos antes del código:
  - qué entra en ventas netas;
  - solo cargas confirmadas de la empresa;
  - límites del periodo en la zona de la empresa, a ambos lados de medianoche;
  - pedidos, y pedidos no disponibles sin documento;
  - unidades netas, y no disponibles sin cantidad;
  - importe medio; periodo sin ventas; periodo vacío;
  - monedas separadas;
  - periodo anterior y comparación no disponible;
  - evolución mensual con huecos, semanas que empiezan en lunes y evolución diaria solo con líneas de ventas netas;
  - permisos; periodo al revés.
- 9 tests de API:
  - resumen y evolución;
  - errores 422;
  - empresa ajena;
  - zona por defecto y elegida, editar, zona desconocida, permisos de edición.
- La matriz de permisos se amplió con `manage_company`.
- **Aceptación** (`tests/db/test_indicators_online_retail.py`): Online Retail confirmado da exactamente las cifras con las que se propusieron las definiciones (ventas netas 9.787.012,6630; 19.776 pedidos; 5.318.951 unidades; 494,89 de importe medio). Los 13 meses de la evolución suman las ventas netas.
- Suite habitual: 411 tests. Aceptación: 14. `alembic check` sin diferencias.
- Prueba con el servidor arrancado, solo con consultas: empresa con su zona; indicadores vacíos con el motivo de la comparación; evolución vacía; periodo al revés (422 en español).

**Problemas encontrados** (todos en mis tests, ninguno en el código):
- un test de la 3.1 comparaba la empresa campo a campo y le faltaba `timezone`, el cambio buscado;
- `make_line` crea las líneas en GBP y mi test esperaba EUR;
- un test no creaba el usuario de desarrollo, así que la API respondía 503 antes de comprobar el acceso;
- dejé un fixture sin usar en el test de aceptación y lo quité.

**Documentación:** `DECISIONS.md` (D24 y ampliación de D19), `DATA_MODEL.md` v1.7, README (endpoints de indicadores) y el plan de este archivo.

### 18 · 16/12/2026 · Etapa 3, tarea 3.5: endpoints de importación

**Commit:** pendiente. La tarea 3.4 quedó en el commit `eba755d`.

**Objetivo.** Importar por la API de principio a fin: subir, seguir el estado, revisar, confirmar o descartar, y revertir.

**Qué se hizo**
- `app/api/imports.py`, bajo `/companies/{id}/imports`:
  - `POST` sube un archivo con un perfil de la empresa y responde 202 con la carga en cola;
  - `GET` devuelve el historial paginado, la más reciente primero;
  - `GET /{carga}` da el estado y el resumen;
  - `GET /{carga}/issues` da las incidencias paginadas y filtrables por nivel, con el total;
  - `POST /{carga}/confirm`, `/discard` y `/revert`.
- `persistence.py`: `get_batch`, `list_batches`, `count_batch_issues` y paginación en `load_batch_issues`.
- Traducción de errores (T12):
  - archivo ya importado: 409 con `previous_batch_id`;
  - otros rechazos de importación: 422;
  - archivo demasiado grande: 413, detectado mientras se copia la subida.
- `get_storage_dir` como dependencia, para que los tests usen una carpeta temporal.
- El resumen de la carga guarda el nombre que subió el usuario, no el de la copia interna.
- Dependencia nueva: `python-multipart`, para recibir archivos.

**Verificación**
- TDD: 17 tests nuevos en `tests/api/test_imports.py`, escritos antes del código:
  - subida inmediata y archivo guardado;
  - formato no admitido; tamaño;
  - perfil ajeno o inexistente;
  - archivo repetido, y repetido con confirmación;
  - resumen tras procesar, con el nombre del usuario;
  - historial ordenado; incidencias paginadas y filtradas; límite de página;
  - confirmar y revertir; descartar; estado incorrecto (409); carga fallida con su motivo;
  - permisos de analista y lector; cargas de otra empresa (404).
- **Aceptación** (`tests/api/test_imports_online_retail.py`), sobre el Excel real:
  - la subida de Online Retail responde 202 en menos de 10 s, con la carga en cola;
  - el trabajador la procesa: 541.909 líneas y 6.668 incidencias;
  - pendiente de revisar no suma nada;
  - al confirmarla, las líneas que cuentan suman 9.747.747,9340.
- Suite habitual: 379 tests. Aceptación: 13.

**Problemas encontrados**
- **Mi consulta de la suma en el test de aceptación hacía un producto cartesiano.** Mezclaba una subconsulta con la tabla `sales_lines` completa: 541.909 × 541.909 filas. La prueba estuvo más de 10 minutos sin terminar. Se paró, se cancelaron sus consultas en PostgreSQL y se corrigió con `with_only_columns`, que conserva el filtro. `sales.py` documenta ahora cómo agregar sobre `counted_sales_lines`, para que los indicadores de la 3.6 no caigan en lo mismo.
- **Un test fallaba por cómo comparten sesión los tests de la API.** Un rechazo deshacía la membresía que el test acababa de crear sin confirmar. En producción cada petición tiene su propia sesión. Se corrigió en el test confirmando esos datos antes.

**Límite conocido:** la API no impide recibir un archivo enorme, solo guardarlo; el límite real irá en el servidor web en el despliegue (T12).

**Documentación:** `DECISIONS.md` (T12), README (cómo importar por la API) y el plan de este archivo.

### 17 · 16/12/2026 · Etapa 3, tarea 3.4: cola de importaciones y revisión antes de confirmar

**Commit:** pendiente. La tarea 3.3 quedó en el commit `79ff81c`.

**Objetivo.** Que las importaciones se procesen fuera de la API (T9) y que una carga no cuente hasta que el usuario la confirme (D20).

**Decisión previa.** D23, aprobada por el usuario: cinco reglas del ciclo de vida (solo cuentan las confirmadas; descartar conserva el historial; el aviso de archivo repetido cuenta las cargas en curso; un reintento si el procesamiento se interrumpe; las pendientes no caducan).

**Qué se hizo**
- **Migración `ea558ac4ec6e`:** siete estados de carga (antes dos) y las columnas `attempts`, `processing_started_at`, `failure_reason`, `confirmed_at` y `discarded_at`.
  - Seis restricciones nuevas mantienen coherentes estado y columnas.
  - Un índice parcial sirve a la cola.
  - Las cargas `completed` existentes pasan a `confirmed`.
  - Se escribió a mano: Alembic no detecta el cambio de valores permitidos ni sabe convertir los datos.
- **`app/services/imports/queue.py`:** `enqueue_import`, `claim_next_batch` (`FOR UPDATE SKIP LOCKED`), `process_batch`, `confirm_batch` y `discard_batch`.
- **`app/worker.py`:** el trabajador, `python -m app.worker`.
- **`app/services/sales.py`:** `counted_sales_lines`, la consulta de partida de todo indicador: solo líneas de cargas confirmadas.
- **`persistence.py` reorganizado:** `save_import` y la cola comparten los mismos pasos (comprobar tamaño, comprobar si ya está importado, guardar el original, escribir el resultado). `save_import` queda como importación directa ya confirmada, para scripts y tests. `revert_batch` solo revierte cargas confirmadas.

**Verificación**
- TDD: 34 tests nuevos en `tests/db/test_import_queue.py`, escritos antes del código. Cubren:
  - encolar;
  - el orden de la cola;
  - procesar con éxito y los tres tipos de fallo;
  - las interrupciones (reintento, segundo fallo, trabajador que perdió la carga);
  - confirmar, descartar y revertir en cada estado;
  - permisos y aislamiento;
  - qué líneas cuentan.
- `tests/db/test_queue_concurrency.py`: dos conexiones reales. Mientras un trabajador tiene bloqueada una carga, otro toma la siguiente sin esperar.
  - Como pasó a la primera, se comprobó aparte que sin `SKIP LOCKED` el segundo trabajador se queda esperando.
- Suite habitual: 362 tests. Aceptación: 12. `alembic check` sin diferencias.
- **Prueba de extremo a extremo** con el trabajador real, contra la base de datos de tests para no dejar datos en la de trabajo: Online Retail completo procesado en 42 s, `pending_review`, con 541.909 líneas, 6.668 incidencias y un total de 9.747.747,9340, las mismas cifras que en la Etapa 2.

**Problemas encontrados**
- **La reorganización introdujo un fallo:** `save_import` insertaba la carga ya confirmada antes de asignarle el resumen. Lo detectó la restricción nueva `summary_once_processed` y se corrigió.
- **Lectura de un estado antiguo:** `SELECT … FOR UPDATE` devolvía el objeto que la sesión ya tenía en memoria, con el estado antiguo, en lugar del que acababa de leer. Un trabajador que reutilizara la sesión decidiría con datos viejos. Se añadió `populate_existing` a esas consultas.
- **La migración duplicaba el prefijo de los nombres** de restricción (`ck_import_batches_ck_…`). Se marcaron como definitivos con `op.f()`.
- **Errores en mis tests:**
  - supuse 12 filas en el archivo del TPV y tiene 16;
  - una expresión `descart` no encontraba «descártala» por la tilde;
  - un SQL de prueba necesitaba convertir el tipo de un parámetro;
  - volví a usar `__import__` en un borrador y lo corregí antes de ejecutarlo.
- **Ampliación de la regla 2:** la primera versión borraba el motivo del fallo al descartar una carga fallida. Se cambió la restricción para conservarlo, porque es historial (anotado en D23).

**Documentación:** `DATA_MODEL.md` v1.6 (columnas, tabla de estados, índice de la cola y sección «La cola de importaciones»), `DECISIONS.md` (D23), README (cómo arrancar el trabajador y estructura) y el plan de este archivo.

### 16 · 16/12/2026 · Etapa 3, tarea 3.3: perfiles de importación

**Commit:** pendiente. La tarea 3.2 quedó en el commit `02a7220`.

**Objetivo.** Que cada empresa tenga sus perfiles de importación, creados a partir de las plantillas incluidas, y que los errores del servicio lleguen a la API con el código HTTP adecuado.

**Qué se hizo**
- `app/services/profiles.py`: listar, consultar, crear y editar los perfiles de una empresa, y listar las plantillas incluidas.
  - Cada operación comprueba su permiso: `view` para consultar y `manage_profiles` para crear y editar (D19).
  - Todas filtran por la empresa del acceso.
- Endpoints:
  - `GET /profile-templates`;
  - `GET` y `POST /companies/{id}/profiles`;
  - `GET` y `PUT /companies/{id}/profiles/{perfil}`.
- La definición del perfil es el propio `ImportProfile` del importador: un perfil incoherente responde 422 con el motivo, con las mismas reglas que se aplicarán al importar.
- `app/services/errors.py` y traducción en `app/main.py` (T11): `AccessDenied` responde 403, `NotFound` 404 y `Conflict` 409. `BatchNotFound` pasa a ser un `NotFound`.
- Un nombre de perfil repetido en la misma empresa responde 409. Se detecta por la restricción única de la base de datos, para que dos peticiones a la vez no puedan crearlo.

**Verificación**
- TDD: 15 tests nuevos en `tests/api/test_profiles.py`, escritos antes del código:
  - plantillas;
  - crear desde una plantilla, consultar, listar en orden;
  - perfil incoherente al crear y al editar (no cambia nada);
  - nombre repetido en la misma empresa (409) y permitido en otra;
  - editar y renombrar;
  - editar un perfil no cambia la copia guardada en una carga anterior;
  - analista y lector pueden consultar pero reciben 403 al crear o editar;
  - un perfil de otra empresa da 404 aunque el usuario sea miembro de las dos.
- Suite habitual: 327 tests.
- Prueba con el servidor arrancado, sin guardar nada: las dos plantillas, la lista de perfiles vacía de la empresa de demostración, un perfil sin moneda rechazado con su motivo y el esquema OpenAPI completo.

**Problemas encontrados**
- El primer borrador de dos tests importaba modelos con `__import__`. Se sustituyó por imports normales antes de ejecutarlos.
- El test del perfil inexistente pasó antes de implementar nada, porque la ruta aún no existía y también daba 404. Sigue siendo válido: después comprueba la respuesta de la ruta real.

**Pendiente:** borrar perfiles. La base de datos impide borrar un perfil que ya usó alguna carga; habrá que decidir si se archivan. Los mensajes de 422 llevan el prefijo «Value error, » de Pydantic: se suma al pendiente de los errores de validación en inglés (entrada 15).

**Documentación:** `DECISIONS.md` (T11), `DATA_MODEL.md` (tabla de permisos con las operaciones de perfiles), README y el plan de este archivo.

### 15 · 16/12/2026 · Etapa 3, tarea 3.2: empresas

**Commit:** pendiente. La tarea 3.1 quedó en el commit `0b22cba`.

**Objetivo.** Que el usuario vea sus empresas y pueda crear una nueva.

**Qué se hizo**
- `app/services/companies.py`:
  - `list_user_companies`: las empresas de las que el usuario es miembro, con su rol, ordenadas por nombre;
  - `create_company`: crea la empresa y hace al usuario propietario en una sola transacción.
- Endpoints `GET /companies` y `POST /companies` (responde 201 con la empresa creada y el rol `owner`).
- El nombre se recorta y debe tener entre 1 y 200 caracteres; los nombres repetidos se permiten (D22, tomada por el asistente y revisable).

**Verificación**
- TDD: 9 tests nuevos en `tests/api/test_companies.py`, escritos antes del código:
  - el listado solo muestra las empresas del usuario, con su rol y en orden;
  - lista vacía;
  - crear hace propietario al usuario, y la empresa nueva se puede abrir y aparece en el listado;
  - nombre recortado; nombre vacío, en blanco o demasiado largo (422);
  - dos empresas con el mismo nombre.
- Suite habitual: 312 tests.
- Prueba con el servidor arrancado contra la base de datos de trabajo: el listado devuelve la empresa de demostración y un nombre en blanco da 422. No se creó ninguna empresa para no dejar datos de prueba.

**Pendiente detectado:** los errores de validación (422) los genera Pydantic y están en inglés («String should have at least 1 character»). `InsightFlow.md` §6.6 pide errores comprensibles. Se resolverá cuando haya interfaz (Etapa 4), traduciéndolos allí o en la API.

**Cambio en el plan:** la traducción a HTTP de los errores del servicio pasa a la 3.3. Los endpoints de empresas no producen ninguno: crear no necesita permiso, y el acceso a una empresa ya responde 404.

**Documentación:** `DECISIONS.md` (D22), README y el plan de este archivo.

### 14 · 16/12/2026 · Etapa 3, tarea 3.1: esqueleto de la API

**Commit:** pendiente. La limpieza y el plan de la Etapa 3 quedaron en el commit `6b59dd3`.

**Objetivo.** Tener la API en marcha con lo que necesitarán todos los endpoints: una sesión de base de datos por petición, el usuario actual (D21) y el acceso a la empresa comprobado antes de ejecutar nada (D14).

**Qué se hizo**
- `app/main.py`: la aplicación FastAPI. Se arranca con `uvicorn app.main:app --reload`.
- `app/api/deps.py`, tres dependencias:
  - `get_session`: una sesión por petición;
  - `get_current_user`: el usuario de desarrollo de `.env`. Si no existe, responde 503 explicando cómo crearlo;
  - `get_company_access`: pasa por `require_access`. Una empresa ajena responde 404, igual que una inexistente.
- Endpoints: `GET /health` (comprueba la base de datos) y `GET /companies/{company_id}` (nombre de la empresa y rol del usuario).
- `app/services/dev_seed.py` y `scripts/seed_dev.py`: crean el usuario de desarrollo y una empresa de demostración de la que es propietario. Ejecutarlo dos veces no duplica nada.
- `get_engine()` en `app/db/engine.py`: una sola conexión compartida por la aplicación.
- Los fixtures de base de datos pasan de `tests/db/conftest.py` a `tests/conftest.py`, para que los usen también los tests de la API.
- Dependencias nuevas: `fastapi`, `uvicorn` y, para los tests, `httpx2`.

**Verificación**
- TDD: 8 tests nuevos en `tests/api/test_app.py`, escritos antes del código:
  - estado y documentación de la API;
  - acceso de un miembro con su rol;
  - una empresa ajena da la misma respuesta que una inexistente;
  - identificador inválido;
  - falta el usuario de desarrollo;
  - los datos de desarrollo se crean y no se duplican.
- Suite habitual: 303 tests.
- Prueba manual contra la base de datos de trabajo: `seed_dev.py` ejecutado dos veces da la misma empresa. Con el servidor arrancado, `/health` responde 200, la empresa de demostración 200 con rol `owner`, una empresa inexistente 404, un identificador inválido 422 y `/docs` 200.

**Problemas encontrados**
- Starlette avisaba de que `httpx` está obsoleto para su cliente de tests. Se sustituyó por `httpx2` y el aviso desapareció.
- El plan incluía en esta tarea traducir a HTTP los errores del servicio. Se pasa a la 3.2, que es cuando existe un endpoint que los produce, para no escribir código sin un test que lo use.

**Documentación:** `DECISIONS.md` (T10), README (arranque de la API, `seed_dev.py` y estructura), `.env.example` (`DEV_USER_EMAIL`) y el plan de este archivo.

### 13 · 16/12/2026 · Limpieza del repositorio y plan de la Etapa 3

**Commit:** pendiente. La tarea 2.7 quedó en el commit `29b4b42`.

**Limpieza.** El usuario preguntó si la carpeta `tests/` era prescindible. Respuesta: la aplicación funciona sin ella, porque ningún código la importa, pero es lo que demuestra lo que afirman los documentos y lo que detecta cuándo un cambio rompe algo. Se conserva. El usuario pidió borrar cualquier archivo que no sea `.md` y no se vaya a volver a usar. Se revisaron uno a uno los 68 archivos versionados que no son `.md`:

| Archivo | Decisión | Motivo |
|---|---|---|
| `tests/test_smoke.py` | Borrado | Solo comprobaba que Pandas estaba instalado; lo cubren otros 295 tests |
| `app/services/imports/profiles/online_retail.py` | Borrado | Alias de la Etapa 1, de cuando el perfil estaba en Python. Los 5 tests que lo usaban cargan ahora el JSON |
| `scripts/inspect_online_retail.py` | Borrado | Solo servía para generar el informe de inspección de la Etapa 0, y Online Retail no cambia. Las cifras del informe las comprueban los tests de aceptación. Se puede recuperar del commit `9ae2ef3` |
| `ipykernel` en `requirements-dev.txt` | Quitado | Era para notebooks y no se ha creado ninguno |
| `scripts/run_import.py` y `app/services/imports/report.py` | Se conservan por ahora | Hoy son la única forma de probar un perfil contra un archivo. Se reevaluarán cuando la API tenga la revisión de cargas (tarea 3.5) |
| El resto | Se conservan | Todos se usan: código, migraciones, configuración, tests, `__init__.py` necesarios y la plantilla de Alembic |

**Decisiones de la Etapa 3**
- D20 (usuario): revisar y confirmar. La carga queda pendiente y no cuenta hasta que se confirma.
- D21 (usuario): usuario de desarrollo fijo.
- T9: el usuario pidió elegir la opción más sencilla de escalar en el futuro. Se eligió una cola en PostgreSQL con un proceso trabajador independiente.

**Verificación:** 295 tests en verde (uno menos: el de humo) y los 11 tests de aceptación del importador.

**Documentación:** `DECISIONS.md` (D20, D21 y T9), plan de la Etapa 3 en este archivo, el README y referencias al script retirado en `IMPORT_FORMAT.md` y en el informe de inspección.

### 12 · 16/12/2026 · Etapa 2, tarea 2.7: acceso, permisos y aislamiento. Etapa 2 terminada

**Commit:** pendiente. La tarea 2.6 quedó en el commit `76f0086`.

**Objetivo.** Cumplir D14 (todo acceso a los datos de una empresa pasa por una comprobación) y probar que una empresa no puede consultar ni modificar datos de otra (`InsightFlow.md` §5).

**Decisión previa.** D19, aprobada por el usuario: permisos por rol. `owner` y `admin` pueden consultar, importar, revertir y gestionar perfiles. `analyst` y `reader` solo pueden consultar; la importación del analista queda para cuando haga falta.

**Qué se hizo**
- `app/services/access.py`:
  - `require_access` comprueba que el usuario es miembro de la empresa y devuelve un `CompanyAccess` con su rol. Una empresa ajena y una inexistente dan el mismo error.
  - `CompanyAccess.require(permiso)` comprueba el rol.
  - `ROLE_PERMISSIONS` es la única tabla de permisos.
- `save_import`, `load_batch_issues` y `revert_batch` reciben un `CompanyAccess` en lugar de un `company_id`, y cada una comprueba su permiso (decisión T8). Así no se pueden llamar sin pasar por la comprobación.
- La carga registra automáticamente en `created_by` quién la hizo.
- Los tests de las tareas 2.3 a 2.6 se adaptaron con un script: 43 llamadas. El fixture `access_to` pasa por `require_access`, igual que lo hará la API.

**Verificación**
- TDD: 29 tests nuevos, escritos antes del código.
  - `test_access.py`: pertenencia, empresa ajena e inexistente, y la matriz completa de 4 roles × 3 permisos.
  - `test_isolation.py`, con dos empresas con datos reales y comprobando después de cada operación que la otra sigue intacta:
    - leer incidencias ajenas;
    - revertir una carga ajena;
    - revertir la propia;
    - importar con un perfil ajeno;
    - acceder con un usuario de la otra empresa;
    - permisos de cada rol para importar, revertir y consultar;
    - registro de quién importó.
- Suite habitual: 296 tests. Aceptación: 12 tests. `alembic check` sin cambios: esta tarea no toca el esquema.

**Problemas encontrados**
- El primer borrador de los tests usaba `batch.company`, una relación que no existe en los modelos. Se sustituyó por una consulta antes de implementar.
- El script de adaptación no reconoció dos llamadas escritas como `make_company().id`. Fallaron al ejecutar los tests y se corrigieron.

**Resultado de la Etapa 2** (`InsightFlow.md` §11: «datos normalizados almacenados de forma persistente y separados por empresa»):
- PostgreSQL en Docker y 7 tablas creadas con 3 migraciones.
- Importaciones guardadas todo o nada, con sus incidencias y el archivo original.
- Detección de archivos repetidos.
- Reversión de cargas.
- Permisos por rol.
- Aislamiento entre empresas garantizado en la base de datos y probado en el servicio.

**Documentación:** `DECISIONS.md` (D19 y T8), `DATA_MODEL.md` v1.5 («Acceso y permisos») y el README.

### 11 · 16/12/2026 · Etapa 2, tarea 2.6: revertir una carga

**Commit:** pendiente. La tarea 2.5 quedó en el commit `dbf7ce4`.

**Objetivo.** Deshacer una carga completa sin afectar a otras (`InsightFlow.md` §6.7).

**Comportamiento** (D18), propuesto en la conversación y aprobado por el usuario:
- Se borran las líneas de venta de la carga y su archivo original (D15).
- Se conservan la carga, marcada como revertida con la fecha, su resumen y sus incidencias.
- Revertir dos veces no hace nada la segunda vez.
- Una carga de otra empresa no se puede revertir.

**Qué se hizo**
- `revert_batch` en `persistence.py`:
  - bloquea la fila de la carga para que dos reversiones simultáneas no se pisen;
  - lanza `BatchNotFound`, el mismo error si la carga no existe o es de otra empresa, para no revelar su existencia;
  - filtra también por empresa al borrar las líneas.
- El archivo se borra después del commit: las filas se pueden recuperar con un rollback, un archivo borrado no. Si el borrado falla, la reversión queda hecha y se registra un aviso con la ruta.
- Un test de la tarea 2.5 marcaba las cargas como revertidas con SQL directo, como atajo provisional. Ahora usa `revert_batch`.
- No hay cambios en el esquema.

**Verificación**
- TDD: 9 tests nuevos, escritos antes del código.
- Probados:
  - se borran las líneas y se conserva el historial, con el mismo resumen y las mismas incidencias;
  - se borra el archivo;
  - otras cargas de la misma empresa y de otra empresa quedan intactas;
  - revertir dos veces;
  - carga de otra empresa y carga inexistente;
  - volver a importar el archivo después de revertir;
  - fallo al borrar el archivo;
  - fecha en UTC.
- Suite habitual: 267 tests.

**Problemas encontrados:** ninguno.

**Documentación:** `DECISIONS.md` (D18), `DATA_MODEL.md` v1.4 («Revertir una carga») y el README.

### 10 · 16/12/2026 · Etapa 2, tarea 2.5: archivo ya importado

**Commit:** pendiente. La tarea 2.4 quedó en el commit `bee3265`.

**Objetivo.** Completar D4: detectar que una empresa importa por segunda vez el mismo archivo y avisar antes de guardarlo.

**Comportamiento**, propuesto en la conversación y aprobado por el usuario:
- Si la empresa tiene una carga activa con la misma huella SHA-256, `save_import` se detiene con `FileAlreadyImported`. El mensaje indica la carga anterior, su nombre de archivo y su fecha.
- Se puede importar igualmente con `allow_duplicate_file=True`. En la Etapa 3, ese aviso será la confirmación que vea el usuario.
- La huella depende del contenido, no del nombre del archivo.
- Una carga revertida no cuenta, y el mismo archivo en otra empresa tampoco.

**Qué se hizo**
- La comprobación se hace antes de leer el archivo: el aviso es inmediato, sin esperar los 26 s que tarda en leerse Online Retail.
- Bloqueo de PostgreSQL por empresa y archivo (`pg_advisory_xact_lock`, decisión T7), para que un doble clic no guarde el archivo dos veces. No estaba en la propuesta inicial; se añadió al ver el riesgo.
- Índice `import_batches (company_id, source_sha256)` con la tercera migración (`18145a0c3b9f`).
- La comprobación de límites y de filas válidas pasó dentro de la transacción, para liberar el bloqueo también cuando se rechaza un archivo.

**Verificación**
- TDD: 6 tests nuevos, escritos antes del código.
- Probados: repetición detectada (también con otro nombre), importación confirmada, otra empresa, carga revertida y el bloqueo.
- El bloqueo se probó con dos conexiones reales: mientras una lo tiene, la otra no puede tomarlo para la misma empresa y archivo, pero sí para otra empresa.
- Antes de crear la migración, el test que compara modelos y migraciones falló al detectar el índice nuevo, como debía.
- Suite habitual: 258 tests. Aceptación: 12 tests en unos 74 s. Migración aplicada a la base de datos de trabajo.

**Problemas encontrados:** ninguno.

**Documentación:** `IMPORT_FORMAT.md` §2.6 (la detección ya no está pendiente), `DATA_MODEL.md` v1.3 (índice, paso 2 del guardado e importaciones simultáneas), `DECISIONS.md` (T7) y el README.

### 9 · 16/12/2026 · Etapa 2, tarea 2.4: incidencias de cada carga

**Commit:** pendiente. La tarea 2.3 quedó en el commit `81c300c`.

**Objetivo.** Guardar los errores, advertencias y notas de cada importación con su carga, para poder consultarlos después (`InsightFlow.md` §6.6).

**Qué se hizo**
- Tabla `import_issues` con la segunda migración (`66bb2b4083cc`). Sigue el patrón de `sales_lines`:
  - clave foránea compuesta con `company_id`, para que una incidencia no pueda ser de otra empresa que su carga;
  - borrado en cascada con la carga;
  - nivel restringido a `error`, `warning` e `info`.
- `save_import` guarda todas las incidencias con `COPY`, en la misma transacción que las líneas, también las de las filas con error que no se guardan como líneas (D17).
- `load_batch_issues` las devuelve como los mismos objetos `Issue` que usa el informe de la Etapa 1, ordenadas (primero las de toda la carga, después por fila) y filtrables por nivel. Filtra siempre por empresa.
- La inserción con `COPY` se generalizó para líneas e incidencias.

**Verificación**
- TDD: 8 tests nuevos, escritos antes del código.
- Las incidencias guardadas coinciden exactamente con las del importador, comparadas como multiconjunto.
- Los errores de las filas 15, 16 y 17 del archivo de ejemplo se conservan con su fila y su campo, aunque esas filas no sean líneas.
- Las incidencias de la carga de otra empresa no se devuelven.
- Restricciones en PostgreSQL: empresa de la carga, nivel válido y borrado en cascada.
- Aceptación: Online Retail se guarda con 541.909 líneas y 6.668 incidencias en unos 42 s.
- Suite habitual: 252 tests. La migración está aplicada a la base de datos de trabajo y `alembic check` no detecta diferencias.

**Problemas encontrados**
- Un test daba por supuesto que el error de la fila 16 (cantidad vacía) se marcaba en el campo `quantity`. El importador lo marca en `amount`, porque lo que falla es el cálculo del importe. Se comprobó ejecutando el importador y se corrigió el test.

**Documentación:** `DATA_MODEL.md` v1.2 (tabla `import_issues`, reglas, índice y cómo se consultan) y el README.

### 8 · 16/12/2026 · Etapa 2, tarea 2.3: guardar una importación como carga

**Commit:** pendiente. La tarea 2.2 quedó en el commit `5ffea62`.

**Objetivo.** Guardar el resultado de una importación en PostgreSQL como una carga, todo o nada, con la copia del perfil usado, y que Online Retail completo se guarde en un tiempo razonable.

**Decisión previa.** D17, aprobada por el usuario: si un archivo tiene filas con error, se guardan las válidas. Se añadió un detalle técnico: si no hay ninguna fila válida, no se crea ninguna carga.

**Qué se hizo**
- `app/services/imports/persistence.py` con `save_import`:
  - comprueba los límites de D16 (50 MB antes de leer el archivo y 1.000.000 de filas);
  - crea la carga con la copia del perfil, la huella, el tamaño y el resumen en JSON (importes como texto);
  - copia el archivo original a `storage/{empresa}/{carga}/` (D15), con un nombre fijo para no usar nunca como ruta el nombre que da el usuario;
  - inserta las líneas y hace commit.
- Si algo falla, deshace la transacción y borra la copia del archivo.
- La inserción usa `COPY` de PostgreSQL (decisión T6).
- Configuración `storage_dir` (por defecto, `storage/` en la raíz) y `storage/` fuera de Git.

**Verificación**
- TDD: 11 tests de guardado y 2 de configuración, escritos antes del código.
- Las líneas guardadas del TPV, con impuestos, descuentos, estados y signos forzados, son idénticas campo a campo a las canónicas.
- Un test comprueba que cada campo del modelo canónico tiene su columna en `sales_lines`.
- Fallos probados sin que quede nada guardado:
  - un perfil de otra empresa: error real de PostgreSQL;
  - un fallo al insertar las líneas cuando el archivo ya estaba copiado: rollback real y archivo borrado;
  - archivos sin filas válidas o por encima de los límites.
- Aceptación: Online Retail se guarda entero (541.909 líneas) y el total en la base de datos coincide al céntimo con el del importador: 9.747.747,9340.
- Suite habitual: 244 tests. Aceptación: 12 tests en unos 70 s.

**Problemas encontrados**
- Con el `INSERT` masivo del ORM, guardar Online Retail tardaba 75 s, 49 de ellos insertando. Con `COPY` baja a 38 s, unos 12 de inserción. Los tests de igualdad campo a campo confirmaron que el cambio no altera ningún valor.
- El primer borrador de un test usaba un método que no existía (`batch_lines`). Se sustituyó por una consulta antes de implementar.
- El test de fallo con un perfil de otra empresa no probaba el borrado del archivo, porque fallaba antes de copiarlo. Se añadió un test con el fallo después de la copia.

**Documentación:** `DECISIONS.md` (D17 y T6), `DATA_MODEL.md` v1.1 (nueva §4, «Cómo se guarda una importación»), el README y `.env.example` (`STORAGE_DIR`, opcional).

### 7 · 16/12/2026 · Etapa 2, tarea 2.2: modelos y primera migración

**Commit:** pendiente. La tarea 2.1 quedó en el commit `9af1a90`.

**Objetivo.** Crear las seis tablas de `InsightFlow.md` §9 con SQLAlchemy y una migración de Alembic, y que la propia base de datos haga cumplir las reglas de integridad y de aislamiento entre empresas.

**Qué se hizo**
- `app/models/`: `Company`, `User`, `CompanyMembership`, `ImportProfile`, `ImportBatch` y `SalesLine`. Las columnas de las líneas siguen el modelo canónico de `IMPORT_FORMAT.md` §1.1, con los tipos de D7.
- Migración inicial `56d59407db06`: generada por Alembic a partir de los modelos y revisada a mano.
- `alembic.ini` sin datos de conexión: `migrations/env.py` los toma de `.env`.
- `app/db/migrations.py`: aplica las migraciones desde el código. Los tests construyen así su base de datos, con las mismas migraciones que cualquier otro entorno.
- Decisión técnica T5: UUID v7, valores cerrados con `CHECK` y claves foráneas compuestas con `company_id`.
- `docs/DATA_MODEL.md` v1.0: tablas, reglas, índices, lo que no está a propósito y cómo cambiar el esquema.

**Reglas garantizadas por PostgreSQL**, cada una con su test:
- Una línea no puede ser de otra empresa que su carga, ni una carga usar el perfil de otra empresa.
- Borrar una empresa borra sus datos y nada de otras empresas.
- Un perfil usado por alguna carga no se puede borrar.
- Una fila del archivo aparece como mucho una vez por carga.
- Tipo de línea, estado y rol solo admiten los valores de los enums de Python.
- Formato de la moneda, el país, la huella SHA-256 y el email; descuento no negativo; una carga revertida guarda cuándo se revirtió.

**Verificación**
- TDD: los 30 tests nuevos se escribieron antes que los modelos y fallaban.
- Las migraciones crean las seis tablas desde cero y las eliminan por completo al deshacerse.
- Un test compara modelos y migraciones; `alembic check` lo confirma desde la terminal.
- Importes de 4 decimales y fechas en UTC se guardan y se leen sin cambios.
- El perfil de Online Retail guardado como JSON se recupera idéntico.
- La migración se aplicó a la base de datos de trabajo con `alembic upgrade head`; sus 13 restricciones `CHECK` tienen los nombres previstos.
- Suite completa: 231 tests en verde.

**Problemas encontrados**
- Alembic copió la comprobación del email (`LIKE '%_@_%'`) con los `%` duplicados. Se sustituyó por `position('@' in email) > 1`, equivalente y sin caracteres que escapar.
- Un test propio usaba `'superadmin'` como rol no válido, pero es más largo que la columna (`varchar(7)`), así que PostgreSQL lo rechazaba por la longitud antes de comprobar la regla. Se cambió por un valor corto.

**Documentación:** `DATA_MODEL.md` (nuevo), `DECISIONS.md` (T5) y el README (migraciones en la puesta en marcha y estructura).

### 6 · 16/12/2026 · Etapa 2, tarea 2.1: PostgreSQL en Docker y conexión

**Commit:** pendiente. El trabajo de la entrada 5 quedó en el commit `217b372`, en la rama nueva `importador-multiorigen` (no se trabaja directamente sobre `master`).

**Objetivo.** Levantar PostgreSQL con Docker Compose, leer la configuración de `.env` y comprobar con un test que el backend se conecta.

**Decisiones previas.** El usuario aprobó las tres recomendaciones para las cuestiones de §16 que bloqueaban la Etapa 2:
- D14: sin login en el prototipo, pero con usuarios y permisos por empresa desde el principio.
- D15: archivos originales en una carpeta local por empresa y carga, hasta que la carga se revierta.
- D16: límites de 50 MB y 1.000.000 de filas por archivo.

También se registraron dos decisiones técnicas: T3 (PostgreSQL 18 en Docker con base de datos de tests aparte) y T4 (SQLAlchemy 2, psycopg 3 y pydantic-settings).

**Qué se hizo**
- `docker-compose.yml`: PostgreSQL 18, escuchando solo en `127.0.0.1`, con volumen persistente y comprobación de salud.
- `docker/postgres/init/01-create-test-db.sh`: crea `insightflow_test` al inicializar el volumen.
- `.env.example` en Git y `.env` local, con una contraseña aleatoria, fuera de Git.
- `.gitattributes`: los scripts `.sh` mantienen finales de línea LF, que necesita el contenedor Linux.
- `app/core/config.py`: configuración con pydantic-settings. La contraseña no aparece al imprimirla y la configuración rechaza que la base de datos de tests coincida con la de trabajo.
- `app/db/engine.py`: conexión con SQLAlchemy y psycopg 3; cada sesión trabaja en UTC.
- Nuevas dependencias fijadas: SQLAlchemy 2.1.10, psycopg 3.3.10 y pydantic-settings 2.16.4.
- Nueva marca de pytest `db` para las pruebas que necesitan la base de datos.

**Verificación**
- TDD: los 9 tests nuevos se escribieron primero y fallaban porque los módulos no existían.
- 6 tests de configuración: URL, escape de caracteres especiales en la contraseña, contraseña oculta, base de datos de tests distinta y contraseña obligatoria.
- 3 tests contra PostgreSQL real: usan la base de datos de tests, la sesión trabaja en UTC y el servidor es la versión 18.
- Con la base de datos parada, esos 3 tests fallan en unos 5 s con el mensaje «PostgreSQL no responde… Arráncalo con docker compose up -d». No se omiten en silencio.
- El log del contenedor confirma que el script de inicialización creó la base de datos de tests.
- Suite completa: 201 tests en verde.

**Problemas encontrados**
- Docker Desktop estaba cerrado y no estaba en la ruta de instalación habitual. Se arrancó desde la instalación por usuario.
- `pytest -m "not db"` sustituye al filtro por defecto (`not dataset`) y vuelve a ejecutar los tests lentos del Excel. El comando documentado para trabajar sin base de datos es `pytest -m "not db and not dataset"`.
- Desde PostgreSQL 18, el volumen de datos se monta en `/var/lib/postgresql` y no en `/var/lib/postgresql/data` como en versiones anteriores.

**Documentación:** `DECISIONS.md` (D14–D16, T3–T4) y el README (puesta en marcha de la base de datos y nuevos comandos de tests).

### 5 · 16/12/2026 · Etapa 1: el importador admite orígenes distintos de Online Retail

**Commit:** pendiente.

**Objetivo.** Resolver las nueve carencias detectadas al revisar si el código servía para otros datos y demostrarlo con un segundo origen, como pide §17.

**Qué se hizo**
- Decisiones de negocio D10–D13, tomadas por el usuario antes de programar:
  - D10: el importe canónico es siempre sin impuestos.
  - D11: el importe es después de descuentos.
  - D12: un estado desconocido da error.
  - D13: un identificador de línea repetido se descarta si es copia exacta y da error si los datos difieren.
- Decisiones técnicas: T1 (catálogo de países con `pycountry`) y T2 (perfiles en JSON).
- Motor ampliado, sin tocar la lógica específica de Online Retail:

| Carencia | Solución |
|---|---|
| Devoluciones exportadas en positivo | Las reglas pueden forzar el signo (`force_sign`) |
| Estados | Vocabulario canónico cerrado, traducción por perfil y `status_label` con el valor original |
| Impuestos y descuentos | Orden de cálculo fijo (`IMPORT_FORMAT.md` §1.4) y redondeo a 4 decimales |
| Formato del CSV | Separador, codificación y filas omitidas antes de la cabecera, configurables |
| Números | Separador de miles validado, símbolo de moneda, paréntesis y signo menos final |
| Países | Catálogo ISO común en inglés y español; las equivalencias del perfil tienen prioridad |
| Duplicados | Identificador de línea (D13) y clave de duplicado configurable |
| Fechas | Hora en otra columna, números de serie de Excel y fechas numéricas con formato |
| Perfiles | Archivos JSON validados al cargarlos; el script acepta un nombre o una ruta |

- Segundo origen: `profiles/tpv_tienda.json` y `sample-data/examples/tpv_tienda_cases.csv`, con 16 filas de casos. Es una tienda española ficticia: cp1252, `;`, fila de título, IVA incluido, estados, devoluciones en positivo y países en español.
- El perfil de Online Retail se generó como JSON a partir del objeto Python anterior, para garantizar que es idéntico.

**Verificación**
- Ciclo TDD en cada bloque: los tests se escribieron primero y se comprobó que fallaban antes de implementar.
- 192 tests rápidos y 11 de aceptación en verde.
- Online Retail da exactamente las mismas cifras que antes del cambio y tarda lo mismo.
- Importar el CSV del TPV con el perfil equivocado se detiene con el mensaje de codificación, en vez de leer caracteres mal interpretados.

**Problemas encontrados**
- Un test propio estaba mal planteado: el JSON «roto» no tenía zona horaria, así que fallaba antes de la comprobación que quería probar. Se corrigió el test; el código no tenía ese fallo.
- En Windows, pasar texto con tildes a Python por la entrada estándar lo corrompe (cp1252). Los scripts auxiliares se guardan como archivo UTF-8 antes de ejecutarlos.

**Documentación:** `IMPORT_FORMAT.md` pasa a la versión 1.1 (nuevas §1.4, §2.8–2.10 y §4; los ejemplos pasan a §5 y las decisiones a §6). También se actualizaron `DECISIONS.md`, el README (sección «Importar un archivo nuevo») y `sample-data/README.md`.

### 4 · 16/12/2026 · Revisión: ¿sirve el código para otros datos?

**Objetivo.** Responder con honestidad si el prototipo funciona con datos distintos de Online Retail.

**Conclusión**
- La arquitectura ya era genérica: un motor común y un perfil por origen.
- Pero solo se había probado con un origen, y tenía nueve carencias.
- Dos de ellas podían dar resultados incorrectos **sin avisar**: devoluciones con importe positivo y estados sin traducir.
- El resto fallaban de forma visible o solo generaban advertencias.

El usuario pidió resolverlas todas: es la entrada 5.

### 3 · 16/12/2026 · Etapa 1: prototipo de importación para Online Retail

**Commit:** `9ae2ef3` (hecho por el usuario e incluye todo lo anterior).

**Objetivo.** Primer hito de §17: convertir Online Retail al modelo canónico y generar un informe fiable de calidad de datos.

**Qué se hizo**
- Paquete `backend/app/services/imports/`:

| Módulo | Función |
|---|---|
| `parsing.py` | Interpretación de valores |
| `canonical.py` | Modelo canónico |
| `profile.py` | Perfil Pydantic |
| `classification.py` | Reglas de clasificación |
| `pipeline.py` | Pipeline completo |
| `report.py` | Informe legible |

- `scripts/run_import.py`: lanza la importación desde la terminal y muestra el informe.
- Tests escritos antes del código (TDD): 94 rápidos, incluidos los 16 casos de ejemplo, y 11 de aceptación sobre el Excel completo, marcados como `dataset`.

**Resultados sobre el archivo completo (541.909 filas)**
- 0 errores.
- Las cifras coinciden con la inspección, que se obtuvo de forma independiente:
  - envíos 2.110, comisiones 87, descuentos 77, ajustes 575 y `other` 97;
  - 5.268 posibles duplicados, 135.080 líneas sin cliente y 1.265 países sin código ISO;
  - importe neto total de 9.747.747,93, idéntico calculado con `Decimal` y con `float`.
- Cifras nuevas que no salen de la inspección: 527.795 ventas, 8.704 cancelaciones y 2.464 movimientos de inventario.

**Problemas encontrados**
- `zoneinfo` necesita el paquete `tzdata` en Windows. Ya lo traía Pandas, pero se declaró como dependencia explícita.

### 2 · 16/12/2026 · Etapa 0: contrato de importación (D1–D9)

**Qué se hizo**
- `docs/IMPORT_FORMAT.md` v1.0: modelo canónico, 9 tipos de línea, reglas generales, perfil de Online Retail y 16 ejemplos de entrada y salida.
- Nueve decisiones aprobadas por el usuario, registradas en `docs/DECISIONS.md`:
  - D1: qué entra en las ventas netas.
  - D2: ajustes de inventario.
  - D3: cancelaciones.
  - D4: duplicados.
  - D5: códigos de producto en mayúsculas.
  - D6: moneda y zona horaria.
  - D7: precisión numérica.
  - D8: códigos dudosos.
  - D9: documentos con varias horas.
- `sample-data/examples/online_retail_cases.csv`: los 16 casos, con datos inventados.

### 1 · 16/12/2026 · Etapa 0: entorno e inspección de Online Retail

**Qué se hizo**
- Entorno:
  - repositorio Git;
  - `backend/` con entorno virtual y dependencias fijadas (`requirements.txt` y `requirements-dev.txt`);
  - pytest y `.gitignore`.
- Descarga de Online Retail desde UCI en `backend/sample-data/raw/`, fuera de Git. SHA-256: `43465a06…676d`.
- `scripts/inspect_online_retail.py`: genera `docs/inspection/online_retail.md` (13 secciones y ningún identificador de cliente).

**Hallazgos principales del archivo**
- Hay tres tipos de documento: ventas, cancelaciones con prefijo `C` y ajustes con prefijo `A`.
- 33 códigos no son productos: envíos, comisiones, descuentos y ajustes manuales.
- El 24,93 % de las líneas no tienen cliente.
- Hay 5.268 filas idénticas y ninguna clave única de línea.
- Algunos precios tienen 3 decimales.
- La moneda no aparece en el archivo y las fechas no tienen zona horaria.

**Problemas encontrados**
- Durante la inspección, `sample-data/` se movió a `backend/`. Las reglas del `.gitignore` estaban ancladas a la raíz y dejaron de proteger la carpeta `raw/`. Se corrigieron con `**/` y se comprobó con `git check-ignore`.
- Una cifra sospechosa (113.452 descripciones con espacios sobrantes) se verificó aparte antes de darla por buena: era correcta.
