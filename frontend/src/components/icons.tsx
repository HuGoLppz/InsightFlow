/**
 * Iconos de la interfaz: trazos simples de 24×24 que heredan el color del texto.
 * Son decorativos (aria-hidden): el texto de al lado dice lo mismo.
 */

import type { ReactNode } from 'react'

function Icon({ children, size = 18 }: { children: ReactNode, size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  )
}

export function PanelIcon() {
  return <Icon><path d="M4 4v16h16" /><path d="M8 15l4-4 3 3 5-6" /></Icon>
}

export function ImportIcon() {
  return <Icon><path d="M12 15V4" /><path d="M7.5 8.5 12 4l4.5 4.5" /><path d="M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4" /></Icon>
}

export function BatchesIcon() {
  return <Icon><path d="M4 7h16" /><path d="M4 12h16" /><path d="M4 17h10" /></Icon>
}

export function ArrowUpIcon() {
  return <Icon size={14}><path d="M12 19V5" /><path d="m6 11 6-6 6 6" /></Icon>
}

export function ArrowDownIcon() {
  return <Icon size={14}><path d="M12 5v14" /><path d="m6 13 6 6 6-6" /></Icon>
}

export function FlatIcon() {
  return <Icon size={14}><path d="M5 12h14" /></Icon>
}

export function AlertIcon() {
  return <Icon size={16}><circle cx="12" cy="12" r="9" /><path d="M12 8v5" /><path d="M12 16.5v.01" /></Icon>
}

/** El símbolo de InsightFlow: tres barras que crecen. */
export function BrandMark() {
  return (
    <svg width={28} height={28} viewBox="0 0 28 28" aria-hidden="true">
      <rect width="28" height="28" rx="7" fill="var(--accent)" />
      <rect x="7" y="15" width="3.5" height="6" rx="1.5" fill="#fff" />
      <rect x="12.25" y="11" width="3.5" height="10" rx="1.5" fill="#fff" />
      <rect x="17.5" y="7" width="3.5" height="14" rx="1.5" fill="#fff" />
    </svg>
  )
}
