import { useEffect } from 'react'
import { useMetronome, type TimeSignature } from './hooks/useMetronome'
import { useTapTempo } from './hooks/useTapTempo'
import './App.css'

const SIGNATURES: TimeSignature[] = [2, 3, 4, 6]

export default function App() {
  const {
    bpm,
    setBpm,
    nudgeBpm,
    playing,
    toggle,
    beatsPerBar,
    setBeatsPerBar,
    currentBeat,
    volume,
    setVolume,
  } = useMetronome()

  const { tap, flash } = useTapTempo(setBpm)

  const swingSeconds = (60 / bpm) * 2

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'BUTTON') return
      if (e.code === 'Space') {
        e.preventDefault()
        toggle()
      } else if (e.code === 'ArrowUp') {
        e.preventDefault()
        nudgeBpm(e.shiftKey ? 5 : 1)
      } else if (e.code === 'ArrowDown') {
        e.preventDefault()
        nudgeBpm(e.shiftKey ? -5 : -1)
      } else if (e.key === 't' || e.key === 'T') {
        tap()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [toggle, nudgeBpm, tap])

  return (
    <div className="app" data-playing={playing}>
      <div className="atmosphere" aria-hidden="true" />

      <header className="brand">
        <h1 className="logo">TOCK</h1>
        <p className="tagline">Feel the beat. Keep it honest.</p>
      </header>

      <main className="stage">
        <div
          className="pendulum"
          style={{ ['--swing' as string]: `${swingSeconds}s` }}
          data-active={playing}
        >
          <div className="pendulum-arc">
            <div className="pendulum-arm">
              <span className="pendulum-weight" data-beat={playing} />
            </div>
          </div>
          <div className="pendulum-pivot" />
        </div>

        <div className="bpm-block" aria-live="polite">
          <span className="bpm-label">BPM</span>
          <div className="bpm-row">
            <button
              type="button"
              className="bpm-step"
              onClick={() => nudgeBpm(-1)}
              aria-label="BPM 1 감소"
            >
              −
            </button>
            <output className="bpm-value" htmlFor="bpm-slider">
              {bpm}
            </output>
            <button
              type="button"
              className="bpm-step"
              onClick={() => nudgeBpm(1)}
              aria-label="BPM 1 증가"
            >
              +
            </button>
          </div>
          <input
            id="bpm-slider"
            className="bpm-slider"
            type="range"
            min={40}
            max={240}
            value={bpm}
            onChange={(e) => setBpm(Number(e.target.value))}
            aria-label="BPM"
          />
        </div>

        <div className="beats" role="list" aria-label="박자">
          {Array.from({ length: beatsPerBar }, (_, i) => (
            <span
              key={i}
              role="listitem"
              className="beat-dot"
              data-active={playing && currentBeat === i}
              data-accent={i === 0}
            />
          ))}
        </div>

        <div className="controls">
          <button
            type="button"
            className="play"
            onClick={toggle}
            aria-pressed={playing}
          >
            {playing ? 'Stop' : 'Start'}
          </button>

          <button
            type="button"
            className="tap"
            data-flash={flash}
            onClick={tap}
          >
            Tap
          </button>
        </div>

        <div className="meta">
          <fieldset className="signature">
            <legend>Time</legend>
            <div className="signature-row">
              {SIGNATURES.map((sig) => (
                <button
                  key={sig}
                  type="button"
                  className="sig-btn"
                  data-active={beatsPerBar === sig}
                  onClick={() => setBeatsPerBar(sig)}
                  aria-pressed={beatsPerBar === sig}
                >
                  {sig === 6 ? '6/8' : `${sig}/4`}
                </button>
              ))}
            </div>
          </fieldset>

          <label className="volume">
            <span>Vol</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.01}
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              aria-label="볼륨"
            />
          </label>
        </div>
      </main>
    </div>
  )
}
