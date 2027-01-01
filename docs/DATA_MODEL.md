# Modelo de datos

**Versión:** 1.21 (migraciones `56d59407db06`, `66bb2b4083cc`, `18145a0c3b9f`, `ea558ac4ec6e`, `9b85c6e0aafc`, `c62714b8d6fa`, `3bfd708e7bd1`, `e2b898c81976`, `0af1b685c72e`, `615319379bb8`, `4de2bbca2c71`, `174259237041`, `c526ddfa23c4`, `31c5d39ad299`, `8b90f164643d`, `4f7a1c2e9d53`, `6a1f0c3b7d24`, `b2d94e7a5f18`, `e83c51d0f6ba`, `9c2e7b41d8a5`, `d7b3e9f1a642` y `e4c8a2f7b913`, tareas 2.2 a 2.7, 3.4, 3.6, E2, E4, E5, E7, E9, E11, el login de la Etapa 6 los importes del resumen por moneda, T37, las invitaciones, D44, el ajuste de los analistas, D47, la categoría y la región, D55 y D56, y restablecer la contraseña, borrar empresas y archivar perfiles, D60, D61 y D63, los resultados guardados, D68, los códigos unidos, D118, y las claves de asistente, D109). Desde `615319379bb8`, la propia base de datos trabaja en UTC (`ALTER DATABASE … SET TimeZone`), además de pedirlo cada conexión
**Fecha:** 22 de diciembre de 2026

Describe las tablas de PostgreSQL y las reglas que garantiza la propia base de datos. El significado de cada campo de una línea de venta está en `docs/IMPORT_FORMAT.md` §1; aquí solo se indica cómo se guarda.

- Modelos: `backend/app/models/`
- Migraciones: `backend/migrations/versions/`
- Tests: `backend/tests/db/`

---

## 1. Tablas

```text
companies ─┬─< company_memberships >── users ─┬─< user_sessions
           │                              ├── password_resets
           │                              ├── two_factor
           │                              ├─< recovery_codes
           │                              └─< login_challenges
           ├─< invitations
           ├─< analysis_results
           ├─< merged_codes, dismissed_matches
           ├─< import_profiles
           │        │ (opcional)
           └─< import_batches ─┬─< sales_lines ··> sales_buckets, sales_documents, search_entries
                               └─< import_issues
```

(`··>`: la base de datos mantiene esas dos tablas a partir de las líneas; ver `sales_buckets`.)

Todas las tablas de negocio llevan `company_id`. Son las seis de `InsightFlow.md` §9, más `import_issues`, que añade la tarea 2.4 para que los errores y advertencias de cada carga se puedan consultar después (§6.6).

### `companies`: empresas o espacios de trabajo

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | UUID v7 generado por PostgreSQL |
| `name` | `text` | No | No puede estar en blanco |
| `timezone` | `text` | No | Zona horaria IANA en la que se agrupan los indicadores por día, semana y mes (D24). Por defecto `Europe/Madrid`. La valida la API con `ZoneInfo`: PostgreSQL no puede comprobar un nombre de zona en un `CHECK` |
| `analysts_can_import` | `boolean` | No | Si los analistas pueden importar con los perfiles que ya hay (D47, D48). Por defecto `false`. Solo lo cambia el propietario (D49) |
| `delete_after` | `timestamptz` | Sí | Con valor, la empresa está cerrada y se borrará a partir de esa fecha (D61). Al recuperarla, vuelve a quedar vacío |
| `trial_ends_at` | `timestamptz` | Sí | Cuándo pasa a solo consulta (D94). La hereda de la cuenta que la crea. Vacío, no caduca |
| `week_start` | `smallint` | No | Día en que empieza la semana (D114): 0 = lunes, hasta 6 = domingo |
| `year_start_month` | `smallint` | No | Mes en que empieza el año (D114), de 1 a 12 |
| `is_example` | `boolean` | No | Empresa de ejemplo, con ventas inventadas (D92): no se importa en ella y su propietario la borra al momento. `false` por defecto |
| `created_at` | `timestamptz` | No | |

### `users`: usuarios de la aplicación

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | |
| `email` | `text` | No | Único. Se guarda en minúsculas y sin espacios; la base de datos rechaza otra forma |
| `display_name` | `text` | No | |
| `created_at` | `timestamptz` | No | |
| `password_hash` | `text` | Sí | Hash Argon2id (T33), nunca la contraseña. Vacío: la cuenta no puede entrar hasta que se le dé una |
| `failed_logins` | `integer` | No | Intentos fallidos seguidos; vuelve a 0 al entrar o al empezar la espera. Por defecto 0 |
| `locked_until` | `timestamptz` | Sí | Tras 5 fallos seguidos, la cuenta no admite intentos hasta esta hora: 15 minutos (D33) |
| `trial_ends_at` | `timestamptz` | Sí | Fin de la prueba de una cuenta creada desde la web (D94), o con una invitación a una empresa en prueba. Vacío, no caduca |
| `language` | `text` | Sí | `es`, `en` o `fr` (D119): el de sus pantallas, sus descargas y sus correos. Vacío hasta que entra o lo elige |

Las cuentas se crean con `backend/scripts/users.py`, con una invitación (D44) o, si el registro está abierto, desde la web (D94).

### `signups`: cuentas pedidas y sin confirmar (D94)

Al confirmarla se crea el usuario y se borra la fila. El trabajador borra las caducadas. No es de ninguna empresa, y el rol `insightflow_app` no tiene ningún permiso sobre ella.

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `email` | `text` | No | Clave primaria: pedirla otra vez sustituye la anterior. En minúsculas y sin espacios (`CHECK`) |
| `display_name` | `text` | No | |
| `password_hash` | `text` | No | Hash Argon2id de la contraseña elegida. Vacío, como el nombre, si el correo ya tenía cuenta: la fila solo evita enviarle más de un mensaje cada 2 minutos |
| `token_hash` | `text` | No | Único. SHA-256 del enlace (`CHECK`) |
| `created_at` | `timestamptz` | No | Entre dos peticiones pasan al menos 2 minutos |
| `expires_at` | `timestamptz` | No | 3 días después |

