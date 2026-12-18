from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection

from apps.accounts.models import UserRole
from apps.accounting.models import FundCode, FundTransaction
from apps.accounting.services import get_fund_by_code, record_fund_transaction
from apps.ops.models import AuditLog
from apps.ops.services import perform_online_sqlite_backup
from tests.conftest import auth_client


@pytest.mark.django_db
def test_strictly_three_roles():
    assert set(UserRole.values) == {"SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"}
    assert "EVENT_VOLUNTEER" not in UserRole.values


@pytest.mark.django_db
def test_health_and_sqlite_pragmas(seeded):
    client = auth_client(seeded["clerk"])
    resp = client.get("/api/ops/health/")
    assert resp.status_code == 200
    assert resp.data["timezone"] == "Asia/Colombo"
    assert resp.data["database"]["foreign_keys"] == 1


@pytest.mark.django_db
def test_rbac_enforcement_across_roles(seeded, sample_households):
    clerk_c = auth_client(seeded["clerk"])
    treasurer_c = auth_client(seeded["treasurer"])
    admin_c = auth_client(seeded["admin"])

    # Clerk cannot approve Zakat, view audit logs, or record expenses
    assert clerk_c.post(f"/api/households/{sample_households['hh1'].id}/approve-zakat/", {"eligible": True}).status_code == 403
    assert clerk_c.get("/api/ops/audit-logs/").status_code == 403
    assert clerk_c.get("/api/accounting/funds/").status_code == 403

    # Treasurer can view funds & jumma till, cannot view audit logs or users
    assert treasurer_c.get("/api/accounting/funds/").status_code == 200
    assert treasurer_c.get("/api/jumma-till/").status_code == 200
    assert treasurer_c.get("/api/ops/audit-logs/").status_code == 403
    assert treasurer_c.get("/api/auth/users/").status_code == 403

    # Admin can access all
    assert admin_c.get("/api/ops/audit-logs/").status_code == 200
    assert admin_c.get("/api/auth/users/").status_code == 200


@pytest.mark.django_db
def test_jwt_login_refresh_and_logout_blacklist(seeded):
    from rest_framework.test import APIClient

    client = APIClient()
    login_resp = client.post(
        "/api/auth/login/",
        {"username": "clerk", "password": "Password123!"},
        format="json",
    )
    assert login_resp.status_code == 200
    access = login_resp.data["access"]
    refresh = login_resp.data["refresh"]

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert client.get("/api/auth/me/").data["role"] == "OFFICE_CLERK"

    # Logout blacklists refresh token
    assert client.post("/api/auth/logout/", {"refresh": refresh}, format="json").status_code == 200
    assert client.post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code == 401


@pytest.mark.django_db
def test_fund_transaction_and_audit_log_immutability_orm_and_sql_triggers(seeded):
    admin = seeded["admin"]
    sandha = get_fund_by_code(FundCode.SANDHA)
    tx = record_fund_transaction(
        fund=sandha,
        entry_type=FundTransaction.EntryType.CREDIT,
        amount=Decimal("1000.00"),
        source_module=FundTransaction.SourceModule.DONATION,
        description="Immutability check",
        created_by=admin,
    )

    # ORM protection
    tx.amount = Decimal("9999.00")
    with pytest.raises(ValidationError):
        tx.save()
    with pytest.raises(ValidationError):
        tx.delete()

    # Raw SQLite trigger protection
    with pytest.raises(IntegrityError):
        with connection.cursor() as cursor:
            cursor.execute("UPDATE accounting_fund_transaction SET amount = 9999 WHERE id = %s", [tx.id])
    with pytest.raises(IntegrityError):
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM accounting_fund_transaction WHERE id = %s", [tx.id])

    audit = AuditLog.objects.first()
    assert audit is not None
    with pytest.raises(ValidationError):
        audit.action = "TAMPERED"
        audit.save()
    with pytest.raises(IntegrityError):
        with connection.cursor() as cursor:
            cursor.execute("UPDATE ops_audit_log SET action = 'TAMPERED' WHERE id = %s", [audit.id])
    with pytest.raises(IntegrityError):
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM ops_audit_log WHERE id = %s", [audit.id])


@pytest.mark.django_db
def test_cross_fund_transfer_blocked_and_reversal_works(seeded):
    c = auth_client(seeded["treasurer"])
    # Cross-fund transfer must be blocked
    assert c.post("/api/accounting/transactions/transfer/", {}, format="json").status_code == 403

    # Donation & reversal
    don = c.post(
        "/api/accounting/transactions/record-donation/",
        {
            "fund_code": "ZAKAT",
            "amount": "5000.00",
            "description": "Zakat donor",
        },
        format="json",
    )
    assert don.status_code == 201
    tx_id = don.data["id"]

    rev = c.post(
        f"/api/accounting/transactions/{tx_id}/reverse/",
        {"reason": "Duplicate entry error"},
        format="json",
    )
    assert rev.status_code == 201
    assert rev.data["entry_type"] == "DEBIT"
    assert rev.data["amount"] == "5000.00"

    # Reversing twice is rejected
    rev2 = c.post(
        f"/api/accounting/transactions/{tx_id}/reverse/",
        {"reason": "Second attempt"},
        format="json",
    )
    assert rev2.status_code == 400

    # Balance sheet nets back to 0.00 for ZAKAT
    funds = {f["code"]: f for f in c.get("/api/accounting/funds/").data}
    assert Decimal(funds["ZAKAT"]["balance"]) == Decimal("0.00")


@pytest.mark.django_db
def test_online_sqlite_backup(seeded, tmp_path):
    import sqlite3

    src_db = tmp_path / "source.sqlite3"
    conn = sqlite3.connect(str(src_db))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, name TEXT);")
    conn.execute("INSERT INTO sample (name) VALUES ('mmws-test');")
    conn.commit()
    conn.close()

    backup_dir = tmp_path / "backups"
    result = perform_online_sqlite_backup(
        backup_dir=backup_dir,
        offsite_hook="",
        source_db_path=src_db,
    )
    assert result["size_bytes"] > 0
    backup_file = backup_dir / result["filename"]
    assert backup_file.exists()
    check_conn = sqlite3.connect(str(backup_file))
    row = check_conn.execute("SELECT name FROM sample;").fetchone()
    check_conn.close()
    assert row == ("mmws-test",)
