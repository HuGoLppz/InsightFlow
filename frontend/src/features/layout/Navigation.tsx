/**
 * La navegación de una empresa, con una forma por tipo de pantalla (T57):
 *
 *   ordenador  arriba: las cinco secciones, el buscador y las tres de apoyo
 *   tablet     arriba: las cinco secciones y «Más»
 *   móvil      abajo: cuatro secciones y «Más»
 *
 * Las pantallas de la sección abierta van en una segunda fila, en las tres.
 */

import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import type { Company } from '../../api/types'
import { BrandMark } from '../../components/BrandMark'
import { ChevronDownIcon, MoreIcon, SearchIcon } from '../../components/icons'
import { Popover } from '../../components/Popover'
import { Sheet } from '../../components/Sheet'
import { t } from '../../i18n'
import { ROLE_LABELS } from '../../labels'
import { AlertCount } from '../alerts/AlertCount'
import { SessionMenu } from '../auth/SessionMenu'
import { ExampleTag } from '../example/ExampleTag'
import { useScreenLink } from '../filters/kept'
import { SearchBox } from '../search/SearchBox'
import { SearchButton } from '../search/SearchButton'
import { useSearchShortcut } from '../search/useSearchShortcut'
import { sectionOf, type Section } from './sections'

type Props = {
  company: Company
  main: Section[]
  support: Section[]
  /** La pantalla abierta, sin la dirección de la empresa. */
  path: string
  onChangeCompany: () => void
}

export function DesktopNav({ company, main, support, path, onChangeCompany }: Props) {
  const search = useRef<HTMLInputElement>(null)
  useSearchShortcut(() => { search.current?.focus(); search.current?.select() })
  return (
    <header className="shell shell-top">
      <Brand company={company} />
      <CompanyMenu company={company} onChangeCompany={onChangeCompany} />
      <SectionNav company={company} sections={main} path={path} />
      <div className="shell-search"><SearchBox key={company.id} company={company} inputRef={search} /></div>
      <SectionNav company={company} sections={support} path={path} label={t('Datos y ajustes')} className="shell-support" />
    </header>
  )
}

export function TabletNav({ company, main, support, path, onChangeCompany }: Props) {
  return (
    <header className="shell shell-top">
      <Brand company={company} mark />
      <SectionNav company={company} sections={main} path={path} />
      <SearchButton company={company} className="shell-icon"><SearchIcon /></SearchButton>
      <MoreButton company={company} sections={support} path={path} className="shell-link" onChangeCompany={onChangeCompany}>
        <span>{t('Más')}</span><ChevronDownIcon />
      </MoreButton>
    </header>
  )
}

export function PhoneNav({ company, main, support, path, onChangeCompany }: Props) {
  const [reports] = main.filter((section) => section.id === 'reports')
  const more = { company, sections: [reports, ...support], path, onChangeCompany }
  return (
    <>
      <header className="shell topbar">
        <Brand company={company} mark />
        <MoreButton {...more} className="topbar-company">
          {company.is_example
            ? <span className="example-name"><span>{company.name}</span><ExampleTag company={company} /></span>
            : <span>{company.name}</span>}
          <ChevronDownIcon />
        </MoreButton>
        <SearchButton company={company} className="shell-icon"><SearchIcon /></SearchButton>
      </header>
      <nav aria-label={t('Secciones')} className="tabbar">
        {main.filter((section) => section !== reports).map((section) => (
          <SectionLink key={section.id} company={company} section={section} path={path} className="tab" icon />
        ))}
        <MoreButton {...more} className="tab" marked><MoreIcon /><span>{t('Más')}</span></MoreButton>
      </nav>
    </>
  )
}

/** Las pantallas de la sección abierta, si tiene más de una. */
export function SubNav({ company, main, support, path }: Omit<Props, 'onChangeCompany'>) {
  const link = useScreenLink(company)
  const section = sectionOf([...main, ...support], path)
  const row = useRef<HTMLDivElement>(null)
  // En un móvil no caben todas: la abierta no puede quedar fuera de la vista.
  const pages = section?.pages.length ?? 0
  useEffect(() => {
    const open = row.current?.querySelector<HTMLElement>('[aria-current]')
    if (row.current && open) row.current.scrollLeft = open.offsetLeft - (row.current.clientWidth - open.offsetWidth) / 2
  }, [path, pages])
  if (!section || section.pages.length < 2) return null
  return (
    <nav className="shell subnav" aria-label={t('Pantallas de {name}', { name: section.label })}>
      <div className="subnav-inner" ref={row}>
        {section.pages.map((page) => (
          <Link key={page.path} to={link(page.path)} className="subnav-link"
                aria-current={page.path === path ? 'page' : path.startsWith(`${page.path}/`) && page.path === '/datos/cargas' ? 'true' : undefined}>
            {page.label}
            {page.path === '/avisos' && <AlertCount company={company} />}
          </Link>
        ))}
      </div>
    </nav>
  )
}