### `user_sessions`: sesiones iniciadas (D33, T33)

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | |
| `user_id` | `uuid` | No | Borrar el usuario borra sus sesiones (`ON DELETE CASCADE`) |
| `token_hash` | `text` | No | Único. SHA-256 en hexadecimal del token de la cookie: 64 caracteres (`CHECK`). El token no se guarda |
| `created_at` | `timestamptz` | No | |
| `last_seen_at` | `timestamptz` | No | Última actividad, escrita como mucho una vez por minuto. Sin uso durante 8 horas, la sesión caduca |
| `expires_at` | `timestamptz` | No | Inicio más 7 días: la sesión caduca aunque se use |

Ni `users` ni `user_sessions` pertenecen a una empresa: no llevan seguridad a nivel de fila. El login ocurre antes de entrar en ninguna empresa. Una sesión caducada se borra cuando alguien intenta usarla; las que nadie vuelve a usar las borra el trabajador, como mucho una vez por hora.

### `password_resets`: enlaces para elegir otra contraseña (D60)

Como mucho uno por usuario: pedir otro lo sustituye. Usarlo, o cambiar la contraseña de otra forma, lo borra; el trabajador borra los caducados.

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `user_id` | `uuid` | No | Clave primaria. Borrar el usuario lo borra |
| `token_hash` | `text` | No | SHA-256 del token del enlace, único. El token no se guarda |
| `created_at` | `timestamptz` | No | Para no enviar dos correos en menos de 2 minutos |
| `expires_at` | `timestamptz` | No | Una hora después |

No es de ninguna empresa, y el rol `insightflow_app` no tiene ningún permiso sobre ella.

### `two_factor`, `recovery_codes` y `login_challenges`: verificación en dos pasos (D95, T54)

`two_factor`, como mucho una por usuario. Sin `enabled_at` está a medio activar, no cambia nada al entrar, y el trabajador la borra a los 30 minutos.

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `user_id` | `uuid` | No | Clave primaria. Borrar el usuario la borra |
| `secret` | `text` | No | El secreto de la aplicación del móvil, cifrado con `TWO_FACTOR_KEY` |
| `created_at` | `timestamptz` | No | Cuándo se empezó a activar |
| `enabled_at` | `timestamptz` | Sí | Desde cuándo está activada |
| `last_step` | `bigint` | Sí | Tramo de 30 segundos del último código usado: ni ese ni los anteriores valen otra vez |
| `failed_codes` | `integer` | No | Códigos equivocados seguidos. Por defecto 0 |
| `locked_until` | `timestamptz` | Sí | Tras 5, no se admiten códigos hasta esta hora: 15 minutos |

`recovery_codes`: los códigos de recuperación sin usar; usarlo lo borra. Su clave primaria son `user_id` y `code_hash`, el SHA-256 del código (`CHECK`).

`login_challenges`: quien ha acertado la contraseña y aún no ha dado el código. Usarlo, cambiar la contraseña o desactivar la verificación lo borra; el trabajador borra los caducados.

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `token_hash` | `text` | No | Clave primaria. SHA-256 del token que recibe el navegador |
| `user_id` | `uuid` | No | Borrar el usuario lo borra |
| `invitation_id` | `uuid` | Sí | La invitación que se acepta al terminar. Revocarla borra la fila |
| `created_at` | `timestamptz` | No | |
| `expires_at` | `timestamptz` | No | 5 minutos después |

Ninguna es de una empresa, y el rol `insightflow_app` no tiene ningún permiso sobre ellas.

### `company_memberships`: quién accede a qué empresa

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `company_id` | `uuid` | No | Clave primaria compuesta con `user_id` |
| `user_id` | `uuid` | No | Un usuario tiene un solo rol por empresa |
| `role` | `varchar` | No | `owner`, `admin`, `analyst` o `reader` (`InsightFlow.md` §5) |
| `created_at` | `timestamptz` | No | |

Solo el propietario los gestiona, y una empresa nunca se queda sin propietario (D45, D46). Lo comprueba `app/services/members.py`, no la base de datos: cada cambio bloquea antes la fila de la empresa.

### `invitations`: invitaciones pendientes (D44)

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | |
| `company_id` | `uuid` | No | Borrar la empresa borra sus invitaciones |
| `email` | `text` | No | Normalizado, como en `users` (`CHECK`). Una invitación por persona y empresa (único con `company_id`): invitar otra vez la sustituye |
| `role` | `varchar` | No | El rol con el que entrará |
| `invited_by` | `uuid` | Sí | Quién invitó. Si se borra su cuenta, queda vacío (`ON DELETE SET NULL`) |
| `token_hash` | `text` | No | Único. SHA-256 del token del enlace: 64 caracteres (`CHECK`). El enlace no se guarda |
| `created_at` | `timestamptz` | No | |
| `expires_at` | `timestamptz` | No | Creación más 7 días. Caducada, el enlace ya no vale, pero el propietario la sigue viendo para volver a invitar o revocarla |

Al aceptarla, la invitación se borra. Lleva seguridad a nivel de fila, como las demás tablas con datos de una empresa; aceptarla ocurre sin sesión y sin entrar en ninguna empresa, como el login, y busca siempre por el token.

