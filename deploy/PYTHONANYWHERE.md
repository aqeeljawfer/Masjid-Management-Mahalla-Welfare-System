# Deploying MMWS Backend on PythonAnywhere (Free Tier)

PythonAnywhere gives you a **persistent disk** for `backend/data/mmws.sqlite3` (WAL mode) and a free HTTPS URL (`https://<username>.pythonanywhere.com`).

> **Free-tier caveat:** PythonAnywhere free accounts block outbound HTTP requests to non-whitelisted APIs, so Notify.lk / SMSGo.lk live SMS sending requires a paid PythonAnywhere plan (or Oracle Cloud Always Free VPS).

## 1. Upload or Clone Code (Bash Console)
```bash
git clone https://github.com/<your-org>/mmws.git ~/mmws
cd ~/mmws/backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p data backups
```

## 2. Migrate & Seed Database
```bash
export DJANGO_DEBUG=0
export DJANGO_SECRET_KEY="generate-a-long-random-string"
python manage.py migrate
python manage.py seed_mmws
python manage.py collectstatic --noinput
```

## 3. Configure Web App (Web Tab)
1. Click **Add a new web app → Manual configuration → Python 3.13**.
2. Set **Virtualenv**: `/home/<username>/.virtualenvs` or `/home/<username>/mmws/backend/.venv`.
3. Set **Source code**: `/home/<username>/mmws/backend`.
4. Open the **WSGI configuration file** and paste [pythonanywhere_wsgi.py](pythonanywhere_wsgi.py), updating:
   - `USERNAME`
   - `DJANGO_SECRET_KEY`
   - `CORS_ALLOWED_ORIGINS` & `CSRF_TRUSTED_ORIGINS` with your live Vercel URL (`https://...vercel.app`).
5. Add a **Static files** mapping:
   - URL: `/static/` → Directory: `/home/<username>/mmws/backend/staticfiles`
6. Click **Reload**.

## 4. Connect Vercel Frontend
In Vercel → **Project Settings → Environment Variables**, set:
- `VITE_API_BASE_URL` = `https://<username>.pythonanywhere.com/api`

Then trigger a **Redeploy** on Vercel.

## 5. Daily Backup (Tasks Tab)
PythonAnywhere Free allows 1 scheduled task/day:
```bash
cd /home/<username>/mmws/backend && /home/<username>/mmws/backend/.venv/bin/python manage.py backup_sqlite
```
*(Set time to `20:30` UTC = `02:00 AM` `Asia/Colombo`.)*
