[← Back to README](README.md) · [Quick Start](QUICK_START.md) · [Walkthrough](WALKTHROUGH.md) · [Architecture](ARCHITECTURE.md) · [Cloud & Neon Deploy](DEPLOYMENT.md) · **Troubleshooting**

---

# Troubleshooting Common Issues

| Symptom | Cause | Fix |
|---|---|---|
| Cannot sign in on first visit | Multi-user app — no pre-created default user exists. | Open `/register` (**Create an account**), enter a standard email (e.g. `owner@shoptycoon.com`) and an 8+ char password, then click **Start Playing**. |
| `422 Validation Error` on email during registration | RFC-reserved domains like `.test` or `.local` are rejected by `email-validator`. | Use a standard domain like `owner@shoptycoon.com` or `demo@example.com`. |
| First request on Live Demo feels slow (20–40s) | Render free tier spins down idle instances after inactivity. | Wait a few seconds for the Render instance to wake up — subsequent requests are fast. |
| `Psycopg cannot use the 'ProactorEventLoop'` on Windows | Running `uvicorn` CLI directly on Windows uses `ProactorEventLoop`, incompatible with async `psycopg 3`. | Start locally with `python run.py --host 127.0.0.1 --port 8000 --reload`. |
| `FATAL: password authentication failed` on `localhost:5432` | A local native PostgreSQL service is already occupying port `5432`. | Set `POSTGRES_PORT=5433` in root `.env`, run `docker compose up -d db`, and use port `5433` in `backend/.env`. |
| `Unable to connect to PostgreSQL` at startup | Docker PostgreSQL container is stopped or `backend/.env` is missing. | Run `docker compose up -d db` and verify `docker compose ps` shows `(healthy)`. |
| `PostgreSQL schema is missing required tables` | Alembic migrations have not been applied yet. | Run `cd backend && alembic upgrade head`. |
| `403 Forbidden` (CSRF) on `POST`/`PATCH`/`DELETE` | Cookie-authenticated mutating requests require `X-CSRF-Token` matching `csrf_token`. | Use the built-in web UI (handled automatically) or pass `Authorization: Bearer <access_token>` in Swagger `/docs`. |
| CORS error on a Vercel Preview URL | Preview domain didn't match `CORS_ORIGIN_REGEX`. | Verify `CORS_ORIGIN_REGEX=^https://shop-tycoon(-[a-z0-9-]+)?\.vercel\.app$` is set in Render. |
| Neon migration fails on `-pooler` | PgBouncer transaction pooling conflicts with Alembic DDL locks. | Set `DATABASE_URL_UNPOOLED` to Neon's direct (non-`-pooler`) endpoint in `backend/.env` / Render. |
