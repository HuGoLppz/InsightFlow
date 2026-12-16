# Modelo de datos

**Versión:** 1.1 (migración `56d59407db06`, tareas 2.2 y 2.3)
**Fecha:** 16 de diciembre de 2026

Describe las tablas de PostgreSQL y las reglas que garantiza la propia base de datos. El significado de cada campo de una línea de venta está en `docs/IMPORT_FORMAT.md` §1; aquí solo se indica cómo se guarda.

- Modelos: `backend/app/models/`
- Migraciones: `backend/migrations/versions/`
- Tests: `backend/tests/db/`

---

## 1. Tablas

```text
companies ─┬─< company_memberships >── users
           ├─< import_profiles
           │        │ (opcional)
           └─< import_batches ─< sales_lines
```

Todas las tablas de negocio llevan `company_id`. Son las seis de `InsightFlow.md` §9; no se ha añadido ninguna.

### `companies`: empresas o espacios de trabajo

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | UUID v7 generado por PostgreSQL |
| `name` | `text` | No | No puede estar en blanco |
| `created_at` | `timestamptz` | No | |

### `users`: usuarios de la aplicación

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | |
| `email` | `text` | No | Único. Se guarda en minúsculas y sin espacios; la base de datos rechaza otra forma |
| `display_name` | `text` | No | |
| `created_at` | `timestamptz` | No | |

No hay contraseña: el prototipo no tiene login (D14). Se añadirá en la Etapa 6.

### `company_memberships`: quién accede a qué empresa

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `company_id` | `uuid` | No | Clave primaria compuesta con `user_id` |
| `user_id` | `uuid` | No | Un usuario tiene un solo rol por empresa |
| `role` | `varchar` | No | `owner`, `admin`, `analyst` o `reader` (`InsightFlow.md` §5) |
| `created_at` | `timestamptz` | No | |

### `import_profiles`: perfiles de importación de cada empresa

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `uuid` | No | |
| `company_id` | `uuid` | No | |
| `name` | `text` | No | Único dentro de la empresa; dos empresas pueden repetirlo |
| `definition` | `jsonb` | No | El perfil completo, con el mismo formato que los JSON de `profiles/` (T2) |
| `created_at`, `updated_at` | `timestamptz` | No | |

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
| `status` | `varchar` | No | `completed` o `reverted` |
| `summary` | `jsonb` | No | Resumen de la importación: filas leídas, importadas, con error… |
| `created_by` | `uuid` | Sí | Usuario que la hizo; queda nulo si se borra el usuario |
| `created_at` | `timestamptz` | No | |
| `reverted_at` | `timestamptz` | Sí | Obligatorio si y solo si `status = 'reverted'` |

### `sales_lines`: líneas de venta en el modelo canónico

| Columna | Tipo | Nulo | Notas |
|---|---|---|---|
| `id` | `bigint` | No | Entero autoincremental, no UUID: puede haber millones de líneas y nunca se exponen una a una |
| `company_id` | `uuid` | No | Siempre la misma empresa que su carga (§2) |
| `import_batch_id` | `uuid` | No | |
| `source_row_number` | `integer` | No | ≥ 1. Única dentro de la carga |
| `transaction_date` | `timestamptz` | No | En UTC |
| `line_type` | `varchar` | No | Valores de `IMPORT_FORMAT.md` §1.2 |
| `amount` | `numeric(18,4)` | No | Sin impuestos y después de descuentos (D10, D11) |
| `unit_price`, `discount_amount`, `tax_amount` | `numeric(18,4)` | Sí | `discount_amount` ≥ 0 |
| `quantity` | `numeric(14,3)` | Sí | |
| `currency` | `text` | No | Tres letras mayúsculas (ISO 4217) |
| `country_code` | `text` | Sí | Dos letras mayúsculas (ISO 3166-1) |
| `status` | `varchar` | Sí | Valores de `IMPORT_FORMAT.md` §1.1 |
| `external_line_id`, `document_id`, `customer_ref`, `product_ref`, `product_name`, `country_label`, `status_label` | `text` | Sí | Tal como se describen en `IMPORT_FORMAT.md` §1.1 |

---

## 2. Reglas que garantiza la base de datos

Se comprueban en PostgreSQL, no solo en Python: ningún error de programación ni ninguna consulta escrita a mano puede saltárselas. Cada una tiene un test en `tests/db/test_models.py`.

