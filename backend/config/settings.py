"""Settings come from the environment. See .env.example for every option."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def flag(name, default=False):
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes"}


DEBUG = flag("DEBUG")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-key-not-for-production-use" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set SECRET_KEY, or DEBUG=1 for local development.")

# The product name is still subject to a trademark check, so it lives in one place.
# The website has the matching setting NEXT_PUBLIC_BRAND_NAME.
BRAND_NAME = os.environ.get("BRAND_NAME", "Hivora")
CONTENT_ID_PREFIX = os.environ.get("CONTENT_ID_PREFIX", "HCID")
# Vercel tells each deployment its own addresses.
VERCEL_HOSTS = [os.environ[name] for name in (
    "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL", "VERCEL_URL") if os.environ.get(name)]
WEB_ORIGIN = os.environ.get(
    "WEB_ORIGIN", f"https://{VERCEL_HOSTS[0]}" if VERCEL_HOSTS else "http://localhost:3000").rstrip("/")

ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
CSRF_TRUSTED_ORIGINS = [WEB_ORIGIN, *(f"https://{host}" for host in VERCEL_HOSTS)]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "core",
    "accounts",
    "content",
    "rights",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.RequestIdMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False
TEMPLATES = []

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "hivora"),
        "USER": os.environ.get("DB_USER", "hivora"),
        "PASSWORD": os.environ.get("DB_PASSWORD", "hivora"),
        "HOST": os.environ.get("DB_HOST", "localhost"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "0")),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"sslmode": os.environ.get("DB_SSLMODE", "prefer")},
    }
}
if flag("DB_TRANSACTION_POOLER"):
    # Each query may land on a different connection, so nothing may outlive a transaction.
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    DATABASES["default"]["OPTIONS"]["prepare_threshold"] = None
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REDIS_URL = os.environ.get("REDIS_URL")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
elif not DEBUG:
    # Rate limits need a cache every worker shares.
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "cache_table"}}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
     "OPTIONS": {"user_attributes": ("email", "handle", "display_name")}},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = 60 * 60 * 2

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = WEB_ORIGIN.startswith("https://")
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["core.auth.SessionAuth"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "240/min",
        "user": "600/min",
        "auth": os.environ.get("AUTH_RATE", "10/min"),
        "google": "30/min",
        "write": "60/min",
    },
    "NUM_PROXIES": int(os.environ.get("NUM_PROXIES", "1")),
    "EXCEPTION_HANDLER": "core.api.exception_handler",
}

EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend" if DEBUG else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_FILE_PATH = os.environ.get("EMAIL_FILE_PATH")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = flag("EMAIL_USE_TLS", True)
# For private tests without an email service. Never use it with the public:
# anyone could then post under an email address that is not theirs.
AUTO_CONFIRM_EMAIL = flag("AUTO_CONFIRM_EMAIL")

# Sign in with Google. The button shows only when both are set.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"

DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", f"{BRAND_NAME} <no-reply@localhost>")

# Uploads are private. They are only ever served through content.views.MediaFileView,
# which checks who is asking. Never point a public web server at this folder, or make the bucket public.
# With SUPABASE_URL set, files go to a private bucket instead of MEDIA_ROOT.
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
SUPABASE_BUCKET = os.environ.get("SUPABASE_BUCKET", "hivora")
SUPABASE_STORAGE_EMAIL = os.environ.get("SUPABASE_STORAGE_EMAIL", "")
SUPABASE_STORAGE_PASSWORD = os.environ.get("SUPABASE_STORAGE_PASSWORD", "")
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "private_media"))
MB = 1024 * 1024
# Supabase's free plan stores files up to 50 MB, and Vercel accepts requests up to 4.5 MB.
UPLOAD_CHUNK_BYTES = 1 * MB
UPLOAD_MAX_BYTES = {"image": 10 * MB, "audio": 25 * MB, "video": 45 * MB}
UPLOAD_MAX_SECONDS = {"audio": 600, "video": 180}
UPLOAD_MAX_PENDING = 5
EVIDENCE_MAX_BYTES = 4 * MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * MB

MINIMUM_AGE = 18
MAX_OPEN_CLAIMS = 3
BAD_FAITH_LIMIT = 2
CLAIM_RESPONSE_DAYS = int(os.environ.get("CLAIM_RESPONSE_DAYS", "5"))
APPEAL_DAYS = 14
DISPUTED_REUSE_DAYS = 30
STAFF_UNLOCK_SECONDS = 30 * 60

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_TZ = True
