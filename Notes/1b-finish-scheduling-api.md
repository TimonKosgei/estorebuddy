# TASK 2 OF 2: CONTENT CALENDAR (only run this AFTER task 1 is done and its migration is applied)

The backend lives in the backend\ subfolder and the dashboard in frontend\dashboard\. Run Python commands from backend\ with its venv (backend\venv) and npm commands from frontend\dashboard\. Use PowerShell/Windows-compatible commands.

You are helping me build EStoreBuddy, a social-commerce assistant for Kenyan small businesses on Instagram. I am a student; keep changes small, readable and well commented. Work step by step. Do NOT edit .env, do NOT run any alembic command, do NOT touch the database, and do NOT add any npm or Python dependency (no calendar libraries: build the calendar with plain React and Tailwind).

## Step 0: verify the prerequisites, and STOP if they are missing
Check that these already exist: PublishedMedia in backend\app\models.py has the columns scheduled_for, attempts, last_attempt_at, published_at; backend\app\routers\posts.py has POST /api/posts/{post_id}/cancel and accepts an optional `scheduled_for` form field on POST /api/posts; backend\app\jobs\publish_due.py exists. If ANY of these is missing, stop and tell me which, without changing anything.

## What already exists on the dashboard
frontend\dashboard\src\: App.jsx, Shell.jsx (sidebar pages: Overview, Inventory, Posts, and a disabled "Content calendar" shown with a "Soon" tag), Posts.jsx (JPEG upload form with caption and optional product, plus a recent-posts list), Inventory.jsx, api.js. Styling is Tailwind v4 with these theme colors already defined: ink, navy, navy-soft, mist, line, muted, brand, ok, warn. Follow the existing look and the existing accessibility habits (labels, aria-current, focus-visible outlines, role="alert" for errors). No emojis.

## Task A: one small backend change (backend\app\routers\posts.py only)
GET /api/posts currently returns the 20 newest posts. Add optional query parameters `start` and `end` (ISO 8601 dates with timezone, e.g. 2026-11-30T00:00:00+03:00). When BOTH are given, return all of the merchant's posts whose effective time falls in [start, end), where effective time = coalesce(scheduled_for, published_at, created_at), ordered by that time ascending, capped at 200 rows. Parse with a clear 400 message on bad input and require end > start and a range of at most 62 days. When they are not given, behave exactly as today. Also make sure the dict from _out() includes scheduled_for, attempts and published_at (add any that are missing).

## Task B: dashboard
1. api.js: change listPosts to accept an optional {start, end}; change createPost(file, caption, productId, scheduledFor) to append `scheduled_for` to the form only when provided; add cancelPost(id) calling POST /api/posts/{id}/cancel. Keep the existing error-parsing helper.

2. Extract the create-post form from Posts.jsx into a reusable src\PostComposer.jsx, props: {onDone, defaultDate}. Add a "When" choice: "Publish now" or "Schedule for later". For scheduling show a date input and a time input. IMPORTANT timezone rule: the business runs in Kenya (Africa/Nairobi, UTC+3, no daylight saving). Interpret the chosen date and time as Nairobi time and send scheduled_for as an ISO string with a +03:00 offset, e.g. `2026-12-05T18:30:00+03:00`, regardless of the browser's own timezone. Client validation matching the server: at least 2 minutes from now, at most 30 days ahead, with plain-English messages. Success messages: "Published to Instagram." or "Scheduled for <date and time, Nairobi>." Posts.jsx keeps working exactly as before using the composer (same layout, plus the new "When" choice).

3. New page src\ContentCalendar.jsx and enable it in Shell.jsx (page id "calendar", remove the "Soon" tag and make it clickable in both the desktop sidebar and the mobile tab bar):
   - A month view: header with the month name and year, Previous / Next / Today buttons. Weeks start on Monday. Fetch posts for the visible grid range (first Monday on or before the 1st, through the Sunday on or after the month's last day) using listPosts({start, end}), computing the range in Nairobi time (+03:00).
   - Bucket each post by day using its effective time (scheduled_for, else published_at, else created_at), converted to Nairobi time by adding 3 hours to the UTC timestamp, not by relying on the browser timezone.
   - Each day cell shows the date number, today highlighted, and for days with posts up to 2 small status-colored chips (time plus a short caption snippet) with "+N more" if there are more. Colors: Scheduled = brand, Published = ok, Failed = warn, Cancelled = muted, Publishing = muted with text "Publishing".
   - Clicking a day opens a panel under the calendar listing that day's posts (thumbnail from image_path, caption, time in Nairobi, status, linked product name if any, permalink for published posts, the error text for failed ones). Scheduled posts have a "Cancel" button that asks for confirmation inline, calls cancelPost, then refreshes. A "Schedule a post for this day" button opens the PostComposer inside the panel with defaultDate set to that day (if the day is in the past, the button is disabled with a short explanation).
   - On narrow screens (below the md breakpoint) show an agenda list grouped by day instead of the 7-column grid, since the grid is unreadable on phones.
   - Show loading, empty ("Nothing scheduled this month.") and error states.
   - Accessibility: the grid is a real table (or role="grid") with a caption, each day is a button with an aria-label like "Saturday 5 December, 2 posts", and keyboard focus works.

4. Do not refactor anything unrelated, and keep each component readable (under about 250 lines each; split into small components if needed).

## Rules
- Before editing, read the existing files and give me a 6-line plan. If anything differs from what I described, tell me before changing it.
- No secrets, tokens or request URLs in any log or console output.
- When finished: run `python -m compileall -q app` in backend\, then `npm run build` in frontend\dashboard\ and fix any errors. Then list the files you changed or added, and give me a short manual test checklist.
