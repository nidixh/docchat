/**
 * DocumentList renders exactly one of four mutually exclusive states
 * (loading / error / empty / list) — each is asserted here, plus the
 * selection and delete interactions.
 */

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { DocumentRead } from '../../api/types'
import { DocumentList } from '../DocumentList'

const baseProps = {
  error: null,
  selectedId: null,
  onSelect: () => {},
  onDelete: () => {},
  onRetry: () => {},
}

function makeDocument(overrides: Partial<DocumentRead> = {}): DocumentRead {
  return {
    id: 1,
    filename: 'notes.txt',
    content_type: 'text/plain',
    size_bytes: 2048,
    chunk_count: 3,
    embedding_model: 'ollama/nomic-embed-text',
    created_at: '2026-06-10T12:00:00Z',
    ...overrides,
  }
}

describe('DocumentList', () => {
  it('shows a spinner while loading', () => {
    render(<DocumentList {...baseProps} status="loading" documents={[]} />)
    expect(screen.getByTestId('documents-loading')).toBeInTheDocument()
  })

  it('shows the error with a retry button that calls onRetry', async () => {
    const onRetry = vi.fn()
    render(
      <DocumentList
        {...baseProps}
        status="error"
        documents={[]}
        error="Could not reach the server"
        onRetry={onRetry}
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Could not reach the server')
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(onRetry).toHaveBeenCalledOnce()
  })

  it('shows the empty state when there are no documents', () => {
    render(<DocumentList {...baseProps} status="ready" documents={[]} />)
    expect(screen.getByText('No documents yet')).toBeInTheDocument()
  })

  it('renders documents with metadata and selects on click', async () => {
    const onSelect = vi.fn()
    render(
      <DocumentList
        {...baseProps}
        status="ready"
        documents={[makeDocument()]}
        onSelect={onSelect}
      />,
    )
    expect(screen.getByText('notes.txt')).toBeInTheDocument()
    expect(screen.getByText(/2\.0 KB · 3 chunks/)).toBeInTheDocument()

    await userEvent.click(screen.getByText('notes.txt'))
    expect(onSelect).toHaveBeenCalledWith(1)
  })

  it('deletes via the per-document delete button', async () => {
    const onDelete = vi.fn()
    render(
      <DocumentList
        {...baseProps}
        status="ready"
        documents={[makeDocument()]}
        onDelete={onDelete}
      />,
    )
    await userEvent.click(screen.getByRole('button', { name: 'Delete notes.txt' }))
    expect(onDelete).toHaveBeenCalledWith(1)
  })

  it('highlights the selected document', () => {
    render(
      <DocumentList
        {...baseProps}
        status="ready"
        documents={[makeDocument(), makeDocument({ id: 2, filename: 'other.pdf' })]}
        selectedId={2}
      />,
    )
    const selectedRow = screen.getByText('other.pdf').closest('div')
    expect(selectedRow).toHaveClass('bg-indigo-50')
  })
})
