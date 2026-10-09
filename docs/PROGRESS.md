# Speaking Microservice — Phase 1 Progress

## Step A Checklist

- [x] **A1** — Read-only checks: fyp_root ✅, fyp_frontend ✅, speaking/data/speaking_ielts.json ✅, Python 3.14.6, Django>=5.0<5.2, psycopg[binary]
- [x] **A2** — venv created, pip upgraded to 26.2.1
- [x] **A3** — Packages installed (Django 5.1.15, DRF 3.17.2, cors-headers 4.9.0, python-dotenv 1.2.4, psycopg[binary] 3.3.6). requirements.txt written.
- [x] **A4** — `startproject config .` and `startapp speaking` done. management/__init__.py, management/commands/__init__.py, docs/ created.
- [x] **A5** — config/settings.py written (dummy DB fallback, no admin/auth/static).
- [x] **A6** — config/urls.py written.
- [x] **A7** — speaking/views.py (health, health_db) and speaking/urls.py written.
- [x] **A8** — speaking/models.py written (Book, Test, Part, CueCard, Topic, Question).
- [x] **A9** — speaking/management/commands/load_speaking_data.py written.
- [x] **A10** — .gitignore, .env.example, .env, README.md, docs/PROGRESS.md written.
- [ ] **A11** — `manage.py check` + `makemigrations speaking` (next)
- [ ] **A12** — Server smoke test on port 8002
- [ ] **A13** — Git init and initial commit

## Step B Checklist (after user says "env ready")

- [ ] **B1** — Confirm DATABASE_URL key exists in .env
- [ ] **B2** — Test health/db/ endpoint
- [ ] **B3** — sqlmigrate: verify all table names start with speaking_
- [ ] **B4** — migrate speaking
- [ ] **B5** — load_speaking_data (expect books=15 tests=60 ...)
- [ ] **B6** — Git commit: question bank tables and loader
- [ ] **B7** — Final report
