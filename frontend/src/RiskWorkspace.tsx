import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { Edition } from './api'
import { riskClient, type RiskClient, type RiskModel, type RiskOffering, type RiskPrediction, type RiskStudent } from './risk'

const percent = (n: number | null) => n === null ? 'Unknown' : `${(n * 100).toFixed(1)}%`
const istDate = (timestamp: string) => new Date(Date.parse(timestamp) + 19800000).toISOString().slice(0, 10)
const time = (timestamp: string) => new Date(timestamp).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })

export default function RiskWorkspace({ edition, client = riskClient }: { edition: Edition; client?: RiskClient }) {
  const [model, setModel] = useState<RiskModel | null>(null)
  const [students, setStudents] = useState<RiskStudent[]>([])
  const [offset, setOffset] = useState(0)
  const [total, setTotal] = useState(0)
  const [student, setStudent] = useState('')
  const [offerings, setOfferings] = useState<RiskOffering[]>([])
  const [offering, setOffering] = useState('')
  const [date, setDate] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingCourses, setLoadingCourses] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<RiskPrediction | null>(null)
  const [retry, setRetry] = useState(0)
  const generation = useRef(0)
  function clearResult() { generation.current++; setResult(null); setBusy(false); setError('') }
  useEffect(() => {
    let active = true
    generation.current++; setResult(null); setBusy(false); setLoading(true); setError(''); setModel(null); setStudent(''); setStudents([]); setTotal(0)
    Promise.all([client.model(), client.students(edition.id, offset)]).then(([info, page]) => {
      if (!active) return
      if (page.edition_id !== edition.id || !Array.isArray(page.items)) throw new Error('Student list does not match this edition.')
      setModel(info); setStudents(page.items); setTotal(page.total)
      setStudent(page.items[0]?.id ?? '')
      setDate(current => current || [edition.config.start_date, istDate(info.available_from)].sort().at(-1)!)
    }).catch(e => { if (active) setError(e.message) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false; generation.current++ }
  }, [client, edition.id, edition.config.start_date, offset, retry])
  useEffect(() => {
    let active = true
    setOfferings([]); setOffering('')
    if (!student) { setLoadingCourses(false); return }
    setLoadingCourses(true)
    client.offerings(edition.id, student).then(page => {
      if (!active) return
      if (page.edition_id !== edition.id || page.student_id !== student || !Array.isArray(page.items)) throw new Error('Course list does not match this student.')
      setOfferings(page.items); setOffering(page.items[0]?.id ?? '')
    }).catch(e => { if (active) setError(e.message) }).finally(() => { if (active) setLoadingCourses(false) })
    return () => { active = false }
  }, [client, edition.id, student, retry])
  const selected = offerings.find(item => item.id === offering)
  const minimum = model && selected ? [selected.start_date, istDate(model.available_from)].sort().at(-1)! : ''
  const maximum = selected ? new Date(Date.parse(`${selected.end_date}T00:00:00Z`) - 86400000).toISOString().slice(0, 10) : ''
  const validWindow = !!minimum && minimum <= maximum
  async function predict(event: FormEvent) {
    event.preventDefault()
    const serial = ++generation.current
    setBusy(true); setError(''); setResult(null)
    const cutoff = `${date}T00:00:00+05:30`
    try {
      const value = await client.predict({ edition_id: edition.id, student_id: student, offering_id: offering, cutoff })
      if (serial !== generation.current) return
      if (!['eligible', 'insufficient_data'].includes(value.status) || value.synthetic_data_only !== true) throw new Error('Unsupported prediction response.')
      if (value.edition_id !== edition.id || value.edition_hash !== edition.logical_content_hash || value.student_id !== student || value.offering_id !== offering || Date.parse(value.cutoff) !== Date.parse(cutoff)) throw new Error('Prediction provenance does not match the selected inputs.')
      if (!model || value.model_version !== model.model_version || value.artifact_sha256 !== model.artifact_sha256 || value.training_edition_id !== model.training_edition_id || value.training_edition_hash !== model.training_edition_hash) throw new Error('Prediction model changed. Reload risk data before trying again.')
      if (value.status === 'eligible' && (typeof value.risk_probability !== 'number' || !Number.isFinite(value.risk_probability) || value.risk_probability < 0 || value.risk_probability > 1 || typeof value.at_risk !== 'boolean')) throw new Error('Prediction response is incomplete.')
      setResult(value)
    } catch (e) { if (serial === generation.current) setError(e instanceof Error ? e.message : 'Unable to load prediction') }
    finally { if (serial === generation.current) setBusy(false) }
  }
  return <section className="panel state-dashboard risk-workspace" aria-labelledby="risk-heading">
    <p className="eyebrow">M4 / ATTENDANCE RISK · SYNTHETIC DATA</p><h2 id="risk-heading">Future attendance risk</h2>
    <p>Forecast one student’s attendance over the next 14 days. This is an experimental synthetic forecast, not a confirmed outcome or a decision about a real student. Room closures do not change this forecast.</p>
    {loading && <p role="status">Loading risk workspace…</p>}
    {error && <p role="alert" className="error">{error} <button type="button" onClick={() => { clearResult(); setRetry(r => r + 1) }}>Reload risk data</button></p>}
    {!loading && model && <>
      <p>Model <code>{model.model_version}</code> · available from {time(model.available_from)} IST.</p>
      {!students.length ? <p>No students in this edition.</p> : <form className="snapshot-controls" onSubmit={predict}>
        <label>Synthetic student<select value={student} onChange={e => { clearResult(); setStudent(e.target.value) }}>{students.map(item => <option key={item.id} value={item.id}>{item.synthetic_label}</option>)}</select></label>
        <label>Course offering<select value={offering} disabled={loadingCourses || !offerings.length} onChange={e => { clearResult(); setOffering(e.target.value) }}>{offerings.map(item => <option key={item.id} value={item.id}>{item.code} · {item.required_room_kind}</option>)}</select></label>
        <label>Prediction cutoff date (IST)<input type="date" required min={minimum || undefined} max={maximum || undefined} value={date} onChange={e => { clearResult(); setDate(e.target.value) }}/></label>
        <button disabled={busy || loadingCourses || !offering || !validWindow || date < minimum || date > maximum}>{busy ? 'Calculating risk…' : 'Calculate attendance risk'}</button>
      </form>}
      {loadingCourses && <p role="status">Loading course offerings…</p>}
      {student && !loadingCourses && !offerings.length && !error && <p>No course offerings for this student.</p>}
      {selected && !validWindow && <p>This edition ends before the model becomes available. Select a later or longer edition in Dataset workspace.</p>}
      <p>Students {total ? offset + 1 : 0}–{Math.min(offset + students.length, total)} of {total}</p>
      <button disabled={loading || offset === 0} onClick={() => { clearResult(); setOffset(n => Math.max(0, n - 50)) }}>Previous students</button>{' '}
      <button disabled={loading || offset + students.length >= total} onClick={() => { clearResult(); setOffset(n => n + 50) }}>Next students</button>
    </>}
    {result && <div aria-live="polite">
      <h3>{result.status === 'insufficient_data' ? 'Insufficient history — no prediction' : result.at_risk ? 'Above the model’s risk threshold' : 'Below the model’s risk threshold'}</h3>
      {result.status === 'eligible' && <p><strong>{percent(result.risk_probability)}</strong> estimated probability that attendance will be below {percent(result.policy.risk_threshold)} during the forecast window. The flag uses a {percent(result.threshold)} probability threshold.</p>}
      <p>{time(result.cutoff)} – {time(result.horizon_end)} IST</p>
      <p>{result.observed_sessions} observed / {result.expected_sessions} expected historical sessions · coverage {percent(result.history_coverage)}. At least {result.policy.minimum_observations} observations and {percent(result.policy.minimum_coverage)} coverage are required.</p>
      {result.features && <p>Trailing attendance: {percent(result.features.attendance_rate)}. Consecutive observed absences: {result.features.consecutive_absences}.</p>}
      <p>{result.notice}</p>
      <p>Evaluation limits: the measured advantage over the simple rule was uncertain. Severe imbalance produced many false positives; sparse data often prevented a prediction.</p>
      <details><summary>Prediction provenance</summary><dl>
        <dt>Model / artifact SHA-256</dt><dd><code>{result.model_version} / {result.artifact_sha256}</code></dd>
        <dt>Source edition / checksum</dt><dd><code>{result.edition_id} / {result.edition_hash}</code></dd>
        <dt>Training edition / checksum</dt><dd><code>{result.training_edition_id} / {result.training_edition_hash}</code></dd>
        <dt>Student / offering IDs</dt><dd><code>{result.student_id} / {result.offering_id}</code></dd>
      </dl></details>
    </div>}
  </section>
}
