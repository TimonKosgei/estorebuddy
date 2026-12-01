import { useEffect, useRef, useState } from 'react'
import { createPost, listProducts } from './api'
import { formatNairobiDateTime, makeNairobiDateTime, nairobiParts } from './nairobiTime'

const MAX_CAPTION = 2200

export default function PostComposer({ onDone, defaultDate }) {
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [caption, setCaption] = useState('')
  const [productId, setProductId] = useState('')
  const [products, setProducts] = useState([])
  const [when, setWhen] = useState(defaultDate ? 'later' : 'now')
  const initialTime = nairobiParts(Date.now() + 60 * 60 * 1000)
  const [scheduleDate, setScheduleDate] = useState(defaultDate || initialTime.date)
  const [scheduleTime, setScheduleTime] = useState(initialTime.time)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [notice, setNotice] = useState(null)
  const [published, setPublished] = useState(null)
  const fileInput = useRef(null)

  useEffect(() => {
    listProducts().then(setProducts).catch(() => setProducts([]))
  }, [])

  useEffect(() => {
    if (defaultDate) setScheduleDate(defaultDate)
  }, [defaultDate])

  useEffect(() => {
    if (!file) {
      setPreview(null)
      return
    }
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function onPick(e) {
    const picked = e.target.files?.[0]
    setNotice(null)
    setPublished(null)
    setError(null)
    if (!picked) {
      setFile(null)
      return
    }
    if (picked.type !== 'image/jpeg') {
      e.target.value = ''
      setFile(null)
      setError('Choose a JPEG image (.jpg or .jpeg).')
      return
    }
    setFile(picked)
  }

  async function onSubmit(e) {
    e.preventDefault()
    if (!file || busy) return

    let scheduledFor
    if (when === 'later') {
      if (!scheduleDate || !scheduleTime) return setError('Choose a date and time to schedule.')
      scheduledFor = makeNairobiDateTime(scheduleDate, scheduleTime)
      const timestamp = Date.parse(scheduledFor)
      if (!Number.isFinite(timestamp) || timestamp < Date.now() + 2 * 60 * 1000)
        return setError('Choose a publish time at least 2 minutes from now.')
      if (timestamp > Date.now() + 30 * 24 * 60 * 60 * 1000)
        return setError('Posts can only be scheduled up to 30 days ahead.')
    }

    setBusy(true)
    setError(null)
    setNotice(null)
    setPublished(null)
    try {
      const post = await createPost(file, caption.trim(), productId, scheduledFor)
      setPublished(post)
      setNotice(
        scheduledFor
          ? `Scheduled for ${formatNairobiDateTime(scheduledFor)} (Nairobi).`
          : 'Published to Instagram.',
      )
      setFile(null)
      setCaption('')
      setProductId('')
      setWhen('now')
      if (fileInput.current) fileInput.current.value = ''
      onDone?.(post)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const input =
    'mt-2 block w-full rounded-lg border border-line bg-white px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand'

  return (
    <form onSubmit={onSubmit} className="space-y-5 rounded-xl border border-line bg-white p-5">
      <div>
        <label htmlFor="photo" className="block text-sm font-medium">
          Photo
        </label>
        <input
          id="photo"
          ref={fileInput}
          type="file"
          accept="image/jpeg"
          onChange={onPick}
          disabled={busy}
          className="mt-2 block w-full text-sm text-muted file:mr-4 file:rounded-lg file:border-0 file:bg-navy file:px-4 file:py-2 file:text-sm file:font-medium file:text-white hover:file:bg-navy-soft"
        />
        <p className="mt-2 text-sm text-muted">JPEG only, up to 8 MB.</p>
        {preview && (
          <img
            src={preview}
            alt="Selected photo preview"
            className="mt-3 max-h-64 rounded-lg border border-line object-contain"
          />
        )}
      </div>

      <div>
        <label htmlFor="product" className="block text-sm font-medium">
          Product <span className="font-normal text-muted">(optional)</span>
        </label>
        <select id="product" value={productId} onChange={(e) => setProductId(e.target.value)} disabled={busy} className={input}>
          <option value="">Not linked to a product</option>
          {products.map((product) => (
            <option key={product.id} value={product.id}>
              {product.name}
            </option>
          ))}
        </select>
        <p className="mt-2 text-sm text-muted">
          {products.length === 0
            ? 'No products available. This post can still be published without a link.'
            : 'Optional: link this post to provide the right price and stock context.'}
        </p>
      </div>

      <fieldset>
        <legend className="text-sm font-medium">When</legend>
        <div className="mt-2 flex flex-wrap gap-4 text-sm">
          <label className="flex items-center gap-2">
            <input type="radio" name="publish-when" checked={when === 'now'} onChange={() => setWhen('now')} />
            Publish now
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" name="publish-when" checked={when === 'later'} onChange={() => setWhen('later')} />
            Schedule for later
          </label>
        </div>
        {when === 'later' && (
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium">
              Date (Nairobi)
              <input
                type="date"
                value={scheduleDate}
                onChange={(e) => setScheduleDate(e.target.value)}
                disabled={busy}
                className={input}
              />
            </label>
            <label className="text-sm font-medium">
              Time (Nairobi)
              <input
                type="time"
                value={scheduleTime}
                onChange={(e) => setScheduleTime(e.target.value)}
                disabled={busy}
                className={input}
              />
            </label>
          </div>
        )}
      </fieldset>

      <div>
        <label htmlFor="caption" className="block text-sm font-medium">
          Caption
        </label>
        <textarea
          id="caption"
          value={caption}
          onChange={(e) => setCaption(e.target.value)}
          disabled={busy}
          rows={4}
          maxLength={MAX_CAPTION}
          placeholder="Nairobi Track 2.0, size 42, KES 6,499. DM to order."
          className={input}
        />
        <p className="mt-1 text-right text-xs text-muted">
          {caption.length} / {MAX_CAPTION}
        </p>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-warn">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-lg border border-ok/30 bg-ok/5 px-4 py-3 text-sm text-ok">
          {notice}{' '}
          {published?.status === 'PUBLISHED' && published.permalink && (
            <a href={published.permalink} target="_blank" rel="noreferrer" className="font-medium underline">
              View post
            </a>
          )}
        </p>
      )}

      <button
        type="submit"
        disabled={!file || busy}
        className="rounded-xl bg-navy px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-navy-soft disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
      >
        {busy ? (when === 'later' ? 'Scheduling…' : 'Publishing…') : when === 'later' ? 'Schedule post' : 'Publish to Instagram'}
      </button>
      {busy && <p className="text-sm text-muted">This can take up to 30 seconds. Keep this page open.</p>}
    </form>
  )
}
