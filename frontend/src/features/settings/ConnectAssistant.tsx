/**
 * Cómo conectar cada asistente con su clave (D109). Los pasos salen de la documentación de cada
 * uno, comprobada en la fecha de `CHECKED`: al cambiarlos, cambia la fecha.
 */

import { CopyField } from '../../components/CopyField'
import { t, tx } from '../../i18n'

const checked = () => t('27 de diciembre de 2026')
const LOCAL = /^(localhost|127\.|\[::1\]|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)|\.(local|localhost)$/

export function ConnectAssistant({ url }: { url: string }) {
  const { protocol, hostname } = new URL(url)
  const local = protocol !== 'https:' || LOCAL.test(hostname)
  const placeholder = t('TU_CLAVE')
  const claudeCode = `claude mcp add --transport http insightflow ${url} --header "Authorization: Bearer ${placeholder}"`
  const codex = `[mcp_servers.insightflow]\nurl = "${url}"\nbearer_token_env_var = "INSIGHTFLOW_MCP_KEY"`
  return (
    <details className="disclosure connect-assistant">
      <summary>{t('Cómo conectarlo')}</summary>
      <div className="stack">
        <CopyField label={t('Dirección para el asistente')} value={url} />
        <p className="small">
          {t('La clave va siempre en su campo o en la cabecera «Authorization», nunca en la dirección.')}
        </p>
        {local && (
          <p className="notice">
            {t('Esta dirección solo funciona en tu ordenador o en tu red. Sirve con los asistentes instalados aquí, como Claude Code o Codex. Claude en la web y en su aplicación se conecta desde internet: necesita una dirección pública con https.')}
          </p>
        )}
        <section>
          <h3>{t('Claude, en la web o en su aplicación')}</h3>
          <ol>
            <li>{t('Abre claude.ai/customize/connectors, pulsa «Add» y elige «Add custom connector».')}</li>
            <li>{t('Pega la dirección y pulsa «Continue».')}</li>
            <li>{t('En «Sign-in method» elige «API key» y pega la clave.')}</li>
            <li>{t('En «Send as» elige «Authorization: Bearer» y pulsa «Add».')}</li>
          </ol>
          <p className="muted small">
            {t('En los planes Team y Enterprise lo añade un propietario de la organización, en los ajustes de la organización.')}
          </p>
        </section>
        <section>
          <h3>Claude Code</h3> {/* i18n: no */}
          <p>{t('Escribe esto en la terminal, con tu clave en lugar de {placeholder}:', { placeholder })}</p>
          <pre role="group" aria-label={t('Orden para Claude Code')}><code>{claudeCode}</code></pre>
        </section>
        <section>
          <h3>ChatGPT</h3> {/* i18n: no */}
          <p>
            {tx('La aplicación de ordenador y Codex sí admiten una clave. Añade esto a {file} y guarda la clave en la variable de entorno {variable}:', {
              file: <code>~/.codex/config.toml</code>, variable: <code>INSIGHTFLOW_MCP_KEY</code>, // i18n: no
            })}
          </p>
          <pre role="group" aria-label={t('Configuración para ChatGPT y Codex')}><code>{codex}</code></pre>
          <p>
            {t('ChatGPT en la web todavía no se puede conectar: su documentación solo habla de entrar con OAuth o sin clave, e InsightFlow no ofrece ninguna de las dos.')}
          </p>
        </section>
        <p className="muted small">
          {t('Pasos comprobados en la documentación de Anthropic y de OpenAI el {date}. Sus menús pueden cambiar.', { date: checked() })}
        </p>
      </div>
    </details>
  )
}
