import { useEffect, useMemo, useState } from 'react'
import {
  listInboxComments,
  listInboxConversations,
  listInboxMessages,
  sendInboxMessage,
} from './api'

const STATUS = {
  RECEIVED: { label: 'New', classes: 'bg-brand/10 text-brand' },
  PROCESSING: { label: 'Processing', classes: 'bg-warn/10 text-warn' },
  PROCESSED: { label: 'Replied', classes: 'bg-ok/10 text-ok' },
  IGNORED: { label: 'Skipped', classes: 'bg-muted/10 text-muted' },
  FAILED: { label: 'Needs attention', classes: 'bg-warn/10 text-warn' },
}

function formatTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Time unavailable'
  return date.toLocaleString('en-KE', { dateStyle: 'medium', timeStyle: 'short' })
}

function relativeTime(value) {
  const elapsed = Math.max(0, Date.now() - new Date(value).getTime())
  const minutes = Math.floor(elapsed / 60000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  return `${Math.floor(hours / 24)}d ago`
}

function StatusBadge({ status }) {
  const item = STATUS[status] || STATUS.RECEIVED
  return <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${item.classes}`}>{item.label}</span>
}

function Avatar({ name }) {
  const initials = (name || 'IG')
    .replace(/^@/, '')
    .split(/[._\s-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase()
  return (
    <span
      aria-hidden="true"
      className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-navy text-xs font-semibold text-white"
    >
      {initials || 'IG'}
    </span>
  )
}

export default function Inbox() {
  const [comments, setComments] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [mobileView, setMobileView] = useState('list')
  const [mode, setMode] = useState('comments')
  const [filter, setFilter] = useState('all')
  const [error, setError] = useState(null)
  const [lastUpdated, setLastUpdated] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    listInboxComments()
      .then((rows) => {
        if (!active) return
        setComments(rows)
        setError(null)
        setLastUpdated(new Date())
        setSelectedId((current) => current || rows[0]?.id || null)
      })
      .catch((e) => {
        if (active) setError(e.message)
      })

    return () => {
      active = false
    }
  }, [refreshKey])

  useEffect(() => {
    const events = new EventSource('/api/inbox/events')
    const refresh = () => setRefreshKey((key) => key + 1)
    events.addEventListener('inbox_update', refresh)
    events.onopen = refresh
    return () => {
      events.close()
    }
  }, [])

  const shown = useMemo(() => {
    if (!comments) return []
    if (filter === 'needs') return comments.filter((item) => item.status === 'FAILED')
    if (filter === 'replied') return comments.filter((item) => item.status === 'PROCESSED')
    return comments
  }, [comments, filter])

  const selected = comments?.find((item) => item.id === selectedId) || shown[0] || comments?.[0] || null

  function chooseComment(item) {
    setSelectedId(item.id)
    setMobileView('thread')
  }

  return (
    <section className="overflow-hidden rounded-xl border border-line bg-white shadow-sm">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3 md:px-5">
        <div>
          <h2 className="font-semibold">Instagram inbox</h2>
          <p className="text-xs text-muted">
            {lastUpdated ? `Live activity · updated ${lastUpdated.toLocaleTimeString()}` : 'Loading activity…'}
          </p>
        </div>
        <button
          type="button"
          onClick={() => setRefreshKey((key) => key + 1)}
          className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Refresh
        </button>
      </header>

      <nav className="flex border-b border-line" aria-label="Inbox type">
        {[
          ['comments', 'Comments'],
          ['messages', 'Direct messages'],
        ].map(([value, label]) => (
          <button
            key={value}
            type="button"
            onClick={() => setMode(value)}
            aria-pressed={mode === value}
            className={`px-4 py-2.5 text-sm ${
              mode === value ? 'border-b-2 border-navy font-medium' : 'text-muted'
            }`}
          >
            {label}
          </button>
        ))}
      </nav>

      {mode === 'comments' && error && (
        <p role="alert" className="border-b border-warn/20 bg-warn/5 px-4 py-2 text-sm text-warn">
          Couldn’t refresh inbox: {error}
        </p>
      )}

      {mode === 'comments' && (
        <>
          <nav className="flex border-b border-line md:hidden" aria-label="Inbox views">
            {[
              ['list', 'Comments'],
              ['thread', 'Conversation'],
              ['activity', 'Activity'],
            ].map(([view, label]) => (
              <button
                key={view}
                type="button"
                onClick={() => setMobileView(view)}
                aria-pressed={mobileView === view}
                className={`flex-1 px-2 py-2.5 text-sm ${
                  mobileView === view ? 'border-b-2 border-navy font-medium' : 'text-muted'
                }`}
              >
                {label}
              </button>
            ))}
          </nav>
          <div className="grid h-[calc(100dvh-16rem)] min-h-[420px] grid-cols-1 md:h-[calc(100dvh-13rem)] md:grid-cols-[16rem_minmax(0,1fr)_18rem]">
        <aside
          aria-label="Recent comments"
          className={`min-h-0 flex-col border-r border-line ${
            mobileView === 'list' ? 'flex' : 'hidden'
          } md:flex`}
        >
          <div className="border-b border-line p-3">
            <div className="flex gap-2">
              {[
                ['all', 'All'],
                ['replied', 'Replied'],
                ['needs', 'Needs attention'],
              ].map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setFilter(value)}
                  aria-pressed={filter === value}
                  className={`rounded-full border px-2.5 py-1 text-xs ${
                    filter === value
                      ? 'border-navy bg-navy text-white'
                      : 'border-line text-muted hover:bg-mist'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
            {comments === null && <p className="p-4 text-sm text-muted">Loading comments…</p>}
            {comments?.length === 0 && (
              <p className="p-4 text-sm text-muted">No Instagram comments received yet.</p>
            )}
            {comments?.length > 0 && shown.length === 0 && (
              <p className="p-4 text-sm text-muted">No comments in this filter.</p>
            )}
            {shown.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => chooseComment(item)}
                aria-current={selected?.id === item.id ? 'true' : undefined}
                className={`grid w-full grid-cols-[2.5rem_minmax(0,1fr)] gap-x-3 border-b border-line p-3 text-left hover:bg-mist focus-visible:outline-2 focus-visible:outline-inset focus-visible:outline-brand ${
                  selected?.id === item.id ? 'bg-mist shadow-[inset_3px_0_0_0_var(--color-brand)]' : ''
                }`}
              >
                <Avatar name={item.customer_username} />
                <span className="min-w-0">
                  <span className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-medium">@{item.customer_username}</span>
                    <span className="shrink-0 text-[11px] text-muted">{relativeTime(item.received_at)}</span>
                  </span>
                  <span className="mt-1 block truncate text-sm text-muted">{item.text || 'Comment has no text'}</span>
                  <span className="mt-2 flex items-center justify-between gap-2">
                    <span className="truncate text-xs text-muted">{item.product_name || 'Unmatched post'}</span>
                    <StatusBadge status={item.status} />
                  </span>
                </span>
              </button>
            ))}
          </div>
        </aside>

        <section
          aria-label="Selected comment"
          className={`min-h-0 flex-col ${
            mobileView === 'thread' ? 'flex' : 'hidden'
          } md:flex`}
        >
          {selected ? <CommentThread item={selected} /> : <EmptyThread loading={comments === null} />}
        </section>

        <aside
          aria-label="Instagram activity"
          className={`min-h-0 flex-col border-l border-line ${
            mobileView === 'activity' ? 'flex' : 'hidden'
          } md:flex`}
        >
          <ActivityFeed comments={comments || []} />
        </aside>
          </div>
        </>
      )}
      {mode === 'messages' && <DirectMessages refreshKey={refreshKey} />}
    </section>
  )
}

