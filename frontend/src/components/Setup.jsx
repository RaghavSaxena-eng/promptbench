import { useEffect, useState } from 'react'

const MAX_VARIANTS = 4

export default function Setup({ suites, models, running, onRun }) {
  const [suiteId, setSuiteId] = useState('')
  const [variants, setVariants] = useState([])
  const [active, setActive] = useState(0)
  const [selectedModels, setSelectedModels] = useState([])
  const [useJudge, setUseJudge] = useState(true)

  const suite = suites.find((s) => s.id === suiteId)

  // pick the first suite and model once they load
  useEffect(() => {
    if (!suiteId && suites.length) selectSuite(suites[0])
  }, [suites])

  useEffect(() => {
    if (!selectedModels.length && models.length) setSelectedModels([models[0]])
  }, [models])

  function selectSuite(s) {
    setSuiteId(s.id)
    setVariants(s.variants.map((v) => ({ ...v })))
    setActive(0)
  }

  function updateVariant(field, value) {
    setVariants((prev) => prev.map((v, i) => (i === active ? { ...v, [field]: value } : v)))
  }

  function addVariant() {
    const base = variants[active] || { system: '', template: '{input}' }
    setVariants((prev) => [...prev, { ...base, name: `Version ${prev.length + 1}` }])
    setActive(variants.length)
  }

  function removeVariant(index) {
    setVariants((prev) => prev.filter((_, i) => i !== index))
    setActive(0)
  }

  function toggleModel(m) {
    setSelectedModels((prev) => (prev.includes(m) ? prev.filter((x) => x !== m) : [...prev, m]))
  }

  const names = variants.map((v) => v.name.trim())
  const duplicateNames = new Set(names).size !== names.length
  const calls = (suite?.cases.length || 0) * variants.length * selectedModels.length
  const canRun = suite && variants.length && selectedModels.length && !duplicateNames && !running
  const current = variants[active]

  return (
    <aside className="setup">
      <section>
        <label className="label">Test suite</label>
        <select value={suiteId} onChange={(e) => selectSuite(suites.find((s) => s.id === e.target.value))}>
          {suites.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
        {suite && (
          <p className="help">
            {suite.description} <strong>{suite.cases.length} cases.</strong>
          </p>
        )}
      </section>

      <section>
        <label className="label">Prompt versions</label>
        <div className="tabs">
          {variants.map((v, i) => (
            <button key={i} className={i === active ? 'active' : ''} onClick={() => setActive(i)}>
              {v.name || 'Untitled'}
            </button>
          ))}
          {variants.length < MAX_VARIANTS && (
            <button className="add" onClick={addVariant} title="Add a version (copies the current one)">
              + Add
            </button>
          )}
        </div>

        {current && (
          <div className="variant">
            <div className="row">
              <input value={current.name} onChange={(e) => updateVariant('name', e.target.value)} placeholder="Name" maxLength={60} />
              {variants.length > 1 && (
                <button className="link danger" onClick={() => removeVariant(active)}>
                  Remove
                </button>
              )}
            </div>
            <label className="small-label">System instruction</label>
            <textarea rows={3} value={current.system} onChange={(e) => updateVariant('system', e.target.value)} placeholder="Optional" />
            <label className="small-label">
              Prompt <span className="muted">· use <code>{'{input}'}</code> and <code>{'{context}'}</code></span>
            </label>
            <textarea rows={5} value={current.template} onChange={(e) => updateVariant('template', e.target.value)} />
          </div>
        )}
        {duplicateNames && <p className="warn">Give each version a different name.</p>}
      </section>

      <section>
        <label className="label">Models</label>
        <div className="checks">
          {models.map((m) => (
            <label key={m} className="check">
              <input type="checkbox" checked={selectedModels.includes(m)} onChange={() => toggleModel(m)} />
              <code>{m}</code>
            </label>
          ))}
        </div>
        <label className="check judge">
          <input type="checkbox" checked={useJudge} onChange={(e) => setUseJudge(e.target.checked)} />
          <span>
            LLM judge <span className="muted">(scores each answer 1–5 against the reference; doubles the API calls)</span>
          </span>
        </label>
      </section>

      <button
        className="run"
        disabled={!canRun}
        onClick={() => onRun({ suite_id: suiteId, variants, models: selectedModels, use_judge: useJudge })}
      >
        {running ? 'Running…' : `Run ${calls} prompt${calls === 1 ? '' : 's'}`}
      </button>
    </aside>
  )
}
