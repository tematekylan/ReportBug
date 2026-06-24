# ReportBug

AI-powered debugging platform for developers. MVP v1 monorepo.

## Stack

- **Frontend**: Next.js 16, TypeScript, Tailwind, shadcn/ui, Monaco
- **Backend**: FastAPI, SQLAlchemy, Alembic, ARQ workers
- **Data**: PostgreSQL 16, Redis 7

## Quick start

### With Docker (recommended)

```bash
cp .env.example .env
# Edit .env with OAuth keys and secrets

docker compose up -d postgres redis
docker compose up api worker
```

Run migrations inside the API container:

```bash
docker compose exec api alembic upgrade head
```

### Frontend (local)

```bash
cd apps/web
cp ../../.env.example .env.local
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

### API only (local Python)

```bash
cd apps/api
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

## Project structure

```
apps/web/          Next.js dashboard
apps/api/          FastAPI + workers
packages/capture-sdk/   Browser capture script
```

## Environment

See [.env.example](.env.example). Required for full auth: `AUTH_GITHUB_ID`, `AUTH_GITHUB_SECRET`, `NEXTAUTH_SECRET`.

Generate Fernet key for API credentials:

```python
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
```

## MVP features

- OAuth login (GitHub / Google)
- Paste / upload code analysis
- URL scanner (Playwright)
- Capture SDK ingest
- BYOK AI providers
- Bug reports + AI fix diff
- Community forum
- Documentation
