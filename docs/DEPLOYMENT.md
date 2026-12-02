# Deployment

## Read this before you plan a deploy

The Phase 1 API is small and deploys anywhere. **The Phase 3 AI backend is
not.** `torch` alone is over 2 GB, and with `sentence-transformers`, `spaCy`,
`chromadb` and OCR the image runs to several gigabytes and needs well over
1 GB of RAM at rest.

That means **Render's free tier (512 MB) will not run the AI backend.** Plan
for one of these:

| Option | What runs where | Cost |
|---|---|---|
| **A. Split profile** (recommended for the hackathon) | Deployed API runs in `mock` portal mode with `LLM_RECORD_MODE=replay` and pre-computed results; the heavy AI runs only on a laptop for the live demo | free |
| **B. Paid instance** | Everything deployed; Render Standard (2 GB) or equivalent | ~$25/month |
| **C. Cloud-hosted LLM only** | Deploy the API without local embeddings, use a hosted embedding API | free tier + API usage |

Option A is what most teams should pick. The judges see the same application.

---

## Frontend — Vercel

```bash
cd frontend
npx vercel            # first deploy, follow the prompts
npx vercel --prod
```

`vercel.json` is committed. Set one environment variable in the Vercel
dashboard:

```
VITE_API_BASE_URL = https://your-api.onrender.com
```

Add that same origin to `BACKEND_CORS_ORIGINS` on the backend.

## Backend — Render

`render.yaml` is committed as a blueprint. In the Render dashboard choose
**New → Blueprint** and point it at the repository.

Set these in the dashboard (never in the repo):

```
SECRET_KEY            generate with: python -c "import secrets;print(secrets.token_urlsafe(48))"
ANTHROPIC_API_KEY     only if LLM_RECORD_MODE is not "replay"
BACKEND_CORS_ORIGINS  https://your-app.vercel.app
ENVIRONMENT           production
```

Setting `ENVIRONMENT=production` also disables the `/auth/demo-credentials`
endpoint, so the demo logins are not exposed on a public deployment.

Migrations run automatically from the start command:

```
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Seeding is **not** automatic in production. To seed a live demo instance, open
a Render shell and run `python -m seeds.run_seed`.

## Database

Use a managed PostgreSQL 16. Render's free Postgres expires after 90 days —
fine for a hackathon, not for anything else. Set `DATABASE_URL` to the
**internal** connection string when the API and the database are in the same
Render region.

## Checklist before you demo publicly

- [ ] `SECRET_KEY` is a fresh random value, not the one in `.env.example`
- [ ] `ENVIRONMENT=production` (this hides the demo credentials endpoint)
- [ ] `DEBUG=false`
- [ ] `BACKEND_CORS_ORIGINS` lists only your real frontend origin
- [ ] `PORTAL_MODE=mock` and the simulated-data notice is visible in the footer
- [ ] `.env` is not committed — check `git log --stat` if you are unsure
- [ ] `/health` returns 200 from the public URL
- [ ] The frontend can sign in against the deployed API
