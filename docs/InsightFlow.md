# InsightFlow

**Documento de producto y referencia técnica**  
**Versión:** 0.1  
**Fecha:** 16 de diciembre de 2026  
**Estado:** definición inicial; las decisiones podrán revisarse a medida que avance el proyecto.

---

## 1. Qué es este documento

Este archivo recoge la visión, el alcance inicial y los criterios técnicos de **InsightFlow**, una aplicación de análisis de ventas y clientes que pueda utilizarse con datos de distintas empresas.

No es una orden para generar toda la aplicación de una sola vez. Es un documento vivo para trabajar por partes: entender los datos, definir el modelo, implementar una funcionalidad, probarla y decidir el siguiente paso.

La prioridad es construir una aplicación útil y técnicamente correcta, mientras se aprende y se documenta el proceso. No se debe añadir complejidad solo para utilizar tecnologías de moda.

## 2. Visión del producto

InsightFlow permitirá a una empresa importar sus datos de ventas, transformarlos a un formato interno común y consultar información útil sobre su actividad comercial.

La aplicación deberá poder trabajar con varias empresas independientes. Cada empresa tendrá sus propios datos, usuarios, configuraciones y plantillas de importación. Los análisis de una empresa nunca deberán mezclar información de otra.

El primer ámbito de aplicación será el de empresas que registren ventas mediante facturas, pedidos o líneas de venta: comercios, tiendas online y negocios con una operativa comercial similar. No se pretende afirmar que la primera versión sirva para cualquier sector o modelo de negocio.

### Problema que resuelve

Las empresas pueden utilizar programas de facturación, TPV o comercio electrónico diferentes. Por ello, sus exportaciones no siempre tienen las mismas columnas, nombres, formatos de fecha o convenciones para representar devoluciones e importes.

La aplicación debe evitar que cada empresa necesite una versión distinta del producto. Para ello, se utilizará un proceso de importación configurable que convierta los datos de origen a un **modelo de datos canónico**.

### Principio central

> Distintos archivos de origen, un mismo modelo interno de datos y los mismos criterios de análisis.

No se exigirá que todas las empresas exporten exactamente el mismo archivo. Se exigirá que los datos aportados contengan la información mínima necesaria para el análisis que se quiera realizar y que sus significados puedan identificarse correctamente.

## 3. Objetivos

1. Permitir crear y gestionar espacios de trabajo independientes para distintas empresas.
2. Importar datos de ventas desde archivos CSV y Excel (`.xlsx`).
3. Adaptar columnas y formatos de origen mediante un asistente de importación.
4. Guardar perfiles de importación reutilizables para cada empresa y origen de datos.
5. Validar los datos antes de incorporarlos y explicar los errores de forma comprensible.
6. Ofrecer indicadores comerciales y visualizaciones útiles.
7. Incorporar análisis de clientes mediante RFM y, posteriormente, segmentación con Machine Learning.
8. Mantener una arquitectura sencilla, documentada, comprobable y ampliable.
9. Utilizar el proyecto como práctica real de Python, ingeniería de datos, SQL, desarrollo de API, React y Machine Learning.

## 4. Fuera del alcance inicial

Para que el proyecto sea realista, la primera versión no intentará:

- Conectarse directamente a todos los ERP, TPV o plataformas de comercio electrónico del mercado.
- Ser una plataforma Big Data distribuida ni utilizar Hadoop, Spark o Kafka sin una necesidad demostrada.
- Generar previsiones empresariales complejas o prometer resultados comerciales. (Desde el 27/12/2026 hay una estimación simple de 3 meses, con su margen de error: D112.)
- Incluir un chatbot que responda preguntas sobre el negocio. (Sigue sin haberlo dentro de la aplicación; un asistente de IA de fuera puede consultar las cifras, solo lectura: D109.)
- Sustituir a un sistema de facturación, contabilidad o gestión empresarial.
- Gestionar pagos, inventario en tiempo real o campañas de marketing. (Sí hay existencias, como una foto que se sube en un archivo aparte: D102. Y listas de correos para otros programas, sin enviar campañas: D107.)
- Unificar automáticamente monedas diferentes mediante tipos de cambio externos.

Estas posibilidades podrán estudiarse en fases posteriores, pero no deben retrasar el MVP.

**Cambio del 27/12/2026, por decisión del usuario:** las existencias por archivo, la previsión de ventas y las consultas desde un asistente de IA ya no quedan fuera (`IMPROVEMENTS.md`, apartado F).

