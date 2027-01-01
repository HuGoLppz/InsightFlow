/**
 * Quién responde de esta instalación, para los textos legales (D147). Sale de `.env`, y no del código:
 * son los datos de quien la publica. Sin el nombre, el identificador fiscal, la dirección y el correo no se enlazan.
 */

const env = (value: unknown) => (typeof value === 'string' && value.trim()) || null

export const OWNER = {
  name: env(import.meta.env.VITE_LEGAL_NAME),
  taxId: env(import.meta.env.VITE_LEGAL_ID),
  address: env(import.meta.env.VITE_LEGAL_ADDRESS),
  hosting: env(import.meta.env.VITE_LEGAL_HOSTING),
  email: env(import.meta.env.VITE_CONTACT_EMAIL),
}

export type Owner = typeof OWNER

export const isComplete = (owner: Owner) => Boolean(owner.name && owner.taxId && owner.address && owner.email)

export const legalReady = isComplete(OWNER)
