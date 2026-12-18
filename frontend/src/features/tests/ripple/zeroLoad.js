/** A percentage labelled 0% always means zero load; arbitrary current points are unaffected. */
export function normalizeRippleZeroLoad({ pdPcts, pdRows, qcRows, ufcsCurrents }) {
  const indices = pdPcts.value.flatMap((column, index) => column.val === 0 ? [index] : [])
  for (const values of [...pdRows.value.map(row => row.currents), ...qcRows.value.map(row => row.currents), ufcsCurrents.value]) {
    if (!Array.isArray(values)) continue
    for (const index of indices) values[index] = 0
  }
}
