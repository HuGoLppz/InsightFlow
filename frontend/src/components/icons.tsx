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

export function AlertsIcon() {
  return <Icon><path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z" /><path d="M10 21h4" /></Icon>
}

export function ImportIcon() {
  return <Icon><path d="M12 15V4" /><path d="M7.5 8.5 12 4l4.5 4.5" /><path d="M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4" /></Icon>
}

export function BatchesIcon() {
  return <Icon><path d="M4 7h16" /><path d="M4 12h16" /><path d="M4 17h10" /></Icon>
}

export function ReportIcon() {
  return <Icon><path d="M6 3h9l4 4v14H6z" /><path d="M15 3v4h4" /><path d="M9 12h6" /><path d="M9 16h6" /></Icon>
}

export function TaxIcon() {
  return <Icon><path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" /><path d="m9.5 13.5 5-5" /><path d="M9.5 8.5h.01" /><path d="M14.5 13.5h.01" /></Icon>
}

export function CustomersIcon() {
  return <Icon><circle cx="9" cy="8" r="3.5" /><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6" /><path d="M16 4.5a3.5 3.5 0 0 1 0 7" /><path d="M18 14.5c1.8.8 3 2.7 3 5.5" /></Icon>
}

export function CountriesIcon() {
  return <Icon><circle cx="12" cy="12" r="9" /><path d="M3 12h18" /><path d="M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z" /></Icon>
}

export function StoresIcon() {
  return <Icon><path d="M4 10v10h16V10" /><path d="M3 10l2-6h14l2 6z" /><path d="M10 20v-5h4v5" /></Icon>
}

export function StockIcon() {
  return <Icon><path d="M3 8l9-4 9 4v8l-9 4-9-4z" /><path d="M3 8l9 4 9-4" /><path d="M12 12v8" /></Icon>
}

export function MembersIcon() {
  return <Icon><circle cx="12" cy="8" r="4" /><path d="M4 21c0-4.4 3.6-8 8-8s8 3.6 8 8" /></Icon>
}

export function SettingsIcon() {
  return <Icon><path d="M4 7h10" /><path d="M18 7h2" /><circle cx="16" cy="7" r="2" /><path d="M4 17h2" /><path d="M10 17h10" /><circle cx="8" cy="17" r="2" /></Icon>
}

export function ScheduleIcon() {
  return <Icon><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></Icon>
}

export function ReturnsIcon() {
  return <Icon><path d="M9 14 4 9l5-5" /><path d="M4 9h10a6 6 0 0 1 0 12h-4" /></Icon>
}

export function ProductsIcon() {
  return <Icon><path d="M12 3 4 7v10l8 4 8-4V7z" /><path d="m4 7 8 4 8-4" /><path d="M12 11v10" /></Icon>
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

export function HelpIcon() {
  return <Icon><circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7" /><path d="M12 17h.01" /></Icon>
}

export function ChevronDownIcon() {
  return <Icon size={16}><path d="m6 9 6 6 6-6" /></Icon>
}

export function CloseIcon() {
  return <Icon size={20}><path d="M6 6l12 12" /><path d="M18 6 6 18" /></Icon>
}

export function MoreIcon() {
  return <Icon><circle cx="5" cy="12" r="1" /><circle cx="12" cy="12" r="1" /><circle cx="19" cy="12" r="1" /></Icon>
}

export function FilterIcon() {
  return <Icon><path d="M4 7h16" /><path d="M7 12h10" /><path d="M10 17h4" /></Icon>
}

export function SearchIcon() {
  return <Icon><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></Icon>
}

export function BookmarkIcon() {
  return <Icon><path d="M7 4h10v16l-5-4-5 4z" /></Icon>
}