function CommentThread({ item }) {
  return (
    <>
      <header className="flex items-center gap-3 border-b border-line px-4 py-3">
        <Avatar name={item.customer_username} />
        <div className="min-w-0 flex-1">
          <p className="truncate font-medium">@{item.customer_username}</p>
          <p className="text-xs text-muted">Instagram comment · {formatTime(item.received_at)}</p>
        </div>
        <StatusBadge status={item.status} />
      </header>

      {item.post_image_path && (
        <a
          href={item.post_permalink || item.post_image_path}
          target="_blank"
          rel="noreferrer"
          className="flex items-center gap-3 border-b border-line bg-mist/60 px-4 py-3"
        >
          <img
            src={item.post_image_path}
            alt=""
            className="h-11 w-11 rounded-lg border border-line object-cover"
          />
          <span className="min-w-0">
            <span className="block truncate text-sm font-medium">{item.product_name || 'Instagram post'}</span>
            <span className="block truncate text-xs text-muted">{item.post_caption || 'View post'}</span>
          </span>
          <span className="ml-auto shrink-0 text-xs text-brand">Open post</span>
        </a>
      )}

      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto bg-mist/40 p-4">
        <div className="max-w-[85%]">
          <p className="mb-1 text-xs text-muted">@{item.customer_username}</p>
          <div className="whitespace-pre-wrap break-words rounded-2xl rounded-bl-sm bg-white px-3 py-2.5 text-sm shadow-sm">
            {item.text || 'This comment contains no text.'}
          </div>
          <p className="mt-1 text-xs text-muted">{formatTime(item.received_at)}</p>
        </div>

        {item.reply_text && (
          <div className="ml-auto max-w-[85%]">
            <p className="mb-1 text-right text-xs text-muted">EStoreBuddy · AI reply</p>
            <div className="whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-ok/10 px-3 py-2.5 text-sm">
              {item.reply_text}
            </div>
            <p className="mt-1 text-right text-xs text-muted">
              {item.processed_at ? formatTime(item.processed_at) : 'Reply generated'}
            </p>
          </div>
        )}

        {!item.reply_text && <OutcomeMessage item={item} />}
      </div>

      <footer className="border-t border-line px-4 py-3 text-xs text-muted">
        Auto-replies are limited to clear product questions about availability, stock, price, size, or color.
      </footer>
    </>
  )
}