### `import_profiles`: perfiles de importación de cada empresa

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | |
| `company_id` | `uuid` | No | |
| `name` | `text` | No | Único dentro de la empresa; dos empresas pueden repetirlo |
| `definition` | `jsonb` | No | El perfil completo, con el mismo formato que los JSON de `profiles/` (T2) |
| `created_at`, `updated_at` | `timestamptz` | No | |
| `archived_at` | `timestamptz` | Sí | Con valor, el perfil está archivado y no se ofrece al importar (D63) |

### `import_batches`: cargas

Una fila por archivo importado.

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | |
| `company_id` | `uuid` | No | |
| `profile_id` | `uuid` | Sí | Perfil guardado que se usó. Nulo si fue un perfil incluido en el código |
| `profile_snapshot` | `jsonb` | No | Copia exacta del perfil en el momento de importar |
| `source_filename` | `text` | No | Nombre original del archivo |
| `source_sha256` | `text` | No | Huella del archivo: 64 caracteres hexadecimales en minúsculas (D4, D15) |
| `source_size_bytes` | `bigint` | No | |
| `status` | `varchar` | No | Ciclo de vida de la carga: ver «Estados de una carga», debajo |
| `summary` | `jsonb` | Sí | Resumen de la importación: filas leídas, importadas, con error…, y los importes por moneda y tipo de línea (`amount_by_currency`, T37). Vacío hasta que se procesa; obligatorio en `pending_review`, `confirmed` y `reverted` |
| `attempts` | `integer` | No | Veces que un trabajador ha empezado a procesarla. 0 al encolarla |
| `processing_started_at` | `timestamptz` | Sí | Cuándo empezó el último intento. Obligatorio en `processing` |
| `heartbeat_at` | `timestamptz` | Sí | Último latido del trabajador que la procesa (tarea E5). Obligatorio en `processing` |
| `failure_reason` | `text` | Sí | Por qué falló. Obligatorio en `failed`; se conserva si después se descarta |
| `failure_i18n` | `jsonb` | Sí | El mismo motivo como texto español y datos, para decirlo en el idioma de quien lo lee (D119). Vacío en las cargas anteriores: se leen en español |
| `created_by` | `uuid` | Sí | Usuario que la hizo; queda nulo si se borra el usuario |
| `created_at` | `timestamptz` | No | |
| `confirmed_at` | `timestamptz` | Sí | Obligatorio si y solo si está `confirmed` o `reverted` (una revertida estuvo confirmada) |
| `discarded_at` | `timestamptz` | Sí | Obligatorio si y solo si `status = 'discarded'` |
| `reverted_at` | `timestamptz` | Sí | Obligatorio si y solo si `status = 'reverted'` |
| `purged_at` | `timestamptz` | Sí | Cuándo terminó el trabajador de borrar las líneas y el archivo de una carga revertida o descartada (tarea E4). Solo en esos dos estados; vacío mientras quede algo por borrar |

**Estados de una carga** (T9, D20, D23):

| Estado | Qué significa | Líneas | Archivo original | Cuenta en los análisis |
|---|---|---|---|---|
| `queued` | Archivo guardado, esperando a un trabajador | No | Sí | No |
| `processing` | Un trabajador la está importando | No | Sí | No |
| `pending_review` | Importada; el usuario revisa el informe | Sí | Sí | **No** |
| `confirmed` | El usuario la dio por buena | Sí | Sí | **Sí** |
| `failed` | No se pudo importar; `failure_reason` dice por qué | No | Sí | No |
| `discarded` | El usuario no la quiso (desde `queued`, `pending_review` o `failed`) | No | No | No |
| `reverted` | Estuvo confirmada y se deshizo | No | No | No |

Las cargas creadas antes de la migración `ea558ac4ec6e` estaban en `completed`: pasan a `confirmed`, con `confirmed_at` igual a su fecha de creación, porque ya contaban en los datos.

`uploaded_with_key` es el nombre de la clave con la que la subió un programa (D93); vacío si la subió una persona.

### `api_keys`: claves para subir archivos desde otro programa (D93)

Nombre, SHA-256 de la clave (`token_hash`, único), perfil, quién la creó, último uso y revocación. La clave en sí no se guarda. El perfil es de la misma empresa (clave foránea compuesta); al borrarlo, o al borrar la empresa, se van sus claves. Si se borra la cuenta que la creó, `created_by` queda vacío y la clave deja de valer. Tiene la política `company_isolation`.

### `assistant_keys`: claves para preguntar desde un asistente de IA (D109)

Nombre, SHA-256 de la clave (`token_hash`, único), si incluye a los clientes (`include_customers`, falso de serie y sin cambios después), quién la creó, último uso y revocación. Es otra tabla, y no un tipo de `api_keys`, para que ninguna consulta pueda aceptar una por la otra. Al borrar la empresa se van sus claves; si se borra la cuenta que la creó, `created_by` queda vacío y la clave deja de valer. Tiene la política `company_isolation`.

