import { asSentence } from '../format'
import { AlertIcon } from './icons'

/** Un error para el usuario, anunciado por los lectores de pantalla. */
export function ErrorMessage({ error }: { error: Error | null }) {
  if (!error) return null
  return (
    <div role="alert" className="alert">
      <AlertIcon />
      <p>{asSentence(error.message)}</p>
    </div>
  )
}