function OutcomeMessage({ item }) {
  const message = {
    RECEIVED: 'Comment received; waiting for processing.',
    PROCESSING: 'Checking product details and preparing a reply…',
    IGNORED: item.error || 'No reply was sent for this comment.',
    FAILED: item.error || 'Reply processing failed. Check the worker logs.',
  }[item.status]

  return (
    <div
      role={item.status === 'FAILED' ? 'alert' : 'status'}
      className={`mx-auto max-w-[90%] rounded-lg px-3 py-2 text-center text-xs ${
        item.status === 'FAILED'
          ? 'bg-warn/10 text-warn'
          : item.status === 'IGNORED'
            ? 'bg-muted/10 text-muted'
            : 'bg-brand/10 text-brand'
      }`}
    >
      {message || 'No reply has been recorded.'}
    </div>
  )
}

function EmptyThread({ loading }) {
  return (
    <div className="grid flex-1 place-items-center p-8 text-center">
      <div>
        <p className="font-medium">{loading ? 'Loading inbox…' : 'Select a comment'}</p>
        {!loading && <p className="mt-1 text-sm text-muted">New Instagram comment activity will appear here.</p>}
      </div>
    </div>
  )
}

function ActivityFeed({ comments }) {
  const sorted = [...comments].sort(
    (a, b) => new Date(b.received_at).getTime() - new Date(a.received_at).getTime(),
  )

  return (
    <>
      <header className="border-b border-line px-4 py-3">
        <h3 className="font-semibold">Instagram activity</h3>
        <p className="text-xs text-muted">Updates as webhook activity arrives</p>
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto px-4">
        {sorted.length === 0 && <p className="py-4 text-sm text-muted">No activity yet.</p>}
        <ol className="divide-y divide-line">
          {sorted.map((item) => (
            <li key={item.id} className="grid grid-cols-[0.5rem_minmax(0,1fr)] gap-3 py-3">
              <span
                aria-hidden="true"
                className={`mt-1.5 h-2 w-2 rounded-full ${
                  item.status === 'PROCESSED'
                    ? 'bg-ok'
                    : item.status === 'FAILED'
                      ? 'bg-warn'
                      : item.status === 'IGNORED'
                        ? 'bg-muted'
                        : 'bg-brand'
                }`}
              />
              <span className="min-w-0">
                <span className="block text-sm font-medium">
                  {item.status === 'PROCESSED'
                    ? `Reply posted to @${item.customer_username}`
                    : item.status === 'FAILED'
                      ? `Reply needs attention · @${item.customer_username}`
                      : item.status === 'IGNORED'
                        ? `Comment skipped · @${item.customer_username}`
                        : `Comment received · @${item.customer_username}`}
                </span>
                <span className="mt-1 block truncate text-xs text-muted">{item.text || 'Comment has no text'}</span>
                <time className="mt-1 block text-xs text-muted" dateTime={item.received_at}>
                  {formatTime(item.received_at)}
                </time>
              </span>
            </li>
          ))}
        </ol>
      </div>
    </>
  )
}

