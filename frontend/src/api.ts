export type Actor = { id: string; username: string; role: 'viewer' | 'planner' }
export type Edition = {
  id: string; seed: number; generator_version: string; logical_content_hash: string;
  config: { start_date: string; weeks: number; students_per_section: number };
  frozen_at: string;
}
export type Room = { id: string; code: string; capacity: number; kind: 'classroom' | 'lab'; lab_type: string | null }
export type Page<T> = { items: T[]; total: number; limit: number; offset: number }

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message) }
}

let sessionVersion = 0
export function rotateSession() { sessionVersion++ }

export async function api<T>(path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const version = sessionVersion
  const csrf = document.cookie.split('; ').find(value => value.startsWith('twin_csrf='))?.split('=')[1]
  const response = await fetch(`/api/v1${path}`, {
    method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}), ...headers },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login' && path !== '/auth/me' && version === sessionVersion) {
      window.dispatchEvent(new Event('twin-session-ended'))
    }
    const error = await response.json().catch(() => ({ message: 'The server could not complete this request.' }))
    throw new ApiError(error.message, response.status)
  }
  return response.status === 204 ? undefined as T : response.json()
}
