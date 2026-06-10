import type { ChatMessage } from '../hooks/useChat'

/** One chat message: user prompt, streaming/finished answer, or error. */
export function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-indigo-600 px-4 py-2.5 text-sm text-white">
          {message.content}
        </div>
      </div>
    )
  }

  if (message.status === 'error') {
    return (
      <div className="flex justify-start">
        <div className="max-w-[85%] rounded-2xl rounded-bl-sm border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {message.content}
        </div>
      </div>
    )
  }

  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] space-y-2 rounded-2xl rounded-bl-sm bg-white px-4 py-2.5 text-sm text-slate-800 shadow-sm ring-1 ring-slate-200">
        <p className="whitespace-pre-wrap">
          {message.content}
          {message.status === 'streaming' && (
            <span className="ml-0.5 inline-block h-4 w-2 animate-pulse bg-indigo-400 align-text-bottom" />
          )}
        </p>
        {message.sources && message.sources.length > 0 && message.status === 'done' && (
          <details className="border-t border-slate-100 pt-2 text-xs">
            <summary className="cursor-pointer font-medium text-slate-500 hover:text-slate-700">
              {message.sources.length} source excerpt
              {message.sources.length > 1 ? 's' : ''}
            </summary>
            <ol className="mt-2 space-y-2">
              {message.sources.map((source) => (
                <li
                  key={source.chunk_index}
                  className="rounded-lg bg-slate-50 p-2 text-slate-600"
                >
                  <p className="mb-1 font-mono text-[10px] text-slate-400">
                    chunk {source.chunk_index} · similarity {source.score.toFixed(3)}
                  </p>
                  <p className="line-clamp-4">{source.text}</p>
                </li>
              ))}
            </ol>
          </details>
        )}
      </div>
    </div>
  )
}
