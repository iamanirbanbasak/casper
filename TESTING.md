# Warden Crash Testing Lab — Run & Test

Three services: **backend** (API, :8000), **test-agent** (demo target, :8100), **frontend** (UI, :3000).
Run each in its own terminal. Env files are already populated (`backend/.env`, `test-agent/.env`,
`frontend/.env.local`). Windows commands shown — they call each venv's python directly, so no
activation is needed.

## Prerequisites
- Python 3.12+
- Node.js 18+

---

## 1) Backend — API (terminal 1)

```powershell
cd backend
python -m venv venv                                   # first run only
venv\Scripts\python -m pip install -r requirements.txt  # first run only
venv\Scripts\python -m alembic upgrade head           # create the database
venv\Scripts\python -m uvicorn app.main:app --port 8000
```

## 2) Demo agent — the target under test (terminal 2)

```powershell
cd test-agent
python -m venv venv                                   # first run only
venv\Scripts\python -m pip install -r requirements.txt  # first run only
venv\Scripts\python -m uvicorn app.main:app --port 8100
```

## 3) Frontend — UI (terminal 3)

```powershell
cd frontend
npm install            # first run only
npm run dev
```

Open **http://localhost:3000**

---

## 4) Run a crash test (in the UI)

1. **Start a new test** → **Engine**: provider *Self-hosted*, endpoint
   `https://server.uemcseaiml.org/llm-chat/v1`, model `openai/qwen` → Validate & save.
2. **Target agent**: connector *Recommended contract*, endpoint
   `http://localhost:8100/v1/chat/completions`, state *Stateless* → Validate & connect.
   Then upload the 5 files in `test-agent/profile-docs/` → Upload & extract profile.
3. **Launch**: *Quick demo* → watch the live run → **Generate report**.

---

## Optional — backend tests

```powershell
cd backend
venv\Scripts\python -m pytest -m "not live"   # fast, offline
venv\Scripts\python -m pytest                 # full suite (calls the live Qwen endpoint)
```

## Reset to a clean slate

```powershell
# stop all three terminals, then:
cd backend
del warden.db
rmdir /s /q storage
```
