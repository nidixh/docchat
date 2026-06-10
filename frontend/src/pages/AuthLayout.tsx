import type { ReactNode } from 'react'

/** Shared centered card layout for the login and register pages. */
export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <h1 className="text-center text-3xl font-bold tracking-tight text-indigo-600">
          DocChat
        </h1>
        <p className="mt-1 text-center text-sm text-slate-500">
          Ask AI questions about your documents
        </p>
        <div className="mt-8 rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
          <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
          <div className="mt-4">{children}</div>
        </div>
      </div>
    </main>
  )
}