## 5. Usuarios y espacios de trabajo

### Tipos de usuario previstos

- **Propietario:** administra el espacio de trabajo, sus miembros y la configuración de la empresa.
- **Administrador:** puede importar datos, gestionar perfiles de importación y consultar los análisis.
- **Analista:** puede consultar los datos y los informes. La posibilidad de importar datos podrá configurarse.
- **Lector:** acceso de solo lectura a los paneles e informes.

En el prototipo local se podrá comenzar con un usuario administrador sencillo. No obstante, el modelo de datos debe contemplar desde el principio que los registros pertenecen a una empresa (`company_id`). La autenticación completa y los permisos detallados se incorporarán antes de considerar el producto apto para un uso real por varias empresas.

### Aislamiento entre empresas

- Cada empresa tendrá un identificador interno único.
- Los registros de negocio, importaciones y perfiles deberán estar asociados a una empresa.
- Todas las consultas del backend deberán respetar el contexto de la empresa activa.
- No se confiará en un `company_id` enviado por el frontend sin verificar que el usuario tiene acceso a esa empresa.
- Las pruebas deberán comprobar que una empresa no puede consultar ni modificar datos de otra.

El aislamiento multiempresa no es una mejora opcional: es una condición de diseño.

## 6. Importación de datos: el concepto más importante

### 6.1. Formatos iniciales

La primera versión admitirá:

- CSV.
- Excel `.xlsx`.

La importación deberá permitir seleccionar una hoja cuando el Excel contenga varias. Otros formatos podrán añadirse cuando exista una necesidad concreta.

### 6.2. Asistente de importación

El recorrido esperado será:

1. El usuario selecciona la empresa y carga un archivo.
2. La aplicación identifica el formato, muestra una vista previa y detecta las columnas disponibles.
3. El usuario indica qué columna corresponde a cada campo interno.
4. El usuario revisa las opciones de interpretación: formato de fecha, separador decimal, moneda, tratamiento de devoluciones e impuestos, entre otras.
5. La aplicación muestra una previsualización de los registros transformados y un resumen de advertencias y errores.
6. El usuario confirma la importación.
7. El backend transforma los datos, valida las reglas y registra el resultado de la carga.
8. El usuario puede guardar la configuración como un perfil reutilizable.

Nunca se deben importar datos silenciosamente cuando una columna importante sea ambigua. La aplicación debe pedir confirmación o detener la importación.

### 6.3. Perfiles de importación

Un perfil de importación guardará, como mínimo:

- Empresa a la que pertenece.
- Nombre descriptivo del perfil.
- Tipo de origen o sistema, si se conoce.
- Correspondencia entre columnas de origen y campos canónicos.
- Formato de fecha y convenciones numéricas.
- Moneda predeterminada, cuando corresponda.
- Reglas de interpretación de estados, cancelaciones y devoluciones.
- Fecha de creación y última modificación.

Por ejemplo, una empresa podría guardar un perfil llamado `Exportación mensual del TPV`. En la siguiente carga del mismo sistema, la aplicación intentará reutilizarlo. Si el proveedor cambia las columnas, el usuario podrá revisar y corregir el mapeo.

Los perfiles pertenecen a una empresa: no deben compartirse automáticamente entre empresas, aunque sus archivos parezcan iguales.

### 6.4. Campos del modelo canónico

El modelo inicial estará orientado a registros de ventas a nivel de línea. Una fila puede representar un producto o concepto dentro de un pedido o factura.

| Campo canónico | Necesidad | Descripción |
|---|---|---|
| `transaction_date` | Obligatorio | Fecha y hora de la operación. |
| `amount` | Obligatorio | Importe de la línea o importe calculable a partir de cantidad y precio. |
| `quantity` | Recomendado | Unidades vendidas; puede no estar disponible en ciertos archivos. |
| `unit_price` | Opcional si existe `amount` | Precio unitario. |
| `document_id` | Muy recomendado | Identificador de pedido, ticket o factura. Necesario para métricas fiables por pedido. |
| `customer_ref` | Opcional | Identificador de cliente en el sistema de origen. Necesario para RFM por cliente. |
| `product_ref` | Opcional | Identificador de producto en el sistema de origen. |
| `product_name` | Opcional | Nombre o descripción del producto. |
| `country` | Opcional | País o mercado asociado a la operación. |
| `currency` | Recomendado | Código de moneda, preferiblemente ISO 4217 (por ejemplo, EUR). |
| `status` | Opcional | Estado original de la operación o línea. |
| `discount_amount` | Opcional | Descuento aplicado, con una regla explícita sobre si es por unidad o por línea. |
| `tax_amount` | Opcional | Impuesto asociado, cuando el origen lo facilite. |

