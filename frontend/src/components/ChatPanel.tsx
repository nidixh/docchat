import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { DocumentRead } from '../api/types'
import { useChat } from '../hooks/useChat'
import { Button } from './ui/Button'
import { MessageBubble } from './MessageBubble'

/** Chat about one selected document, with progressively rendered answers. */
export function ChatPanel({ document }: { document: DocumentRead }) {
  const { messages, streaming, ask } = useChat(document.id)
  const [question, setQuestion] = useState('')
  const scrollRef = useRef<HTMLDivElement>(null)

  // Keep the latest tokens in view while the answer streams.
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight })
  }, [messages])

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const trimmed = question.trim()
    if (!trimmed || streaming) return
    setQuestion('')
    void ask(trimmed)
  }

  return (
    <div className="flex h-full flex-col rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
      <div className="border-b border-slate-100 px-4 py-3">
        <p className="truncate text-sm font-semibold text-slate-800">{document.filename}</p>
        <p className="text-xs text-slate-400">
          Answers are grounded in this document's content
        </p>
      </div>

      <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.length === 0 && (
          <p className="py-8 text-center text-sm text-slate-400">
            Ask anything about this document — try “What is this document about?”
          </p>
        )}
        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} />
        ))}
      </div>

      <form
        onSubmit={handleSubmit}
        className="flex items-end gap-2 border-t border-slate-100 p-3"
      >
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              handleSubmit(e)
            }
          }}
          rows={1}
          maxLength={2000}
          placeholder="Ask a question…"
          aria-label="Your question"
          className="max-h-32 flex-1 resize-none rounded-lg border-0 bg-slate-50 px-3 py-2 text-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-inset focus:ring-indigo-600"
        />
        <Button type="submit" loading={streaming} disabled={!question.trim()}>
          Send
        </Button>
      </form>
    </div>
  )
}