### `sales_lines`: líneas de venta en el modelo canónico

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `bigint` | No | Entero autoincremental, no UUID: puede haber millones de líneas y nunca se exponen una a una |
| `company_id` | `uuid` | No | Siempre la misma empresa que su carga (§2) |
| `import_batch_id` | `uuid` | No | |
| `source_row_number` | `integer` | No | ≥ 1. Única dentro de la carga junto con `row_part` |
| `row_part` | `smallint` | No | 0: la fila del archivo; 1 a 3: un importe de su pedido (descuento, envío, reembolso; D97) |
| `transaction_date` | `timestamptz` | No | En UTC |
| `line_type` | `varchar` | No | Valores de `IMPORT_FORMAT.md` §1.2 |
| `amount` | `numeric(18,4)` | No | Sin impuestos y después de descuentos (D10, D11) |
| `unit_price`, `discount_amount`, `tax_amount` | `numeric(18,4)` | Sí | `discount_amount` ≥ 0 |
| `cost_amount` | `numeric(18,4)` | Sí | Coste de toda la línea, sin impuestos y con su signo (D79). Nulo en las líneas importadas antes de que existiera |
| `tax_rate` | `numeric(7,4)` | Sí | Tipo de impuesto en porcentaje, de 0 a 100, según el archivo o el perfil; nunca deducido (D101). Nulo en las líneas importadas antes de que existiera |
| `quantity` | `numeric(14,3)` | Sí | |
| `currency` | `text` | No | Tres letras mayúsculas (ISO 4217) |
| `country_code` | `text` | Sí | Dos letras mayúsculas (ISO 3166-1) |
| `status` | `varchar` | Sí | Valores de `IMPORT_FORMAT.md` §1.1 |
| `external_line_id`, `document_id`, `customer_ref`, `product_ref`, `product_name`, `product_category`, `country_label`, `region`, `store`, `channel`, `seller`, `supplier`, `brand`, `payment_method`, `discount_reason`, `product_model`, `product_size`, `product_color`, `status_label` | `text` | Sí | Tal como se describen en `IMPORT_FORMAT.md` §1.1 |
| `customer_name` | `text` | Sí | Nombre del cliente (D142). Dato personal, con las mismas reglas que el correo |
| `customer_email` | `text` | Sí | Correo del cliente, en minúsculas (D107). Dato personal: no está en `search_entries` ni en las incidencias, y se borra con su carga |

### `sales_buckets` y `sales_documents`: totales precalculados (tarea E2)

Los indicadores no recorren las líneas, que pueden ser millones: leen estas dos tablas.
- **`sales_buckets`:** por carga, moneda y tramo de 15 minutos UTC (`bucket_start`), el número de líneas, las ventas netas (D1) y cuántas líneas las forman, las unidades netas (D24), las ventas sin documento, las líneas sin cantidad y la primera fecha. De las líneas de las ventas netas que traen su coste (D79), cuánto suman (`costed_net_amount`), cuánto cuestan (`cost_amount`) y cuántas son (`costed_line_count`). Clave: `(import_batch_id, currency, bucket_start)`.
- **`sales_documents`:** documentos distintos con alguna venta, por carga, moneda y tramo. Sirve para contar pedidos sin contar dos veces un documento.

**Por qué tramos de 15 minutos en UTC.** Todas las zonas horarias actuales tienen un desfase múltiplo de 15 minutos, así que un día local de cualquier empresa es una suma exacta de tramos. Cambiar la zona horaria de la empresa no obliga a recalcular nada. Las fechas en que una zona tenía otro desfase (antes de 1901 en Madrid, por ejemplo) se rechazan con un mensaje.

**Quién las mantiene:** disparadores de PostgreSQL, por sentencia, no por fila:
- al insertar líneas, también con `COPY`, se suman a los tramos y se apuntan sus documentos;
- al borrar líneas, desaparecen los totales de sus cargas: las líneas de una carga solo se borran enteras (revertir, descartar);
- las líneas no se modifican: un `UPDATE` da error, porque dejaría los totales desfasados.

Así es imposible olvidarse de actualizarlos desde el código. Cuesta unos 2 s por cada 541.909 líneas insertadas. Las listas de tipos de línea que usan los disparadores copian las de `indicators.py`; un test comprueba que coinciden.

### `search_entries`: lo que se busca (D87)

Por carga: cada cliente, cada producto con cada uno de sus nombres (con cuántas líneas lo llevan y la última, para elegir el que se enseña, D35) y cada número de pedido. La clave es la carga, el tipo (`customer`, `product` u `order`), el código, el resumen md5 del nombre y la moneda. La mantienen disparadores por sentencia al insertar y borrar líneas, como los totales. Con Online Retail son unas 28.000 filas (9 MB) y una búsqueda tarda unos 25 ms, frente a unos 180 ms recorriendo las líneas.

### `analysis_results`: resultados guardados de los análisis (D68)

La respuesta de cada análisis ya calculado, para no repetirlo. Es una caché: vaciarla no pierde nada.
- **Clave:** la empresa y lo que se pidió (ruta y parámetros).
- **Huella:** las cargas confirmadas, la zona horaria y el código que lo calcula. Si no coincide con la actual, el resultado no se usa.
- **Limpieza:** se borran los de la empresa al confirmar o revertir una carga y al cambiar la zona horaria; como mucho quedan 500 por empresa. Las copias de seguridad no los incluyen.

### `sales_targets`: objetivos de ventas (D89, D122)

Una fila por empresa, de quién es, mes y moneda: `scope` (`company`, `store` o `seller`), `place_key` (la clave de la tienda o el vendedor; vacía en los de la empresa, `CHECK`), `month` (el primer día del mes), `currency` (tres letras) y `amount` (`numeric(18,2)`, mayor que 0). Clave primaria: (`company_id`, `scope`, `place_key`, `month`, `currency`). Un mes sin fila no tiene objetivo. Las ventas con las que se compara no se guardan: las de la empresa salen de `sales_buckets`; las de una tienda o un vendedor, de las líneas.

### `report_subscriptions`: quién recibe el informe por correo (D90)

Una fila por miembro y empresa: `company_id` y `user_id` (clave primaria y ajena a `company_memberships`, así que se borra al salir de la empresa), `frequency` (`weekly` o `monthly`), `token` (único; solo sirve para dejar de recibirlo, y va entero porque hace falta en cada correo) y `sent_through` (último día del último periodo enviado, para no repetirlo).

### `saved_views`: vistas guardadas (D103)

