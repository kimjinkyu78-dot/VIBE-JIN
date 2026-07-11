import { useCallback, useRef, useState } from 'react'

/** Tap tempo: averages recent intervals between taps. */
export function useTapTempo(onTempo: (bpm: number) => void) {
  const tapsRef = useRef<number[]>([])
  const [flash, setFlash] = useState(false)

  const tap = useCallback(() => {
    const now = performance.now()
    const taps = tapsRef.current
    if (taps.length && now - taps[taps.length - 1] > 2000) {
      tapsRef.current = []
    }
    tapsRef.current.push(now)
    const recent = tapsRef.current.slice(-5)

    setFlash(true)
    window.setTimeout(() => setFlash(false), 120)

    if (recent.length < 2) return

    let total = 0
    for (let i = 1; i < recent.length; i++) {
      total += recent[i] - recent[i - 1]
    }
    const avg = total / (recent.length - 1)
    const bpm = Math.round(60000 / avg)
    onTempo(Math.min(240, Math.max(40, bpm)))
  }, [onTempo])

  return { tap, flash }
}
