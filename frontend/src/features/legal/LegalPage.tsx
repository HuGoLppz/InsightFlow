/** Las páginas legales (D147): son públicas. Lo que dicen está en `LegalText.tsx`. */

import { useEffect } from 'react'
import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import { PageHeader } from '../../components/PageHeader'
import { t, useLanguage } from '../../i18n'
import { OWNER, type Owner } from './legal'
import { LegalText, TITLES } from './LegalText'
import './Legal.css'

type Props = { kind: keyof typeof TITLES, owner?: Owner }

export function LegalPage({ kind, owner = OWNER }: Props) {
  const language = useLanguage()
  useEffect(() => { window.scrollTo(0, 0) }, [kind])
  return (
    <main className="legal">
      <PageHeader title={TITLES[kind]} back={<Link to="/" className="brand"><BrandMark /><span>InsightFlow</span></Link>} />
      {language !== 'es' && <p className="notice">{t('Este texto solo está en español, que es el que vale.')}</p>}
      <LegalText kind={kind} owner={owner} />
    </main>
  )
}
