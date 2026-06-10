/** Document API calls. */

import { request } from './client'
import type { DocumentRead } from './types'

export function listDocuments(): Promise<DocumentRead[]> {
  return request<DocumentRead[]>('/api/documents')
}

export function uploadDocument(file: File): Promise<DocumentRead> {
  const form = new FormData()
  form.append('file', file)
  return request<DocumentRead>('/api/documents', { body: form })
}

export function deleteDocument(id: number): Promise<void> {
  return request<void>(`/api/documents/${id}`, { method: 'DELETE' })
}
