import { useCallback, useEffect, useState } from 'react'
import { getMe, logout } from './api'
import Login from './Login'
import Shell from './Shell'

// The backend sends ?ig_error=... when the merchant cancels on Instagram.
// Read it once at load and clean the address bar so a refresh doesn't repeat it.
function takeIgError() {
  const params = new URLSearchParams(window.location.search)
  if (!params.has('ig_error')) return null
  const value = params.get('ig_error')
  window.history.replaceState({}, '', window.location.pathname)
  return value
}
const initialIgError = takeIgError()

function messageFor(code) {
  if (!code) return null
  if (code === 'user_denied' || code === 'access_denied')
    return "Instagram access wasn't approved. Connect again and choose Allow."
  return "Instagram couldn't complete the connection. Try again."
}

export default function App() {
  const [me, setMe] = useState(undefined) // undefined = loading, null = logged out
  const [loadError, setLoadError] = useState(null)

  const load = useCallback(() => {
    setLoadError(null)
    getMe()
      .then(setMe)
      .catch(() => setLoadError("Can't reach the server. Check that the backend is running."))
  }, [])

  useEffect(load, [load])

  async function handleLogout() {
    await logout()
    setMe(null)
  }

  if (loadError) {
    return (
      <div className="min-h-screen grid place-items-center p-6">
        <div className="max-w-sm text-center">
          <p className="text-ink">{loadError}</p>
          <button
            onClick={load}
            className="mt-4 rounded-lg bg-navy px-4 py-2 text-sm font-medium text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            Try again
          </button>
        </div>
      </div>
    )
  }

  if (me === undefined) {
    return <div className="min-h-screen grid place-items-center text-muted">Loading…</div>
  }

  if (me === null) return <Login error={messageFor(initialIgError)} />

  return <Shell me={me} onLogout={handleLogout} />
}
