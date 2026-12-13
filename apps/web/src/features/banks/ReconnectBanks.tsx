import { useState } from 'react'
import { usePlaidLink } from 'react-plaid-link'
import { notice, plainButton } from '@/lib/ui'
import { useCreateReconnectTokenMutation } from './api'
import { OAUTH_RETURN_PATH } from './LinkBankButton'
import type { BankLink } from './schemas'
import { useOpenLinkOnce } from './useOpenLinkOnce'

// Its own key, so an OAuth bank sending him back reopens Link to reconnect, never to link a second copy.
const RECONNECT_TOKEN_KEY = 'moneythread.reconnectToken'

type Props = {
  bankLinks: BankLink[]
  canReconnect: boolean
  onReconnected: () => Promise<void>
  onError: (message: string) => void
}

function reconnectReturn(): { token: string; receivedRedirectUri: string } | null {
  if (window.location.pathname !== OAUTH_RETURN_PATH) return null
  const token = localStorage.getItem(RECONNECT_TOKEN_KEY)
  return token ? { token, receivedRedirectUri: window.location.href } : null
}

/** Names each bank that wants him to sign in again, and opens Plaid Link in update mode to do it. */
export function ReconnectBanks({ bankLinks, canReconnect, onReconnected, onError }: Props) {
  const [createReconnectToken] = useCreateReconnectTokenMutation()
  const [returning] = useState(reconnectReturn)
  const [token, setToken] = useState<string | null>(returning?.token ?? null)
  const [busy, setBusy] = useState(returning !== null)

  function finish() {
    localStorage.removeItem(RECONNECT_TOKEN_KEY)
    if (window.location.pathname === OAUTH_RETURN_PATH) window.history.replaceState(null, '', '/')
    setToken(null)
    setBusy(false)
  }

  const { open, ready } = usePlaidLink({
    token,
    receivedRedirectUri: returning && token === returning.token ? returning.receivedRedirectUri : undefined,
    // Update mode keeps the bank's access token, so there is nothing to exchange; a refresh reads the bank again.
    onSuccess: () => {
      onReconnected().finally(finish)
    },
    onExit: finish,
  })

  useOpenLinkOnce(token, ready, open)

  function start(bankLink: BankLink) {
    setBusy(true)
    createReconnectToken(bankLink.id)
      .unwrap()
      .then((body) => {
        localStorage.setItem(RECONNECT_TOKEN_KEY, body.link_token)
        setToken(body.link_token)
      })
      .catch(() => {
        setBusy(false)
        onError('Plaid could not be reached. Try again in a minute.')
      })
  }

  const needing = bankLinks.filter((bankLink) => bankLink.needs_login)
  if (needing.length === 0) return null

  return (
    <section aria-label="Banks to reconnect" className={`${notice} mb-4 grid gap-2`}>
      {needing.map((bankLink) => (
        <div key={bankLink.id} className="flex flex-wrap items-center gap-3">
          <p className="min-w-0 flex-1">
            {bankLink.institution_name} needs you to sign in again before its new transactions can come in.
          </p>
          {canReconnect && (
            <button
              type="button"
              aria-label={`Reconnect ${bankLink.institution_name}`}
              className={`${plainButton} text-ink`}
              onClick={() => start(bankLink)}
              disabled={busy}
            >
              {busy ? 'Reconnecting…' : 'Reconnect'}
            </button>
          )}
        </div>
      ))}
    </section>
  )
}
