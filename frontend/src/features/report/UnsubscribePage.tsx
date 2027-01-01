/**
 * El enlace «dejar de recibir este correo» (D90). Es pública y no hace nada al abrirse: los
 * antivirus abren los enlaces de los correos. El token llega detrás de «#».
 */

import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useLocation } from 'react-router'
import { useApi } from '../../api/context'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { AuthLayout } from '../auth/AuthLayout'
import { t, tx } from '../../i18n'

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
                note={<Link to="/entrar" className="touch-link">{t('Entrar en InsightFlow')}</Link>}>
      <h1 id="unsubscribe-title">{info.data?.alerts ? t('Avisos por correo') : t('Informe por correo')}</h1>
      {token === '' && <p>{t('Este enlace está incompleto: cópialo entero desde el correo.')}</p>}
      {info.isPending && token !== '' && <Loading />}
      <ErrorMessage error={info.error ?? leave.error} />
      {leave.isSuccess
        ? <p role="status">{t('Hecho. Ya no recibirás este correo.')}</p>
        : info.data && (
          <>
            {info.data.alerts
              ? <p>{tx('Recibes los avisos de <b>{company}</b>. ¿Quieres dejar de recibirlos?', { company: info.data.company, b: (text) => <strong>{text}</strong> })}</p>
              : info.data.report
              ? (
                <p>
                  {info.data.frequency === 'weekly'
                    ? tx('Recibes cada semana el Excel del informe «{report}» de <b>{company}</b>. ¿Quieres dejar de recibirlo?',
                         { report: info.data.report, company: info.data.company, b: (text) => <strong>{text}</strong> })
                    : tx('Recibes cada mes el Excel del informe «{report}» de <b>{company}</b>. ¿Quieres dejar de recibirlo?',
                         { report: info.data.report, company: info.data.company, b: (text) => <strong>{text}</strong> })}
                </p>
              )
              : (
                <p>
                  {info.data.frequency === 'weekly'
                    ? tx('Recibes cada semana el informe de <b>{company}</b>. ¿Quieres dejar de recibirlo?',
                         { company: info.data.company, b: (text) => <strong>{text}</strong> })
                    : tx('Recibes cada mes el informe de <b>{company}</b>. ¿Quieres dejar de recibirlo?',
                         { company: info.data.company, b: (text) => <strong>{text}</strong> })}
                </p>
              )}
            <button type="button" className="btn btn-primary" disabled={leave.isPending}
                    onClick={() => leave.mutate()}>
              {t('Dejar de recibirlo')}
            </button>
          </>
        )}
    </AuthLayout>
  )
}
