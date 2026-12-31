# Hivora

A social network where credit travels with the work. People post, register originals, reuse each other's work with
credit, and settle disputes about who made what.

This is the first version: one loop, on the web, for phone and desktop.

| Part | What it is |
| --- | --- |
| `backend/` | Django and PostgreSQL. Holds every rule. |
| `web/` | Next.js website. Talks to the server at `/api/v1`. |

## Run it on your computer

You need Python 3.13, Node 22, Docker and `ffmpeg`.

```bash
docker compose up -d

cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DEBUG=1
python manage.py migrate
python manage.py runserver

# in a second terminal
cd web
npm install
npm run dev
```

Open http://localhost:3000. With `DEBUG=1`, emails are printed in the server's terminal, including the link that
confirms a new account.

To review disputes, confirm an account and then run `python manage.py make_reviewer you@example.com`. Appeals need a
second reviewer.

## Test it

```bash
cd backend && DEBUG=1 python manage.py test --settings=config.test_settings --parallel

# The browser test wipes and refills its own database, hivora_e2e.
docker compose exec postgres createdb -U hivora hivora_e2e
cd backend && DEBUG=1 DB_NAME=hivora_e2e python manage.py migrate
cd web && npx playwright install chromium && npm run e2e
```

## Rules the server enforces

- **A registration is a claim, not proof.** Every passport starts as "Unverified claim" and says "first registered".
- **Content IDs are random**, so nobody can count or browse the records.
- **Three licence questions**: remix, commercial use, adverts. Credit is always required.
- **Everyone in the chain has a say.** A reuse needs a yes from every creator above it, and a remix cannot have looser
  terms than its source. One approval covers one published work.
- **History is kept.** Licence versions and audit events cannot be edited. Earlier permissions keep their terms.
- **Credit disputes leave content up** with a label. Only a legal notice can hide it, and only a reviewer can do that.
- **Fair review.** The other person gets time to reply, reviewers cannot judge their own case, and a different reviewer
  hears the appeal. A successful appeal puts everything back.
- **Good-faith reuse is protected.** If credit changes, people who reused the work get 30 days to agree terms.
- **Private means private.** Evidence opens only for its owner and reviewers, and each reviewer download is logged.
- **Deleting an account removes the person** and keeps an anonymous entry so credit chains stay whole.

The licence rules are in `backend/rights/licensing.py`, and disputes are in `backend/rights/claims.py`.

## Put it online

`vercel.json` runs both parts as one Vercel project: `web/` as Next.js and `backend/` as a container with `ffmpeg`.
The browser sees one address. The database and private files are on Supabase:

- The server's tables are in their own schema, `hivora`, which Supabase's public Data API does not serve.
- The server signs in to storage as an account that can reach only the private `hivora` bucket.

Sign in with Google needs `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. The button stays hidden until both are set.
The Google client's redirect address is `<site address>/api/v1/auth/google/callback`.

Every setting is in `backend/.env.example`. The database is brought up to date when the server starts.

## Before real people use it

- Run `python manage.py expire_disputed_reuses` once a day.
- Connect an email service and turn off `AUTO_CONFIRM_EMAIL`. Without one, password resets cannot be sent.
- Back up the database and uploads. Supabase's free plan has no backups.
- Move to paid hosting. Vercel's free plan is for non-commercial use.
- Scan uploads for malware. Today they are only checked by type, size and length.
- Add a second sign-in step for reviewers. Today they confirm their password again.
- Have a lawyer review the terms, privacy and legal notice pages, which are marked as drafts.
- Register with Ghana's Data Protection Commission, and finish the trademark check.

The name lives in two settings, `BRAND_NAME` and `NEXT_PUBLIC_BRAND_NAME`, so it can change in one step.

## Not built yet

Collaboration agreements and revenue splits, Hives, messages, payments, and automatic matching of altered copies.
Exact copies are caught today. There is no crypto.