**Aislamiento entre empresas**
- Una línea de venta no puede pertenecer a una empresa distinta de la de su carga. Lo impide una clave foránea compuesta: `(import_batch_id, company_id)` → `import_batches (id, company_id)`.
- Una carga no puede usar el perfil de otra empresa. Mismo mecanismo: `(profile_id, company_id)` → `import_profiles (id, company_id)`.
- Borrar una empresa borra en cascada sus perfiles, cargas, líneas y permisos, y nada de otras empresas.

Estas restricciones garantizan la coherencia de los datos guardados, pero no sustituyen a la comprobación de permisos al consultar (D14). Esa se probará en la tarea 2.7.

**Trazabilidad** (`InsightFlow.md` §12)
- Cada línea sabe de qué carga y de qué fila del archivo viene, y no puede haber dos líneas de la misma fila en una carga.
- Cada carga guarda una copia del perfil que usó y la huella SHA-256 del archivo.
- Un perfil que ha usado alguna carga no se puede borrar.
- Borrar una carga borra sus líneas.

**Valores cerrados**
- `line_type`, `status` y `role` solo admiten los valores de los enums de Python (`LineType`, `LineStatus`, `Role`, `BatchStatus`). Se guardan como `varchar` con una restricción `CHECK` y no como tipo `ENUM` de PostgreSQL, que es incómodo de ampliar. Añadir un valor al enum exige una migración nueva.

**Formatos:** moneda, código de país, huella SHA-256, email normalizado, descuento no negativo, nombre de empresa no vacío.

---

## 3. Índices

Solo los que ya tienen una consulta que los justifica. Se añadirán más cuando aparezcan las consultas de análisis.

| Índice | Para |
|---|---|
| `sales_lines (company_id, transaction_date)` | Casi todos los análisis filtran por empresa y periodo |
| `sales_lines (import_batch_id, source_row_number)` | Único; también sirve para leer o borrar las líneas de una carga |
| `import_batches (company_id, created_at)` | Historial de cargas de una empresa |
| `company_memberships (user_id)` | Empresas a las que tiene acceso un usuario |

---

## 4. Cómo se guarda una importación

`save_import` (`backend/app/services/imports/persistence.py`) lo hace todo o nada:

1. Rechaza el archivo si supera 50 MB, antes de leerlo (D16).
2. Lo importa con el pipeline de `IMPORT_FORMAT.md`.
3. Lo rechaza si tiene más de 1.000.000 de filas (D16) o si no tiene ninguna fila válida (D17). En ambos casos no se guarda nada.
4. Crea la carga (`import_batches`) con la copia del perfil, la huella, el tamaño y el resumen. Los importes del resumen se guardan como texto para no perder precisión en JSON.
5. Copia el archivo original a `storage/{empresa}/{carga}/original.csv` o `.xlsx` (D15). El nombre que dio el usuario se guarda en la carga y nunca se usa como ruta.
6. Inserta las líneas válidas con `COPY` (T6) y hace commit.

Si algo falla en cualquier paso, se deshace la transacción y se borra la copia del archivo. Las filas con error no se guardan como líneas (D17).

La función no comprueba permisos: quien la llama debe haber verificado que el usuario puede importar en esa empresa (D14).

---

## 5. Lo que no está, a propósito

- **Tablas de documentos, clientes y productos:** `InsightFlow.md` §9 pide esperar a que un caso de uso lo justifique. Por ahora son columnas de texto en `sales_lines`. El análisis RFM de la Etapa 5 dirá si hace falta separarlas.
- **Incidencias de cada carga:** se añadirán en la tarea 2.4, con su propia migración.
- **Contraseñas y sesiones:** Etapa 6 (D14).

---

## 6. Cómo cambiar el esquema

1. Cambia el modelo en `backend/app/models/`.
2. Desde `backend/`, genera la migración: `alembic revision --autogenerate -m "qué cambia"`.
3. **Revísala a mano:** Alembic no detecta todo; por ejemplo, no ve los cambios en las restricciones `CHECK`.
4. Aplícala: `alembic upgrade head`.
5. Actualiza este documento.

El test `test_models_and_migrations_describe_the_same_schema` falla si un modelo y las migraciones dejan de coincidir.
