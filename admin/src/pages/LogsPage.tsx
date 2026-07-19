import { useEffect, useState } from 'react'
import { api, type TradeLog } from '../api'

export default function LogsPage() {
  const [logs, setLogs] = useState<TradeLog[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    const load = () =>
      api
        .logs(200)
        .then(setLogs)
        .catch((e) => setError(e instanceof Error ? e.message : 'Failed'))
    void load()
    const id = window.setInterval(load, 4000)
    return () => window.clearInterval(id)
  }, [])

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>로그</h1>
          <p>주문·익절·손절·재진입·관리자 변경 이력</p>
        </div>
      </header>
      {error && <div className="error">{error}</div>}
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>시간</th>
              <th>레벨</th>
              <th>카테고리</th>
              <th>종목</th>
              <th>메시지</th>
            </tr>
          </thead>
          <tbody>
            {logs.map((log) => (
              <tr key={log.id}>
                <td className="mono">
                  {log.created_at ? new Date(log.created_at).toLocaleString('ko-KR') : '-'}
                </td>
                <td>{log.level}</td>
                <td>{log.category}</td>
                <td>{log.symbol ?? '-'}</td>
                <td>{log.message}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}
