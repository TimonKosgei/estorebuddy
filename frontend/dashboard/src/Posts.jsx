import { useEffect, useRef, useState } from 'react'
import { createPost, listPosts, listProducts } from './api'

const MAX_CAPTION = 2200

export default function Posts() {
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [caption, setCaption] = useState('')
  const [productId, setProductId] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [published, setPublished] = useState(null)
  const [posts, setPosts] = useState(null)
  const [products, setProducts] = useState([])
  const fileInput = useRef(null)

  const refresh = () => listPosts().then(setPosts).catch(() => setPosts([]))
  useEffect(() => {
    refresh()
    listProducts().then(setProducts).catch(() => setProducts([]))
  }, [])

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
    setBusy(true)
    setError(null)
    setPublished(null)
    try {
      const post = await createPost(file, caption.trim(), productId)
      setPublished(post)
      setFile(null)
      setCaption('')
      setProductId('')
      if (fileInput.current) fileInput.current.value = ''
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
      refresh()
    }
  }

  return (
    <div className="space-y-8">
      <section aria-labelledby="new-post">
        <h2 id="new-post" className="text-base font-semibold">
          Create a post
        </h2>

        <form onSubmit={onSubmit} className="mt-3 space-y-5 rounded-xl border border-line bg-white p-5">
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
            <select
              id="product"
              value={productId}
              onChange={(e) => setProductId(e.target.value)}
              disabled={busy}
              className="mt-2 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
            >
              <option value="">Select a product</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <p className="mt-2 text-sm text-muted">
              {products.length === 0
                ? 'No products available. This post can still be published without a link.'
                : 'Optional: link this post to provide the right price and stock context.'}
            </p>
          </div>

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
              className="mt-2 w-full rounded-lg border border-line px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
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

          {published && (
            <p role="status" className="rounded-lg border border-ok/30 bg-ok/5 px-4 py-3 text-sm text-ok">
              Published to Instagram.{' '}
              {published.permalink && (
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
            {busy ? 'Publishing…' : 'Publish to Instagram'}
          </button>
          {busy && <p className="text-sm text-muted">This can take up to 30 seconds. Keep this page open.</p>}
        </form>
      </section>

      <section aria-labelledby="recent">
        <h2 id="recent" className="text-base font-semibold">
          Recent posts
        </h2>
        <div className="mt-3 divide-y divide-line rounded-xl border border-line bg-white">
          {posts === null && <p className="p-5 text-muted">Loading…</p>}
          {posts?.length === 0 && <p className="p-5 text-muted">No posts yet. Publish your first one above.</p>}
          {posts?.map((p) => (
            <PostRow key={p.id} post={p} />
          ))}
        </div>
      </section>
    </div>
  )
}

function PostRow({ post }) {
  const ok = post.status === 'PUBLISHED'
  return (
    <div className="flex gap-4 p-4">
      <img src={post.image_path} alt="" className="h-16 w-16 shrink-0 rounded-lg border border-line object-cover" />
      <div className="min-w-0 flex-1">
        <p className="line-clamp-2 text-sm">{post.caption || <span className="text-muted">No caption</span>}</p>
        {post.product_name && (
          <p className="mt-1 inline-block rounded-full bg-mist px-2.5 py-0.5 text-xs text-muted">
            Linked to {post.product_name}
          </p>
        )}
        <p className="mt-1 text-xs text-muted">{new Date(post.created_at).toLocaleString()}</p>
        {!ok && post.error && <p className="mt-1 text-xs text-warn">{post.error}</p>}
      </div>
      <div className="text-right text-sm">
        <span className={ok ? 'font-medium text-ok' : 'font-medium text-warn'}>{ok ? 'Published' : 'Failed'}</span>
        {ok && post.permalink && (
          <a href={post.permalink} target="_blank" rel="noreferrer" className="mt-1 block text-xs text-brand underline">
            View post
          </a>
        )}
      </div>
    </div>
  )
}
