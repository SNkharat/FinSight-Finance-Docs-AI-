# FinSight: Finance Docs AI

A learning project: a finance document platform that reads invoices and bank statements,
reconciles them, flags anomalies, forecasts cash flow, and answers questions in plain English.

Built step by step over 13 weeks. See [Notes/FinSight learning roadmap.pdf](Notes/FinSight%20learning%20roadmap.pdf).

> All data in this project is synthetic or public. No real client documents.

## Architecture

```
React dashboard ──REST + JWT──► Django core API ──REST──► FastAPI AI service ──► LLM API
                                   │       │                    ▲
                                   ▼       ▼                    │
                             PostgreSQL  Celery + Redis ────────┘
                             (+pgvector)      │
                                              ▼
                                           AWS S3
```

## Project structure

| Folder | What it is | Starts |
|--------|------------|--------|
| `backend/` | Django core API | Week 1 |
| `frontend/` | React dashboard (Vite) | Week 3 |
| `ai-service/` | FastAPI OCR, ML and RAG | Week 4 |
| `db/init/` | SQL run when the database is first created | Week 0 |
| `Notes/` | Learning notes | Week 0 |

## Quick start

Requirements: Git and Docker Desktop.

```bash
git clone https://github.com/SNkharat/FinSight-Finance-Docs-AI-.git
cd FinSight-Finance-Docs-AI-
cp .env.example .env        # then edit the passwords in .env
docker compose up -d
docker compose ps           # db and redis should show "healthy"
```

Connect to the database:

```bash
docker compose exec db psql -U finsight -d finsight
```

Stop everything: `docker compose down` (data is kept). Delete all data: `docker compose down -v`.

## Branches

```
feature/*  ──PR──►  dev  ──PR──►  test  ──PR──►  main
```

- `main`: stable code only
- `test`: code being tested before release
- `dev`: where finished features are merged
- `feature/*`, `docs/*`: one branch per task

## Progress

- [x] Week 0: Git and Docker setup
- [x] Week 1: Django models and PostgreSQL
- [ ] Week 2: REST APIs, JWT and roles
- [ ] Week 3: React dashboard
- [ ] Week 4: OCR service in FastAPI
- [ ] Week 5: LLM structured extraction
- [ ] Week 6: Scraping, reconciliation and Excel reports
- [ ] Week 7: First ML model and MLflow
- [ ] Week 8: Anomaly detection and forecasting
- [ ] Week 9: RAG chat
- [ ] Week 10: Testing and CI
- [ ] Week 11: Cloud deployment (AWS + GCP)
- [ ] Week 12: Polish and portfolio

# how to seed data under Quick start, after docker compose ps
docker compose up -d backend
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_data
