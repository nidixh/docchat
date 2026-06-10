/**
 * Chat state for one document. Each ask() appends the user message and a
 * streaming assistant message that fills in token-by-token; the transcript
 * resets when the user selects a different document.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../api/client'
import { streamQuery } from '../api/query'
import type { SourceChunk } from '../api/types'

export type MessageStatus = 'streaming' | 'done' | 'error'

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources?: SourceChunk[]
  status: MessageStatus
}

export interface UseChat {
  messages: ChatMessage[]
  streaming: boolean
  ask: (question: string) => Promise<void>
}

let nextId = 1

export function useChat(documentId: number): UseChat {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [streaming, setStreaming] = useState(false)
  const abortRef = useRef<AbortController | null>(null)

  // New document selected: clear the transcript and cancel any live stream.
  useEffect(() => {
    setMessages([])
    setStreaming(false)
    abortRef.current?.abort()
    return () => abortRef.current?.abort()
  }, [documentId])

  const ask = useCallback(
    async (question: string) => {
      const assistantId = nextId + 1
      setMessages((current) => [
        ...current,
        { id: nextId, role: 'user', content: question, status: 'done' },
        { id: assistantId, role: 'assistant', content: '', status: 'streaming' },
      ])
      nextId += 2
      setStreaming(true)

      const update = (patch: Partial<ChatMessage>) =>
        setMessages((current) =>
          current.map((message) =>
            message.id === assistantId ? { ...message, ...patch } : message,
          ),
        )

      const controller = new AbortController()
      abortRef.current = controller
      try {
        await streamQuery(
          documentId,
          question,
          {
            onSources: (sources) => update({ sources }),
            onToken: (text) =>
              setMessages((current) =>
                current.map((message) =>
                  message.id === assistantId
                    ? { ...message, content: message.content + text }
                    : message,
                ),
              ),
            onError: (detail) => update({ status: 'error', content: detail }),
          },
          controller.signal,
        )
        // Mark done only if an in-band error didn't already settle it.
        setMessages((current) =>
          current.map((message) =>
            message.id === assistantId && message.status === 'streaming'
              ? { ...message, status: 'done' }
              : message,
          ),
        )
      } catch (err) {
        if (controller.signal.aborted) return
        const detail =
          err instanceof ApiError ? err.message : 'Could not reach the server'
        update({ status: 'error', content: detail })
      } finally {
        if (!controller.signal.aborted) setStreaming(false)
      }
    },
    [documentId],
  )

  return { messages, streaming, ask }
}
