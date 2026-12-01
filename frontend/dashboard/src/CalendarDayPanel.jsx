import { useState } from 'react'
import PostComposer from './PostComposer'
import { cancelPost } from './api'
import { effectiveTime } from './CalendarBits'
import { formatNairobiDay, nairobiParts } from './nairobiTime'

const STATUS_LABELS = {
  SCHEDULED: 'Scheduled',
  PUBLISHED: 'Published',
  FAILED: 'Failed',
  CANCELLED: 'Cancelled',
  PUBLISHING: 'Publishing',
}

function CalendarPost({ post, onCancelled }) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const time = nairobiParts(effectiveTime(post))?.time

  async function confirmCancel() {
    setBusy(true)
    setError(null)
    try {
      await cancelPost(post.id)
      setConfirming(false)
      onCancelled()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="flex gap-3 p-4">
      <img src={post.image_path} alt="" className="h-16 w-16 shrink-0 rounded-lg border border-line object-cover" />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{time} · {STATUS_LABELS[post.status] || post.status}</p>
        <p className="mt-1 whitespace-pre-wrap break-words text-sm">{post.caption || 'No caption'}</p>
        {post.product_name && <p className="mt-1 text-xs text-muted">Linked to {post.product_name}</p>}
        {post.status === 'PUBLISHED' && post.permalink && (
          <a href={post.permalink} target="_blank" rel="noreferrer" className="mt-1 inline-block text-xs text-brand underline">
            View post
          </a>
        )}
        {post.status === 'FAILED' && post.error && <p className="mt-1 text-xs text-warn">{post.error}</p>}
        {post.status === 'SCHEDULED' && (
          <div className="mt-2">
            {!confirming ? (
              <button
                type="button"
                onClick={() => setConfirming(true)}
                className="rounded-lg border border-line px-3 py-1 text-xs font-medium hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                Cancel
              </button>
            ) : (
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span>Cancel this scheduled post?</span>
                <button type="button" onClick={confirmCancel} disabled={busy} className="font-medium text-warn underline">
                  {busy ? 'Cancelling…' : 'Confirm cancel'}
                </button>
                <button type="button" onClick={() => setConfirming(false)} disabled={busy} className="underline">
                  Keep scheduled
                </button>
              </div>
            )}
          </div>
        )}
        {error && <p role="alert" className="mt-2 text-xs text-warn">{error}</p>}
      </div>
    </article>
  )
}

export default function CalendarDayPanel({ date, posts, onChanged }) {
  const [composerOpen, setComposerOpen] = useState(false)
  const today = nairobiParts(Date.now()).date
  const inPast = date < today

  return (
    <section aria-labelledby="selected-day" className="rounded-xl border border-line bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-4">
        <h2 id="selected-day" className="font-semibold">
          {formatNairobiDay(date, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}
        </h2>
        <button
          type="button"
          onClick={() => setComposerOpen((open) => !open)}
          disabled={inPast}
          className="rounded-lg bg-navy px-3 py-1.5 text-sm font-medium text-white hover:bg-navy-soft disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          {composerOpen ? 'Close composer' : 'Schedule a post for this day'}
        </button>
        {inPast && <p className="w-full text-xs text-muted">Choose today or a future day to schedule a post.</p>}
      </div>

      {composerOpen && (
        <div className="border-b border-line p-4">
          <PostComposer key={date} defaultDate={date} onDone={onChanged} />
        </div>
      )}
      {posts.length === 0 ? (
        <p className="p-4 text-sm text-muted">No posts for this day.</p>
      ) : (
        <div className="divide-y divide-line">
          {posts.map((post) => <CalendarPost key={post.id} post={post} onCancelled={onChanged} />)}
        </div>
      )}
    </section>
  )
}
