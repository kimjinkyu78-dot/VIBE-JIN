const TOKEN_KEY = 'autobot_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  const res = await fetch(path, { ...init, headers })
  if (res.status === 401) {
    setToken(null)
    throw new Error('Unauthorized')
  }
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || res.statusText)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export type AvgLevel = { price_offset_pct: number; size_pct: number }

export type StrategySettings = {
  symbols: string[]
  betting_amount_usdt: number
  entry_size_pct: number
  max_averages: number
  avg_levels: AvgLevel[]
  tp_activate_roi_pct: number
  tp_peak_drawdown_pct: number
  sl_roi_pct: number
  reentry_pct: number
  session_entry_time: string
  session_exit_time: string
  reentry_cutoff_hours: number
  leverage: number
  margin_mode: string
  trading_mode: string
  bot_enabled: boolean
  mainnet_confirmed: boolean
  bybit_api_key: string
  bybit_api_secret: string
  updated_at?: string | null
}

export type Position = {
  id: number
  symbol: string
  side: string
  status: string
  entry_price: number
  qty: number
  avg_fills: number
  peak_roi: number
  current_roi: number
  last_exit_price: number | null
  reentry_armed: boolean
}

export type Dashboard = {
  status: {
    running: boolean
    dry_run: boolean
    trading_mode: string
    bot_enabled: boolean
    session: {
      id: number | null
      status: string | null
      started_at: string | null
      ends_at: string | null
    }
    positions: Position[]
    now_kst: string
  }
  settings: StrategySettings
}

export type TradeLog = {
  id: number
  level: string
  category: string
  message: string
  symbol: string | null
  created_at: string | null
}

export async function login(username: string, password: string) {
  const body = new URLSearchParams()
  body.set('username', username)
  body.set('password', password)
  const res = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body,
  })
  if (!res.ok) throw new Error('Login failed')
  const data = (await res.json()) as { access_token: string }
  setToken(data.access_token)
}

export const api = {
  dashboard: () => request<Dashboard>('/api/dashboard'),
  settings: () => request<StrategySettings>('/api/settings'),
  updateSettings: (body: Partial<StrategySettings>) =>
    request<StrategySettings>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(body),
    }),
  start: () => request<{ running: boolean; message: string }>('/api/bot/start', { method: 'POST' }),
  stop: () => request<{ running: boolean; message: string }>('/api/bot/stop', { method: 'POST' }),
  emergencyClose: () => request<{ message: string }>('/api/bot/emergency-close', { method: 'POST' }),
  openSession: () => request<Record<string, unknown>>('/api/bot/open-session', { method: 'POST' }),
  closeSession: () => request<{ message: string }>('/api/bot/close-session', { method: 'POST' }),
  logs: (limit = 100) => request<TradeLog[]>(`/api/logs?limit=${limit}`),
}
