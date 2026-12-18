# Backend Engineering Guards (MMWS)

1. **Thin Views, Fat Services**: Never put business logic, ledger calculations, allocation formulas, or multi-model writes in DRF views or serializers. Place them in `apps/<app>/services.py`.
2. **Atomic Transactions**: Wrap every multi-record mutation (payments, reversals, Janaza recording, Qurbani allocation/lock/claim, Jumma Till signoff, certificate issuance) in `django.db.transaction.atomic()`.
3. **Explicit RBAC on Every Endpoint**: Every APIView and ViewSet must declare `permission_classes` using `IsSuperAdmin`, `IsTreasurerOrAdmin`, or `IsClerkOrAbove`. Never rely on implicit defaults alone or add a fourth role.
4. **SQLite WAL Pragmas**: All database connections must enforce `journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=5000`, and `foreign_keys=ON`.
5. **Ledger & Audit Immutability**:
   - `FundTransaction` and `AuditLog` must reject `UPDATE` and `DELETE` both in Python (`save()`/`delete()`) and in SQLite triggers installed via migration.
   - Ledger corrections must create a balanced reversal `FundTransaction` referencing the original entry.
6. **Fund Isolation**: Never implement cross-fund transfers between `SANDHA`, `ZAKAT`, `FITRAH`, `SADAKAH`, and `JUMMA_TILL`. Every `FundTransaction` binds strictly to a single `Fund`.
7. **NIC Validation**: Normalize NIC (`re.sub(r"[\s-]+", "", val).upper()`) and validate against `^(\d{9}[vVxX]|\d{12})$`. Enforce uniqueness at the database level via conditional `UniqueConstraint`.
8. **Idempotency & Concurrency**: Qurbani QR parcel claims must run inside `transaction.atomic()`, check existing claim rows with a unique constraint on `(campaign, household)`, and return an idempotent conflict/already-claimed response without double-decrementing stock.
9. **Timezone Discipline**: Store UTC internally (`USE_TZ=True`) with `TIME_ZONE = "Asia/Colombo"`, and render/schedule/stamp receipts, backups, and arrears cycles explicitly in `Asia/Colombo`.
10. **Soft Deletes**: Prefer `is_deleted=True` on mutable domain entities; filter out soft-deleted records in default API querysets.
11. **Zero Placeholders**: No `TODO`, `pass`, stubs, or hardcoded mock responses in production modules.
