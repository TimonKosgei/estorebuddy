const NAIROBI_OFFSET_MS = 3 * 60 * 60 * 1000
const DAY_MS = 24 * 60 * 60 * 1000

const pad = (value) => String(value).padStart(2, '0')

export function nairobiParts(value) {
  const timestamp = typeof value === 'number' ? value : Date.parse(value)
  if (!Number.isFinite(timestamp)) return null

  const shifted = new Date(timestamp + NAIROBI_OFFSET_MS)
  const year = shifted.getUTCFullYear()
  const month = shifted.getUTCMonth() + 1
  const day = shifted.getUTCDate()
  return {
    year,
    month,
    day,
    date: `${year}-${pad(month)}-${pad(day)}`,
    time: `${pad(shifted.getUTCHours())}:${pad(shifted.getUTCMinutes())}`,
  }
}

export function makeNairobiDateTime(date, time = '00:00') {
  return `${date}T${time}:00+03:00`
}

export function monthGrid(year, month) {
  const first = new Date(Date.UTC(year, month, 1))
  const mondayOffset = (first.getUTCDay() + 6) % 7
  const start = new Date(Date.UTC(year, month, 1 - mondayOffset))
  const last = new Date(Date.UTC(year, month + 1, 0))
  const daysToSunday = 6 - ((last.getUTCDay() + 6) % 7)
  const end = new Date(Date.UTC(year, month + 1, daysToSunday + 1))
  const days = []

  for (let timestamp = start.getTime(); timestamp < end.getTime(); timestamp += DAY_MS) {
    const date = new Date(timestamp)
    days.push(`${date.getUTCFullYear()}-${pad(date.getUTCMonth() + 1)}-${pad(date.getUTCDate())}`)
  }

  const dateKey = (date) =>
    `${date.getUTCFullYear()}-${pad(date.getUTCMonth() + 1)}-${pad(date.getUTCDate())}`
  return { days, start: dateKey(start), end: dateKey(end) }
}

export function formatNairobiDay(date, options = {}) {
  const [year, month, day] = date.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString('en-KE', {
    ...options,
    timeZone: 'UTC',
  })
}

export function formatNairobiDateTime(value) {
  const parts = nairobiParts(value)
  if (!parts) return ''
  const dateText = formatNairobiDay(parts.date, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
  return `${dateText} at ${parts.time}`
}

export function monthLabel(year, month) {
  return new Date(Date.UTC(year, month, 1)).toLocaleDateString('en-KE', {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  })
}
