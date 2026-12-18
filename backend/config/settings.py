import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(key: str, default: bool = False) -> bool:
    return os.environ.get(key, str(int(default))).strip().lower() in ("1", "true", "yes", "on")


def env_list(key: str, default: str = "") -> list[str]:
    raw = os.environ.get(key, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "mmws-dev-insecure-secret-key-change-in-production-0123456789",
)
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,testserver,masjid-management-mahalla-welfare-system-1qx6es28m.vercel.app,.vercel.app",
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    # Domain apps
    "apps.ops.apps.OpsConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.households.apps.HouseholdsConfig",
    "apps.accounting.apps.AccountingConfig",
    "apps.sandha.apps.SandhaConfig",
    "apps.janaza.apps.JanazaConfig",
    "apps.qurbani.apps.QurbaniConfig",
    "apps.jumma_till.apps.JummaTillConfig",
    "apps.sms_center.apps.SmsCenterConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database: prefer DATABASE_URL (Postgres on Vercel/prod), fallback to SQLite locally
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL:
    try:
        import dj_database_url

        DATABASES = {
            "default": dj_database_url.config(
                default=DATABASE_URL,
                conn_max_age=600,
                ssl_require=not DEBUG,
            )
        }
    except ImportError:
        DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "/tmp/mmws.sqlite3",
            }
        }
else:
    SQLITE_DB_PATH = Path(
        os.environ.get("SQLITE_DB_PATH", str(BASE_DIR / "data" / "mmws.sqlite3"))
    )
    if not os.environ.get("VERCEL"):
        SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(SQLITE_DB_PATH),
            "OPTIONS": {
                "timeout": 20,
            },
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("TIME_ZONE", "Asia/Colombo")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path("/tmp/media") if os.environ.get("VERCEL") else (BASE_DIR / "media")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.ops.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 25,
    "DATETIME_FORMAT": "%Y-%m-%dT%H:%M:%S%z",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("JWT_ACCESS_MINUTES", "30"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.environ.get("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
CORS_ALLOWED_ORIGIN_REGEXES = env_list(
    "CORS_ALLOWED_ORIGIN_REGEXES",
    r"^https://.*\.vercel\.app$",
)
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,https://*.vercel.app",
)

# Mosque Metadata
MOSQUE_NAME = os.environ.get("MOSQUE_NAME", "Masjid Al-Noor")
MOSQUE_ADDRESS = os.environ.get("MOSQUE_ADDRESS", "No. 45, Main Street, Colombo 12, Sri Lanka")
MOSQUE_PHONE = os.environ.get("MOSQUE_PHONE", "+94 11 234 5678")
MOSQUE_REG_NO = os.environ.get("MOSQUE_REG_NO", "WAKF/COL/00123")
MOSQUE_EMAIL = os.environ.get("MOSQUE_EMAIL", "office@masjidalnoor.lk")

# Sandha Defaults
SANDHA_STANDARD_FEE_LKR = os.environ.get("SANDHA_STANDARD_FEE_LKR", "1000.00")
SANDHA_ARREARS_THRESHOLD_MONTHS = int(os.environ.get("SANDHA_ARREARS_THRESHOLD_MONTHS", "3"))

# Backup configuration
BACKUP_DIR = Path(
    os.environ.get(
        "BACKUP_DIR",
        "/tmp/backups" if os.environ.get("VERCEL") else str(BASE_DIR / "backups"),
    )
)
BACKUP_RETENTION_DAYS = int(os.environ.get("BACKUP_RETENTION_DAYS", "30"))
BACKUP_OFFSITE_HOOK = os.environ.get("BACKUP_OFFSITE_HOOK", "")

# SMS Gateways (Sri Lanka)
SMS_DEFAULT_PROVIDER = os.environ.get("SMS_DEFAULT_PROVIDER", "NOTIFYLK")
NOTIFYLK_USER_ID = os.environ.get("NOTIFYLK_USER_ID", "")
NOTIFYLK_API_KEY = os.environ.get("NOTIFYLK_API_KEY", "")
NOTIFYLK_SENDER_ID = os.environ.get("NOTIFYLK_SENDER_ID", "NotifyDEMO")
SMSGO_API_KEY = os.environ.get("SMSGO_API_KEY", "")
SMSGO_SENDER_ID = os.environ.get("SMSGO_SENDER_ID", "MMWS")