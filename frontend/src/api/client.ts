/**
 * Minimal typed fetch wrapper.
 *
 * fetch (not axios) on purpose: the query endpoint streams server-sent
 * events, which needs fetch's ReadableStream — one HTTP layer for
 * everything keeps the client dependency-free and consistent.
 */

import type { ApiErrorBody } from './types'

/** Empty in dev (Vite proxies /api); the deployed backend URL in prod. */
export const API_BASE: string = import.meta.env.VITE_API_URL ?? ''

const TOKEN_KEY = 'docchat.token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null): void {
  if (token === null) localStorage.removeItem(TOKEN_KEY)
  else localStorage.setItem(TOKEN_KEY, token)
}

/** Error carrying the backend's {detail, code} envelope plus HTTP status. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    detail: string,
  ) {
    super(detail)
    this.name = 'ApiError'
  }
}

/** Parse an error response body, tolerating non-JSON (e.g. proxy errors). */
async function toApiError(response: Response): Promise<ApiError> {
  let body: ApiErrorBody | null = null
  try {
    body = (await response.json()) as ApiErrorBody
  } catch {
    /* non-JSON body */
  }
  return new ApiError(
    response.status,
    body?.code ?? 'UNKNOWN',
    body?.detail ?? `Request failed with status ${response.status}`,
  )
}

export interface RequestOptions {
  method?: string
  /** JSON-serialized unless it's FormData/URLSearchParams. */
  body?: unknown
  signal?: AbortSignal
}

/**
 * Perform an API request and parse the JSON response as T.
 * Attaches the Bearer token when present and throws ApiError on non-2xx.
 */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await rawRequest(path, options)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** Like request() but returns the raw Response — used by the SSE consumer. */
export async function rawRequest(
  path: string,
  options: RequestOptions = {},
): Promise<Response> {
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers['Authorization'] = `Bearer ${token}`

  let body: BodyInit | undefined
  if (options.body instanceof FormData || options.body instanceof URLSearchParams) {
    body = options.body // browser sets the correct Content-Type itself
  } else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method ?? (body === undefined ? 'GET' : 'POST'),
    headers,
    body,
    signal: options.signal,
  })
  if (!response.ok) throw await toApiError(response)
  return response
}
