/**
 * Una pantalla de la aplicación: la imagen que toca según el tamaño y el modo claro u
 * oscuro. Las cuatro versiones de cada una las genera `npm run demo:capturas`
 * (demo/portada.ts), así que siguen a la aplicación cuando cambia.
 */

const files = import.meta.glob<string>('./images/*.webp', { eager: true, query: '?url', import: 'default' })

export type ShotName = 'panel' | 'productos' | 'perdidos' | 'retencion' | 'devoluciones' | 'paises'

/** El tamaño al que se hicieron, para reservar su sitio antes de que carguen. */
const SIZES = {
  panel: { wide: [1320, 860], phone: [390, 760] },
  analysis: { wide: [860, 492], phone: [358, 520] },
}

type Props = {
  name: ShotName
  alt: string
  className?: string
  /** La que se ve nada más abrir la página: se pide la primera. */
  first?: boolean
}

export function ProductShot({ name, alt, className = '', first = false }: Props) {
  const url = (size: 'wide' | 'phone', scheme: 'light' | 'dark') => files[`./images/${name}-${size}-${scheme}.webp`]
  const { wide, phone } = name === 'panel' ? SIZES.panel : SIZES.analysis
  return (
    <picture className={`lp-shot ${className}`}>
      <source media="(max-width: 599px) and (prefers-color-scheme: dark)" srcSet={url('phone', 'dark')}
              width={phone[0]} height={phone[1]} />
      <source media="(max-width: 599px)" srcSet={url('phone', 'light')} width={phone[0]} height={phone[1]} />
      <source media="(prefers-color-scheme: dark)" srcSet={url('wide', 'dark')} width={wide[0]} height={wide[1]} />
      <img src={url('wide', 'light')} alt={alt} width={wide[0]} height={wide[1]}
           loading={first ? 'eager' : 'lazy'} fetchPriority={first ? 'high' : 'auto'} decoding="async" />
    </picture>
  )
}
