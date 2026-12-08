import { useState } from 'react'
import Inventory from './Inventory'
import Posts from './Posts'
import ContentCalendar from './ContentCalendar'
import Inbox from './Inbox'

const PAGES = [
  { id: 'overview', label: 'Overview' },
  { id: 'inbox', label: 'Instagram inbox' },
  { id: 'inventory', label: 'Inventory' },
  { id: 'posts', label: 'Posts' },
  { id: 'calendar', label: 'Content calendar' },
]

function daysLeft(iso) {
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000)
}

export default function Shell({ me, onLogout }) {
  const [page, setPage] = useState('overview')
  const account = me.accounts[0]
  const title = PAGES.find((p) => p.id === page).label

  return (
    <div className="min-h-screen md:grid md:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="hidden md:flex flex-col bg-navy text-white px-4 py-6">
        <div className="flex items-center gap-3 px-2">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-white text-navy font-bold">E</span>
          <div className="leading-tight">
            <p className="font-semibold">EStoreBuddy</p>
            <p className="text-xs text-white/50">Social commerce</p>
          </div>
        </div>

        <nav className="mt-8 flex flex-col gap-1" aria-label="Main">
          {PAGES.map((p) => (
            <button
              key={p.id}
              onClick={() => setPage(p.id)}
              aria-current={page === p.id ? 'page' : undefined}
              className={`rounded-lg px-3 py-2 text-left text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white ${
                page === p.id ? 'bg-white font-medium text-navy' : 'text-white/80 hover:bg-white/10'
              }`}
            >
              {p.label}
            </button>
          ))}
        </nav>
      </aside>

      <div className="min-w-0">
        <header className="border-b border-line bg-white">
          <div className="flex items-center justify-between gap-4 px-5 py-4 md:px-8">
            <div className="flex items-center gap-3 md:hidden">
              <span className="grid h-8 w-8 place-items-center rounded-lg bg-navy text-white font-bold">E</span>
              <span className="font-semibold">EStoreBuddy</span>
            </div>
            <h1 className="hidden md:block text-lg font-semibold tracking-tight">{title}</h1>

            <div className="flex items-center gap-3">
              {account && <span className="text-sm text-muted">@{account.username}</span>}
              <button
                onClick={onLogout}
                className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                Log out
              </button>
            </div>
          </div>

          <nav className="flex gap-1 overflow-x-auto border-t border-line px-3 md:hidden" aria-label="Main">
            {PAGES.map((p) => (
              <button
                key={p.id}
                onClick={() => setPage(p.id)}
                aria-current={page === p.id ? 'page' : undefined}
                className={`whitespace-nowrap px-3 py-2.5 text-sm ${page === p.id ? 'border-b-2 border-navy font-medium' : 'text-muted'}`}
              >
                {p.label}
              </button>
            ))}
          </nav>
        </header>

        <main className={page === 'inbox' ? 'px-3 py-4 md:px-6' : 'mx-auto max-w-3xl px-5 py-8 md:px-8'}>
          {page === 'overview' && <Overview me={me} goTo={setPage} />}
          {page === 'inbox' && <Inbox />}
          {page === 'inventory' && <Inventory />}
          {page === 'posts' && <Posts />}
          {page === 'calendar' && <ContentCalendar />}
        </main>
      </div>
    </div>
  )
}

function Overview({ me, goTo }) {
  const go = (id, label) => (
    <button onClick={() => goTo(id)} className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-mist">
      {label}
    </button>
  )
  return (
    <div className="space-y-6">
      <section aria-labelledby="channels">
        <h2 id="channels" className="text-base font-semibold">
          Connected channels
        </h2>
        <div className="mt-3 rounded-xl border border-line bg-white">
          {me.accounts.length === 0 ? (
            <p className="p-5 text-muted">No account connected yet.</p>
          ) : (
            me.accounts.map((a) => <ChannelRow key={a.username} account={a} />)
          )}
        </div>
      </section>

      <section aria-labelledby="next">
        <h2 id="next" className="text-base font-semibold">
          Getting started
        </h2>
        <ul className="mt-3 divide-y divide-line rounded-xl border border-line bg-white">
          <Step done>Connect Instagram</Step>
          <Step action={go('inventory', 'Add products')}>Add your products and stock</Step>
          <Step action={go('posts', 'Create a post')}>Publish a post and link it to a product</Step>
        </ul>
      </section>
    </div>
  )
}

function ChannelRow({ account }) {
  const days = daysLeft(account.token_expires_at)
  const expiring = days <= 7
  return (
    <div className="flex items-center justify-between gap-4 p-5">
      <div className="min-w-0">
        <p className="font-medium">@{account.username}</p>
        <p className="text-sm text-muted capitalize">{account.channel}</p>
      </div>
      <div className="text-right">
        <span className="inline-flex items-center gap-1.5 text-sm font-medium text-ok">
          <span className="h-2 w-2 rounded-full bg-ok" aria-hidden="true" />
          Connected
        </span>
        <p className={`text-sm ${expiring ? 'text-warn' : 'text-muted'}`}>
          {days > 0 ? `Access lasts ${days} more days` : 'Access expired. Reconnect Instagram.'}
        </p>
      </div>
    </div>
  )
}

function Step({ done, action, children }) {
  return (
    <li className="flex items-center gap-3 px-5 py-4">
      <span
        className={`grid h-5 w-5 shrink-0 place-items-center rounded-full border ${
          done ? 'border-ok bg-ok text-white' : 'border-line text-transparent'
        }`}
        aria-hidden="true"
      >
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none">
          <path d="M5 12.5l4.5 4.5L19 7" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
      <span className={`flex-1 ${done ? 'text-muted line-through' : ''}`}>{children}</span>
      <span className="sr-only">{done ? 'Done' : 'Not done yet'}</span>
      {action}
    </li>
  )
}
