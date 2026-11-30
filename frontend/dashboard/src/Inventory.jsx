import { useEffect, useMemo, useState } from 'react'
import { createProduct, listProducts, updateVariant } from './api'

const money = (n) => `KES ${Number(n).toLocaleString('en-KE')}`

function daysSince(iso) {
  return Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000)
}

function agoLabel(days) {
  if (days <= 0) return 'today'
  if (days === 1) return 'yesterday'
  return `${days} days ago`
}

const STATUS = {
  in: { label: 'In stock', cls: 'bg-ok/10 text-ok' },
  low: { label: 'Low stock', cls: 'bg-warn/10 text-warn' },
  out: { label: 'Out of stock', cls: 'bg-red-50 text-red-700' },
  sold: { label: 'Sold', cls: 'bg-red-50 text-red-700' },
}

const STALE_AFTER_DAYS = 14

function Badge({ status }) {
  const s = STATUS[status] ?? STATUS.in
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${s.cls}`}>{s.label}</span>
}

export default function Inventory() {
  const [products, setProducts] = useState(null)
  const [loadError, setLoadError] = useState(null)
  const [search, setSearch] = useState('')
  const [adding, setAdding] = useState(false)

  const load = () =>
    listProducts()
      .then((rows) => {
        setProducts(rows)
        setLoadError(null)
      })
      .catch((e) => setLoadError(e.message))

  useEffect(() => {
    load()
  }, [])

  const shown = useMemo(() => {
    if (!products) return []
    const q = search.trim().toLowerCase()
    if (!q) return products
    return products.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        (p.category ?? '').toLowerCase().includes(q) ||
        p.variants.some((v) => v.sku.toLowerCase().includes(q)),
    )
  }, [products, search])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Products and stock</h2>
          <p className="text-sm text-muted">Keep counts up to date so replies stay accurate.</p>
        </div>
        {!adding && (
          <button
            onClick={() => setAdding(true)}
            className="rounded-xl bg-navy px-4 py-2 text-sm font-medium text-white hover:bg-navy-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            Add product
          </button>
        )}
      </div>

      {adding && (
        <AddProduct
          onCancel={() => setAdding(false)}
          onCreated={() => {
            setAdding(false)
            load()
          }}
        />
      )}

      {products && products.length > 0 && (
        <div>
          <label htmlFor="search" className="sr-only">
            Search products
          </label>
          <input
            id="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name, category or SKU"
            className="w-full rounded-lg border border-line bg-white px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
          />
        </div>
      )}

      {loadError && (
        <p role="alert" className="rounded-lg border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-warn">
          {loadError}
        </p>
      )}

      {products === null && !loadError && <p className="text-muted">Loading…</p>}

      {products?.length === 0 && !adding && (
        <div className="rounded-xl border border-dashed border-line bg-white p-8 text-center">
          <p className="font-medium">No products yet</p>
          <p className="mt-1 text-sm text-muted">Add your first product to start tracking stock.</p>
        </div>
      )}

      {products?.length > 0 && shown.length === 0 && <p className="text-muted">Nothing matches that search.</p>}

      <div className="space-y-4">
        {shown.map((p) => (
          <ProductCard key={p.id} product={p} onChanged={load} />
        ))}
      </div>
    </div>
  )
}

function ProductCard({ product, onChanged }) {
  return (
    <article className="rounded-xl border border-line bg-white">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line p-4">
        <div className="min-w-0">
          <h3 className="font-medium">{product.name}</h3>
          <p className="mt-0.5 text-sm text-muted">
            {[product.category, product.kind === 'one_off' ? 'One-of-a-kind' : null].filter(Boolean).join(' · ') ||
              'No category'}
          </p>
        </div>
        <Badge status={product.status} />
      </header>
      <ul className="divide-y divide-line">
        {product.variants.map((v) => (
          <VariantRow key={v.id} variant={v} kind={product.kind} onChanged={onChanged} />
        ))}
      </ul>
    </article>
  )
}

function VariantRow({ variant: v, kind, onChanged }) {
  const [editing, setEditing] = useState(false)
  const [price, setPrice] = useState(String(v.price))
  const [stock, setStock] = useState(String(v.stock_qty))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const label = [v.size, v.color].filter(Boolean).join(' / ') || 'Standard'
  const age = daysSince(v.stock_updated_at)
  const stale = age >= STALE_AFTER_DAYS

  async function save() {
    setError(null)
    const priceNum = Number(price)
    const stockNum = Number(stock)
    if (price.trim() === '' || Number.isNaN(priceNum) || priceNum < 0) return setError('Enter a valid price.')
    if (stock.trim() === '' || !Number.isInteger(stockNum) || stockNum < 0) return setError('Stock must be a whole number.')
    setBusy(true)
    try {
      await updateVariant(v.id, { price: priceNum, stock_qty: stockNum })
      setEditing(false)
      onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  function cancel() {
    setEditing(false)
    setError(null)
    setPrice(String(v.price))
    setStock(String(v.stock_qty))
  }

  return (
    <li className="p-4">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
        <div className="min-w-[8rem] flex-1">
          <p className="text-sm font-medium">{label}</p>
          <p className="text-xs text-muted">{v.sku}</p>
        </div>

        {editing ? (
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Price (KES)" value={price} onChange={setPrice} inputMode="decimal" />
            <Field label="In stock" value={stock} onChange={setStock} inputMode="numeric" />
            <button
              onClick={save}
              disabled={busy}
              className="rounded-lg bg-navy px-3 py-1.5 text-sm font-medium text-white hover:bg-navy-soft disabled:opacity-40"
            >
              {busy ? 'Saving…' : 'Save'}
            </button>
            <button onClick={cancel} disabled={busy} className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-mist">
              Cancel
            </button>
          </div>
        ) : (
          <>
            <p className="text-sm">{money(v.price)}</p>
            <p className="w-20 text-sm">{v.stock_qty} {v.stock_qty === 1 ? 'unit' : 'units'}</p>
            <Badge status={v.status} />
            <button
              onClick={() => setEditing(true)}
              className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
            >
              Update
            </button>
          </>
        )}
      </div>

      <p className={`mt-2 text-xs ${stale ? 'text-warn' : 'text-muted'}`}>
        {stale ? `Stock not checked for ${age} days. Update it to confirm the count.` : `Stock updated ${agoLabel(age)}`}
      </p>
      {error && (
        <p role="alert" className="mt-2 text-sm text-warn">
          {error}
        </p>
      )}
      {kind === 'one_off' && editing && <p className="mt-2 text-xs text-muted">One-of-a-kind pieces hold 0 or 1.</p>}
    </li>
  )
}

function Field({ label, value, onChange, inputMode }) {
  return (
    <label className="block text-xs font-medium text-muted">
      {label}
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        inputMode={inputMode}
        className="mt-1 block w-28 rounded-lg border border-line px-2.5 py-1.5 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
      />
    </label>
  )
}

const emptyRow = () => ({ size: '', color: '', price: '', stock: '' })

function AddProduct({ onCancel, onCreated }) {
  const [name, setName] = useState('')
  const [category, setCategory] = useState('')
  const [description, setDescription] = useState('')
  const [kind, setKind] = useState('standard')
  const [rows, setRows] = useState([emptyRow()])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const oneOff = kind === 'one_off'

  function chooseKind(next) {
    setKind(next)
    if (next === 'one_off') setRows((r) => r.slice(0, 1))
  }

  const setRow = (i, key, value) =>
    setRows((rs) => rs.map((r, idx) => (idx === i ? { ...r, [key]: value } : r)))

  async function submit(e) {
    e.preventDefault()
    setError(null)
    if (!name.trim()) return setError('Give the product a name.')

    const variants = []
    for (const r of rows) {
      const price = Number(r.price)
      if (r.price.trim() === '' || Number.isNaN(price) || price < 0) return setError('Enter a price for every row.')
      let stock = 1
      if (!oneOff) {
        stock = Number(r.stock)
        if (r.stock.trim() === '' || !Number.isInteger(stock) || stock < 0)
          return setError('Stock must be a whole number in every row.')
      }
      variants.push({ size: r.size, color: r.color, price, stock_qty: stock })
    }

    setBusy(true)
    try {
      await createProduct({ name, category, description, kind, variants })
      onCreated()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const input =
    'mt-1 block w-full rounded-lg border border-line px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand'

  return (
    <form onSubmit={submit} className="space-y-5 rounded-xl border border-line bg-white p-5">
      <h3 className="font-semibold">New product</h3>

      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-sm font-medium">
          Name
          <input value={name} onChange={(e) => setName(e.target.value)} className={input} placeholder="Nairobi Track 2.0" />
        </label>
        <label className="block text-sm font-medium">
          Category <span className="font-normal text-muted">(optional)</span>
          <input value={category} onChange={(e) => setCategory(e.target.value)} className={input} placeholder="Shoes" />
        </label>
      </div>

      <label className="block text-sm font-medium">
        Description <span className="font-normal text-muted">(optional)</span>
        <textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={2} className={input} />
      </label>

      <fieldset>
        <legend className="text-sm font-medium">What kind of item is it?</legend>
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          <Choice checked={!oneOff} onChange={() => chooseKind('standard')} title="Regular item" hint="You restock it. Can have several sizes or colors." />
          <Choice checked={oneOff} onChange={() => chooseKind('one_off')} title="One-of-a-kind piece" hint="Only one exists. Shows as Sold once it goes." />
        </div>
      </fieldset>

      <div>
        <p className="text-sm font-medium">{oneOff ? 'Details' : 'Sizes, colors, prices and stock'}</p>
        <p className="text-sm text-muted">
          {oneOff
            ? 'Size and color are optional.'
            : 'No sizes or colors? Leave them blank and fill in one row.'}
        </p>

        <div className="mt-3 space-y-3">
          {rows.map((r, i) => (
            <div key={i} className="grid grid-cols-2 gap-3 sm:flex sm:items-end">
              <MiniField label="Size" value={r.size} onChange={(v) => setRow(i, 'size', v)} placeholder="42, M" />
              <MiniField label="Color" value={r.color} onChange={(v) => setRow(i, 'color', v)} placeholder="Black" />
              <MiniField label="Price (KES)" value={r.price} onChange={(v) => setRow(i, 'price', v)} inputMode="decimal" />
              {!oneOff && <MiniField label="In stock" value={r.stock} onChange={(v) => setRow(i, 'stock', v)} inputMode="numeric" />}
              {!oneOff && rows.length > 1 && (
                <button
                  type="button"
                  onClick={() => setRows((rs) => rs.filter((_, idx) => idx !== i))}
                  className="rounded-lg border border-line px-3 py-2 text-sm hover:bg-mist"
                  aria-label={`Remove row ${i + 1}`}
                >
                  Remove
                </button>
              )}
            </div>
          ))}
        </div>

        {!oneOff && (
          <button
            type="button"
            onClick={() => setRows((rs) => [...rs, emptyRow()])}
            className="mt-3 text-sm font-medium text-brand underline"
          >
            Add another size or color
          </button>
        )}
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-warn">
          {error}
        </p>
      )}

      <div className="flex gap-3">
        <button
          type="submit"
          disabled={busy}
          className="rounded-xl bg-navy px-5 py-2.5 text-sm font-medium text-white hover:bg-navy-soft disabled:opacity-40"
        >
          {busy ? 'Saving…' : 'Save product'}
        </button>
        <button type="button" onClick={onCancel} disabled={busy} className="rounded-xl border border-line px-5 py-2.5 text-sm font-medium hover:bg-mist">
          Cancel
        </button>
      </div>
    </form>
  )
}

function Choice({ checked, onChange, title, hint }) {
  return (
    <label
      className={`flex cursor-pointer gap-3 rounded-lg border p-3 ${checked ? 'border-navy bg-mist' : 'border-line'}`}
    >
      <input type="radio" name="kind" checked={checked} onChange={onChange} className="mt-1" />
      <span>
        <span className="block text-sm font-medium">{title}</span>
        <span className="block text-xs text-muted">{hint}</span>
      </span>
    </label>
  )
}

function MiniField({ label, value, onChange, placeholder, inputMode }) {
  return (
    <label className="block text-xs font-medium text-muted sm:flex-1">
      {label}
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        inputMode={inputMode}
        className="mt-1 block w-full rounded-lg border border-line px-3 py-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
      />
    </label>
  )
}
