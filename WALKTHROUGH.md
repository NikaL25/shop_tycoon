[← Back to README](README.md) · [Quick Start](QUICK_START.md) · **Walkthrough** · [Architecture](ARCHITECTURE.md) · [Cloud & Neon Deploy](DEPLOYMENT.md) · [Troubleshooting](TROUBLESHOOTING.md)

---

# How to Use & Test Shop Tycoon (5-Minute Walkthrough)

Try it live here: **[Launch Live Demo on Vercel →](https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/)**  
*(Or open `http://localhost:5173` when running locally. Note: Render's free tier may take 20–40 seconds to wake up on the very first request.)*

---

## Step 1 — Register Your Account First (`/register`)

> **Important:** Shop Tycoon is a **multi-user app** with no pre-created default login. Visiting the app while signed out redirects you to `/login` — create your own private account first!

1. Click **"Create an account"** on the Sign In screen (or open `/register`).
2. Fill in the **Create Your Empire** form:
   - **Email Address:** any standard email format, e.g. `owner@shoptycoon.com`  
     *(Avoid RFC-reserved test domains like `.test` or `.local` — `email-validator` rejects them.)*
   - **Password:** at least **8 characters**, e.g. `ShopTycoon123!`
   - **Confirm Password:** repeat the exact same password
3. Click **Start Playing**.

**What happens automatically:**
- Your password is hashed with **Argon2** and your session is secured via `HttpOnly` JWT cookies + CSRF protection.
- The backend atomically provisions your own **Sunrise Corner Stall**, `$1,500.00` starting capital, and starter stock.
- You land directly on **`/dashboard`**.

---

## Step 2 — 7-Step Interactive Feature Tour

| Step | Page (Route) | What to Try | What to Observe |
|---|---|---|---|
| **1** | **Dashboard** (`/dashboard`) | Click **Simulate 3 Days** (optionally set seed `42`). | Simulated customers buy from your stock, daily revenue/profit charts update, and cash updates live. |
| **2** | **Store World** (`/stores`) | Click any colored shelf (`BEVERAGES`, `BAKERY`, `SNACKS`) inside the isometric SVG store. | Live stock inspector pops up with real PostgreSQL counts and **Restock** / **Sell** shortcuts. |
| **3** | **Suppliers** (`/purchases`) | Add items to cart and click **Confirm & Receive Delivery** — then try ordering more than your balance. | Cash moves into **Inventory Value** (Net Profit does *not* falsely drop!). Over-budget orders roll back cleanly with `INSUFFICIENT_FUNDS`. |
| **4** | **Sales & Sim** (`/sales`) | Ring up a basket on the POS register — then try selling more units than in stock. | Stock deducts under `SELECT ... FOR UPDATE` row locks, COGS snapshots are saved, and shortages abort atomically with `409 Conflict`. |
| **5** | **Finance** (`/finance`) | Click **Take Owner Payout** (`$100.00`), then check the **6-Point Reconciliation Audit**. | Cash decreases by `$100`, **Net Profit stays unchanged**, and all 6 checks show **ALL CHECKS PASSED**. |
| **6** | **Automation** (`/automation`) | Create a rule (e.g. *stock < 15 → reorder 25*) and click **Run Rules Check Now**. | Affordable orders execute via `PurchaseService`; unaffordable ones log `FAILED` with the exact reason. |
| **7** | **Demand & Growth** (`/demand`, `/growth`) | Click **Adapt Forecasts Now** on Demand, then track milestones on **Growth** to unlock Stage 2 (**Shop**) & Stage 3 (**Retail Chain**). | Exponential smoothing updates *future* demand without altering past sales; Stage 3 lets you open up to 5 independent branches. |

---

## Step 3 — Testing the REST API in Swagger (`/docs`)

- Live Swagger UI: `https://shop-tycoon.onrender.com/docs` (or `http://127.0.0.1:8000/docs` locally)
1. Call `POST /api/v1/auth/register` or `POST /api/v1/auth/login` and copy `access_token`.
2. Click **Authorize** at the top right, paste your `access_token`, and confirm.
3. Try any protected `/api/v1/*` endpoint directly!
