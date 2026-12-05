import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeStore } from '@/app/store/store'
import { banksApi } from './api'

function answer(body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('bank responses are checked before the page sees them', () => {
  it('WHEN the link token answer has no token THEN linking fails', async () => {
    answer({ token: 'link-sandbox-1' })
    const store = makeStore()

    const result = await store.dispatch(banksApi.endpoints.createLinkToken.initiate())

    expect('error' in result).toBe(true)
  })
})
