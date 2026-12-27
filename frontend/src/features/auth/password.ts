import { t } from '../../i18n'

/** La longitud mínima de una contraseña nueva (D58). La que vale es la comprobación de la API. */
export const MIN_PASSWORD_LENGTH = 12
export const passwordHint = () =>
  t('Al menos {min} caracteres. Una frase es más fácil de recordar.', { min: MIN_PASSWORD_LENGTH })
