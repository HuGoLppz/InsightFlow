import { useEffect, useState } from 'react'

/** El apartado que se está leyendo, para marcarlo en el menú: el que cruza el centro de la pantalla. */
export function useCurrentSection(hrefs: string[]): string | null {
  const [current, setCurrent] = useState<string | null>(null)
  const list = hrefs.join(' ')
  useEffect(() => {
    if (!('IntersectionObserver' in window)) return
    const crossing = new Set<string>()
    const observer = new IntersectionObserver((entries) => {
      for (const { target, isIntersecting } of entries) {
        if (isIntersecting) crossing.add(`#${target.id}`)
        else crossing.delete(`#${target.id}`)
      }
      setCurrent(list.split(' ').find((href) => crossing.has(href)) ?? null)
    }, { rootMargin: '-45% 0px -55% 0px' })
    for (const href of list.split(' ')) {
      const section = document.querySelector(href)
      if (section) observer.observe(section)
    }
    return () => observer.disconnect()
  }, [list])
  return current
}
