
import os
from pathlib import Path
from urllib.parse import urlparse, unquote, parse_qs


BASE_DIR = Path(__file__).resolve().parent.parent


# =====================================================
# DJANGO SECURITY AND ENVIRONMENT CONFIGURATION
# =====================================================

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "local-dev-only-change-me"
)

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1,web"
    ).split(",")
    if host.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        ""
    ).split(",")
    if origin.strip()
]


# =====================================================
# HTTPS SECURITY FOR RENDER
# =====================================================

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SECURE_SSL_REDIRECT = not DEBUG

SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"


# =====================================================
# APPLICATION CONFIGURATION
# =====================================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "django_prometheus",

    "music_tutor.apps.MusicTutorConfig",
]


# =====================================================
# MIDDLEWARE CONFIGURATION
# =====================================================

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",

    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",

    "django_prometheus.middleware.PrometheusAfterMiddleware",
]


# =====================================================
# URL AND TEMPLATE CONFIGURATION
# =====================================================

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
    }
]

WSGI_APPLICATION = "config.wsgi.application"


# =====================================================
# DATABASE CONFIGURATION
# Neon: DATABASE_URL
# Docker: POSTGRES_* variables
# Local development: SQLite
# =====================================================

database_url = os.environ.get("DATABASE_URL")

if database_url:

    parsed_url = urlparse(database_url)

    query_options = parse_qs(parsed_url.query)

    if parsed_url.scheme not in ("postgres", "postgresql"):
        raise ValueError("DATABASE_URL must use PostgreSQL.")

    DATABASES = {
        "default": {
            "ENGINE": "django_prometheus.db.backends.postgresql",

            "NAME": unquote(parsed_url.path.lstrip("/")),

            "USER": unquote(parsed_url.username or ""),

            "PASSWORD": unquote(parsed_url.password or ""),

            "HOST": parsed_url.hostname,

            "PORT": str(parsed_url.port or 5432),

            "CONN_MAX_AGE": 60,

            "OPTIONS": {
                "sslmode": query_options.get(
                    "sslmode",
                    ["require"]
                )[0],
            },
        }
    }

elif os.environ.get("DB_ENGINE") == "postgres":

    DATABASES = {
        "default": {
            "ENGINE": "django_prometheus.db.backends.postgresql",

            "NAME": os.environ.get(
                "POSTGRES_DB",
                "harmonyclass"
            ),

            "USER": os.environ.get(
                "POSTGRES_USER",
                "harmonyclass"
            ),

            "PASSWORD": os.environ.get(
                "POSTGRES_PASSWORD",
                "harmonyclass"
            ),

            "HOST": os.environ.get(
                "POSTGRES_HOST",
                "db"
            ),

            "PORT": os.environ.get(
                "POSTGRES_PORT",
                "5432"
            ),

            "CONN_MAX_AGE": 60,

            "OPTIONS": {
                "sslmode": os.environ.get(
                    "POSTGRES_SSLMODE",
                    "prefer"
                ),
            },
        }
    }

else:

    DATABASES = {
        "default": {
            "ENGINE": "django_prometheus.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# =====================================================
# PASSWORD VALIDATION
# =====================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"
    },
]


# =====================================================
# INTERNATIONALIZATION
# =====================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# =====================================================
# STATIC FILES CONFIGURATION
# =====================================================

STATIC_URL = "static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

STATICFILES_DIRS = [
    BASE_DIR / "static"
]

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}


# =====================================================
# MEDIA AND AUDIO UPLOAD CONFIGURATION
# =====================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"

FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

DATA_UPLOAD_MAX_MEMORY_SIZE = 25 * 1024 * 1024


# =====================================================
# AUTHENTICATION CONFIGURATION
# =====================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"

LOGIN_REDIRECT_URL = "dashboard"

LOGOUT_REDIRECT_URL = "home"
