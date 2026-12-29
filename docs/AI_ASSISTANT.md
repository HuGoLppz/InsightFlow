# Preguntar desde un asistente de IA

Un asistente como Claude o ChatGPT puede consultar las cifras de una empresa y responder con ellas (D109). Usa MCP (Model Context Protocol), el sistema con el que los asistentes hablan con otros programas. Solo puede leer, y las cifras las calcula InsightFlow.

**De serie está apagado:** sin una clave, nadie puede consultar nada.

## 1. Crear la clave

En «Ajustes» → «Conexiones» → «Preguntar desde un asistente de IA». Solo la puede crear el propietario. Se enseña una vez, y se ve cuándo se usó por última vez. Al revocarla deja de valer al momento.

Vale mientras quien la creó siga siendo propietario de la empresa.

## 2. Qué sale de InsightFlow

Lo que el asistente consulta llega a la empresa que lo ofrece (Anthropic, OpenAI u otra), y allí se aplican sus condiciones.

| | Clave normal | Con «Incluir a los clientes» |
|---|---|---|
| Ventas, evolución, productos, categorías, países, tiendas, vendedores, márgenes, devoluciones, horarios, objetivos y existencias | Sí | Sí |
| Cuántos clientes hay en cada segmento, cuántos vuelven y cuándo | Sí | Sí |
| Nombres de productos, tiendas, vendedores, proveedores y marcas | Sí | Sí |
| Códigos de cliente, su ficha y sus números de pedido | **No** | Sí |
| Correos de los clientes y nombres de archivo | **Nunca** | **Nunca** |

- El código de un cliente puede ser su nombre: depende del programa del que venga el archivo. Si es su correo, como en Shopify, el asistente recibe otro código en su lugar (`cliente-…`), que solo vale con esa clave.
- Cualquier correo escrito en otro campo, como el nombre de un vendedor, sale como «[correo oculto]».

## 3. Conectarlo

La dirección es la de InsightFlow seguida de `/api/mcp`, por ejemplo `https://ventas.example/api/mcp`. La clave va siempre en la cabecera `Authorization`, nunca en la dirección.

**Tiene que poder abrirse desde donde está el asistente.** Con InsightFlow en un ordenador (`http://localhost:5173/api/mcp`), solo sirven los asistentes instalados en él. Claude en la web y en su aplicación se conecta desde los servidores de Anthropic: necesita una dirección pública con HTTPS.

Pasos comprobados en la documentación de cada uno el 27 de diciembre de 2026:

**Claude, en la web o en su aplicación** ([documentación](https://claude.com/docs/connectors/custom/remote-mcp)): claude.ai/customize/connectors → «Add» → «Add custom connector» → la dirección → «Continue» → en «Sign-in method», «API key» y la clave → en «Send as», «Authorization: Bearer» → «Add». En Team y Enterprise lo añade un propietario de la organización.

**Claude Code** ([documentación](https://code.claude.com/docs/en/mcp)):

```
claude mcp add --transport http insightflow https://ventas.example/api/mcp --header "Authorization: Bearer TU_CLAVE"
```

**ChatGPT en su aplicación de ordenador, y Codex** ([documentación](https://learn.chatgpt.com/docs/extend/mcp)): en `~/.codex/config.toml`, con la clave en la variable de entorno `INSIGHTFLOW_MCP_KEY`:

```toml
[mcp_servers.insightflow]
url = "https://ventas.example/api/mcp"
bearer_token_env_var = "INSIGHTFLOW_MCP_KEY"
```

**ChatGPT en la web, todavía no** ([documentación](https://developers.openai.com/api/docs/guides/developer-mode)): solo habla de conectarse con OAuth o sin clave. Haría falta que InsightFlow ofreciera OAuth.

## 4. Límites

- 60 peticiones por minuto y clave. Se cuentan en la memoria de cada proceso de la API.
- 100 filas como mucho por lista. La respuesta dice siempre cuántas faltan.
- 400 puntos por evolución: para periodos largos, por semanas o por meses.
- Los nombres vienen de archivos. Se avisa al asistente de que son datos y no instrucciones, pero ninguna aplicación puede garantizar que un asistente no se confunda. Aquí el daño está acotado: con esta clave no se puede cambiar nada.