`id`, empresa, persona, `name` (1 a 60 caracteres, `CHECK`), `screen` (una de la lista, `CHECK`), `params` (JSON con los filtros que admite la pantalla, comprobados al guardar) y `shared`. Depende de la pertenencia (`company_id`, `user_id`) con `ON DELETE CASCADE`: al salir de la empresa se borran. Un informe a medida (D99) es una fila con `screen` = `report`; sus columnas y agrupaciones van en `params`.

### `report_downloads`: descargas programadas (D113)

Informe (`view_id`, de `saved_views`), persona, empresa, `frequency` (semanal o mensual), `token` para dejar de recibirlo y `sent_through` (último día ya enviado). La clave es informe y persona. Se borra con el informe y con la pertenencia (`ON DELETE CASCADE`).

### `chart_notes`: notas en los gráficos (D104)

`id`, empresa, `author_id` (`ON DELETE SET NULL`), `date_from` y `date_to` (días en la zona de la empresa; `CHECK` de orden), `text` (1 a 150 caracteres) y fecha de creación. No intervienen en ningún cálculo.

### `activity_log`: registro de actividad (D116)

`id`, empresa, `user_id` (`ON DELETE SET NULL`), `action` (`tipo.lo_que_pasó`), `target`, `detail` y fecha. El rol de la aplicación solo puede añadir y leer (sin `UPDATE`, `DELETE` ni `TRUNCATE`). El trabajador borra lo de más de 12 meses.

### `stock_snapshots` y `stock_items`: existencias (D102)

`stock_snapshots` es una foto confirmada: fecha (`snapshot_date`), nombre del archivo, moneda de su coste, cómo se leyó (`reading`, para proponerlo la próxima vez) y quién la subió (`created_by`, que queda vacío si borra su cuenta). `stock_items` tiene un producto por foto y tienda (clave `snapshot_id`, `store_key`, `product_ref`), con la cantidad (puede ser negativa) y el coste por unidad. Se borran con su foto (`company_id`, `snapshot_id`) y con la empresa. Solo se conservan 12 por empresa. No tienen relación con `sales_lines`: se unen por el código al consultar. Las dos con seguridad a nivel de fila.
### `benchmark_runs` y `benchmark_results`: comparación con otras tiendas (D115)

`companies.benchmark_sector` es el sector con el que la empresa participa; vacío, no participa. `benchmark_runs` tiene un mes calculado por fila, y `benchmark_results` los tres cuartiles redondeados de cada cifra por mes, sector y moneda, solo de grupos de 10 empresas o más. Ninguna de las dos tiene identificadores de empresa, así que no llevan seguridad a nivel de fila. A la aplicación se le quita todo menos leer: las escribe el trabajador.
### `merged_codes`: clientes y productos repetidos (D118)

Qué códigos cuentan como otro. Las líneas no cambian: la equivalencia se aplica al leerlas (§4).

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | UUID v7 |
| `company_id` | `uuid` | No | Se borra con la empresa |
| `kind` | `varchar` | No | `customer` o `product` |
| `code` | `text` | No | El que traía el archivo. Único por empresa y tipo: un código, en un solo grupo |
| `main_code` | `text` | No | Con el que cuenta. Nunca está unido a otro: no hay cadenas (lo cuida `services/merges.py`, con un candado por empresa) |
| `joined_to` | `text` | No | Con cuál se unió. Al separar un código, dice cuáles se van con él |
| `created_by` | `uuid` | Sí | `ON DELETE SET NULL` |
| `created_at` | `timestamptz` | No | |

`main_code` lleva `n_distinct = 1`, y el rol de la aplicación puede hacer `ANALYZE` de esta tabla (`MAINTAIN`): sin eso, PostgreSQL calcula mal cuántos clientes o productos distintos hay y los análisis tardan más del doble.

### `dismissed_matches`: parecidos descartados (D118)

Empresa, `kind` y los dos códigos (`code_a` < `code_b`, `CHECK`), que forman la clave, y la fecha. No se vuelven a sugerir.

### `import_issues`: errores, advertencias y notas de cada carga

Se guardan todas las incidencias de la importación, también las de las filas con error que no llegaron a ser líneas (D17): la carga explica por qué falta cada fila.

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `bigint` | No | Entero autoincremental |
| `company_id` | `uuid` | No | Siempre la misma empresa que su carga |
| `import_batch_id` | `uuid` | No | |
| `level` | `varchar` | No | `error`, `warning` o `info` (`IMPORT_FORMAT.md` §2.7) |
| `code` | `text` | No | Identificador estable, por ejemplo `possible_duplicate` |
| `message` | `text` | No | Texto para el usuario |
| `message_i18n` | `jsonb` | Sí | El mismo mensaje como texto español y datos: `{"text": "falta «{field}»", "params": {"field": "importe"}}` (D119). Vacío en las anteriores: se leen en español |
| `source_row_number` | `integer` | Sí | Fila del archivo; nulo en las notas sobre toda la carga |
| `field` | `text` | Sí | Campo canónico afectado |

---

### `alerts`, `alert_reads` y `alert_checks`: avisos (D111)

- `alerts`: tipo (`sales_drop`, `returns_up`, `no_data`), moneda, periodo, las cifras en `data` y, si ya no se da, `retired_at`. Única por empresa, tipo, moneda y periodo.
- `alert_reads`: quién ha visto cada aviso.
- `alert_checks`: con qué cargas y qué día miró el trabajador cada empresa por última vez.

Las tres tienen la política `company_isolation` y se borran con la empresa.

### `shop_connections`: tiendas conectadas (D141)

La tienda, desde qué día se traen pedidos, hasta dónde se ha llegado, el último fallo y la clave, **cifrada** con `CONNECTIONS_KEY`. Cada vez que trae pedidos crea una carga.

### `supplier_lead_times`: cuánto tarda cada proveedor (D143)

Solo los que se han cambiado. Los demás usan 14 días.

