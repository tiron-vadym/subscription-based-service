# Subscription Service (FastAPI)

This repository is a subscription-focused test assignment built with an emphasis on architecture.

## Features / Requirements Covered

- 2 tiers: `Starter` and `Pro`
- Each tier supports `weekly` and `monthly` periods
- No auth required for the demo: the “current user” is derived from a browser cookie (or optionally `X-User-Id` header)
- Upgrade / downgrade a subscription tier from the UI + API
- Cancel a subscription
- Email notifications for:
  - successful payment
  - cancellation
- Analytics events for:
  - successful payment
  - cancellation
- Stripe Sandbox integration:
  - checkout via Stripe Checkout
  - subscription state updated via Stripe webhooks
- Google Analytics integration is mocked (events are logged)
- Real SMTP is optional:
  - if `SMTP_HOST` is empty, emails are written to DB + `outbox.log`

## Architecture Highlights

Project layers are split like this:

- `app/api` — HTTP routes (FastAPI)
- `app/services` — integrations/adapters (Stripe, email, analytics)
- `app/crud.py` — data access / persistence logic
- `app/web` — minimal HTML UI over the existing API
- `app/tasks` — background jobs (Celery)

The main idea: use-case code should not know how email delivery works or where analytics events go.

## UI

Open `http://localhost:8000/`:

- see current tier and subscription status
- choose Starter / Pro and weekly / monthly period
- upgrade / downgrade tier
- cancel subscription

## Webhook (Stripe)

Stripe calls your endpoint after payment/subscription changes.

Endpoint:

- `POST /api/v1/webhooks/stripe`

Configuration:

- signature secret: `STRIPE_WEBHOOK_SECRET`

What happens on `checkout.session.completed`:

- the subscription is activated in our DB
- payment row is upserted
- our custom success email is queued/sent
- analytics event is logged

Important: this project uses real Stripe recurring subscriptions (`mode="subscription"`), so you still need a webhook forwarder while testing locally.

## Stripe Keys

- `STRIPE_SECRET_KEY` (`sk_test_...`): used server-side to create Stripe Checkout Sessions
- `STRIPE_PUBLISHABLE_KEY` (`pk_test_...`): kept for completeness
- `STRIPE_WEBHOOK_SECRET` (`whsec_...`): used to verify webhook signatures

## Running Without Auth

- If `X-User-Id` header is provided, it is used.
- Otherwise, the backend creates `demo_user_id` cookie and uses it as the “current user”.

## Quick Start (Local)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Before starting, verify `.env`:

- `DATABASE_URL` is required (PostgreSQL connection string)
- `TEST_DATABASE_URL` is required for tests
- do not commit real passwords; `.env.example` contains placeholders

Then open:

- UI: `http://localhost:8000/`
- API docs: `http://localhost:8000/docs`

## Docker (Recommended)

Docker stack is used to run the project closer to production:

- `web` — FastAPI + Alembic + UI
- `redis` — Celery broker
- `worker` — Celery worker (email + analytics)
- PostgreSQL is provided as `postgres`

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Notes:

- PostgreSQL data is stored in the named volume `postgres_data`
- `web` runs `alembic upgrade head` on startup
- in containers `CELERY_TASK_ALWAYS_EAGER=false`, so tasks go through Celery/Redis

If you only need to rebuild images:

```powershell
docker compose build
```

## Redis + Celery

Celery is used to deliver email notifications and send analytics events (mocked via logging).

Local development tip:

- keep `CELERY_TASK_ALWAYS_EAGER=true` to run tasks immediately (no worker needed)

For a real queue mode:

```powershell
# 1) start Redis locally
# 2) disable eager mode in .env
$env:CELERY_TASK_ALWAYS_EAGER="false"

# 3) start celery worker
celery -A app.tasks.celery_app:celery_app worker --loglevel=INFO
```

## Alembic

```powershell
alembic upgrade head
```

After migrations:

- the `tier` table is seeded with `Starter` and `Pro`

## Stripe webhook forwarding (Local)

```powershell
stripe login
stripe listen --forward-to localhost:8000/api/v1/webhooks/stripe
```

The command prints `whsec_...` — store it in `.env` as `STRIPE_WEBHOOK_SECRET`.

## Tests

```powershell
# TEST_DATABASE_URL must point to a separate PostgreSQL DB for tests
pytest -q
```

