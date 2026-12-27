/**
 * Descargar los correos de una lista de clientes para Mailchimp o Klaviyo (D107). Solo lo ven
 * el propietario y los administradores. Aquí nunca se enseña un correo: solo cuántos hay.
 *
 * Está plegado, y no se cuenta nada hasta abrirlo.
 */

import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { ContactFormat, ContactList } from '../../api/client'
import type { Company, Contacts } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { saveFile } from '../../components/saveFile'
import { formatInteger } from '../../format'
import { canExportContacts } from '../../permissions'
import { t, options, tx } from '../../i18n'

const FORMATS = options<{ id: ContactFormat, label: string }, 'label'>([
  { id: 'mailchimp', label: 'Descargar para Mailchimp' },
  { id: 'klaviyo', label: 'Descargar para Klaviyo' },
], 'label')

export function ContactDownload({ company, list, title }: {
  company: Company, list: ContactList,
  title: string,
}) {
  const api = useApi()
  const [open, setOpen] = useState(false)
  const allowed = canExportContacts(company)
  const contacts = useQuery({
    queryKey: ['contacts', company.id, list],
    queryFn: () => api.countContacts(company.id, list),
    enabled: allowed && open,
  })
  const download = useMutation({
    mutationFn: (format: ContactFormat) => api.downloadContacts(company.id, list, format),
    onSuccess: ({ blob, filename }) => saveFile(blob, filename),
  })
  if (!allowed) return null

  return (
    <details className="card contact-download" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>{title}</summary>
      <div className="stack-sm">
        <ErrorMessage error={contacts.error ?? download.error} />
        {contacts.isLoading && <p className="muted">{t('Contando los correos…')}</p>}
        {contacts.data && <Counts contacts={contacts.data} />}
        {contacts.data && contacts.data.addresses > 0 && (
          <>
            <p className="notice notice-warn">
              {t('Para enviarles publicidad necesitas su consentimiento. InsightFlow no sabe quién lo ha dado: compruébalo antes de usar la lista, y quita a quien se haya dado de baja.')}
            </p>
            <div className="contact-buttons">
              {FORMATS.map(({ id, label }) => (
                <button key={id} type="button" className="btn btn-secondary" disabled={download.isPending}
                        onClick={() => download.mutate(id)}>
                  {label}
                </button>
              ))}
            </div>
            <p className="muted small">
              {t('Es un archivo CSV con un correo por línea, que subes tú: InsightFlow no se conecta con esos servicios. De cada cliente va el correo de su compra más reciente que lo traiga.')}
            </p>
          </>
        )}
      </div>
    </details>
  )
}

function Counts({ contacts }: { contacts: Contacts }) {
  const { customers, with_email, without_email, addresses } = contacts
  if (customers === 0) return <p>{t('No hay clientes en esta lista.')}</p>
  if (with_email === 0) {
    return (
      <p>
        {t('Ningún cliente de esta lista tiene correo. Para tenerlo, indica la columna del correo en el perfil de importación. Para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
      </p>
    )
  }
  return (
    <>
      <dl className="contact-counts">
        <div><dt>{t('Clientes con correo')}</dt><dd className="num">{formatInteger(with_email)}</dd></div>
        <div><dt>{t('Clientes sin correo, que no van en el archivo')}</dt><dd className="num">{formatInteger(without_email)}</dd></div>
      </dl>
      {addresses < with_email && (
        <p>
          {tx('Varios clientes comparten correo. Correos distintos en el archivo: <b>{addresses}</b>.',
              { addresses: formatInteger(addresses), b: (text) => <strong className="num">{text}</strong> })}
        </p>
      )}
    </>
  )
}