### `alert_subscriptions`: quién recibe los avisos por correo (D144)

Una fila por persona y empresa, con la huella del enlace para dejarlo.

**Columnas añadidas a otras tablas:** si un perfil confirma solas sus cargas; si una carga se confirmó sola, o por qué no (D138); y de qué tipo es una clave de subida (D140).

## 2. Reglas que garantiza la base de datos

Se comprueban en PostgreSQL, no solo en Python: ningún error de programación ni ninguna consulta escrita a mano puede saltárselas. Cada una tiene un test en `tests/db/test_models.py`.

**Aislamiento entre empresas**
- Una línea de venta o una incidencia no puede pertenecer a una empresa distinta de la de su carga. Lo impide una clave foránea compuesta: `(import_batch_id, company_id)` → `import_batches (id, company_id)`.
- Una carga no puede usar el perfil de otra empresa. Mismo mecanismo: `(profile_id, company_id)` → `import_profiles (id, company_id)`.
- Borrar una empresa borra en cascada sus perfiles, cargas, líneas y permisos, y nada de otras empresas.

Estas restricciones garantizan la coherencia de los datos guardados, pero no sustituyen a la comprobación de permisos (§4, «Acceso y permisos»).

**Trazabilidad** (`InsightFlow.md` §12)
- Cada línea sabe de qué carga y de qué fila del archivo viene, y no puede haber dos líneas de la misma fila en una carga.
- Cada carga guarda una copia del perfil que usó y la huella SHA-256 del archivo.
- Un perfil que ha usado alguna carga no se puede borrar: se archiva (D63).
- Borrar una carga borra sus líneas y sus incidencias.
- Las líneas no se modifican después de guardarse, y los totales precalculados siempre corresponden a las líneas guardadas (tarea E2).

**Valores cerrados**
- `line_type`, `status`, `role` y `level` solo admiten los valores de los enums de Python (`LineType`, `LineStatus`, `Role`, `BatchStatus`, `Level`). Se guardan como `varchar` con una restricción `CHECK` y no como tipo `ENUM` de PostgreSQL, que es incómodo de ampliar. Añadir un valor al enum exige una migración nueva.

**Formatos:** moneda, código de país, huella SHA-256, email normalizado, descuento no negativo, nombre de empresa no vacío.

---

## 3. Índices

Solo los que ya tienen una consulta que los justifica. Se añadirán más cuando aparezcan las consultas de análisis.

| Índice | Para |
|---|---|
| `sales_lines (company_id, transaction_date)` | Casi todos los análisis filtran por empresa y periodo |
| `sales_lines (import_batch_id, source_row_number, row_part)` | Único; también sirve para leer o borrar las líneas de una carga |
| `import_batches (company_id, created_at, id)` (`ix_import_batches_history`) | Historial de cargas de una empresa, por páginas con cursor (tarea E7) |
| `import_batches (company_id, source_sha256)` | Saber si la empresa ya importó un archivo (D4) |
| `import_batches (created_at)` solo en `queued` y `processing` (`ix_import_batches_queue`) | La cola: el trabajador busca la carga más antigua que espera trabajo. Parcial: no crece con el historial |
| `import_batches (created_at)` solo en revertidas o descartadas sin `purged_at` (`ix_import_batches_purge`) | Lo que el trabajador tiene pendiente de borrar (tarea E4) |
| `company_memberships (user_id)` | Empresas a las que tiene acceso un usuario |
| `user_sessions (token_hash)` | Único: encontrar la sesión de una petición |
| `user_sessions (user_id)` | Cerrar las sesiones de un usuario al cambiar o restablecer su contraseña |
| `invitations (token_hash)` | Único: encontrar la invitación de un enlace |
| `invitations (company_id, email)` | Único: una invitación por persona y empresa; también sirve para listarlas |
| `import_issues (import_batch_id, coalesce(source_row_number, 0), id)` (`ix_import_issues_page`) | Incidencias de una carga: primero las de toda la carga, después por fila, por páginas con cursor (tarea E7) |
| `search_entries (company_id, kind)` | El buscador (D87) |
| `sales_lines (company_id, document_id)`, sin las líneas sin documento | Abrir un pedido por su número (D87) |
| `sales_buckets (company_id, bucket_start)` y `sales_documents (company_id, bucket_start)` | Indicadores de una empresa en un periodo (tarea E2) |

---

## 4. Cómo se guarda una importación

Hay dos formas, con los mismos pasos:

- **La cola** (`backend/app/services/imports/queue.py`), que usa la API (T9, D20). Ver «La cola de importaciones», debajo.
- **`save_import`**, la importación directa: de una vez y ya confirmada, sin revisión. Es para scripts y tests.

`save_import` (`backend/app/services/imports/persistence.py`) lo hace todo o nada:

1. Rechaza el archivo si supera 50 MB, antes de leerlo (D16).
2. Calcula la huella SHA-256 y comprueba si la empresa ya tiene una carga activa con el mismo archivo (D4). Si la tiene, se detiene con `FileAlreadyImported`, que indica la carga anterior y su fecha, salvo que se confirme con `allow_duplicate_file=True`. Se comprueba antes de leer el archivo, así que el aviso es inmediato.
3. Lo importa con el pipeline de `IMPORT_FORMAT.md`.
4. Lo rechaza si tiene más de 1.000.000 de filas (D16) o si no tiene ninguna fila válida (D17). En ambos casos no se guarda nada.
5. Crea la carga (`import_batches`), ya `confirmed`, con la copia del perfil, la huella, el tamaño y el resumen. Los importes del resumen se guardan como texto para no perder precisión en JSON.
6. Copia el archivo original a `{empresa}/{carga}/original.csv` o `.xlsx` (D15): en la carpeta `storage/` o, con `STORAGE_BACKEND=s3`, en el bucket de S3 (tarea E10). El nombre que dio el usuario se guarda en la carga y nunca se usa como ruta.
7. Inserta las líneas válidas y todas las incidencias con `COPY` (T6) y hace commit.

