# EStoreBuddy Project Status Report

Review date: 2026-11-30

## 1. FILE TREE

Backend files (line counts), excluding `venv`, `uploads`, `__pycache__`, and `.git`:
```text
backend/.env | 21
backend/.env.example | 18
backend/alembic.ini | 3
backend/alembic/env.py | 33
backend/alembic/script.py.mako | 25
backend/alembic/versions/.gitkeep | 0
backend/alembic/versions/07641351a8bb_initial_schema.py | 68
backend/app/__init__.py | 0
backend/app/config.py | 16
backend/app/db.py | 19
backend/app/deps.py | 21
backend/app/instagram.py | 150
backend/app/main.py | 32
backend/app/models.py | 142
backend/app/routers/__init__.py | 0
backend/app/routers/auth.py | 100
backend/app/routers/inventory.py | 245
backend/app/routers/posts.py | 144
backend/app/routers/session.py | 29
backend/app/security.py | 30
backend/app/storage.py | 6
backend/requirements.txt | 10
```

Frontend source files (line counts):
```text
frontend/dashboard/src/App.jsx | 65
frontend/dashboard/src/Inventory.jsx | 421
frontend/dashboard/src/Login.jsx | 67
frontend/dashboard/src/Posts.jsx | 216
frontend/dashboard/src/Shell.jsx | 173
frontend/dashboard/src/api.js | 48
frontend/dashboard/src/index.css | 14
frontend/dashboard/src/main.jsx | 10
```

## 2. GIT

Git repository: yes.

`git status --short`:
```text
 M backend/.env
 M backend/app/__pycache__/__init__.cpython-315.pyc
 M backend/app/__pycache__/config.cpython-315.pyc
 M backend/app/__pycache__/db.cpython-315.pyc
 M backend/app/__pycache__/deps.cpython-315.pyc
 M backend/app/__pycache__/instagram.cpython-315.pyc
 M backend/app/__pycache__/main.cpython-315.pyc
 M backend/app/__pycache__/models.cpython-315.pyc
 M backend/app/__pycache__/security.cpython-315.pyc
 M backend/app/instagram.py
 M backend/app/main.py
 M backend/app/models.py
 M backend/app/routers/__pycache__/__init__.cpython-315.pyc
 M backend/app/routers/__pycache__/auth.cpython-315.pyc
 M backend/app/routers/__pycache__/session.cpython-315.pyc
 M backend/requirements.txt
 M frontend/dashboard/package.json
 M frontend/dashboard/src/Shell.jsx
 M frontend/dashboard/src/api.js
 M frontend/dashboard/vite.config.js
?? Notes/EStoreBuddy.docx
?? Photos/
?? backend/alembic.ini
?? backend/alembic/
?? backend/app/__pycache__/storage.cpython-315.pyc
?? backend/app/routers/__pycache__/inventory.cpython-315.pyc
?? backend/app/routers/__pycache__/posts.cpython-315.pyc
?? backend/app/routers/inventory.py
?? backend/app/routers/posts.py
?? backend/app/storage.py
?? backend/uploads/
?? frontend/dashboard/dist/
?? frontend/dashboard/src/Inventory.jsx
?? frontend/dashboard/src/Posts.jsx
```

`git log --oneline -10`: `1ef5b62 first commit`; `2211b62 first commit`.

Ignore check (`git check-ignore -v --no-index`): `.env` not ignored; `backend/.env` not ignored; `backend/venv` not ignored; `frontend/dashboard/node_modules` ignored by `frontend/.gitignore:5`; `frontend/dashboard/dist` not ignored; `backend/uploads` not ignored. No root `.gitignore` was found.

## 3. BACKEND API

- `GET /health` - Health probe; no session.
- `GET /auth/instagram/login` - Start Instagram OAuth; no session.
- `GET /auth/instagram/callback` - Exchange OAuth code, create/reconnect account, establish session; no prior session.
- `POST /auth/instagram/deauthorize` - Placeholder Meta acknowledgement; no session.
- `POST /auth/instagram/delete` - Placeholder Meta acknowledgement; no session.
- `GET /api/me` - Return merchant and accounts; session required.
- `POST /api/logout` - Clear session; session required.
- `GET /api/products` - List active merchant products and variants; session required.
- `POST /api/products` - Create product and variants; session required.
- `PATCH /api/products/{product_id}` - Update product; session required.
- `POST /api/products/{product_id}/variants` - Add variant; session required.
- `PATCH /api/variants/{variant_id}` - Update price/stock; session required.
- `GET /api/posts` - List 20 latest posts; session required.
- `POST /api/posts` - Upload, link product, and publish JPEG; session required.
- `GET /media/{path}` - Serve public uploaded media; no app session.

## 4. DATABASE MODELS

`merchants`: `merchant_id` UUID PK/default UUID4; `business_name` VARCHAR(255); `created_at` timezone DATETIME. Relationship to `social_accounts`.

`social_accounts`: `account_id` UUID PK; `merchant_id` UUID FK to `merchants.merchant_id`; `channel` VARCHAR(20), default `instagram`; `external_id` VARCHAR(64); `username` VARCHAR(255); `access_token_enc` TEXT; `token_expires_at` timezone DATETIME; `scopes` TEXT/default `""`; `created_at`/`updated_at` timezone DATETIME. Unique (`channel`, `external_id`).

