export default function Login({ error }) {
  return (
    <div className="min-h-screen md:grid md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="bg-navy text-white px-8 py-10 md:px-14 md:py-16 flex flex-col justify-between gap-12">
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-white text-navy font-bold">
            E
          </span>
          <span className="font-semibold tracking-tight">EStoreBuddy</span>
        </div>

        <div className="max-w-md">
          <h1 className="text-3xl md:text-4xl font-semibold leading-tight tracking-tight">
            Run your Instagram shop from one place
          </h1>
          <p className="mt-4 text-white/70 leading-relaxed">
            Post your products, keep stock in step with what you sell, and get paid by M-Pesa
            without leaving the chat.
          </p>
        </div>

        <p className="hidden md:block text-sm text-white/50">Built for Kenyan small businesses.</p>
      </aside>

      <main className="grid place-items-center px-6 py-12 md:px-12">
        <div className="w-full max-w-sm">
          <h2 className="text-2xl font-semibold tracking-tight">Connect your Instagram</h2>
          <p className="mt-2 text-muted leading-relaxed">
            Sign in with the Instagram business account you sell from. You'll approve access on
            Instagram, and we never see your password.
          </p>

          {error && (
            <p
              role="alert"
              className="mt-5 rounded-lg border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-warn"
            >
              {error}
            </p>
          )}

          <a
            href="/auth/instagram/login"
            className="mt-6 flex w-full items-center justify-center gap-3 rounded-xl bg-navy px-5 py-3.5 font-medium text-white transition-colors hover:bg-navy-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            <InstagramMark />
            Connect Instagram
          </a>

          <p className="mt-4 text-sm text-muted">
            Works with Instagram Business and Creator accounts.
          </p>
        </div>
      </main>
    </div>
  )
}

function InstagramMark() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="3" y="3" width="18" height="18" rx="5" stroke="currentColor" strokeWidth="1.8" />
      <circle cx="12" cy="12" r="4" stroke="currentColor" strokeWidth="1.8" />
      <circle cx="17.2" cy="6.8" r="1.2" fill="currentColor" />
    </svg>
  )
}
