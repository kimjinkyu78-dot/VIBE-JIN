import { useCallback, useEffect, useState } from 'react'
import { api, type Dashboard } from '../api'

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')

  const refresh = useCallback(async () => {
    try {
      setData(await api.dashboard())
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load')
    }
  }, [])

  useEffect(() => {
    void refresh()
    const id = window.setInterval(() => void refresh(), 3000)
    return () => window.clearInterval(id)
  }, [refresh])

  async function run(label: string, fn: () => Promise<unknown>) {
    setBusy(label)
    try {
      await fn()
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Action failed')
    } finally {
      setBusy('')
    }
  }

  if (!data) {
    return <div className="page">{error || '로딩 중...'}</div>
  }

  const { status } = data

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>대시보드</h1>
          <p>세션·포지션·봇 상태를 실시간으로 확인합니다.</p>
        </div>
        <div className="actions">
          <button disabled={!!busy} onClick={() => run('start', api.start)}>
            Start
          </button>
          <button className="secondary" disabled={!!busy} onClick={() => run('stop', api.stop)}>
            Stop
          </button>
          <button className="secondary" disabled={!!busy} onClick={() => run('open', api.openSession)}>
            세션 오픈
          </button>
          <button className="secondary" disabled={!!busy} onClick={() => run('close', api.closeSession)}>
            강제청산
          </button>
          <button className="danger" disabled={!!busy} onClick={() => run('panic', api.emergencyClose)}>
            긴급 전량청산
          </button>
        </div>
      </header>

      {error && <div className="error">{error}</div>}

      <section className="stat-row">
        <div>
          <span>봇</span>
          <strong className={status.running ? 'ok' : ''}>{status.running ? 'RUNNING' : 'STOPPED'}</strong>
        </div>
        <div>
          <span>모드</span>
          <strong>{status.trading_mode}</strong>
        </div>
        <div>
          <span>Dry-run</span>
          <strong>{status.dry_run ? 'ON' : 'OFF'}</strong>
        </div>
        <div>
          <span>세션</span>
          <strong>{status.session.status ?? '-'}</strong>
        </div>
        <div>
          <span>KST</span>
          <strong className="mono">{new Date(status.now_kst).toLocaleString('ko-KR')}</strong>
        </div>
      </section>

      <section className="panel">
        <h2>포지션</h2>
        <table>
          <thead>
            <tr>
              <th>종목</th>
              <th>방향</th>
              <th>상태</th>
              <th>진입가</th>
              <th>수량</th>
              <th>물타기</th>
              <th>ROI</th>
              <th>Peak ROI</th>
              <th>재진입</th>
            </tr>
          </thead>
          <tbody>
            {status.positions.length === 0 && (
              <tr>
                <td colSpan={9}>열린 포지션 없음</td>
              </tr>
            )}
            {status.positions.map((p) => (
              <tr key={p.id}>
                <td>{p.symbol}</td>
                <td className={p.side === 'Buy' ? 'long' : 'short'}>{p.side === 'Buy' ? 'LONG' : 'SHORT'}</td>
                <td>{p.status}</td>
                <td className="mono">{p.entry_price}</td>
                <td className="mono">{p.qty}</td>
                <td>
                  {p.avg_fills}/{data.settings.max_averages}
                </td>
                <td className="mono">{p.current_roi.toFixed(2)}%</td>
                <td className="mono">{p.peak_roi.toFixed(2)}%</td>
                <td>{p.reentry_armed ? '대기' : '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="panel note">
        <h2>ROI 계산</h2>
        <p>
          ROI = (미실현손익 / 포지션 마진) × 100. 익절은 ROI ≥ 활성기준 이후 최고점 ROI 대비 하락률로
          트레일링합니다. 손절은 물타기 {data.settings.max_averages}회 완료 후 ROI ≤ -
          {data.settings.sl_roi_pct}% 일 때 시장가 탈출합니다.
        </p>
      </section>
    </div>
  )
}
