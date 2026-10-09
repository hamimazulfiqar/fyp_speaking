# VeneraIELTS — Speaking Microservice

Independent Django service (port 8002) for the IELTS Speaking module.

## Quick Start

```powershell
# From F:\fyp_ielts\FYP_code\speaking\
.\venv\Scripts\Activate.ps1
python manage.py runserver 8002
```

## Health Endpoints

- `GET http://127.0.0.1:8002/api/speaking/health/` — service liveness
- `GET http://127.0.0.1:8002/api/speaking/health/db/` — database connectivity

## Load Question Bank (requires DATABASE_URL in .env)

```powershell
python manage.py migrate speaking
python manage.py load_speaking_data
```