Después se añadieron más campos opcionales (coste, tienda, canal, vendedor, proveedor, marca, forma de pago, tipo de impuesto y correo del cliente): la lista vigente está en `IMPORT_FORMAT.md`.

Los nombres anteriores son nombres internos, no nombres que deban aparecer necesariamente en los archivos de las empresas.

**Regla de importación:** para construir un registro válido debe existir una fecha y un importe, o bien una cantidad y un precio unitario que permitan calcularlo. La disponibilidad de `document_id`, `customer_ref` y datos de producto determinará qué análisis pueden ofrecerse.

No se inventarán identificadores de cliente ni de pedido cuando no existan en origen. Si faltan, se desactivarán o limitarán las métricas que dependan de ellos y se explicará el motivo.

### 6.5. Reglas de interpretación

Los archivos de venta no siempre representan los importes de la misma manera. La aplicación deberá hacer explícitas las siguientes decisiones:

- Si el importe incluye impuestos o no.
- Si los descuentos ya están descontados del importe o deben aplicarse aparte.
- Cómo identifica el origen una cancelación, una devolución o un reembolso.
- Si una devolución aparece como cantidad negativa, importe negativo o estado específico.
- Qué zona horaria se aplica cuando el archivo no la especifica.
- Qué moneda corresponde a los importes.

No se deben sumar importes de monedas distintas como si fueran equivalentes. En la primera versión se podrá trabajar con una moneda por conjunto de análisis o mostrar los resultados separados por moneda. La conversión a una moneda común quedará para una fase posterior.

### 6.6. Validación y calidad

Antes de confirmar una carga se deberán detectar, como mínimo:

- Fechas vacías o imposibles de interpretar.
- Importes y cantidades que no sean numéricos.
- Filas vacías o incompletas.
- Monedas no reconocidas o ausentes cuando sean necesarias.
- Posibles duplicados.
- Estados desconocidos.
- Registros con valores negativos o devoluciones cuya interpretación no esté configurada.

El resultado de la validación distinguirá entre:

- **Error:** el registro no se puede importar de forma segura.
- **Advertencia:** el registro puede importarse, pero tiene alguna limitación o requiere atención.
- **Información:** resumen de lo que se ha detectado.

El usuario deberá ver cuántas filas se han leído, cuántas son válidas, cuántas tienen errores y cuántas se han descartado. Los errores deberán señalar la fila y el campo afectado siempre que sea posible.

### 6.7. Duplicados y nuevas importaciones

No se debe asumir que dos filas con los mismos valores son necesariamente duplicadas: una empresa puede realizar varias ventas legítimas idénticas.

La aplicación deberá utilizar, por orden de preferencia:

1. Un identificador único de línea proporcionado por el sistema de origen, si existe.
2. Una combinación configurable de campos que identifique la línea de forma fiable.
3. Una detección de posibles duplicados que solicite revisión, sin borrar datos automáticamente.

Cada carga tendrá un identificador, un resumen y un estado. Debe ser posible consultar el historial de importaciones y, con controles adecuados, revertir una carga completa sin afectar a otras.

## 7. Funcionalidades del producto

### 7.1. Panel general

Primera vista del negocio seleccionado, con indicadores como:

- Ventas netas según las reglas configuradas.
- Número de pedidos o documentos.
- Unidades vendidas, si existen cantidades.
- Importe medio por pedido, si existe un identificador de documento fiable.
- Evolución de ventas por día, semana o mes.
- Comparación con un periodo anterior, cuando los datos lo permitan.

Cada indicador debe mostrar su definición o permitir consultar cómo se calcula. No se mostrarán métricas como si fueran fiables cuando falten los campos necesarios.

### 7.2. Análisis de productos

- Productos con mayor importe de ventas.
- Productos con mayor volumen de unidades.
- Evolución temporal por producto.
- Comparación entre productos o categorías, si el archivo dispone de esos datos.

### 7.3. Análisis geográfico

- Ventas por país o región, cuando exista esa información.
- Evolución por mercado.
- Filtros por localización.

