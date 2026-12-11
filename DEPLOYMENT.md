[← Back to README](README.md) · [Quick Start](QUICK_START.md) · [Walkthrough](WALKTHROUGH.md) · [Architecture](ARCHITECTURE.md) · **Cloud & Neon Deploy** · [Troubleshooting](TROUBLESHOOTING.md)

---

# Cloud Deployment Guide (Vercel + Render + Neon PostgreSQL)

Shop Tycoon is deployed live using:
- **Frontend:** Vercel — **[https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/](https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/)**
- **Backend:** Render — `https://shop-tycoon.onrender.com` (`Swagger: /docs`)
- **Database:** Neon Serverless PostgreSQL 16

---

## 1. Neon Cloud PostgreSQL Setup

1. Create a free project in the [Neon Console](https://console.neon.tech).
2. Copy **both** connection strings:
   - **Pooled endpoint** (contains `-pooler`) → `DATABASE_URL` (runtime app traffic)
   - **Direct endpoint** (no `-pooler`) → `DATABASE_URL_UNPOOLED` (Alembic DDL migrations)
3. Standard `postgresql://` URLs from Neon are automatically normalized to `postgresql+psycopg://` with `sslmode=require` by `backend/app/core/config.py`.
4. Run migrations against Neon:
   ```bash
   cd backend
   alembic upgrade head
   ```

---

## 2. Render Backend Environment Variables

In **Render → Web Service → Environment**, configure:

| Key | Value | Purpose |
|---|---|---|
| `APP_ENV` | `production` | Enables production cookie defaults |
| `DEBUG` | `false` | Disables FastAPI debug mode |
| `DATABASE_URL` | `postgresql+psycopg://<user>:<pass>@<ep>-pooler.<region>.aws.neon.tech/<db>?sslmode=require` | Pooled Neon connection |
| `DATABASE_URL_UNPOOLED` | `postgresql+psycopg://<user>:<pass>@<ep>.<region>.aws.neon.tech/<db>?sslmode=require` | Direct Neon connection for Alembic |
| `JWT_SECRET_KEY` | `<random 32+ char string>` | JWT signing secret (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `COOKIE_SECURE` | `true` | Required for HTTPS + `SameSite=None` |
| `COOKIE_SAMESITE` | `none` | Required for cross-domain cookies (`vercel.app` ↔ `onrender.com`) |
| `CORS_ORIGINS` | `https://shop-tycoon-chi.vercel.app,http://localhost:5173,http://127.0.0.1:5173` | Allowed exact frontend origins (no trailing slash) |
| `CORS_ORIGIN_REGEX` | `^https://shop-tycoon(-[a-z0-9-]+)?\.vercel\.app$` | Allows project Vercel preview URLs with `allow_credentials=True` |

---

## 3. Vercel Frontend Settings

- **Root Directory:** `frontend` *(ensures `frontend/vercel.json` SPA rewrites are active)*
- **Environment Variable (Production & Preview):**
  - `VITE_API_BASE_URL` = `https://shop-tycoon.onrender.com/api/v1`

---

## 4. Optional Utility Scripts (`backend/scripts/`)

- **Claim legacy pre-auth rows (`owner_id IS NULL`):**
  ```bash
  cd backend
  python scripts/claim_legacy_data.py --email owner@shoptycoon.com --dry-run
  python scripts/claim_legacy_data.py --email owner@shoptycoon.com
  ```
- **Migrate legacy SQLite (`backend/shop_tycoon.db`) to PostgreSQL:**
  ```bash
  cd backend
  python scripts/migrate_sqlite_to_postgres.py --dry-run
  python scripts/migrate_sqlite_to_postgres.py
  ```
