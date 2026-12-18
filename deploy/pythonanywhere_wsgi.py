"""
PythonAnywhere WSGI configuration for MMWS Django Backend.

Copy the contents of this file into the WSGI configuration file on PythonAnywhere
(Web tab -> Code -> WSGI configuration file) and replace YOUR_USERNAME below.
"""

import os
import sys

USERNAME = "YOUR_USERNAME"
PROJECT_BACKEND = f"/home/{USERNAME}/mmws/backend"

if PROJECT_BACKEND not in sys.path:
    sys.path.insert(0, PROJECT_BACKEND)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_DEBUG", "0")
os.environ.setdefault("TIME_ZONE", "Asia/Colombo")
os.environ.setdefault("SQLITE_DB_PATH", f"/home/{USERNAME}/mmws/backend/data/mmws.sqlite3")
os.environ.setdefault("BACKUP_DIR", f"/home/{USERNAME}/mmws/backend/backups")

# IMPORTANT: Override these in PythonAnywhere WSGI or via a .env loader before go-live
os.environ.setdefault("DJANGO_SECRET_KEY", "REPLACE_WITH_LONG_RANDOM_SECRET_KEY")
os.environ.setdefault(
    "DJANGO_ALLOWED_HOSTS",
    f"{USERNAME}.pythonanywhere.com,localhost,127.0.0.1",
)
os.environ.setdefault(
    "CORS_ALLOWED_ORIGINS",
    "https://YOUR_VERCEL_APP.vercel.app",
)
os.environ.setdefault(
    "CSRF_TRUSTED_ORIGINS",
    "https://YOUR_VERCEL_APP.vercel.app",
)

from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
