import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-speaking-service")
DEBUG = os.getenv("DEBUG", "True").lower() == "true"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUDIO_ROOT = BASE_DIR / "audio"
MAX_AUDIO_BYTES = int(os.getenv("MAX_AUDIO_MB", "10")) * 1024 * 1024
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base.en")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
PAUSE_THRESHOLD_SECONDS = float(os.getenv("PAUSE_THRESHOLD_SECONDS", "0.7"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-flash-latest"
GEMINI_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "60"))
SCORE_PRONUNCIATION_WITH_AUDIO = os.getenv("SCORE_PRONUNCIATION_WITH_AUDIO", "true").lower() == "true"
LOW_CONFIDENCE_THRESHOLD = float(os.getenv("LOW_CONFIDENCE_THRESHOLD", "0.6"))
SPEAKING_ADMIN_ROLES = {r.strip() for r in os.getenv("SPEAKING_ADMIN_ROLES", "admin").split(",") if r.strip()}
SPEAKING_DEV_ROLE = os.getenv("SPEAKING_DEV_ROLE", "student")  # only used when the dev no-login switch is on
SPEAKING_GENERATED_BOOK = "VeneraIELTS Generated"
SPEAKING_GENERATE_LIMIT_PER_HOUR = int(os.getenv("SPEAKING_GENERATE_LIMIT_PER_HOUR", "10"))
SPEAKING_AUTO_PUBLISH_GENERATED = os.getenv("SPEAKING_AUTO_PUBLISH_GENERATED", "false").lower() == "true"
GENERATION_EXAMPLE_COUNT = int(os.getenv("GENERATION_EXAMPLE_COUNT", "3"))
GENERATION_TEMPERATURE = float(os.getenv("GENERATION_TEMPERATURE", "0.9"))
SPEAKING_ALLOW_TEXT_ANSWERS = DEBUG  # typed answers are a development testing aid only
INTERNAL_SERVICE_TOKEN = os.getenv("INTERNAL_SERVICE_TOKEN", "")
SPEAKING_DEV_AUTH_BYPASS = os.getenv("SPEAKING_DEV_AUTH_BYPASS", "false").lower() == "true"
APPEND_SLASH = False  # all our URLs are defined WITH a trailing slash

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"speaking": {"handlers": ["console"], "level": "INFO"}},
}

INSTALLED_APPS = [
    "rest_framework",
    "speaking",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": ["speaking.authentication.GatewayAuthentication"],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "EXCEPTION_HANDLER": "speaking.exceptions.api_exception_handler",
}

DATABASE_URL = os.getenv("DATABASE_URL", "")
if DATABASE_URL:
    _db = urlparse(DATABASE_URL)
    if _db.scheme not in ("postgres", "postgresql"):
        raise RuntimeError("DATABASE_URL must be a PostgreSQL URL.")
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _db.path.lstrip("/"),
            "USER": unquote(_db.username or ""),
            "PASSWORD": unquote(_db.password or ""),
            "HOST": _db.hostname,
            "PORT": str(_db.port or 5432),
            "OPTIONS": {"sslmode": "require"},
        }
    }
else:
    # No database configured yet: lets `check` and `makemigrations` run offline.
    DATABASES = {"default": {"ENGINE": "django.db.backends.dummy"}}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_TZ = True
