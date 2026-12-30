# RetailIQ — Deployment Guide

RetailIQ is configured for **zero-friction production deployment** across cloud PaaS hosts, Docker Compose VPS servers, and temporary public tunnels.

> **Important Resource Note:** Because RetailIQ runs Scikit-learn K-Means clustering, Plotly/Kaleido SVG rendering, and Playwright headless Chromium PDF exports, allocate at least **1 GB RAM (2 GB recommended)** in production.

---

## Option 1 — Render (1-Click Blueprint with Managed PostgreSQL 16)

1. Push your latest commit to GitHub (`https://github.com/yaiuhxr/DWM`).
2. Sign in to [Render](https://render.com) → **New** → **Blueprint** → select `yaiuhxr/DWM`.
3. Render automatically reads [`render.yaml`](../render.yaml) and provisions:
   - **`retailiq-db`**: Managed PostgreSQL 16 database.
   - **`retailiq`**: Single-container Docker service (root [`Dockerfile`](../Dockerfile)) serving **both** the compiled React SPA and the FastAPI backend + Chromium PDF engine on Render's `$PORT`, with auto-generated `SECRET_KEY`.
4. After deployment completes, update `ALLOWED_ORIGINS` on the `retailiq` service to match your exact Render URL (e.g. `https://your-service-name.onrender.com`).
5. Verify readiness at `https://your-service-name.onrender.com/api/v1/ready`.

> **Note:** On Render's Starter plan (512 MB RAM), PDF exports of very large multi-page reports may need Standard (2 GB RAM) or a persistent disk mounted at `/app/data` if you want generated PDF files and joblib artifacts to survive container restarts.

---

## Option 2 — Railway (Managed PostgreSQL + Root Dockerfile)

1. Create a new project on [Railway](https://railway.app) → **Deploy from GitHub repo** → select `yaiuhxr/DWM`.
2. Railway automatically detects [`railway.json`](../railway.json) and builds the root [`Dockerfile`](../Dockerfile).
3. Add a **PostgreSQL** plugin to the project.
4. Set environment variables on the web service:
   ```env
   ENVIRONMENT=production
   SECRET_KEY=<generate-48-char-random-string>
   DATABASE_URL=${{Postgres.DATABASE_URL}}
   ALLOWED_ORIGINS=https://<your-railway-domain>.up.railway.app
   ```
   *(Cloud `postgres://` and `postgresql://` URLs are normalized automatically to `postgresql+psycopg2://` by RetailIQ.)*
5. Generate a public domain under **Settings → Networking**.

---

## Option 3 — Docker Compose (Any Linux/Windows VPS or Local Docker)

```bash
git clone https://github.com/yaiuhxr/DWM.git
cd DWM
cp .env.example .env
# Edit .env: set ENVIRONMENT=production, strong SECRET_KEY, POSTGRES_PASSWORD, and ALLOWED_ORIGINS
docker compose up --build -d
```

- Web App (gzip-compressed Nginx): `http://<server-ip>:8080`
- Backend API / Swagger: `http://<server-ip>:8000/docs`
- Put Caddy, Nginx, or Cloudflare in front for HTTPS TLS termination.

---

## Option 4 — Temporary Public HTTPS Link (Cloudflare Quick Tunnel)

`frontend/vite.config.ts` enables `allowedHosts: true` so tunnel URLs work out of the box on port `5173`.

```powershell
# Install once on Windows
winget install --id Cloudflare.cloudflared -e

# Terminal 1
.\start-windows.ps1

# Terminal 2
cloudflared tunnel --url http://127.0.0.1:5173
```

Open the printed `https://*.trycloudflare.com` URL on any computer or phone on any network. Press `Ctrl+C` in Terminal 2 when finished sharing.

---

## Production Security Checklist
- [ ] `ENVIRONMENT=production` (forces `SECRET_KEY` validation; enables `Strict-Transport-Security` header).
- [ ] Strong random `SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- [ ] Strong `POSTGRES_PASSWORD` (not committed to Git).
- [ ] `ALLOWED_ORIGINS` set strictly to your deployed HTTPS origin(s).
- [ ] Never commit `.env`, `data/.jwt_secret`, `*.db`, or `*.joblib`.
- [ ] Verify `GET /api/v1/ready` returns `{"status": "ready", "database": "connected"}`.
