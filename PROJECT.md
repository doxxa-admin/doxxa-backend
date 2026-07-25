# Doxxa — Project Source of Truth

> Single authoritative reference for the product, architecture, and conventions.
> Update this file whenever a major decision changes. All AI agents and contributors should read this first.

---

## 1. Product

### What it is
Doxxa is a web app that helps a user **build a course from online resources**. The user picks a topic; the system **scrapes the web** for relevant resources (articles, docs, videos, PDFs), and assembles them into a structured, study-ready course.

### Core user flow
1. User signs up / logs in.
2. User creates a new course by entering a topic / learning goal.
3. Backend scrapes the web for relevant resources and stores them as **documents**.
4. User opens the course and sees:
   - **Resource list** (left/side): cards of all scraped resources for the course.
   - **Preview pane** (main): rendered preview of the currently selected resource/section.
   - **Quiz / Q&A pane**: auto-generated questions for the current section, with answer checking.
   - **Chat pane**: chat with the retrieved documents (RAG over the course's scraped corpus).
5. User progresses through sections; chat and quizzes are scoped to the relevant document(s).

### Non-goals (for now)
- No drag-and-drop course authoring.
- No social / sharing / public course pages (may revisit later).
- No mobile app.
- No marketplace / multi-tenant LMS features.

---

## 2. Architecture

### Decision: **single backend + SPA frontend. No SSR server.**

Rationale:
- Product is fully behind login → no SEO requirement.
- Heavy backend work (scraping, embeddings, LLM calls) belongs in one place.
- One auth surface (FastAPI sets `httpOnly` cookie) → fewer security pitfalls.
- Simpler deploys: static SPA on CDN + one API service.

### High-level diagram

```
[ Browser SPA (Vite + React) ]
            |
            |  HTTPS (httpOnly cookie auth)
            v
[ FastAPI API server ]  <----->  [ Postgres ]
       |        |                [ Redis (cache + queue) ]
       |        |
       |        +--> [ Worker pool (arq) ]
       |                  |
       |                  +--> Web scraping (httpx + selectolax / playwright)
       |                  +--> Embeddings + LLM calls
       |
       +--> SSE/WebSocket for job progress + chat streaming
            |
            v
       [ Vector store (pgvector in Postgres) ]
```

### Components

- **Frontend SPA** — Vite + React + TanStack Router (client-only) + TanStack Query + Tailwind. Static build, deploy to Vercel/Netlify/CloudFront.
- **API** — FastAPI. Owns auth, courses, resources, chat, quiz endpoints.
- **Workers** — `arq` (Redis-backed) for scraping, embedding, quiz generation jobs.
- **DB** — Postgres with `pgvector` extension for embeddings.
- **Cache / queue** — Redis.
- **LLM / embeddings** — pluggable provider (OpenAI by default; abstract behind an interface).
- **Scraper** — `httpx` + `selectolax` for static pages, `playwright` for JS-heavy sites. Respect robots.txt; cache responses.

---

## 3. Repositories

| Repo | Path | Role | Status |
|---|---|---|---|
| `doxxa_new_backend` | `/Users/oyebisilayode/doxxa_new_backend` | FastAPI backend | **Active** |
| `Doxxa_Frontend/doxxa` | `/Users/oyebisilayode/DOXXA/doxxa_lms/Doxxa_Frontend/doxxa` | New SPA frontend (being stripped of TanStack Start server bits) | **Active** |
| `Doxxa_LMS_Frontend` | `/Users/oyebisilayode/DOXXA/doxxa_lms/Doxxa_LMS_Frontend` | Legacy LMS frontend | **Deprecated** — do not add features |

---

## 4. Frontend conventions

### Stack
- Vite + React 18+ + TypeScript (strict).
- TanStack Router (file-based, client-side only — no server functions).
- TanStack Query for all server state.
- Tailwind CSS for styling. Optional shadcn/ui for components.
- Lucide for icons.

### Migration tasks (from current TanStack Start setup)
- Remove `src/server/` (`session.server.ts`).
- Remove `*.server.ts` files in `features/` (e.g. `auth.api.server.ts`).
- Replace server functions with `fetch` calls inside TanStack Query hooks.
- Auth cookie is set by FastAPI; frontend just calls endpoints with `credentials: "include"`.
- Drop SSR config from `vite.config.ts` / TanStack Start.

### Folder layout (target)
```
src/
  api/             # fetch client + typed endpoint wrappers
  components/      # shared UI
  features/
    auth/
    courses/
    resources/
    chat/
    quiz/
  hooks/
  routes/          # TanStack Router file-based routes (client only)
  lib/             # utilities
  main.tsx
```

### UI layout for the course view
- **Left column**: scrollable list of resource cards (title, source, type, status).
- **Main column (top)**: preview of the selected resource/section.
- **Main column (bottom-left)**: quiz / Q&A panel for the current section.
- **Main column (bottom-right)**: chat panel scoped to the course's documents.
- Responsive: collapse to tabs on small screens.

---

## 5. Backend conventions

### Stack
- Python 3.11+, FastAPI, Pydantic v2.
- SQLAlchemy 2.x + Alembic migrations.
- Postgres + `pgvector`.
- `arq` for background jobs (Redis).
- `httpx` for outbound HTTP. `playwright` only when needed.
- `pytest` + `pytest-asyncio` for tests.

### Folder layout (current → target)
```
app/
  config.py
  main.py
  dependencies/
  middleware/
  models/        # SQLAlchemy models
  schemas/       # Pydantic models
  routers/
    auth/
    courses/
    resources/
    chat/
    quiz/
  services/      # business logic (scraping, embedding, llm, rag)
  workers/       # arq tasks
  util.py
```

### API conventions
- All routes prefixed `/api/v1`.
- JSON in/out. Errors as `{ "detail": "..." }` with proper status codes.
- Auth via `httpOnly` `Secure` `SameSite=Lax` session cookie. CSRF token header for mutating requests.
- Streaming endpoints (chat, scrape progress) use **SSE** unless bidirectional needed.
- Pagination: cursor-based (`?cursor=&limit=`), default limit 20, max 100.

---

## 6. Data model (initial)

```
User(id, email, password_hash, created_at)

Course(id, user_id, title, topic, status, created_at)
  status: draft | scraping | ready | failed

Resource(id, course_id, url, source_domain, title, kind, status, fetched_at)
  kind: article | pdf | video | doc | other
  status: pending | fetched | parsed | indexed | failed

Document(id, resource_id, content_text, content_html, metadata_json)

Chunk(id, document_id, position, text, embedding vector(1536))

QuizItem(id, course_id, resource_id, question, choices_json, answer, rationale)

ChatMessage(id, course_id, user_id, role, content, citations_json, created_at)
```

---

## 7. Background jobs

| Job | Trigger | Steps |
|---|---|---|
| `scrape_course` | course created | search → collect URLs → enqueue `fetch_resource` per URL |
| `fetch_resource` | per resource | download → parse → store `Document` → enqueue `index_document` |
| `index_document` | per document | chunk → embed → upsert to pgvector |
| `generate_quiz` | resource indexed | LLM generates QuizItems for the resource |

Progress is published to Redis pub/sub; API streams to client via SSE.

---

## 8. RAG (chat with documents)

- Retrieve top-k chunks from the **current course's** corpus only (filter by `course_id`).
- Prompt template includes citations `[1], [2]` mapped to chunk IDs.
- Stream tokens to client; attach `citations_json` on completion.
- Persist user + assistant messages in `ChatMessage`.

---

## 9. Auth & Onboarding

### Principles
- **Backend owns auth fully.** The frontend is a UI consumer. No parallel session system on the frontend.
- **Cookies, not localStorage.** Tokens never touch JavaScript.
- **Two cookies during signup, one for normal use:**
  - `doxxa_onboarding` — opaque signup token, set by `/auth/onboard/initial`, cleared after `/auth/register`.
  - `doxxa_session` — opaque auth token, set by `/auth/login` and `/auth/register`.
- Both cookies are scoped to **`.doxxa.com`** in production so future Astro marketing site at `doxxa.com` and the SPA at `app.doxxa.com` share the session.

### Cookie attributes
- `HttpOnly`
- `Secure` (prod), `Secure=false` (local dev over http://localhost)
- `SameSite=Lax`
- `Domain=.doxxa.com` (prod) / unset (local dev)
- `Path=/`
- `Max-Age`: session 30 days, onboarding 7 days

### Domain layout (target)
```
doxxa.com           → Astro marketing site (future)
app.doxxa.com       → SPA (the app)
api.doxxa.com       → FastAPI
```
Until the marketing site exists, deploy SPA at `app.doxxa.com` and API at `api.doxxa.com` from day one. Park `doxxa.com` as a redirect to `app.doxxa.com`.

### Endpoints (`/api/v1/auth` — currently `/auth`, `v1` prefix to be added later)

| Method | Path | Purpose | Cookies |
|---|---|---|---|
| `POST` | `/auth/onboard/initial` | Create onboarding row + signup OTP | sets `doxxa_onboarding` |
| `POST` | `/auth/onboard/isTutor` | Mark onboarding row as tutor | reads `doxxa_onboarding` |
| `POST` | `/auth/validate-otp` | Validate signup or forgot-password OTP | reads `doxxa_onboarding` for signup |
| `POST` | `/auth/register` | Transfer onboarding → user | clears `doxxa_onboarding`, sets `doxxa_session` |
| `POST` | `/auth/login` | Email + password login | sets `doxxa_session` |
| `POST` | `/auth/logout` | End session | clears both cookies |
| `GET` | `/auth/me` | Return `{ user, onboarding }` (either may be null) | reads cookies |
| `POST` | `/auth/forgot-password` | Send reset OTP | none |
| `POST` | `/auth/update-password` | Reset password with OTP | none |

### Onboarding state machine

```
(new email)
   │  POST /auth/onboard/initial
   ▼
onboarding row created (isEmailVerified=false)  ← doxxa_onboarding set
   │  POST /auth/validate-otp (signup)
   ▼
onboarding.isEmailVerified = true
   │  POST /auth/onboard/isTutor (optional)
   ▼
onboarding marked tutor
   │  POST /auth/register
   ▼
user created, onboarding soft-deleted  ← doxxa_session set, doxxa_onboarding cleared
```

The frontend reads `GET /auth/me` on app load and routes based on which of `user` / `onboarding` is present:
- both null → `/signup`
- onboarding present, no user → `/signup/role` or `/signup/verify` based on `isEmailVerified`
- user present → `/dashboard`

### CSRF
- Defer for MVP. `SameSite=Lax` cookies + CORS allow-list provide reasonable protection against cross-origin POST.
- **TODO**: add double-submit CSRF token (`doxxa_csrf` non-HttpOnly cookie + `X-CSRF-Token` header) before public launch.

### CORS (FastAPI)
```python
allow_origins = [
  "http://localhost:5173",       # vite dev
  "https://app.doxxa.com",
  "https://doxxa.com",           # future marketing
]
allow_credentials = True
```

### Removed: `X-App-Backend` shared secret
The `APP_BACKEND_SECRET` middleware existed for the old SSR-proxy pattern (trusted server caller). With the SPA-direct architecture it is **disabled** (set `APP_BACKEND_SECRET=""`). Keep the middleware code for now in case we re-introduce a trusted internal channel.

### Frontend obligations
- Every fetch uses `credentials: "include"`.
- No reading or writing of auth tokens from JS.
- `VITE_API_URL` env var points to the API origin (`http://localhost:8000` dev, `https://api.doxxa.com` prod).
- Route guards call `GET /auth/me` and branch on `user` / `onboarding`.

---

## 10. Environments & deployment

- **Local dev**: `docker-compose` for Postgres + Redis. FastAPI via `uvicorn --reload`. Frontend via `vite dev`. Frontend proxies `/api` to backend.
- **Staging / prod**: backend on Fly.io / Render / Railway. Frontend on Vercel / Netlify / CloudFront. Postgres managed (Neon / Supabase / RDS).
- **Secrets**: `.env` files locally; platform secret manager in prod. Never commit secrets.

---

## 11. Conventions for AI agents working on this repo

When making changes, an agent **must**:

1. **Read this file first.** If a change conflicts with it, update this file in the same PR.
2. **Prefer minimal, root-cause fixes.** No drive-by refactors.
3. **Do not add features to** `Doxxa_LMS_Frontend` (deprecated).
4. **Do not reintroduce SSR / TanStack Start server functions** in the new frontend.
5. **Keep auth in FastAPI.** No parallel session systems on the frontend server.
6. **All new backend endpoints**: under `/api/v1`, typed Pydantic schemas, tests in `tests/`.
7. **All new frontend data fetching**: through TanStack Query hooks in `features/<area>/`.
8. **Long-running work** goes in an `arq` worker, never inline in a request handler.
9. **LLM / embedding calls** go through `app/services/llm.py` (single abstraction), not scattered.
10. **Update the data model section** of this doc when adding/changing tables.

---

## 12. Open questions / TODO

- Choice of search/discovery layer for "find resources for topic" (Bing API? Brave Search API? Google CSE? Custom crawler?).
- Whether to allow user-supplied URLs in addition to scraped ones (likely yes, low priority).
- Quiz generation cost controls (cap per course).
- Rate limiting / abuse prevention for scraping.
- Eventual export (PDF / Markdown) of a built course.

---

_Last updated: 2026-05-14._