### 7.4. Análisis de clientes

- Clientes con mayor importe acumulado.
- Frecuencia de compra.
- Clientes nuevos y recurrentes, si existe información suficiente.
- Distribución de valor y actividad de clientes.

### 7.5. Segmentación RFM y Machine Learning

La primera implementación será un análisis RFM interpretable:

- **Recency (recencia):** tiempo desde la última compra.
- **Frequency (frecuencia):** número de pedidos o compras.
- **Monetary (valor monetario):** importe acumulado de compras.

Después se podrá aplicar K-Means para agrupar clientes a partir de esas variables. El modelo deberá incluir preparación de variables, tratamiento de escalas, elección razonada del número de grupos y evaluación de resultados.

Los grupos se describirán según sus características observadas. No se les asignarán nombres comerciales engañosos ni se presentarán como verdades absolutas. Se explicarán las limitaciones del conjunto de datos y se permitirá consultar las variables que justifican cada segmento.

Si los datos no incluyen identificadores de cliente fiables, la segmentación RFM no estará disponible. La aplicación deberá indicarlo claramente.

## 8. Arquitectura técnica propuesta

La arquitectura recomendada busca aprovechar la experiencia previa con React y, al mismo tiempo, utilizar Python en el núcleo de los procesos de datos y Machine Learning.

### Frontend

- React.
- Vite como herramienta de desarrollo y compilación.
- JavaScript inicialmente, o TypeScript si se decide aprovechar el proyecto para incorporarlo progresivamente.
- Componentes organizados por funcionalidad.
- Hojas de estilo separadas; estilos globales en `app.css`.
- Diseño responsive para escritorio y tablet, sin desplazamiento horizontal innecesario.

El frontend se ocupará de la experiencia de usuario, los formularios, las tablas, las visualizaciones y la comunicación con la API. No será responsable de calcular indicadores oficiales ni de ejecutar modelos de Machine Learning.

### Backend

- Python.
- FastAPI para exponer la API REST.
- Pydantic para validar los datos de entrada y salida.
- SQLAlchemy para el acceso a la base de datos.
- Alembic para las migraciones.
- Pandas y NumPy para los procesos de transformación y análisis.
- Scikit-learn para los modelos de Machine Learning.

El backend será responsable de validar las importaciones, transformar los archivos, aplicar las reglas de negocio, consultar la base de datos y ejecutar los análisis.

### Base de datos

- PostgreSQL.
- Modelo relacional con separación por empresa.
- Identificadores internos propios, sin depender de los identificadores de los sistemas de origen.
- Restricciones e índices para mantener la integridad y facilitar las consultas.

PostgreSQL es una elección deliberada: los datos de ventas tienen relaciones claras entre empresas, documentos, clientes, productos e importaciones. No se necesita una base de datos NoSQL para este MVP.

### Entorno de desarrollo

- Git y GitHub.
- Entorno virtual de Python.
- Variables de entorno para configuración y secretos.
- Docker Compose como opción para levantar PostgreSQL y simplificar la configuración local.
- Pruebas automatizadas para las transformaciones y reglas de negocio.

No se necesita separar el sistema en microservicios. Una aplicación organizada en módulos será más sencilla de desarrollar, probar y mantener.

## 9. Modelo de datos inicial orientativo

El modelo definitivo se diseñará después de estudiar los datos reales del primer conjunto de prueba. Como punto de partida se contemplan estas entidades:

- `companies`: empresas o espacios de trabajo.
- `users`: usuarios de la aplicación.
- `company_memberships`: relación entre usuarios, empresas y roles.
- `import_profiles`: plantillas de correspondencia y configuración.
- `import_batches`: historial y resultado de cada importación.
- `sales_lines`: datos de venta normalizados a nivel de línea.

Todos los registros de negocio e importación deberán estar asociados a una empresa. Las referencias externas, como el identificador de cliente o producto, se interpretarán dentro de esa empresa y su sistema de origen; nunca serán identificadores globales.

El esquema es orientativo. No se crearán tablas adicionales hasta que exista una necesidad funcional clara. También habrá que decidir si conviene separar documentos, clientes y productos en tablas propias cuando se conozcan los casos de uso y la calidad de los datos.

## 10. Primer conjunto de datos

Para comenzar se propone utilizar **Online Retail**, un conjunto de datos público de transacciones de comercio electrónico disponible en el repositorio UCI Machine Learning Repository.

