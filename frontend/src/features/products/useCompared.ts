import { useState } from 'react'

/** Con más líneas, el gráfico no se lee (D54). La API tampoco admite más. */
export const MAX_COMPARED = 5

/**
 * Lo elegido para comparar. Cada elemento conserva su color (`slot`, de 1 a 5)
 * mientras siga elegido, aunque se quiten otros.
 */
export function useCompared() {
  const [slots, setSlots] = useState<(string | null)[]>(() => Array<string | null>(MAX_COMPARED).fill(null))
  const items = slots.flatMap((key, i) => (key === null ? [] : [{ key, slot: i + 1 }]))
  return {
    items,
    has: (key: string) => slots.includes(key),
    full: items.length === MAX_COMPARED,
    toggle: (key: string) => setSlots((old) => {
      const at = old.includes(key) ? old.indexOf(key) : old.indexOf(null)
      return old.map((current, i) => (i !== at ? current : current === key ? null : key))
    }),
    clear: () => setSlots(Array<string | null>(MAX_COMPARED).fill(null)),
  }
}

export type Compared = ReturnType<typeof useCompared>
