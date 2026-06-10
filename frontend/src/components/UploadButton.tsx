import { useRef, type ChangeEvent } from 'react'
import { Button } from './ui/Button'

interface UploadButtonProps {
  onUpload: (file: File) => Promise<unknown>
  uploading: boolean
}

/** "Upload document" button wrapping a hidden file input. */
export function UploadButton({ onUpload, uploading }: UploadButtonProps) {
  const inputRef = useRef<HTMLInputElement>(null)

  async function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = '' // allow re-selecting the same file
    if (!file) return
    await onUpload(file).catch(() => {
      /* the hook records uploadError; the page renders it */
    })
  }

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept=".txt,.md,.pdf"
        className="hidden"
        onChange={handleChange}
        data-testid="file-input"
      />
      <Button
        onClick={() => inputRef.current?.click()}
        loading={uploading}
        className="w-full"
      >
        {uploading ? 'Indexing…' : 'Upload document'}
      </Button>
    </>
  )
}