**Importaciones simultáneas del mismo archivo.** Antes de comprobar si el archivo ya existe, `save_import` toma un bloqueo de PostgreSQL (`pg_advisory_xact_lock`) por empresa y huella (T7). Si llegan dos peticiones a la vez, por ejemplo por un doble clic, la segunda espera a que termine la primera y entonces ve su carga. El bloqueo se libera solo al terminar la transacción y no afecta a otras empresas ni a otros archivos.

Si algo falla en cualquier paso, se deshace la transacción y se borra la copia del archivo. Las filas con error no se guardan como líneas, pero sus incidencias sí (D17).

`load_batch_issues` devuelve las incidencias de una carga como los mismos objetos `Issue` que produce el importador: primero las de toda la carga y después por fila. Se pueden filtrar por nivel. Filtra siempre por empresa: pedir la carga de otra empresa no devuelve nada.


### La cola de importaciones

Funciones de `queue.py`. Todas hacen commit.

1. **`enqueue_import`** (permiso de importar): si la empresa ya tiene 10 cargas en `queued` o `processing`, lanza `TooManyImports` y la API responde 429 (D25). Después, rechaza el archivo si supera 50 MB, comprueba si ya está importado (igual que `save_import`, con el mismo bloqueo), copia el archivo original fuera de la transacción y, en otra, repite las comprobaciones y crea la carga en `queued` (T45). No lo lee: es inmediato.
2. **`claim_next_batch`** (trabajador): toma una carga en `queued`, por turnos entre empresas, y la pasa a `processing`, sumando un intento. Le toca a la empresa con menos cargas procesándose y, a igualdad, a la que tiene la carga en cola más antigua. Una empresa con 2 cargas procesándose espera (D25). Un bloqueo consultivo por empresa (`pg_try_advisory_xact_lock`) impide que dos trabajadores superen ese límite a la vez; si otro trabajador está tomando una carga de esa empresa, se pasa a la siguiente, sin esperar. Usa `SELECT … FOR UPDATE SKIP LOCKED`: varios trabajadores a la vez nunca toman la misma carga, y ninguno espera a otro. También retoma las cargas en `processing` que llevan más de 2 minutos sin latido, porque su trabajador se cayó; si ya se intentaron 2 veces, quedan `failed` (D23). Mientras procesa, el trabajador renueva `heartbeat_at` cada 30 segundos desde un hilo aparte y con su propia conexión, solo si la carga sigue siendo suya (mismo estado y mismo intento). Así una carga enorme puede tardar lo que haga falta sin que otro trabajador la retome a mitad (tarea E5).
3. **`process_batch`** (trabajador): importa el archivo guardado con la copia del perfil, **por bloques** (tarea E3).
   - Lee el archivo fila a fila y escribe cada bloque de 10.000 líneas, con sus incidencias, en una transacción corta. Mientras dura, la carga está `processing` y sus líneas no cuentan, así que el resultado sigue siendo todo o nada.
   - Al empezar borra lo que hubiera dejado un intento anterior de la misma carga.
   - Si todo va bien, guarda el resumen y la carga queda `pending_review`.
   - Si el archivo no se puede leer, tiene demasiadas filas o falla algo inesperado, borra lo escrito y la carga queda `failed` con el motivo. Sin filas válidas también queda `failed`, pero conserva las incidencias, que explican por qué.
   - Antes de cada bloque, y antes de terminar, comprueba con la carga bloqueada que sigue siendo suya (mismo estado y mismo número de intento). Si otro trabajador la retomó, deja de escribir; el otro borra lo escrito al empezar.
4. **`confirm_batch`** (permiso de importar): `pending_review` → `confirmed`. Desde ese momento cuenta en los análisis. Confirmar dos veces no hace nada; cualquier otro estado da `BatchNotReady` (409 en la API).
5. **`discard_batch`** (permiso de importar): desde `queued`, `pending_review` o `failed` → `discarded`. Solo cambia el estado; las líneas y el archivo los borra después el trabajador, como al revertir (tarea E4). Conserva el resumen, las incidencias y el motivo del fallo. Una carga confirmada no se descarta: se revierte.

El trabajador es `python -m app.worker`: un bucle de `claim_next_batch` y `process_batch` (`app/worker.py`).

**Qué cuenta en los análisis.** Solo las cargas `confirmed` de la empresa del acceso. `counted_sales_lines` (`app/services/sales.py`) es la consulta de partida para recorrer líneas, y los indicadores aplican el mismo filtro a los totales precalculados (tarea E2). Las líneas de una carga `processing` o `pending_review` existen en la base de datos, pero no cuentan.

**Los códigos unidos (D118) se aplican en un solo sitio.** Los análisis leen de `SalesLine` (`app/models/merges.py`), que es `sales_lines` con `customer_ref` y `product_ref` ya cambiados por el principal, y los originales en `original_customer_ref` y `original_product_ref`. La tabla tal como se importó es `ImportedLine`, y solo la usan la importación y el borrado. El buscador hace lo mismo en `search.entries`. `tests/api/test_merged_codes.py` recorre todas las rutas que leen y falla si una ignora las uniones, o si una ruta nueva no está en su lista.

---

### Revertir una carga

`revert_batch` deshace una carga completa sin tocar ninguna otra (D18):

