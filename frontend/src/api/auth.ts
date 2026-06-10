/** Auth API calls. */

import { request } from './client'
import type { Token, UserRead } from './types'

export function register(email: string, password: string): Promise<UserRead> {
  return request<UserRead>('/api/auth/register', { body: { email, password } })
}

/** OAuth2 password flow: form-encoded, `username` carries the email. */
export function login(email: string, password: string): Promise<Token> {
  return request<Token>('/api/auth/login', {
    body: new URLSearchParams({ username: email, password }),
  })
}

export function me(): Promise<UserRead> {
  return request<UserRead>('/api/auth/me')
}
