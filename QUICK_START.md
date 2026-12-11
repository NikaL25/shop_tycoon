[← Back to README](README.md) · **Quick Start** · [Walkthrough](WALKTHROUGH.md) · [Architecture](ARCHITECTURE.md) · [Cloud & Neon Deploy](DEPLOYMENT.md) · [Troubleshooting](TROUBLESHOOTING.md)

---

# Quick Start — Run Shop Tycoon Locally in 3 Minutes

Want to try it right now without installing anything? Open the **[Live Demo on Vercel](https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/)**.

---

## Prerequisites

- **Docker Desktop** (or Docker Engine + Docker Compose v2)
- **Python 3.12+** (tested on Python 3.13)
- **Node.js 20+** & **npm 10+**
- **Git**

---

## Step 1 — Start PostgreSQL 16 in Docker

```bash
git clone <your-repo-url>
cd shop-tycoon

# Start PostgreSQL 16 with persistent volume (shop_tycoon_pgdata)
docker compose up -d db

# Confirm status is "(healthy)"
docker compose ps
```

> **Port `5432` already in use?** Copy `.env.example` to `.env` in the repo root, set `POSTGRES_PORT=5433`, re-run `docker compose up -d db`, and use port `5433` in `backend/.env`.

---

## Step 2 — Configure & Run the Async Backend (Terminal 1)

### Windows (PowerShell)
```powershell
cd backend
copy .env.example .env

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Apply PostgreSQL migrations
alembic upgrade head

# Start server (configures SelectorEventLoop automatically for async psycopg 3 on Windows)
python run.py --host 127.0.0.1 --port 8000 --reload
```

### macOS / Linux
```bash
cd backend
cp .env.example .env

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> Check `backend/.env`:
> - `DATABASE_URL` matches your Docker credentials/port (`localhost:5432` or `5433`).
> - `JWT_SECRET_KEY` is at least 16 characters (generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`).

- **API Health:** `http://127.0.0.1:8000/api/v1/health`
- **Swagger Docs:** `http://127.0.0.1:8000/docs`

---

## Step 3 — Run the Frontend (Terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** and continue with the **[Create Account & 5-Minute Walkthrough →](WALKTHROUGH.md)**!

---

## Running Tests & Stopping Safely

```bash
# Run all 22 async PostgreSQL tests (uses isolated shop_tycoon_test database)
cd backend
pytest -v

# Strict TypeScript check + production bundle
cd ../frontend
npx tsc -b && npm run build

# Stop Docker PostgreSQL safely (keeps ALL data in volume shop_tycoon_pgdata)
docker compose down
```

> **Warning:** Never run `docker compose down -v` unless you want to permanently delete all database data.
