import { useEffect, useState, type ReactNode } from 'react'
import { usePlaidLink } from 'react-plaid-link'
import { useCreateLinkTokenMutation, useLinkBankMutation } from './api'
import { useOpenLinkOnce } from './useOpenLinkOnce'

// Must match PLAID_REDIRECT_URI on the API and Allowed redirect URIs in the Plaid dashboard.
export const OAUTH_RETURN_PATH = '/oauth-return'
// An OAuth bank reloads the page on its way back, so the token has to outlive this tab's memory.
const LINK_TOKEN_KEY = 'moneythread.linkToken'

type Props = {
  onError: (message: string) => void
  className: string
  icon: ReactNode
  labelClassName: string
}

function oauthReturn(): { token: string; receivedRedirectUri: string } | null {
  if (window.location.pathname !== OAUTH_RETURN_PATH) return null
  const token = localStorage.getItem(LINK_TOKEN_KEY)
  return token ? { token, receivedRedirectUri: window.location.href } : null
}

function leaveOauthReturn() {
  localStorage.removeItem(LINK_TOKEN_KEY)
  if (window.location.pathname === OAUTH_RETURN_PATH) window.history.replaceState(null, '', '/')
}

export function LinkBankButton({ onError, className, icon, labelClassName }: Props) {
  const [createLinkToken] = useCreateLinkTokenMutation()
  const [linkBank] = useLinkBankMutation()
  const [returning] = useState(oauthReturn)
  const [token, setToken] = useState<string | null>(returning?.token ?? null)
  const [busy, setBusy] = useState(returning !== null)

  function finish() {
    leaveOauthReturn()
    setToken(null)
    setBusy(false)
  }

  const { open, ready } = usePlaidLink({
    token,
    receivedRedirectUri: returning && token === returning.token ? returning.receivedRedirectUri : undefined,
    onSuccess: (publicToken, metadata) => {
      if (!publicToken) return
      linkBank({
        public_token: publicToken,
        institution_id: metadata.institution?.institution_id ?? null,
        institution_name: metadata.institution?.name ?? 'Bank',
      })
        .unwrap()
        .catch(() => onError('Linking the bank failed. Try again in a minute.'))
        .finally(finish)
    },
    onExit: finish,
  })

  useEffect(() => {
    if (returning === null && window.location.pathname === OAUTH_RETURN_PATH) leaveOauthReturn()
  }, [returning])

  useOpenLinkOnce(token, ready, open)

  function start() {
    setBusy(true)
    createLinkToken()
      .unwrap()
      .then((body) => {
        localStorage.setItem(LINK_TOKEN_KEY, body.link_token)
        setToken(body.link_token)
      })
      .catch(() => {
        setBusy(false)
        onError('Plaid could not be reached. Try again in a minute.')
      })
  }

  const label = busy ? 'Linking…' : 'Link a bank'
  return (
    <button type="button" aria-label={label} title={label} className={className} onClick={start} disabled={busy}>
      {icon}
      <span className={labelClassName}>{label}</span>
    </button>
  )
}