function DirectMessages({ refreshKey }) {
  const [conversations, setConversations] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [messages, setMessages] = useState(null)
  const [draft, setDraft] = useState('')
  const [error, setError] = useState(null)
  const [sending, setSending] = useState(false)
  const [mobileView, setMobileView] = useState('list')

  useEffect(() => {
    let active = true
    listInboxConversations()
      .then((rows) => {
        if (!active) return
        setConversations(rows)
        setSelectedId((current) =>
          rows.some((conversation) => conversation.id === current)
            ? current
            : rows[0]?.id || null,
        )
        setError(null)
      })
      .catch((e) => {
        if (active) setError(e.message)
      })
    return () => {
      active = false
    }
  }, [refreshKey])

  useEffect(() => {
    let active = true
    if (!selectedId) {
      setMessages([])
      return () => {
        active = false
      }
    }
    setMessages(null)
    listInboxMessages(selectedId)
      .then((rows) => {
        if (active) setMessages(rows)
      })
      .catch((e) => {
        if (active) setError(e.message)
      })
    return () => {
      active = false
    }
  }, [selectedId, refreshKey])

  const selected = conversations?.find((item) => item.id === selectedId) || null
  const replyExpiresAt = selected?.reply_window_expires_at
    ? new Date(selected.reply_window_expires_at).getTime()
    : 0
  const canReply = Boolean(selected && replyExpiresAt > Date.now())
  const textBytes = new TextEncoder().encode(draft.trim()).length

  async function submit(event) {
    event.preventDefault()
    if (!selected || !canReply || !draft.trim() || textBytes > 1000 || sending) return
    setSending(true)
    setError(null)
    try {
      const sent = await sendInboxMessage(selected.id, draft)
      setMessages((current) => [...(current || []), sent])
      setDraft('')
      setConversations(await listInboxConversations())
    } catch (e) {
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  function chooseConversation(conversation) {
    setSelectedId(conversation.id)
    setMobileView('thread')
  }

  return (
    <div className="grid h-[calc(100dvh-13rem)] min-h-[420px] grid-cols-1 md:grid-cols-[19rem_minmax(0,1fr)]">
      <aside
        aria-label="Direct message conversations"
        className={`min-h-0 flex-col border-r border-line ${
          mobileView === 'list' ? 'flex' : 'hidden'
        } md:flex`}
      >
        <header className="border-b border-line px-4 py-3">
          <h3 className="font-semibold">Direct messages</h3>
          <p className="text-xs text-muted">Conversations arrive through Instagram webhooks</p>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto">
          {conversations === null && <p className="p-4 text-sm text-muted">Loading messages…</p>}
          {conversations?.length === 0 && (
            <p className="p-4 text-sm text-muted">No direct messages received yet.</p>
          )}
          {conversations?.map((conversation) => (
            <button
              key={conversation.id}
              type="button"
              onClick={() => chooseConversation(conversation)}
              aria-current={selectedId === conversation.id ? 'true' : undefined}
              className={`grid w-full grid-cols-[2.5rem_minmax(0,1fr)] gap-x-3 border-b border-line p-3 text-left hover:bg-mist focus-visible:outline-2 focus-visible:outline-inset focus-visible:outline-brand ${
                selectedId === conversation.id
                  ? 'bg-mist shadow-[inset_3px_0_0_0_var(--color-brand)]'
                  : ''
              }`}
            >
              <Avatar name={conversation.customer_label} />
              <span className="min-w-0">
                <span className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-medium">{conversation.customer_label}</span>
                  <span className="shrink-0 text-[11px] text-muted">
                    {relativeTime(conversation.last_message_at)}
                  </span>
                </span>
                <span className="mt-1 block truncate text-sm text-muted">
                  {conversation.last_message_preview || 'Shared content'}
                </span>
                <span className="mt-2 block text-xs text-muted">
                  {conversation.can_reply ? 'Reply window open' : 'Reply window closed'}
                </span>
              </span>
            </button>
          ))}
        </div>
      </aside>

      <section
        aria-label="Selected direct message conversation"
        className={`min-h-0 flex-col ${mobileView === 'thread' ? 'flex' : 'hidden'} md:flex`}
      >
        {error && (
          <p role="alert" className="border-b border-warn/20 bg-warn/5 px-4 py-2 text-sm text-warn">
            {error}
          </p>
        )}
        {selected ? (
          <>
            <header className="flex items-center gap-3 border-b border-line px-4 py-3">
              <button
                type="button"
                onClick={() => setMobileView('list')}
                className="mr-1 text-sm text-brand md:hidden"
              >
                Back
              </button>
              <Avatar name={selected.customer_label} />
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{selected.customer_label}</p>
                <p className="text-xs text-muted">Instagram direct message</p>
              </div>
            </header>
            <div className="min-h-0 flex-1 space-y-4 overflow-y-auto bg-mist/40 p-4">
              {messages === null && <p className="text-sm text-muted">Loading conversation…</p>}
              {messages?.map((message) => (
                <div
                  key={message.id}
                  className={`max-w-[85%] ${
                    message.direction === 'OUTBOUND' ? 'ml-auto' : ''
                  }`}
                >
                  <p
                    className={`mb-1 text-xs text-muted ${
                      message.direction === 'OUTBOUND' ? 'text-right' : ''
                    }`}
                  >
                    {message.direction === 'OUTBOUND' ? 'You' : selected.customer_label}
                  </p>
                  <div
                    className={`whitespace-pre-wrap break-words rounded-2xl px-3 py-2.5 text-sm shadow-sm ${
                      message.direction === 'OUTBOUND'
                        ? 'rounded-br-sm bg-brand/10'
                        : 'rounded-bl-sm bg-white'
                    }`}
                  >
                    {message.text ||
                      (message.attachment_type
                        ? `Sent a ${message.attachment_type}`
                        : 'Shared content')}
                  </div>
                  <p
                    className={`mt-1 text-xs text-muted ${
                      message.direction === 'OUTBOUND' ? 'text-right' : ''
                    }`}
                  >
                    {formatTime(message.sent_at)}
                  </p>
                </div>
              ))}
              {messages?.length === 0 && (
                <p className="text-center text-sm text-muted">No message history is available.</p>
              )}
            </div>
            <form onSubmit={submit} className="border-t border-line p-3">
              {canReply ? (
                <>
                  <div className="flex items-end gap-2">
                    <textarea
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                      maxLength={1000}
                      rows={2}
                      placeholder="Write a reply…"
                      aria-label="Message"
                      className="min-h-12 flex-1 resize-y rounded-lg border border-line px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-brand"
                    />
                    <button
                      type="submit"
                      disabled={!draft.trim() || textBytes > 1000 || sending}
                      className="rounded-lg bg-navy px-4 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {sending ? 'Sending…' : 'Send'}
                    </button>
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    Replies are available within 24 hours of the customer’s latest message · {textBytes}/1000 bytes
                  </p>
                </>
              ) : (
                <p className="text-sm text-muted">
                  The standard 24-hour reply window is closed. The customer must message again before you can reply.
                </p>
              )}
            </form>
          </>
        ) : (
          <EmptyThread loading={conversations === null} />
        )}
      </section>
    </div>
  )
}
