import { useState } from 'react'
import { DocumentList } from '../components/DocumentList'
import { UploadButton } from '../components/UploadButton'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorBanner } from '../components/ui/ErrorBanner'
import { useAuth } from '../context/AuthContext'
import { useDocuments } from '../hooks/useDocuments'

/**
 * The main workspace: documents in a sidebar, chat about the selected
 * document in the main panel. On small screens the panels stack.
 */
export function WorkspacePage() {
  const { user, logout } = useAuth()
  const docs = useDocuments()
  const [selectedId, setSelectedId] = useState<number | null>(null)

  const selected = docs.documents.find((doc) => doc.id === selectedId) ?? null

  async function handleDelete(id: number) {
    await docs.remove(id)
    if (selectedId === id) setSelectedId(null)
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
        <h1 className="text-lg font-bold tracking-tight text-indigo-600">DocChat</h1>
        <div className="flex items-center gap-3">
          <span className="hidden text-sm text-slate-500 sm:inline">{user?.email}</span>
          <Button variant="ghost" onClick={logout}>
            Sign out
          </Button>
        </div>
      </header>

      <div className="flex flex-1 flex-col gap-4 p-4 sm:px-6 lg:flex-row">
        <aside className="w-full shrink-0 space-y-3 lg:w-80">
          <UploadButton onUpload={docs.upload} uploading={docs.uploading} />
          {docs.uploadError && (
            <ErrorBanner message={docs.uploadError} onRetry={docs.clearUploadError} />
          )}
          <DocumentList
            status={docs.status}
            documents={docs.documents}
            error={docs.error}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onDelete={handleDelete}
            onRetry={docs.refresh}
          />
        </aside>

        <main className="min-h-[50vh] flex-1">
          {selected ? (
            <div className="flex h-full items-center justify-center rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
              <p className="text-sm text-slate-500">
                Chat about <span className="font-semibold">{selected.filename}</span> coming
                next.
              </p>
            </div>
          ) : (
            <EmptyState
              title="Select a document"
              description="Pick a document from the list to start asking questions about it."
            />
          )}
        </main>
      </div>
    </div>
  )
}
