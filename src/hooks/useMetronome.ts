import { useCallback, useEffect, useRef, useState } from 'react'

export type TimeSignature = 2 | 3 | 4 | 6

const LOOKAHEAD_MS = 25
const SCHEDULE_AHEAD = 0.12

function createClick(
  ctx: AudioContext,
  time: number,
  accent: boolean,
  volume: number,
) {
  const osc = ctx.createOscillator()
  const gain = ctx.createGain()

  osc.type = 'sine'
  osc.frequency.value = accent ? 1320 : 880

  const peak = accent ? 0.45 * volume : 0.28 * volume
  gain.gain.setValueAtTime(0.0001, time)
  gain.gain.exponentialRampToValueAtTime(peak, time + 0.002)
  gain.gain.exponentialRampToValueAtTime(0.0001, time + (accent ? 0.07 : 0.045))

  osc.connect(gain)
  gain.connect(ctx.destination)
  osc.start(time)
  osc.stop(time + 0.09)
}

export function useMetronome() {
  const [bpm, setBpm] = useState(100)
  const [playing, setPlaying] = useState(false)
  const [beatsPerBar, setBeatsPerBar] = useState<TimeSignature>(4)
  const [currentBeat, setCurrentBeat] = useState(0)
  const [volume, setVolume] = useState(0.85)

  const audioRef = useRef<AudioContext | null>(null)
  const nextNoteTimeRef = useRef(0)
  const beatRef = useRef(0)
  const timerRef = useRef<number | null>(null)
  const bpmRef = useRef(bpm)
  const beatsRef = useRef(beatsPerBar)
  const volumeRef = useRef(volume)
  const playingRef = useRef(playing)

  useEffect(() => {
    bpmRef.current = bpm
  }, [bpm])
  useEffect(() => {
    beatsRef.current = beatsPerBar
  }, [beatsPerBar])
  useEffect(() => {
    volumeRef.current = volume
  }, [volume])
  useEffect(() => {
    playingRef.current = playing
  }, [playing])

  const ensureAudio = useCallback(async () => {
    if (!audioRef.current) {
      audioRef.current = new AudioContext()
    }
    if (audioRef.current.state === 'suspended') {
      await audioRef.current.resume()
    }
    return audioRef.current
  }, [])

  const schedule = useCallback(() => {
    const ctx = audioRef.current
    if (!ctx) return

    while (nextNoteTimeRef.current < ctx.currentTime + SCHEDULE_AHEAD) {
      const beat = beatRef.current
      const accent = beat === 0
      createClick(ctx, nextNoteTimeRef.current, accent, volumeRef.current)

      const beatForUi = beat
      const delay = Math.max(
        0,
        (nextNoteTimeRef.current - ctx.currentTime) * 1000,
      )
      window.setTimeout(() => {
        if (playingRef.current) setCurrentBeat(beatForUi)
      }, delay)

      const secondsPerBeat = 60.0 / bpmRef.current
      nextNoteTimeRef.current += secondsPerBeat
      beatRef.current = (beat + 1) % beatsRef.current
    }
  }, [])

  const stopScheduler = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
  }, [])

  const start = useCallback(async () => {
    const ctx = await ensureAudio()
    beatRef.current = 0
    setCurrentBeat(0)
    nextNoteTimeRef.current = ctx.currentTime + 0.06
    setPlaying(true)
    stopScheduler()
    schedule()
    timerRef.current = window.setInterval(schedule, LOOKAHEAD_MS)
  }, [ensureAudio, schedule, stopScheduler])

  const stop = useCallback(() => {
    stopScheduler()
    setPlaying(false)
    setCurrentBeat(0)
    beatRef.current = 0
  }, [stopScheduler])

  const toggle = useCallback(() => {
    if (playingRef.current) stop()
    else void start()
  }, [start, stop])

  useEffect(() => () => stopScheduler(), [stopScheduler])

  const nudgeBpm = useCallback((delta: number) => {
    setBpm((v) => Math.min(240, Math.max(40, v + delta)))
  }, [])

  const setBpmClamped = useCallback((value: number) => {
    setBpm(Math.min(240, Math.max(40, Math.round(value))))
  }, [])

  return {
    bpm,
    setBpm: setBpmClamped,
    nudgeBpm,
    playing,
    toggle,
    stop,
    beatsPerBar,
    setBeatsPerBar,
    currentBeat,
    volume,
    setVolume,
  }
}
