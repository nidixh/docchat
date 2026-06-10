/**
 * SSE consumer for the /api/query endpoint.
 *
 * The backend streams `sources` (retrieved excerpts), then `token` deltas,
 * then `done` — or an in-band `error` event if generation fails after the
 * stream has opened. Pre-stream failures (404/409/503) arrive as normal
 * HTTP errors and are thrown as ApiError by rawRequest.
 */

import { rawRequest } from './client'
import type { SourceChunk } from './types'

export interface StreamCallbacks {
  onSources: (sources: SourceChunk[]) => void
  onToken: (text: string) => void
  /** In-band stream error (the `error` SSE event). */
  onError: (detail: string, code: string) => void
}

/** Parse one SSE block ("event: x\ndata: y") into its event name and data. */
function parseBlock(block: string): { event: string; data: string } | null {
  let event = ''
  const dataLines: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice('event:'.length).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice('data:'.length).trim())
  }
  if (!event) return null
  return { event, data: dataLines.join('\n') }
}

/**
 * POST the question and dispatch SSE events to callbacks until the stream
 * ends. Resolves when the `done` (or `error`) event is received.
 */
export async function streamQuery(
  documentId: number,
  question: string,
  callbacks: StreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const response = await rawRequest('/api/query', {
    body: { document_id: documentId, question },
    signal,
  })
  const reader = response.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    // Events are separated by a blank line; anything after the last
    // separator may be incomplete and stays in the buffer.
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() ?? ''
    for (const rawBlock of blocks) {
      const block = parseBlock(rawBlock)
      if (!block) continue
      switch (block.event) {
        case 'sources':
          callbacks.onSources(JSON.parse(block.data))
          break
        case 'token':
          callbacks.onToken((JSON.parse(block.data) as { text: string }).text)
          break
        case 'error': {
          const body = JSON.parse(block.data) as { detail: string; code: string }
          callbacks.onError(body.detail, body.code)
          return
        }
        case 'done':
          return
      }
    }
  }
}