1. Bloquea la fila de la carga (`SELECT … FOR UPDATE`): si llegan dos reversiones a la vez, la segunda espera y después la encuentra ya revertida.
2. Si la carga no existe en esa empresa, lanza `BatchNotFound`. Es el mismo error si existe en otra empresa, para no revelar su existencia.
3. Si ya estaba revertida, no hace nada. Si no está `confirmed`, lanza `BatchNotReady`: una carga sin confirmar se descarta, no se revierte.
4. Marca la carga como `reverted`, con la fecha en `reverted_at`, y hace commit. Desde ese momento sus líneas no cuentan. Es inmediato: no borra nada en la petición (tarea E4).
5. Después, el trabajador (`cleanup.purge_next`) borra sus líneas en bloques de 50.000, cada uno en una transacción corta. Cuando no queda ninguna, borra la carpeta del archivo original (D15) y solo entonces marca `purged_at`. Si el archivo no se puede borrar, se registra un aviso con la ruta, la carga sigue pendiente y se reintenta a los 5 minutos, sin frenar a las demás (T41).

Descartar funciona igual: cambia el estado y el trabajador borra después. El trabajador solo borra cuando no hay importaciones en cola, porque en una importación alguien espera el resultado. Varios trabajadores a la vez no borran la misma carga (`FOR UPDATE SKIP LOCKED`). `/health` dice cuántas cargas quedan por borrar (`pending_purge`).

Se conservan la carga, su resumen y sus incidencias. Una carga revertida no cuenta como archivo ya importado: el mismo archivo se puede volver a importar sin confirmación.

---

### Acceso y permisos

Las operaciones (`save_import`, `load_batch_issues` y `revert_batch`) no reciben un `company_id`, sino un `CompanyAccess` (`backend/app/services/access.py`):

1. `require_access(session, user_id, company_id)` comprueba en `company_memberships` que el usuario es miembro de la empresa y devuelve su acceso, con su rol. Si no lo es, lanza `AccessDenied`. Una empresa ajena y una inexistente dan el mismo error, para no revelar qué empresas existen.
2. Cada operación comprueba que el rol tiene el permiso necesario (D19) y filtra siempre por la empresa del acceso.
3. **Segunda barrera, en PostgreSQL (tarea E11).** En la API, tras comprobar el acceso, la petición entra en la empresa (`app/db/tenancy.py`).
   - **Qué hace.** Cada transacción de la sesión empieza con `SET LOCAL ROLE insightflow_app` y `app.company_id` = la empresa.
   - **Qué impone.** Las 20 tablas con datos de una empresa (`companies`, `company_memberships`, `invitations`, `import_profiles`, `import_batches`, `import_issues`, `sales_lines`, `sales_buckets`, `sales_documents`, `search_entries`, `analysis_results`, `sales_targets`, `report_subscriptions`, `api_keys`, `assistant_keys`, `saved_views`, `chart_notes`, `activity_log`, `merged_codes` y `dismissed_matches`) tienen seguridad a nivel de fila con la política `company_isolation`. Ese rol solo ve y escribe filas de esa empresa, aunque una consulta olvide el filtro, y sin empresa no ve nada.
   - **Quién no está sujeto.** El trabajador y los scripts no entran en ninguna empresa: trabajan con el rol propietario de las tablas, al que las políticas no se aplican (sin `FORCE`), y pueden usar `COPY`.
   - **Tablas futuras.** Un test exige la política en toda tabla nueva con `company_id`.

| Permiso | Operaciones | Roles |
|---|---|---|
| `view` | Consultar cargas, incidencias, perfiles e indicadores | Todos |
| `import` | `save_import`, confirmar y descartar cargas | `owner`, `admin`; `analyst` si la empresa tiene `analysts_can_import` (D47, D48) |
| `revert` | `revert_batch` (D48) | `owner`, `admin` |
| `manage_profiles` | `create_profile`, `update_profile`, `delete_profile`, `set_archived` (D63) | `owner`, `admin` |
| `manage_company` | `update_company` (nombre y zona horaria) | `owner`, `admin` |
| `manage_members` | Ver, cambiar de rol y quitar miembros; invitar, ver y revocar invitaciones (D45); cambiar `analysts_can_import` (D49) | `owner` |
| `delete_company` | Borrar la empresa (D61) | `owner` |

Cuando acaba la prueba de la empresa (D94), de los permisos del rol solo quedan `view`, `export`, `manage_members` (sin invitar) y `delete_company`.

Ver y recuperar las empresas que se van a borrar ocurre fuera de ellas, porque ya nadie puede entrar: `company_deletion.py` filtra por el usuario y su rol de propietario.

Así no se puede llamar al servicio con un `company_id` sin pasar por la comprobación (`InsightFlow.md` §5). La carga registra en `created_by` el usuario del acceso. En la API, el `user_id` sale de la sesión iniciada (D33): sin sesión, la petición responde 401 antes de llegar al servicio. Los tests de `tests/db/test_isolation.py` y `tests/db/test_access.py` comprueban el aislamiento y los permisos en el servicio, y `tests/api/test_isolation.py` en todos los endpoints de la API (tarea 3.7).

---

## 5. Lo que no está, a propósito

- **Tablas de documentos, clientes y productos:** `InsightFlow.md` §9 pide esperar a que un caso de uso lo justifique. Por ahora son columnas de texto en `sales_lines`. El análisis RFM de la Etapa 5 dirá si hace falta separarlas.

---

## 6. Cómo cambiar el esquema

1. Cambia el modelo en `backend/app/models/`.
2. Desde `backend/`, genera la migración: `alembic revision --autogenerate -m "qué cambia"`.
3. **Revísala a mano:** Alembic no detecta todo; por ejemplo, no ve los cambios en las restricciones `CHECK`.
4. Aplícala: `alembic upgrade head`.
5. Actualiza este documento.

El test `test_models_and_migrations_describe_the_same_schema` falla si un modelo y las migraciones dejan de coincidir.
