/**
 * La navegación de una empresa, con una forma por tipo de pantalla (T51):
 *
 *   ordenador  barra lateral con la empresa, las secciones y la sesión
 *   tablet     columna estrecha con las secciones; la empresa y la sesión, en «Cuenta»
 *   móvil      barra inferior con cuatro secciones; el resto, la empresa y la sesión, en «Más»
 */

import { useEffect, useId, useRef, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router'
import type { Company } from '../../api/types'
import { BrandMark } from '../../components/BrandMark'
import { ChevronDownIcon, MoreIcon, SearchIcon } from '../../components/icons'
import { Sheet } from '../../components/Sheet'
import { ROLE_LABELS } from '../../labels'
import { SessionMenu } from '../auth/SessionMenu'
import { SearchBox } from '../search/SearchBox'
import { SearchButton } from '../search/SearchButton'
import { useSearchShortcut } from '../search/useSearchShortcut'
import { AlertCount } from '../alerts/AlertCount'
import { useOriginValues } from '../origins/useOriginValues'
import { phoneSections, sectionGroups, type Section } from './sections'
import { ExampleTag } from '../example/ExampleTag'
import { t } from '../../i18n'

type Props = {
  company: Company
  /** La dirección de la empresa, de la que cuelgan sus secciones. */
  base: string
  onChangeCompany: () => void
}

export function Sidebar({ company, base, onChangeCompany }: Props) {
  const search = useRef<HTMLInputElement>(null)
  useSearchShortcut(() => { search.current?.focus(); search.current?.select() })
  const hasOrigins = useHasOrigins(company)
  return (
    <aside className="sidebar">
      <Brand base={base} />
      <CompanyBox company={company} onChangeCompany={onChangeCompany} />
      <SearchBox key={company.id} company={company} inputRef={search} />
      <nav aria-label={t('Secciones')} className="sidebar-nav">
        {sectionGroups(company, hasOrigins).map((group) => (
          <SectionGroupList key={group.title} title={group.title} sections={group.sections} base={base} company={company} />
        ))}
      </nav>
      <SessionMenu collapsible />
    </aside>
  )
}

function SectionGroupList({ title, sections, base, company }: { title: string, sections: Section[], base: string, company: Company }) {
  const id = useId()
  return (
    <div role="group" aria-labelledby={id} className="nav-group">
      <span id={id} className="nav-group-title">{title}</span>
      {sections.map((section) => <SectionLink key={section.path} section={section} base={base} company={company} />)}
    </div>
  )
}

export function Rail({ company, base, onChangeCompany }: Props) {
  const [open, setOpen] = useSheet()
  const hasOrigins = useHasOrigins(company)
  return (
    <>
      <aside className="rail">
        <Link to={base} className="rail-brand" aria-label={t('InsightFlow, panel general')}><BrandMark /></Link>
        <SearchButton company={company} className="tab">
          <SearchIcon /><span>{t('Buscar')}</span>
        </SearchButton>
        <nav aria-label={t('Secciones')} className="rail-nav">
          {sectionGroups(company, hasOrigins).flatMap((group) => group.sections).map((section) => (
            <SectionLink key={section.path} section={section} base={base} company={company} short />
          ))}
        </nav>
        <button type="button" className="tab" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)}>
          <CompanyInitial name={company.name} />
          <span>{t('Cuenta')}</span>
        </button>
      </aside>
      {open && (
        <Sheet title={t('Cuenta')} onClose={() => setOpen(false)}>
          <CompanyBox company={company} onChangeCompany={onChangeCompany} />
          <SessionMenu />
        </Sheet>
      )}
    </>
  )
}

export function PhoneBar({ company, base, onChangeCompany }: Props) {
  const [open, setOpen] = useSheet()
  const { pathname } = useLocation()
  const { bar, more } = phoneSections(company, useHasOrigins(company))
  const inMore = more.some((section) => pathname.startsWith(base + section.path))
  return (
    <>
      <header className="topbar">
        <Brand base={base} />
        <SearchButton company={company} className="topbar-search">
          <SearchIcon />
        </SearchButton>
        <button type="button" className="topbar-company" aria-haspopup="dialog" onClick={() => setOpen(true)}>
          {company.is_example
            ? <span className="example-name"><span>{company.name}</span><ExampleTag company={company} /></span>
            : <span>{company.name}</span>}
          <ChevronDownIcon />
        </button>
      </header>
      <nav aria-label={t('Secciones')} className="tabbar">
        {bar.map((section) => <SectionLink key={section.path} section={section} base={base} company={company} short />)}
        <button type="button" className="tab" aria-haspopup="dialog" aria-expanded={open}
                aria-current={inMore || undefined} onClick={() => setOpen(true)}>
          <MoreIcon /><span>{t('Más')}</span><AlertCount company={company} />
        </button>
      </nav>
      {open && (
        <Sheet title={t('Más')} onClose={() => setOpen(false)}>
          <nav aria-label={t('Más secciones')} className="sheet-nav">
            {more.map((section) => <SectionLink key={section.path} section={section} base={base} company={company} />)}
          </nav>
          <CompanyBox company={company} onChangeCompany={onChangeCompany} />
          <SessionMenu />
        </Sheet>
      )}
    </>
  )
}

function useHasOrigins(company: Company): boolean {
  return (useOriginValues(company).data?.dimensions.length ?? 0) > 0
}

/** Si el panel está abierto. Al ir a otra página, se cierra. */
function useSheet() {
  const { key } = useLocation()
  const state = useState(false)
  const setOpen = state[1]
  useEffect(() => setOpen(false), [key, setOpen])
  return state
}

function SectionLink({ section, base, company, short = false }: { section: Section, base: string, company: Company, short?: boolean }) {
  const text = (short && section.short) || section.label
  return (
    <NavLink to={base + section.path} end={section.path === ''} className={short ? 'tab' : 'nav-link'}
             aria-label={text === section.label ? undefined : section.label}>
      {section.icon}<span>{text}</span>
      {section.path === '/avisos' && <AlertCount company={company} />}
    </NavLink>
  )
}

function Brand({ base }: { base: string }) {
  return (
    <Link to={base} className="brand" aria-label={t('InsightFlow, panel general')}>
      <BrandMark />
      <span>InsightFlow</span>
    </Link>
  )
}

function CompanyInitial({ name }: { name: string }) {
  return <span className="company-initial" aria-hidden="true">{name.trim().charAt(0).toUpperCase()}</span>
}

function CompanyBox({ company, onChangeCompany }: { company: Company, onChangeCompany: () => void }) {
  return (
    <div className="company-box">
      <CompanyInitial name={company.name} />
      <div className="company-box-text">
        <strong>{company.name}</strong>
        <ExampleTag company={company} />
        <span className="muted">{ROLE_LABELS[company.role]} · {company.timezone}</span>
      </div>
      <button type="button" className="btn btn-secondary btn-sm" onClick={onChangeCompany}>{t('Cambiar de empresa')}</button>
    </div>
  )
}
