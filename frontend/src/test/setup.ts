// Registers jest-dom matchers (toBeInTheDocument, ...) with Vitest's expect.
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// We don't enable Vitest globals, so Testing Library's automatic cleanup
// never registers itself — unmount rendered trees between tests manually.
afterEach(cleanup)
