function formatCost(usd) {
  if (!usd) return '–'
  return usd < 0.01 ? `$${usd.toFixed(5)}` : `$${usd.toFixed(3)}`
}

export default function Summary({ run }) {
  const rows = run.summary
  const fastest = Math.min(...rows.map((r) => r.avg_latency_ms || Infinity))
  const cheapest = Math.min(...rows.map((r) => r.est_cost_usd || Infinity))

  return (
    <section className="panel">
      <div className="panel-head">
        <h2>Results</h2>
        <span className="muted small">
          {run.suite_name} · {run.cases.length} cases · {new Date(run.created_at).toLocaleString()}
        </span>
      </div>

      <div className="table-wrap">
        <table className="summary">
          <thead>
            <tr>
              <th>#</th>
              <th>Prompt version</th>
              <th>Model</th>
              <th>Checks passed</th>
              {run.use_judge && <th>Judge</th>}
              <th>Avg latency</th>
              <th>Tokens</th>
              <th>Est. cost</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={`${r.variant}-${r.model}`} className={i === 0 ? 'winner' : ''}>
                <td>{i === 0 ? <span className="crown">Best</span> : i + 1}</td>
                <td className="strong">{r.variant}</td>
                <td>
                  <code>{r.model}</code>
                </td>
                <td>
                  <div className="bar-cell">
                    <div className="bar">
                      <div style={{ width: `${r.pass_rate * 100}%` }} />
                    </div>
                    <span>{Math.round(r.pass_rate * 100)}%</span>
                  </div>
                </td>
                {run.use_judge && <td>{r.avg_judge != null ? `${r.avg_judge.toFixed(1)} / 5` : '–'}</td>}
                <td className={r.avg_latency_ms === fastest && rows.length > 1 ? 'good' : ''}>
                  {r.avg_latency_ms ? `${(r.avg_latency_ms / 1000).toFixed(2)} s` : '–'}
                </td>
                <td>{r.total_tokens.toLocaleString()}</td>
                <td className={r.est_cost_usd === cheapest && rows.length > 1 ? 'good' : ''}>{formatCost(r.est_cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small note">Ranked by checks passed, then judge score. Costs use the prices in backend/prices.json.</p>
    </section>
  )
}