Referencia: <https://archive.ics.uci.edu/dataset/352/online+retail>

Se utilizará como primera fuente de pruebas, no como formato obligatorio para las empresas futuras. Sus nombres de columnas y particularidades servirán para diseñar el primer perfil de importación.

Antes de desarrollar el importador, habrá que inspeccionar el archivo real, comprobar sus tipos, valores nulos, identificadores, cancelaciones, devoluciones y convenciones de importes. No se debe dar por supuesto que los datos están limpios.

Más adelante será conveniente incorporar uno o dos archivos de ejemplo con estructuras distintas para comprobar que el sistema de mapeo realmente funciona.

## 11. Plan de desarrollo por etapas

El trabajo se hará de forma incremental. Cada etapa deberá terminar con algo comprobable antes de pasar a la siguiente.

### Etapa 0 — Comprender los datos y cerrar el contrato

- Descargar e inspeccionar Online Retail.
- Documentar columnas, tipos, valores nulos y particularidades.
- Definir el modelo canónico mínimo.
- Acordar cómo se representan importes, cancelaciones y devoluciones.
- Crear ejemplos pequeños de entrada y salida esperada.

**Resultado:** especificación del formato interno y reglas de transformación.

### Etapa 1 — Prototipo de importación en Python

- Leer el archivo de prueba.
- Aplicar un mapeo explícito de columnas.
- Transformar los datos al modelo canónico.
- Validar filas y generar un informe de errores.
- Crear pruebas con ejemplos válidos e inválidos.

**Resultado:** proceso de importación reproducible, todavía sin interfaz web.

### Etapa 2 — Persistencia y multiempresa

- Crear la base de datos PostgreSQL.
- Diseñar las primeras tablas y migraciones.
- Crear empresas y asociar las importaciones y ventas.
- Guardar perfiles y lotes de importación.
- Probar el aislamiento de datos entre empresas.

**Resultado:** datos normalizados almacenados de forma persistente y separados por empresa.

### Etapa 3 — API de importación y consulta

- Crear endpoints para empresas, perfiles e importaciones.
- Implementar carga y previsualización de archivos.
- Devolver errores y advertencias de validación.
- Exponer consultas para los indicadores principales.

**Resultado:** backend funcional y documentado mediante OpenAPI de FastAPI.

### Etapa 4 — Dashboard con React

- Crear selección de empresa.
- Implementar el asistente de importación.
- Construir el panel general.
- Añadir filtros y gráficos.
- Mostrar información sobre la calidad y procedencia de los datos.

**Resultado:** primera aplicación utilizable de principio a fin.

### Etapa 5 — Análisis RFM y Machine Learning

- Implementar el cálculo RFM.
- Añadir comprobaciones de calidad de los identificadores de cliente.
- Probar K-Means con variables preparadas y escaladas.
- Evaluar y describir los segmentos.
- Mostrar los resultados en el dashboard.

**Resultado:** módulo de segmentación de clientes explicable y reproducible.

### Etapa 6 — Endurecimiento y demostración

- Añadir pruebas de integración.
- Revisar errores, rendimiento y experiencia de usuario.
- Mejorar la gestión de permisos y la autenticación.
- Documentar la arquitectura, el modelo de datos y las decisiones técnicas.
- Preparar datos de demostración y capturas.
- Publicar una demo sin información privada.

**Resultado:** proyecto presentable en GitHub y portfolio.

## 12. Criterios de calidad

Una funcionalidad no se considerará terminada únicamente porque se vea bien en pantalla.

- Las reglas de negocio deben estar en el backend, no duplicadas en el frontend.
- Las transformaciones importantes deben tener pruebas.
- Los errores de importación deben poder entenderse y reproducirse.
- Los análisis deben utilizar definiciones consistentes de ventas, pedidos, devoluciones y clientes.
- Los resultados deben poder rastrearse hasta una importación concreta.
- Las consultas deben respetar siempre el aislamiento entre empresas.
- No se deben incluir contraseñas, tokens, archivos privados ni datos personales reales en Git.
- El README debe explicar cómo instalar, ejecutar y probar el proyecto.
- Las decisiones relevantes deben quedar documentadas.

## 13. Privacidad y uso de datos

El primer desarrollo utilizará datos públicos o sintéticos. No se introducirán datos reales de clientes o empresas sin autorización expresa y una revisión adecuada de las obligaciones aplicables.

