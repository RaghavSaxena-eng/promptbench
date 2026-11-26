import { useEffect, useState } from 'react'
import { createRun, getConfig, getRun, getRuns, getSuites } from './api'
import Setup from './components/Setup'
import Summary from './components/Summary'
import CaseGrid from './components/CaseGrid'

export default function App() {
  const [config, setConfig] = useState({ models: [] })
  const [suites, setSuites] = useState([])
  const [history, setHistory] = useState([])
  const [run, setRun] = useState(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([getConfig(), getSuites(), getRuns()])
      .then(([cfg, s, h]) => {
        setConfig(cfg)
        setSuites(s)
        setHistory(h)
      })
      .catch(() => setError("Can't reach the API. Is the backend running on port 8000?"))
  }, [])

  async function handleRun(payload) {
    setError('')
    setRunning(true)
    try {
      const result = await createRun(payload)
      setRun(result)
      setHistory(await getRuns())
    } catch (err) {
      setError(err.message)
    } finally {
      setRunning(false)
    }
  }

  async function openRun(id) {
    if (!id) return
    try {
      setRun(await getRun(id))
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <img src="/favicon.svg" alt="" width="26" height="26" />
          PromptBench
        </div>
        <select className="history" value={run?.id || ''} onChange={(e) => openRun(e.target.value)}>
          <option value="">{history.length ? 'Past runs…' : 'No runs yet'}</option>
          {history.map((h) => (
            <option key={h.id} value={h.id}>
              {new Date(h.created_at).toLocaleString()} · {h.suite_name}
            </option>
          ))}
        </select>
      </header>

      <div className="workspace">
        <Setup suites={suites} models={config.models} running={running} onRun={handleRun} />

        <main className="results">
          {error && <div className="error">{error}</div>}

          {running && (
            <div className="panel waiting">
              <span className="spinner" />
              Running prompts… this takes a few seconds per call.
            </div>
          )}

          {!running && run && (
            <>
              <Summary run={run} />
              <CaseGrid run={run} />
            </>
          )}

          {!running && !run && !error && (
            <div className="panel intro">
              <h1>Compare prompts with evidence</h1>
              <p>
                Pick a test suite, write two or more prompt versions, and run them against the same cases. Each
                output is scored with rule-based checks and, optionally, an LLM judge, so you can see which prompt
                actually works better, how fast it is and what it costs.
              </p>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
