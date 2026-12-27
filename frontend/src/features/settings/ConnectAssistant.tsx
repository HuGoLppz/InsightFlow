/**
 * Cómo conectar cada asistente con su clave (D109). Los pasos salen de la documentación de cada
 * uno, comprobada en la fecha de `CHECKED`: al cambiarlos, cambia la fecha.
 */

import { CopyField } from '../../components/CopyField'

const CHECKED = '27 de diciembre de 2026'
const LOCAL = /^(localhost|127\.|\[::1\]|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)|\.(local|localhost)$/

export function ConnectAssistant({ url }: { url: string }) {
  const { protocol, hostname } = new URL(url)
  const local = protocol !== 'https:' || LOCAL.test(hostname)
  const claudeCode = `claude mcp add --transport http insightflow ${url} --header "Authorization: Bearer TU_CLAVE"`
  const codex = `[mcp_servers.insightflow]\nurl = "${url}"\nbearer_token_env_var = "INSIGHTFLOW_MCP_KEY"`
  return (
    <details className="connect-assistant">
      <summary>Cómo conectarlo</summary>
      <div className="stack">
        <CopyField label="Dirección para el asistente" value={url} />
        <p className="small">
          La clave va siempre en su campo o en la cabecera «Authorization», nunca en la dirección.
        </p>
        {local && (
          <p className="notice">
            Esta dirección solo funciona en tu ordenador o en tu red. Sirve con los asistentes
            instalados aquí, como Claude Code o Codex. Claude en la web y en su aplicación se conecta
            desde internet: necesita una dirección pública con https.
          </p>
        )}
        <section>
          <h3>Claude, en la web o en su aplicación</h3>
          <ol>
            <li>Abre claude.ai/customize/connectors, pulsa «Add» y elige «Add custom connector».</li>
            <li>Pega la dirección y pulsa «Continue».</li>
            <li>En «Sign-in method» elige «API key» y pega la clave.</li>
            <li>En «Send as» elige «Authorization: Bearer» y pulsa «Add».</li>
          </ol>
          <p className="muted small">
            En los planes Team y Enterprise lo añade un propietario de la organización, en los ajustes de
            la organización.
          </p>
        </section>
        <section>
          <h3>Claude Code</h3>
          <p>Escribe esto en la terminal, con tu clave en lugar de TU_CLAVE:</p>
          <pre role="group" aria-label="Orden para Claude Code"><code>{claudeCode}</code></pre>
        </section>
        <section>
          <h3>ChatGPT</h3>
          <p>
            La aplicación de ordenador y Codex sí admiten una clave. Añade esto a
            {' '}<code>~/.codex/config.toml</code> y guarda la clave en la variable de entorno
            {' '}<code>INSIGHTFLOW_MCP_KEY</code>:
          </p>
          <pre role="group" aria-label="Configuración para ChatGPT y Codex"><code>{codex}</code></pre>
          <p>
            ChatGPT en la web todavía no se puede conectar: su documentación solo habla de entrar con
            OAuth o sin clave, e InsightFlow no ofrece ninguna de las dos.
          </p>
        </section>
        <p className="muted small">
          Pasos comprobados en la documentación de Anthropic y de OpenAI el {CHECKED}. Sus menús pueden cambiar.
        </p>
      </div>
    </details>
  )
}
