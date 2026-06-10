import type { DocumentRead } from '../api/types'
import { formatBytes, formatDate } from '../lib/format'
import { EmptyState } from './ui/EmptyState'
import { ErrorBanner } from './ui/ErrorBanner'
import { Spinner } from './ui/Spinner'
import type { DocumentsStatus } from '../hooks/useDocuments'

interface DocumentListProps {
  status: DocumentsStatus
  documents: DocumentRead[]
  error: string | null
  selectedId: number | null
  onSelect: (id: number) => void
  onDelete: (id: number) => void
  onRetry: () => void
}

/** Renders exactly one of: spinner, error banner, empty state, or the list. */
export function DocumentList({
  status,
  documents,
  error,
  selectedId,
  onSelect,
  onDelete,
  onRetry,
}: DocumentListProps) {
  if (status === 'loading') {
    return (
      <div className="flex justify-center py-8" data-testid="documents-loading">
        <Spinner className="size-6 text-indigo-600" />
      </div>
    )
  }
  if (status === 'error') {
    return <ErrorBanner message={error ?? 'Failed to load documents'} onRetry={onRetry} />
  }
  if (documents.length === 0) {
    return (
      <EmptyState
        title="No documents yet"
        description="Upload a .txt, .md, or .pdf file to start asking questions."
      />
    )
  }
  return (
    <ul className="space-y-1.5">
      {documents.map((doc) => (
        <li key={doc.id}>
          <div
            className={`group flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left transition-colors ${
              doc.id === selectedId
                ? 'bg-indigo-50 ring-1 ring-inset ring-indigo-200'
                : 'hover:bg-slate-100'
            }`}
          >
            <button
              type="button"
              onClick={() => onSelect(doc.id)}
              className="min-w-0 flex-1 text-left"
            >
              <p className="truncate text-sm font-medium text-slate-800">{doc.filename}</p>
              <p className="text-xs text-slate-500">
                {formatBytes(doc.size_bytes)} · {doc.chunk_count}{' '}
                {doc.chunk_count === 1 ? 'chunk' : 'chunks'} · {formatDate(doc.created_at)}
              </p>
            </button>
            <button
              type="button"
              aria-label={`Delete ${doc.filename}`}
              onClick={() => onDelete(doc.id)}
              className="rounded p-1 text-slate-400 opacity-0 transition-opacity hover:bg-red-50 hover:text-red-600 focus:opacity-100 group-hover:opacity-100"
            >
              <svg viewBox="0 0 20 20" fill="currentColor" className="size-4">
                <path
                  fillRule="evenodd"
                  d="M8.75 1A2.75 2.75 0 0 0 6 3.75v.443c-.795.077-1.584.176-2.365.298a.75.75 0 1 0 .23 1.482l.149-.022.841 10.518A2.75 2.75 0 0 0 7.596 19h4.807a2.75 2.75 0 0 0 2.742-2.53l.841-10.52.149.023a.75.75 0 0 0 .23-1.482 41.03 41.03 0 0 0-2.365-.298V3.75A2.75 2.75 0 0 0 11.25 1h-2.5ZM10 4c.84 0 1.673.025 2.5.075V3.75c0-.69-.56-1.25-1.25-1.25h-2.5c-.69 0-1.25.56-1.25 1.25v.325C8.327 4.025 9.16 4 10 4ZM8.58 7.72a.75.75 0 0 0-1.5.06l.3 7.5a.75.75 0 1 0 1.5-.06l-.3-7.5Zm4.34.06a.75.75 0 1 0-1.5-.06l-.3 7.5a.75.75 0 1 0 1.5.06l.3-7.5Z"
                  clipRule="evenodd"
                />
              </svg>
            </button>
          </div>
        </li>
      ))}
    </ul>
  )
}
