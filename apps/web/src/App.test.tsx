import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

function respondWith(status: number, body: unknown) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status })))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('App', () => {
  it('WHEN the health check is still running THEN it says checking', () => {
    vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise(() => {})))
    render(<App />)
    expect(screen.getByText('Database: checking…')).toBeInTheDocument()
  })

  it('WHEN the API reports the database up THEN it shows Database: up', async () => {
    respondWith(200, { ok: true, database: 'up' })
    render(<App />)
    expect(await screen.findByText('Database: up')).toBeInTheDocument()
    expect(fetch).toHaveBeenCalledWith('/api/health', expect.anything())
  })

  it('WHEN the API reports the database down THEN it shows Database: down', async () => {
    respondWith(503, { ok: false, database: 'down' })
    render(<App />)
    expect(await screen.findByText('Database: down')).toBeInTheDocument()
  })

  it('WHEN the API cannot be reached THEN it shows Database: unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    render(<App />)
    expect(await screen.findByText('Database: unreachable')).toBeInTheDocument()
  })
})