`products`: `product_id` UUID PK; `merchant_id` UUID FK to `merchants.merchant_id`, indexed; `name` VARCHAR(255); `description` TEXT/default `""`; `category` VARCHAR(100) nullable; `kind` VARCHAR(20)/default `standard`; `is_active` BOOLEAN/default true; `created_at` timezone DATETIME. Cascade relationship to variants.

`product_variants`: `variant_id` UUID PK; `product_id` UUID FK to `products.product_id`, indexed; `sku` VARCHAR(40), unique/default generated `SKU-` + six hex digits; `size` VARCHAR(30) nullable; `color` VARCHAR(30) nullable; `price` NUMERIC(10,2), nonnegative; `stock_qty` INTEGER/default 0, nonnegative; `stock_updated_at`/`created_at` timezone DATETIME. Checks `stock_qty >= 0` and `price >= 0`.

`published_media`: `media_id` UUID PK; `merchant_id` UUID FK to `merchants.merchant_id`; `account_id` UUID FK to `social_accounts.account_id`; `product_id` UUID FK to `products.product_id`; `platform_media_id` VARCHAR(64) nullable; `caption` TEXT/default `""`; `image_filename` VARCHAR(100); `permalink` TEXT nullable; `status` VARCHAR(20); `error` TEXT nullable; `created_at` timezone DATETIME.

## 5. MIGRATIONS

`backend/alembic/versions/07641351a8bb_initial_schema.py`: Creates `products` and `product_variants`, indexes, SKU uniqueness, stock/price checks, nullable `published_media.product_id`, and its foreign key.

Alembic `current`: `07641351a8bb (head)`; `heads`: `07641351a8bb (head)`; current equals head: yes.

## 6. BACKGROUND JOBS

No `backend/app/worker.py` or `backend/app/jobs/` exists. No jobs or schedules.

## 7. CONFIGURATION

Settings in `config.py`: `DATABASE_URL`, `PUBLIC_BASE_URL`, `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `TOKEN_ENCRYPTION_KEY`, `STATE_SECRET`, `SESSION_SECRET` optional/fallback.

Names in `backend/.env`: `DATABASE_URL`, `PUBLIC_BASE_URL`, `DASHBOARD_URL`, `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`, `TOKEN_ENCRYPTION_KEY`, `STATE_SECRET`, `SESSION_SECRET`. Required setting missing: none. `DASHBOARD_URL` is not declared in `config.py`.

## 8. DEPENDENCIES

Python: `fastapi>=0.115`; `uvicorn[standard]>=0.30`; `sqlalchemy>=2.0`; `alembic>=1.13`; `psycopg[binary]>=3.2`; `pydantic-settings>=2.4`; `httpx>=0.27`; `cryptography>=43.0`; `itsdangerous>=2.2`; `python-multipart>=0.0.9`.

Node dependencies: `react ^18.3.1`, `react-dom ^18.3.1`. Dev: `@tailwindcss/vite ^4.0.0`, `@vitejs/plugin-react ^4.3.4`, `tailwindcss ^4.0.0`, `vite ^6.0.0`.

Python `3.15.0` (venv); Node `v26.13.1`.

## 9. FRONTEND

- `main.jsx`: boots React; no direct API calls.
- `App.jsx`: session gate and OAuth error handling; `GET /api/me`, `POST /api/logout`.
- `Login.jsx`: Instagram connection page; links to `GET /auth/instagram/login`.
- `Shell.jsx`: responsive navigation and overview; no direct API calls.
- `Inventory.jsx`: product search/create, stock and price updates; `GET /api/products`, `POST /api/products`, `PATCH /api/variants/{variant_id}`.
- `Posts.jsx`: required-product JPEG publishing and history; `GET /api/posts`, `POST /api/posts`, `GET /api/products`.
- `api.js`: shared fetch helpers for session, inventory, and posts.
- `index.css`: Tailwind/global styles; no API calls.

## 10. WORKING VS UNFINISHED

Working: Instagram OAuth, encrypted tokens, session auth, product/variant CRUD and validation, stock status, product-required posting, JPEG Instagram publishing, post history, public media, and post-linked product context.

Placeholders/TODOs: deauthorize and delete endpoints only acknowledge; no comment ingestion/reply implementation; M-Pesa appears in copy only.

Issues:
- The model makes `PublishedMedia.product_id` required/nonnullable, but migration makes it nullable.
- Migration is named initial yet does not create `merchants`, `social_accounts`, or `published_media`.
- Downgrade uses `op.drop_constraint(None, ...)`; the foreign key also has no explicit name.
- `/media` is public and uploaded images are saved before publication, so failed posts can leave orphan public files.
- Deauthorize/delete endpoints perform no real removal.
- `.env`, venv, dist, and uploads are not ignored; risk of committing secrets/generated data.
- `DASHBOARD_URL` is present in `.env` but absent from `config.py`.
- No tests or test scripts were found.

## 11. HOW TO RUN

Backend:
```powershell
cd C:\Users\timon\Documents\EStore\backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Dashboard:
```powershell
cd C:\Users\timon\Documents\EStore\frontend\dashboard
npm run dev
```

Ngrok:
```powershell
ngrok http 5173
```

No worker command applies. The ngrok URL serves the public callback while the Vite server proxies `/api`, `/auth`, `/health`, and `/media` to FastAPI.
