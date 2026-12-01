import { formatNairobiDay, nairobiParts } from './nairobiTime'

export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

const STATUS_CLASSES = {
  SCHEDULED: 'bg-brand/10 text-brand',
  PUBLISHED: 'bg-ok/10 text-ok',
  FAILED: 'bg-warn/10 text-warn',
  CANCELLED: 'bg-muted/10 text-muted',
  PUBLISHING: 'bg-muted/10 text-muted',
}

export function effectiveTime(post) {
  return post.scheduled_for || post.published_at || post.created_at
}

export function dayAriaLabel(date, count) {
  const dateName = formatNairobiDay(date, { weekday: 'long', day: 'numeric', month: 'long' })
  return `${dateName}, ${count} ${count === 1 ? 'post' : 'posts'}`
}

function shortCaption(caption) {
  const clean = (caption || 'No caption').trim()
  return clean.length > 22 ? `${clean.slice(0, 22)}…` : clean
}

export function PostChip({ post }) {
  const time = nairobiParts(effectiveTime(post))?.time
  const text = post.status === 'PUBLISHING' ? 'Publishing' : `${time || ''} ${shortCaption(post.caption)}`
  return (
    <span className={`block truncate rounded px-1.5 py-0.5 text-left text-[10px] leading-4 ${STATUS_CLASSES[post.status] || STATUS_CLASSES.CANCELLED}`}>
      {text}
    </span>
  )
}

export function DayButton({ date, posts, selected, today, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={dayAriaLabel(date, posts.length)}
      aria-pressed={selected}
      className={`min-h-24 w-full rounded-lg border p-1.5 text-left focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand ${
        selected ? 'border-brand bg-brand/5' : 'border-line bg-white hover:bg-mist'
      }`}
    >
      <span className={`grid h-6 w-6 place-items-center rounded-full text-xs ${today ? 'bg-navy text-white' : ''}`}>
        {Number(date.slice(-2))}
      </span>
      <span className="mt-1 block space-y-1">
        {posts.slice(0, 2).map((post) => <PostChip key={post.id} post={post} />)}
        {posts.length > 2 && <span className="block px-1.5 text-[10px] text-muted">+{posts.length - 2} more</span>}
      </span>
    </button>
  )
}
