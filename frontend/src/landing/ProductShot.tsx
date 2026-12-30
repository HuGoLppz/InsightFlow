/**
 * Una pantalla de la aplicación: la imagen que toca según el tamaño y el modo claro u
 * oscuro. Las cuatro versiones de cada una las genera `npm run demo:presentacion`
 * (demo/presentacion.spec.ts), así que siguen a la aplicación cuando cambia.
 */

const files = import.meta.glob<string>('./images/*.webp', { eager: true, query: '?url', import: 'default' })

export type ShotName = 'hoy' | 'productos' | 'perdidos' | 'retencion' | 'devoluciones' | 'paises'

/** El tamaño al que se hicieron, para reservar su sitio antes de que carguen. */
const WIDE = [1120, 700]
const PHONE = [390, 640]

export function ProductShot({ name, alt }: { name: ShotName, alt: string }) {
  const url = (size: 'wide' | 'phone', scheme: 'light' | 'dark') => files[`./images/${name}-${size}-${scheme}.webp`]
  return (
    <picture className="lp-shot">
      <source media="(max-width: 599px) and (prefers-color-scheme: dark)" srcSet={url('phone', 'dark')}
              width={PHONE[0]} height={PHONE[1]} />
      <source media="(max-width: 599px)" srcSet={url('phone', 'light')} width={PHONE[0]} height={PHONE[1]} />
      <source media="(prefers-color-scheme: dark)" srcSet={url('wide', 'dark')} width={WIDE[0]} height={WIDE[1]} />
      <img src={url('wide', 'light')} alt={alt} width={WIDE[0]} height={WIDE[1]} loading="lazy" decoding="async" />
    </picture>
  )
}