function SectionNav({ company, sections, path, label, className = '' }: {
  company: Company, sections: Section[], path: string, label?: string, className?: string,
}) {
  return (
    <nav aria-label={label ?? t('Secciones')} className={`shell-nav ${className}`.trim()}>
      {sections.map((section) => (
        <SectionLink key={section.id} company={company} section={section} path={path} className="shell-link" />
      ))}
    </nav>
  )
}

function SectionLink({ company, section, path, className, icon = false }: {
  company: Company, section: Section, path: string, className: string, icon?: boolean,
}) {
  const link = useScreenLink(company)
  const [first] = section.pages
  const open = sectionOf([section], path) !== undefined
  return (
    // «page» si es esa misma pantalla; «true» si es otra de la sección.
    <Link to={link(first.path)} className={className} aria-current={first.path === path ? 'page' : open || undefined}>
      {icon && section.icon}<span>{section.label}</span>
      {section.id === 'today' && <AlertCount company={company} />}
    </Link>
  )
}

/** «Más»: las secciones que no caben a la vista, la empresa y la sesión. */
function MoreButton({ company, sections, path, className, marked = false, onChangeCompany, children }: {
  company: Company, sections: Section[], path: string, className: string, marked?: boolean,
  onChangeCompany: () => void, children: ReactNode,
}) {
  const [open, setOpen] = useSheet()
  const link = useScreenLink(company)
  const inside = sectionOf(sections, path) !== undefined
  return (
    <>
      <button type="button" className={className} aria-haspopup="dialog" aria-expanded={open}
              aria-current={(marked && inside) || undefined} onClick={() => setOpen(true)}>
        {children}
      </button>
      {open && (
        <Sheet title={t('Más')} onClose={() => setOpen(false)}>
          <nav aria-label={t('Más secciones')} className="sheet-nav">
            {sections.map((section) => (
              <div key={section.id} role="group" aria-label={section.label} className="sheet-group">
                {section.pages.length > 1 && <strong>{section.label}</strong>}
                {section.pages.map((page) => (
                  <Link key={page.path} to={link(page.path)} className="nav-link" aria-current={page.path === path ? 'page' : undefined}>
                    {page.label}
                  </Link>
                ))}
              </div>
            ))}
          </nav>
          <CompanyBox company={company} onChangeCompany={onChangeCompany} />
          <SessionMenu />
        </Sheet>
      )}
    </>
  )
}

/** Si el panel está abierto. Al ir a otra página, se cierra. */
function useSheet() {
  const { key } = useLocation()
  const state = useState(false)
  const setOpen = state[1]
  useEffect(() => setOpen(false), [key, setOpen])
  return state
}

function Brand({ company, mark = false }: { company: Company, mark?: boolean }) {
  const link = useScreenLink(company)
  return (
    <Link to={link('')} className="brand" aria-label={t('InsightFlow, ir a «Hoy»')}>
      <BrandMark />
      {!mark && <span>InsightFlow</span>}
    </Link>
  )
}

/** La empresa y la sesión, en un ordenador. */
function CompanyMenu({ company, onChangeCompany }: { company: Company, onChangeCompany: () => void }) {
  return (
    <Popover title={t('Empresa y cuenta')} className="shell-company"
             label={<><span>{company.name}</span><ExampleTag company={company} /></>}>
      <CompanyBox company={company} onChangeCompany={onChangeCompany} />
      <SessionMenu />
    </Popover>
  )
}

function CompanyBox({ company, onChangeCompany }: { company: Company, onChangeCompany: () => void }) {
  return (
    <div className="company-box">
      <div className="company-box-text">
        <strong>{company.name}</strong>
        <ExampleTag company={company} />
        <span className="muted">{ROLE_LABELS[company.role]} · {company.timezone}</span>
      </div>
      <button type="button" className="btn btn-secondary btn-sm" onClick={onChangeCompany}>{t('Cambiar de empresa')}</button>
    </div>
  )
}
