/** El peso más alto de una columna: sus barras se miden contra él, y no contra 100. */
export function largest(rows: readonly { share_pct: string | null }[]): number {
  return Math.max(0, ...rows.map((row) => Number(row.share_pct ?? 0)))
}
