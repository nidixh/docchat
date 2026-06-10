/**
 * TypeScript mirrors of the backend's Pydantic schemas.
 * Single source of truth for every payload crossing the API boundary.
 */

export interface UserRead {
  id: number
  email: string
  created_at: string
}

export interface Token {
  access_token: string
  token_type: 'bearer'
}

export interface DocumentRead {
  id: number
  filename: string
  content_type: string
  size_bytes: number
  chunk_count: number
  embedding_model: string
  created_at: string
}

/** A retrieved excerpt sent in the `sources` SSE event. */
export interface SourceChunk {
  chunk_index: number
  text: string
  score: number
}

/** The backend's uniform error envelope. */
export interface ApiErrorBody {
  detail: string
  code: string
}
