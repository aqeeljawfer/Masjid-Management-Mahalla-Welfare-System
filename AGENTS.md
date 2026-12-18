# Masjid Management & Mahalla Welfare System (MMWS)

Single-Mosque Edition for Sri Lanka (`Asia/Colombo` timezone everywhere).

## Architecture
- **Backend (`backend/`)**: Python 3.13, Django 5.2 LTS, Django REST Framework, SimpleJWT (refresh rotation + blacklist), SQLite in WAL mode (`backend/data/mmws.sqlite3`), ReportLab PDFs, OpenPyXL Excel exports, QR code generation.
- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Axios, TanStack React Query, React Router, `html5-qrcode`, `lucide-react`.
- **Ops (`deploy/`)**: Docker Compose, Nginx TLS 1.2+ reverse proxy, automated daily 02:00 AM `Asia/Colombo` online SQLite backup (`backup_sqlite`) with off-site sync hook.

## Strictly 3 Roles (RBAC)
1. `SUPER_ADMIN` — System settings, Zakat eligibility approval, immutable audit logs, master reports, user management.
2. `TREASURER` — Sandha fee tiers, Jumma Till dual-signoff cash counts, segregated ledgers, expenses, monthly balance sheets.
3. `OFFICE_CLERK` — Households/members, QR membership ID cards, Sandha payments & 80mm thermal receipts, Janaza logging, certificates, mobile QR distribution verification.

No `EVENT_VOLUNTEER` or fourth role is permitted anywhere in the codebase.

## Domain Invariants
1. **Segregated Funds**: Exactly five isolated funds (`SANDHA`, `ZAKAT`, `FITRAH`, `SADAKAH`, `JUMMA_TILL`). Cross-fund transfers are forbidden.
2. **Immutable Double-Entry Ledger**: `FundTransaction` rows cannot be updated or deleted — enforced in Django `save()`/`delete()` AND SQLite `BEFORE UPDATE`/`BEFORE DELETE` triggers. Corrections require explicit reversal entries.
3. **Append-Only AuditLog**: Captures `user_id`, `action`, `old_value`, `new_value`, and `timestamp` (`Asia/Colombo`); immutable at model and DB levels.
4. **NIC Normalization & Validation**: Strip spaces/hyphens, uppercase, validate `^(\d{9}[vVxX]|\d{12})$`, enforce uniqueness for non-deleted members.
5. **Atomic Operations**: All business logic lives in `services.py` inside `transaction.atomic()`. Views remain thin DRF wrappers.
6. **Soft Deletes**: Core records use `is_deleted` and timestamps (`created_at`, `updated_at`).

## Common Commands
### Backend
```bash
cd backend
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py seed_mmws
python manage.py calculate_sandha_arrears
python manage.py backup_sqlite
python manage.py process_sms_outbox
pytest
```

### Frontend
```bash
cd frontend
npm install
npx tsc --noEmit
npm run build
npm run dev
```

## Security & Rules
See [.agents/rules/backend-guards.md](.agents/rules/backend-guards.md) for mandatory backend engineering guards.