Los identificadores de clientes pueden ser datos personales o permitir identificar a una persona cuando se combinan con otra información. Para una demo pública se deberán utilizar datos públicos, ficticios o debidamente anonimizados. La aplicación no debe mostrar información personal innecesaria.

Antes de un uso real habrá que revisar autenticación, permisos, transporte seguro, almacenamiento de archivos, copias de seguridad, eliminación de datos y obligaciones de protección de datos. Este proyecto educativo no debe presentarse como una solución que ya garantiza el cumplimiento normativo.

## 14. Estructura inicial del repositorio

La estructura exacta se decidirá cuando comience la implementación. Como orientación:

```text
retail-intelligence/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── features/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── app.css
│   │   └── main.jsx
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   │       ├── imports/
│   │       ├── analytics/
│   │       └── machine_learning/
│   ├── tests/
│   └── requirements.txt
├── docs/
│   ├── DATA_MODEL.md
│   ├── IMPORT_FORMAT.md
│   └── DECISIONS.md
├── sample-data/
│   └── README.md
├── .env.example
├── .gitignore
└── README.md
```

Los archivos de datos cargados por usuarios, los entornos virtuales, las credenciales y los archivos `.env` reales deberán quedar fuera del control de versiones.

## 15. Cómo trabajar en el proyecto con Claude

Este documento debe servir como contexto compartido y referencia de decisiones, no como petición para que Claude genere toda la aplicación de golpe.

La forma de trabajo recomendada es:

1. **Explorar antes de modificar.** Cuando exista código, revisar primero la estructura del repositorio y entender qué está implementado.
2. **Trabajar por unidades pequeñas.** Elegir una tarea concreta, definir qué debe ocurrir y limitar los archivos afectados.
3. **Explicar las decisiones.** Antes de introducir una biblioteca, patrón o abstracción relevante, explicar qué problema resuelve y qué alternativa sencilla existe.
4. **No inventar requisitos.** Si una regla de negocio afecta a los resultados y no está definida, señalar la duda en lugar de elegir silenciosamente.
5. **Probar lo importante.** Añadir o ejecutar pruebas para importaciones, cálculos, permisos y aislamiento de empresas.
6. **Actualizar la documentación.** Si cambia el modelo canónico, una regla de negocio o la arquitectura, actualizar los documentos correspondientes.
7. **Evitar datos ficticios en la aplicación final.** Los datos de demostración deben estar claramente identificados como tales.
8. **Priorizar comprensión y mantenimiento.** El código debe ser legible y explicable por quien desarrolla el proyecto; no se busca maximizar la cantidad de código generado.

Al empezar cada nueva tarea conviene acordar: objetivo, comportamiento esperado, criterios de aceptación y pruebas. Después se implementa solo esa parte y se revisa el resultado antes de continuar.

## 16. Decisiones pendientes

Estas decisiones se resolverán cuando se inspeccionen los datos y se concrete el primer prototipo:

- Si el primer importador trabajará solo con CSV o también con Excel desde el inicio.
- Cómo se representarán exactamente los documentos de venta y sus líneas.
- Qué reglas concretas se aplicarán a cancelaciones, devoluciones, descuentos e impuestos en cada perfil.
- Cómo se detectarán duplicados cuando el origen no proporcione un identificador único de línea.
- Si el primer prototipo tendrá autenticación o se ejecutará localmente con un usuario de desarrollo.
- Cómo se almacenarán temporalmente los archivos originales y cuánto tiempo se conservarán.
- Qué límites de tamaño y número de filas tendrán las primeras importaciones.
- Qué otros sectores, además del comercio y el comercio electrónico, se quieren cubrir.

No es necesario resolver todas estas cuestiones antes de comenzar. Sí es necesario resolver cada una antes de implementar la funcionalidad que dependa de ella.

---

## 17. Definición del primer hito

El primer hito no es construir el dashboard ni entrenar un modelo de Machine Learning.

**El primer hito consiste en poder tomar el conjunto de datos Online Retail, inspeccionarlo, transformarlo a un modelo canónico documentado y generar un informe fiable de calidad de datos.**

Cuando eso funcione y existan pruebas, se podrá diseñar el importador configurable para que otro archivo —con columnas distintas— pueda convertirse al mismo modelo sin modificar el código de análisis.

Ese será el primer indicio real de que InsightFlow puede trabajar con datos de distintas empresas y no es simplemente un dashboard conectado a un único CSV.
