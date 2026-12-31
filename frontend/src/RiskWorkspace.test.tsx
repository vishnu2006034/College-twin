import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import RiskWorkspace from './RiskWorkspace'
import type { RiskClient, RiskPrediction } from './risk'

const edition = { id: 'edition', seed: 42, generator_version: '1.0.0', logical_content_hash: 'hash', frozen_at: '2026-01-01', config: { start_date: '2026-01-05', weeks: 16, students_per_section: 30 } }
const policy = { history_days: 28, horizon_days: 14, minimum_observations: 5, minimum_coverage: .8, risk_threshold: .75 }
const model = { model_version: 'v1', artifact_sha256: 'checksum', available_from: '2026-03-30T00:00:00+05:30', policy, training_edition_id: 'training', training_edition_hash: 'traininghash' }
const prediction: RiskPrediction = { status: 'eligible', synthetic_data_only: true, edition_id: 'edition', edition_hash: 'hash', student_id: 'student', offering_id: 'offering', cutoff: model.available_from, horizon_end: '2026-04-13T00:00:00+05:30', model_version: 'v1', artifact_sha256: 'checksum', model_available_from: model.available_from, training_edition_id: 'training', training_edition_hash: 'traininghash', policy, threshold: .35, risk_probability: .6, at_risk: true, features: { attendance_rate: .7, observed_sessions: 10, consecutive_absences: 2, attendance_trend: null, coverage: 1 }, history_coverage: 1, observed_sessions: 10, expected_sessions: 10, notice: 'Synthetic forecast, not a confirmed outcome.' }
function client(): RiskClient {
  return {
    model: vi.fn(async () => model),
    students: vi.fn(async () => ({ edition_id: 'edition', items: [{ id: 'student', synthetic_label: 'Student 1' }], offset: 0, total: 1, limit: 50 })),
    offerings: vi.fn(async () => ({ edition_id: 'edition', student_id: 'student', items: [{ id: 'offering', code: 'CS1', required_room_kind: 'classroom', start_date: '2026-01-05', end_date: '2026-04-27' }] })),
    predict: vi.fn(async () => prediction),
  }
}
async function ready() { await waitFor(() => expect(screen.getByRole('button', { name: 'Calculate attendance risk' })).toBeEnabled()) }
afterEach(cleanup)

test('renders real-client contract with forecast and provenance', async () => {
  const api = client(); render(<RiskWorkspace edition={edition} client={api}/>); await ready()
  fireEvent.click(screen.getByText('Calculate attendance risk'))
  expect(await screen.findByText('Above the model’s risk threshold')).toBeVisible()
  expect(screen.getByText('60.0%')).toBeVisible()
  expect(api.predict).toHaveBeenCalledWith({ edition_id: 'edition', student_id: 'student', offering_id: 'offering', cutoff: model.available_from })
  fireEvent.click(screen.getByText('Prediction provenance'))
  expect(screen.getByText('edition / hash')).toBeVisible()
})

test('insufficient history never displays a probability', async () => {
  const api = client(); api.predict = vi.fn(async () => ({ ...prediction, status: 'insufficient_data' as const, risk_probability: null, at_risk: null, features: null, observed_sessions: 4 }))
  render(<RiskWorkspace edition={edition} client={api}/>); await ready(); fireEvent.click(screen.getByText('Calculate attendance risk'))
  expect(await screen.findByText('Insufficient history — no prediction')).toBeVisible()
  expect(screen.queryByText(/estimated probability/)).not.toBeInTheDocument()
})

test('rejects cross-edition result instead of showing stale risk', async () => {
  const api = client(); api.predict = vi.fn(async () => ({ ...prediction, edition_id: 'other' }))
  render(<RiskWorkspace edition={edition} client={api}/>); await ready(); fireEvent.click(screen.getByText('Calculate attendance risk'))
  expect(await screen.findByRole('alert')).toHaveTextContent('provenance does not match')
  expect(screen.queryByText('60.0%')).not.toBeInTheDocument()
})

test('changing cutoff discards an in-flight prediction', async () => {
  let resolve!: (value: RiskPrediction) => void
  const api = client(); api.predict = vi.fn(() => new Promise<RiskPrediction>(done => { resolve = done }))
  render(<RiskWorkspace edition={edition} client={api}/>); await ready(); fireEvent.click(screen.getByText('Calculate attendance risk'))
  fireEvent.change(screen.getByLabelText('Prediction cutoff date (IST)'), { target: { value: '2026-04-06' } })
  resolve(prediction)
  await waitFor(() => expect(screen.getByText('Calculate attendance risk')).toBeEnabled())
  expect(screen.queryByText('60.0%')).not.toBeInTheDocument()
})

test('pre-model editions explain unavailable cutoff window', async () => {
  const api = client(); api.offerings = vi.fn(async () => ({ edition_id: 'edition', student_id: 'student', items: [{ id: 'offering', code: 'CS1', required_room_kind: 'classroom', start_date: '2026-01-05', end_date: '2026-01-12' }] }))
  render(<RiskWorkspace edition={edition} client={api}/>)
  expect(await screen.findByText(/This edition ends before/)).toBeVisible()
  expect(screen.getByText('Calculate attendance risk')).toBeDisabled()
})

test('network failure can retry without an invented fallback', async () => {
  const api = client(); api.predict = vi.fn().mockRejectedValueOnce(new Error('Unavailable')).mockResolvedValue(prediction)
  render(<RiskWorkspace edition={edition} client={api}/>); await ready(); fireEvent.click(screen.getByText('Calculate attendance risk'))
  expect(await screen.findByRole('alert')).toHaveTextContent('Unavailable')
  fireEvent.click(screen.getByText('Calculate attendance risk'))
  expect(await screen.findByText('60.0%')).toBeVisible()
})

test('student pagination requests next bounded page', async () => {
  const api = client(); api.students = vi.fn(async (_edition, offset) => ({ edition_id: 'edition', offset, total: 51, limit: 50, items: [{ id: 'student', synthetic_label: offset ? 'Last student' : 'Student 1' }] }))
  render(<RiskWorkspace edition={edition} client={api}/>); await ready(); fireEvent.click(screen.getByText('Next students'))
  await screen.findByText('Last student')
  expect(api.students).toHaveBeenLastCalledWith('edition', 50)
})

test('model replacement requires reloading provenance before displaying a score', async () => {
  const api = client(); api.predict = vi.fn(async () => ({ ...prediction, artifact_sha256: 'replacement' }))
  render(<RiskWorkspace edition={edition} client={api}/>); await ready(); fireEvent.click(screen.getByText('Calculate attendance risk'))
  expect(await screen.findByRole('alert')).toHaveTextContent('Prediction model changed')
  expect(screen.queryByText('60.0%')).not.toBeInTheDocument()
})

test('failed reload clears the previously loaded model and selection controls', async () => {
  const api = client(); api.model = vi.fn().mockResolvedValueOnce(model).mockRejectedValue(new Error('Model unavailable'))
  api.predict = vi.fn().mockRejectedValue(new Error('Reload required'))
  render(<RiskWorkspace edition={edition} client={api}/>); await ready(); fireEvent.click(screen.getByText('Calculate attendance risk'))
  await screen.findByRole('alert'); fireEvent.click(screen.getByText('Reload risk data'))
  expect(await screen.findByRole('alert')).toHaveTextContent('Model unavailable')
  expect(screen.queryByText('Calculate attendance risk')).not.toBeInTheDocument()
})
