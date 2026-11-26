import { useState } from 'react'

export default function CaseGrid({ run }) {
  const combos = run.summary.map((s) => ({ variant: s.variant, model: s.model }))
  const multiModel = run.models.length > 1

  return (
    <section className="panel">
      <div className="panel-head">
        <h2>Outputs by case</h2>
      </div>
      <div className="cases">
        {run.cases.map((c, index) => (
          <CaseRow
            key={index}
            index={index}
            testCase={c}
            results={combos.map((combo) =>
              run.results.find((r) => r.case_index === index && r.variant === combo.variant && r.model === combo.model),
            )}
            multiModel={multiModel}
          />
        ))}
      </div>
    </section>
  )
}

function CaseRow({ index, testCase, results, multiModel }) {
  const [open, setOpen] = useState(index === 0)
  const passed = results.filter((r) => r?.passed).length

  return (
    <div className={`case ${open ? 'open' : ''}`}>
      <button className="case-head" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="case-num">{index + 1}</span>
        <span className="case-input">{testCase.input}</span>
        <span className={`case-score ${passed === results.length ? 'all' : passed === 0 ? 'none' : ''}`}>
          {passed}/{results.length} passed
        </span>
      </button>

      {open && (
        <div className="case-body">
          {testCase.expected && (
            <div className="expected">
              <span className="muted small">Reference</span>
              <p>{testCase.expected}</p>
            </div>
          )}
          <div className="outputs">
            {results.map(
              (r) =>
                r && (
                  <div key={`${r.variant}-${r.model}`} className={`output ${r.passed ? 'pass' : 'fail'}`}>
                    <div className="output-head">
                      <strong>{r.variant}</strong>
                      {multiModel && <code>{r.model}</code>}
                      {r.judge_score != null && (
                        <span className="judge-badge" title={r.judge_reason}>
                          Judge {r.judge_score}/5
                        </span>
                      )}
                    </div>
                    {r.error ? <p className="output-error">Error: {r.error}</p> : <pre className="output-text">{r.output}</pre>}
                    <ul className="check-list">
                      {r.checks.map((ch, i) => (
                        <li key={i} className={ch.passed ? 'ok' : 'no'}>
                          {ch.passed ? '✓' : '✕'} {ch.detail}
                        </li>
                      ))}
                    </ul>
                    {r.judge_reason && <p className="judge-reason">“{r.judge_reason}”</p>}
                    {!r.error && (
                      <div className="output-meta">
                        {r.latency_ms} ms · {r.input_tokens + r.output_tokens} tokens
                      </div>
                    )}
                  </div>
                ),
            )}
          </div>
        </div>
      )}
    </div>
  )
}
