import { useEffect, useState } from 'react'
import { listPosts } from './api'
import PostComposer from './PostComposer'

export default function Posts() {
  const [posts, setPosts] = useState(null)

  const refresh = () => listPosts().then(setPosts).catch(() => setPosts([]))
  useEffect(() => {
    refresh()
  }, [])

  return (
    <div className="space-y-8">
      <section aria-labelledby="new-post">
        <h2 id="new-post" className="text-base font-semibold">
          Create a post
        </h2>
        <div className="mt-3">
          <PostComposer onDone={refresh} />
        </div>
      </section>

      <section aria-labelledby="recent">
        <h2 id="recent" className="text-base font-semibold">
          Recent posts
        </h2>
        <div className="mt-3 divide-y divide-line rounded-xl border border-line bg-white">
          {posts === null && <p className="p-5 text-muted">Loading…</p>}
          {posts?.length === 0 && <p className="p-5 text-muted">No posts yet. Publish your first one above.</p>}
          {posts?.map((post) => <PostRow key={post.id} post={post} />)}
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
