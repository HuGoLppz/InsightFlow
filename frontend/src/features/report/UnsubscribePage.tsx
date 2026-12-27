/**
 * El enlace «dejar de recibir este correo» (D90). Es pública y no hace nada al abrirse: los
 * antivirus abren los enlaces de los correos. El token llega detrás de «#».
 */

import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useLocation } from 'react-router'
import { useApi } from '../../api/context'
import { ErrorMessage } from '../../components/ErrorMessage'
import { AuthLayout } from '../auth/AuthLayout'

export function UnsubscribePage() {
  const api = useApi()
  const token = useLocation().hash.slice(1)
  const info = useQuery({
    queryKey: ['report-unsubscribe', token],
    queryFn: () => api.getUnsubscribeInfo(token),
    enabled: token !== '',
    retry: false,
  })
  const leave = useMutation({ mutationFn: () => api.unsubscribeReport(token) })

  return (
    <AuthLayout titleId="unsubscribe-title"
                note={<Link to="/entrar" className="touch-link">Entrar en InsightFlow</Link>}>
      <h1 id="unsubscribe-title">Informe por correo</h1>
      {token === '' && <p>Este enlace está incompleto: cópialo entero desde el correo.</p>}
      {info.isPending && token !== '' && <p className="muted">Cargando…</p>}
      <ErrorMessage error={info.error ?? leave.error} />
      {leave.isSuccess
        ? <p role="status">Hecho. Ya no recibirás este correo.</p>
        : info.data && (
          <>
            {info.data.report
              ? (
                <p>
                  Recibes {info.data.frequency === 'weekly' ? 'cada semana' : 'cada mes'} el Excel del informe{' '}
                  «{info.data.report}» de <strong>{info.data.company}</strong>. ¿Quieres dejar de recibirlo?
                </p>
              )
              : (
                <p>
                  Recibes {info.data.frequency === 'weekly' ? 'cada semana' : 'cada mes'} el informe de{' '}
                  <strong>{info.data.company}</strong>. ¿Quieres dejar de recibirlo?
                </p>
              )}
            <button type="button" className="btn btn-primary" disabled={leave.isPending}
                    onClick={() => leave.mutate()}>
              Dejar de recibirlo
            </button>
          </>
        )}
    </AuthLayout>
  )
}
