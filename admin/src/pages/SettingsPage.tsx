import { useEffect, useState, type FormEvent } from 'react'
import { api, type AvgLevel, type StrategySettings } from '../api'

const DEFAULT_SYMBOLS = ['ETHUSDT', 'XRPUSDT', 'SOLUSDT', 'DOGEUSDT']

export default function SettingsPage() {
  const [form, setForm] = useState<StrategySettings | null>(null)
  const [apiKey, setApiKey] = useState('')
  const [apiSecret, setApiSecret] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    void api
      .settings()
      .then(setForm)
      .catch((e) => setError(e instanceof Error ? e.message : 'Load failed'))
  }, [])

  function update<K extends keyof StrategySettings>(key: K, value: StrategySettings[K]) {
    if (!form) return
    setForm({ ...form, [key]: value })
  }

  function updateLevel(index: number, patch: Partial<AvgLevel>) {
    if (!form) return
    const avg_levels = form.avg_levels.map((level, i) => (i === index ? { ...level, ...patch } : level))
    setForm({ ...form, avg_levels })
  }

  function toggleSymbol(symbol: string) {
    if (!form) return
    const exists = form.symbols.includes(symbol)
    const symbols = exists ? form.symbols.filter((s) => s !== symbol) : [...form.symbols, symbol]
    update('symbols', symbols)
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!form) return
    setMessage('')
    setError('')
    try {
      const body: Partial<StrategySettings> = {
        ...form,
        max_averages: form.avg_levels.length,
      }
      if (apiKey.trim()) body.bybit_api_key = apiKey.trim()
      else delete body.bybit_api_key
      if (apiSecret.trim()) body.bybit_api_secret = apiSecret.trim()
      else delete body.bybit_api_secret
      const saved = await api.updateSettings(body)
      setForm(saved)
      setApiKey('')
      setApiSecret('')
      setMessage('설정이 저장되었습니다.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Save failed')
    }
  }

  if (!form) return <div className="page">{error || '로딩 중...'}</div>

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>전략 설정</h1>
          <p>괄호 수치·종목·세션 시간을 관리자에서 조정합니다.</p>
        </div>
      </header>

      {message && <div className="ok-banner">{message}</div>}
      {error && <div className="error">{error}</div>}

      <form className="settings-form" onSubmit={onSubmit}>
        <section className="panel">
          <h2>종목 선택</h2>
          <div className="chip-row">
            {DEFAULT_SYMBOLS.map((symbol) => (
              <label key={symbol} className="chip">
                <input
                  type="checkbox"
                  checked={form.symbols.includes(symbol)}
                  onChange={() => toggleSymbol(symbol)}
                />
                {symbol}
              </label>
            ))}
          </div>
          <label>
            추가 심볼 (쉼표 구분)
            <input
              value={form.symbols.filter((s) => !DEFAULT_SYMBOLS.includes(s)).join(',')}
              onChange={(e) => {
                const extras = e.target.value
                  .split(',')
                  .map((s) => s.trim().toUpperCase())
                  .filter(Boolean)
                update(
                  'symbols',
                  [...DEFAULT_SYMBOLS.filter((s) => form.symbols.includes(s)), ...extras],
                )
              }}
              placeholder="예: ADAUSDT"
            />
          </label>
        </section>

        <section className="panel">
          <h2>세션 (KST)</h2>
          <div className="grid-2">
            <label>
              진입 시각
              <input
                value={form.session_entry_time}
                onChange={(e) => update('session_entry_time', e.target.value)}
              />
            </label>
            <label>
              강제청산 시각
              <input
                value={form.session_exit_time}
                onChange={(e) => update('session_exit_time', e.target.value)}
              />
            </label>
          </div>
        </section>

        <section className="panel">
          <h2>진입 / 물타기</h2>
          <div className="grid-3">
            <label>
              베팅금액 (USDT)
              <input
                type="number"
                step="any"
                value={form.betting_amount_usdt}
                onChange={(e) => update('betting_amount_usdt', Number(e.target.value))}
              />
            </label>
            <label>
              초기 진입 비중 (%)
              <input
                type="number"
                step="any"
                value={form.entry_size_pct}
                onChange={(e) => update('entry_size_pct', Number(e.target.value))}
              />
            </label>
            <label>
              물타기 최대 횟수
              <input
                type="number"
                value={form.avg_levels.length}
                onChange={(e) => {
                  const n = Math.max(0, Math.min(10, Number(e.target.value) || 0))
                  let avg_levels = [...form.avg_levels]
                  while (avg_levels.length < n) {
                    avg_levels.push({ price_offset_pct: 1.5 + avg_levels.length * 2, size_pct: 1 })
                  }
                  avg_levels = avg_levels.slice(0, n)
                  setForm({ ...form, avg_levels, max_averages: n })
                }}
              />
            </label>
          </div>
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>가격 오프셋 %</th>
                <th>베팅대비 비중 %</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {form.avg_levels.map((level, i) => (
                <tr key={i}>
                  <td>{i + 1}</td>
                  <td>
                    <input
                      type="number"
                      step="any"
                      value={level.price_offset_pct}
                      onChange={(e) => updateLevel(i, { price_offset_pct: Number(e.target.value) })}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      step="any"
                      value={level.size_pct}
                      onChange={(e) => updateLevel(i, { size_pct: Number(e.target.value) })}
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="ghost"
                      onClick={() =>
                        setForm({
                          ...form,
                          avg_levels: form.avg_levels.filter((_, idx) => idx !== i),
                          max_averages: form.avg_levels.length - 1,
                        })
                      }
                    >
                      삭제
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button
            type="button"
            className="secondary"
            onClick={() =>
              setForm({
                ...form,
                avg_levels: [...form.avg_levels, { price_offset_pct: 1.5, size_pct: 1 }],
                max_averages: form.avg_levels.length + 1,
              })
            }
          >
            물타기 레벨 추가
          </button>
          <p className="hint">롱은 진입가 아래, 숏은 진입가 위에 동일 오프셋으로 예약됩니다.</p>
        </section>

        <section className="panel">
          <h2>익절 / 손절 / 재진입</h2>
          <div className="grid-3">
            <label>
              익절 활성 ROI (%)
              <input
                type="number"
                step="any"
                value={form.tp_activate_roi_pct}
                onChange={(e) => update('tp_activate_roi_pct', Number(e.target.value))}
              />
            </label>
            <label>
              최고점 ROI 대비 하락 % (n)
              <input
                type="number"
                step="any"
                value={form.tp_peak_drawdown_pct}
                onChange={(e) => update('tp_peak_drawdown_pct', Number(e.target.value))}
              />
            </label>
            <label>
              손절 ROI % (n)
              <input
                type="number"
                step="any"
                value={form.sl_roi_pct}
                onChange={(e) => update('sl_roi_pct', Number(e.target.value))}
              />
            </label>
            <label>
              재진입 거리 % (n)
              <input
                type="number"
                step="any"
                value={form.reentry_pct}
                onChange={(e) => update('reentry_pct', Number(e.target.value))}
              />
            </label>
            <label>
              재진입 마감 (청산 N시간 전)
              <input
                type="number"
                step="any"
                value={form.reentry_cutoff_hours}
                onChange={(e) => update('reentry_cutoff_hours', Number(e.target.value))}
              />
            </label>
          </div>
          <p className="hint">
            예: 최고점 ROI 22%, 하락설정 50% → ROI 11%에서 익절. 손절은 물타기 완료 후 -{form.sl_roi_pct}%
            .
          </p>
        </section>

        <section className="panel">
          <h2>거래소</h2>
          <div className="grid-3">
            <label>
              레버리지
              <input
                type="number"
                value={form.leverage}
                onChange={(e) => update('leverage', Number(e.target.value))}
              />
            </label>
            <label>
              마진 모드
              <select value={form.margin_mode} onChange={(e) => update('margin_mode', e.target.value)}>
                <option value="isolated">isolated</option>
                <option value="cross">cross</option>
              </select>
            </label>
            <label>
              트레이딩 모드
              <select
                value={form.trading_mode}
                onChange={(e) => update('trading_mode', e.target.value)}
              >
                <option value="testnet">testnet</option>
                <option value="mainnet">mainnet</option>
              </select>
            </label>
          </div>
          <label className="chip">
            <input
              type="checkbox"
              checked={form.mainnet_confirmed}
              onChange={(e) => update('mainnet_confirmed', e.target.checked)}
            />
            메인넷 전환 확인 (실거래 주의)
          </label>
          <div className="grid-2">
            <label>
              API Key {form.bybit_api_key ? `(저장됨: ${form.bybit_api_key})` : ''}
              <input
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="변경 시에만 입력"
              />
            </label>
            <label>
              API Secret {form.bybit_api_secret ? '(저장됨)' : ''}
              <input
                type="password"
                value={apiSecret}
                onChange={(e) => setApiSecret(e.target.value)}
                placeholder="변경 시에만 입력"
              />
            </label>
          </div>
        </section>

        <div className="actions">
          <button type="submit">설정 저장</button>
        </div>
      </form>
    </div>
  )
}
