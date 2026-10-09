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
- [x] **A11** — `manage.py check` → "System check identified no issues". `makemigrations speaking` → 0001_initial.py with 6 models confirmed.
- [x] **A12** — Server smoke test: `Invoke-RestMethod http://127.0.0.1:8002/api/speaking/health/` → service=speaking status=ok ✅
- [x] **A13** — git init -b main, verified .env/venv/__pycache__ excluded, committed "Speaking service: initial scaffold" (24 files).

**Next: Step B** — Waiting for user to set DATABASE_URL in speaking\.env and reply "env ready".

## Step B Checklist (after user says "env ready")

- [x] **B1** — Confirm DATABASE_URL key exists in .env ✅
- [x] **B2** — Test health/db/ endpoint ✅
- [x] **B3** — sqlmigrate: verify all table names start with speaking_ ✅
- [x] **B4** — migrate speaking ✅
- [x] **B5** — load_speaking_data (books=15 tests=60 parts=180 cue_cards=60 topics=188 questions=612) ✅
- [x] **B6** — Git commit: question bank tables and loader ✅
- [x] **B7** — Final report ✅
Phase 1 complete

## Phase 2A Checklist
- [x] Create speaking/serializers.py ✅
- [x] Replace speaking/views.py with read-only question bank views ✅
- [x] Update speaking/urls.py ✅
- [x] Tested /books/, /tests/random/, /tests/<id>/, and /tests/999999/ (404) ✅
- [x] Git commit: read-only question APIs ✅

Phase 2A complete.

## Phase 2B Checklist
- [x] Create speaking/authentication.py (GatewayAuthentication, GatewayUser) ✅
- [x] Update config/settings.py (remove CORS, set GatewayAuthentication, INTERNAL_SERVICE_TOKEN) and requirements.txt ✅
- [x] Update speaking/views.py (public health endpoints, me endpoint) & speaking/urls.py ✅
- [x] Verified fail-closed with empty token (503) and authenticated gateway requests (200 / 401) ✅
- [x] Git commit: accept only gateway requests (internal token) ✅

Phase 2B complete in the service; the gateway route in fyp_root is Tanzeel's part.

## Phase 3 Checklist
- [x] Append TestSession and ResponseRecord models to speaking/models.py ✅
- [x] Create speaking/session_service.py (build_steps, progress, session_summary, session_payload) ✅
- [x] Create speaking/exceptions.py (api_exception_handler) ✅
- [x] Configure EXCEPTION_HANDLER in config/settings.py ✅
- [x] Add AnswerSerializer to speaking/serializers.py ✅
- [x] Add session endpoints to speaking/views.py & speaking/urls.py ✅
- [x] Run makemigrations speaking (0002), verify sqlmigrate, apply migrate speaking ✅
- [x] Verify all 10 checks via tmp_verify.py (PASS 1-10) and clean up test rows & script ✅
- [x] Git commit: Speaking service: test sessions and answers ✅

Phase 3 complete.

