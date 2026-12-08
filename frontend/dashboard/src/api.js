// All calls are same-origin: the dev server proxies /api, /auth and /media to FastAPI.

async function parse(res) {
  if (res.ok) return res.json()
  let message = `Something went wrong (${res.status}). Try again.`
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') message = body.detail
    else if (Array.isArray(body.detail) && body.detail[0]?.msg) message = body.detail[0].msg
  } catch {
    /* keep the generic message */
  }
  throw new Error(message)
}

function sendJson(method, url, body) {
  return fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).then(parse)
}

/** Returns the logged-in merchant, or null when there is no session. */
export async function getMe() {
  const res = await fetch('/api/me')
  if (res.status === 401) return null
  return parse(res)
}

export async function logout() {
  await fetch('/api/logout', { method: 'POST' })
}

export const listProducts = () => fetch('/api/products').then(parse)
export const createProduct = (product) => sendJson('POST', '/api/products', product)
export const updateVariant = (id, changes) => sendJson('PATCH', `/api/variants/${id}`, changes)
export const listInboxComments = () => fetch('/api/inbox/comments').then(parse)
export const listInboxConversations = () => fetch('/api/inbox/conversations').then(parse)
export const listInboxMessages = (id) =>
  fetch(`/api/inbox/conversations/${encodeURIComponent(id)}/messages`).then(parse)
export const sendInboxMessage = (id, text) =>
  sendJson('POST', `/api/inbox/conversations/${encodeURIComponent(id)}/messages`, { text })

export const listPosts = ({ start, end } = {}) => {
  const params = new URLSearchParams()
  if (start) params.set('start', start)
  if (end) params.set('end', end)
  const query = params.toString()
  return fetch(`/api/posts${query ? `?${query}` : ''}`).then(parse)
}

export async function createPost(file, caption, productId, scheduledFor) {
  const form = new FormData()
  form.append('image', file)
  form.append('caption', caption)
  if (productId) form.append('product_id', productId)
  if (scheduledFor) form.append('scheduled_for', scheduledFor)
  return parse(await fetch('/api/posts', { method: 'POST', body: form }))
}

export async function cancelPost(id) {
  return parse(await fetch(`/api/posts/${encodeURIComponent(id)}/cancel`, { method: 'POST' }))
}
