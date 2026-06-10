/**
 * Document list state machine.
 *
 * `status` is an explicit union — 'loading' | 'error' | 'ready' — so the UI
 * renders exactly one of spinner / error banner / (list or empty state)
 * instead of inferring state from nullable data.
 */

import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../api/client'
import * as documentsApi from '../api/documents'
import type { DocumentRead } from '../api/types'

export type DocumentsStatus = 'loading' | 'error' | 'ready'

export interface UseDocuments {
  status: DocumentsStatus
  documents: DocumentRead[]
  error: string | null
  refresh: () => void
  upload: (file: File) => Promise<DocumentRead>
  remove: (id: number) => Promise<void>
  uploading: boolean
  uploadError: string | null
  clearUploadError: () => void
}

function message(err: unknown): string {
  return err instanceof ApiError ? err.message : 'Could not reach the server'
}

export function useDocuments(): UseDocuments {
  const [status, setStatus] = useState<DocumentsStatus>('loading')
  const [documents, setDocuments] = useState<DocumentRead[]>([])
  const [error, setError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)

  const refresh = useCallback(() => {
    setStatus('loading')
    setError(null)
    documentsApi
      .listDocuments()
      .then((list) => {
        setDocuments(list)
        setStatus('ready')
      })
      .catch((err) => {
        setError(message(err))
        setStatus('error')
      })
  }, [])

  useEffect(refresh, [refresh])

  const upload = useCallback(async (file: File) => {
    setUploading(true)
    setUploadError(null)
    try {
      const created = await documentsApi.uploadDocument(file)
      setDocuments((current) => [created, ...current])
      return created
    } catch (err) {
      setUploadError(message(err))
      throw err
    } finally {
      setUploading(false)
    }
  }, [])

  const remove = useCallback(async (id: number) => {
    await documentsApi.deleteDocument(id)
    setDocuments((current) => current.filter((doc) => doc.id !== id))
  }, [])

  return {
    status,
    documents,
    error,
    refresh,
    upload,
    remove,
    uploading,
    uploadError,
    clearUploadError: useCallback(() => setUploadError(null), []),
  }
}
