import { useEffect, useMemo, useState } from 'react'
import { listPosts } from './api'
import { DayButton, PostChip, WEEKDAYS, dayAriaLabel, effectiveTime } from './CalendarBits'
import DayPanel from './CalendarDayPanel'
import {
  formatNairobiDay,
  makeNairobiDateTime,
  monthGrid,
  monthLabel,
  nairobiParts,
} from './nairobiTime'

export default function ContentCalendar() {
  const current = nairobiParts(Date.now())
  const [month, setMonth] = useState({ year: current.year, month: current.month - 1 })
  const [posts, setPosts] = useState([])
  const [selectedDay, setSelectedDay] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [reloadKey, setReloadKey] = useState(0)
  const today = nairobiParts(Date.now()).date
  const grid = useMemo(() => monthGrid(month.year, month.month), [month.year, month.month])
  const monthKey = `${month.year}-${String(month.month + 1).padStart(2, '0')}`

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    listPosts({
      start: makeNairobiDateTime(grid.start),
      end: makeNairobiDateTime(grid.end),
    })
      .then((rows) => {
        if (active) setPosts(rows)
      })
      .catch((e) => {
        if (active) {
          setPosts([])
          setError(e.message)
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [grid.start, grid.end, reloadKey])

  const grouped = useMemo(() => {
    const result = {}
    for (const post of posts) {
      const date = nairobiParts(effectiveTime(post))?.date
      if (!date) continue
      if (!result[date]) result[date] = []
      result[date].push(post)
    }
    for (const dayPosts of Object.values(result)) {
      dayPosts.sort((a, b) => Date.parse(effectiveTime(a)) - Date.parse(effectiveTime(b)))
    }
    return result
  }, [posts])

  function moveMonth(amount) {
    setSelectedDay(null)
    setMonth((currentMonth) => {
      const shifted = new Date(Date.UTC(currentMonth.year, currentMonth.month + amount, 1))
      return { year: shifted.getUTCFullYear(), month: shifted.getUTCMonth() }
    })
  }

  function showToday() {
    const now = nairobiParts(Date.now())
    setMonth({ year: now.year, month: now.month - 1 })
    setSelectedDay(now.date)
  }

  function refreshPosts() {
    setReloadKey((key) => key + 1)
  }

  const agendaDays = grid.days.filter((date) => date.startsWith(monthKey))

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold">{monthLabel(month.year, month.month)}</h2>
        <div className="flex gap-2">
          <button type="button" onClick={() => moveMonth(-1)} className="rounded-lg border border-line px-3 py-1.5 text-sm hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand">Previous</button>
          <button type="button" onClick={showToday} className="rounded-lg border border-line px-3 py-1.5 text-sm hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand">Today</button>
          <button type="button" onClick={() => moveMonth(1)} className="rounded-lg border border-line px-3 py-1.5 text-sm hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand">Next</button>
        </div>
      </header>

      {loading && <p role="status" className="text-sm text-muted">Loading calendar…</p>}
      {error && <p role="alert" className="rounded-lg border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-warn">{error}</p>}
      {!loading && !error && posts.length === 0 && <p className="text-sm text-muted">Nothing scheduled this month.</p>}

      <div className={loading ? 'opacity-60' : ''}>
        <div className="hidden md:block overflow-x-auto">
          <table className="w-full table-fixed border-separate border-spacing-1">
            <caption className="sr-only">Content calendar for {monthLabel(month.year, month.month)}</caption>
            <thead>
              <tr>
                {WEEKDAYS.map((day) => <th key={day} scope="col" className="pb-2 text-xs font-medium text-muted">{day}</th>)}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: grid.days.length / 7 }, (_, week) => (
                <tr key={week}>
                  {grid.days.slice(week * 7, week * 7 + 7).map((date) => {
                    const dayPosts = grouped[date] || []
                    const inMonth = date.startsWith(monthKey)
                    return (
                      <td key={date} className="align-top">
                        <DayButton
                          date={date}
                          posts={dayPosts}
                          selected={selectedDay === date}
                          today={today === date}
                          onClick={() => setSelectedDay(date)}
                        />
                        {!inMonth && <span className="sr-only">Outside this month</span>}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="space-y-2 md:hidden">
          {agendaDays.map((date) => {
            const dayPosts = grouped[date] || []
            return (
              <section key={date} className="rounded-xl border border-line bg-white">
                <button
                  type="button"
                  onClick={() => setSelectedDay(date)}
                  aria-label={dayAriaLabel(date, dayPosts.length)}
                  aria-pressed={selectedDay === date}
                  className={`flex w-full items-center justify-between rounded-xl p-3 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${selectedDay === date ? 'bg-brand/5' : ''}`}
                >
                  <span className="font-medium">{formatNairobiDay(date, { weekday: 'long', day: 'numeric', month: 'long' })}</span>
                  <span className="text-xs text-muted">{dayPosts.length} {dayPosts.length === 1 ? 'post' : 'posts'}</span>
                </button>
                {dayPosts.length > 0 && (
                  <div className="space-y-1 border-t border-line p-3">
                    {dayPosts.map((post) => <PostChip key={post.id} post={post} />)}
                  </div>
                )}
              </section>
            )
          })}
        </div>
      </div>

      {selectedDay && (
        <DayPanel
          date={selectedDay}
          posts={grouped[selectedDay] || []}
          onChanged={refreshPosts}
        />
      )}
    </div>
  )
}
