from decimal import Decimal

import pytest

from apps.households.models import Member
from apps.sms_center.models import SmsOutbox
from tests.conftest import auth_client


@pytest.mark.django_db
def test_household_sequential_ids_and_nic_normalization(seeded, sample_households):
    hh1 = sample_households["hh1"]
    hh2 = sample_households["hh2"]
    hh3 = sample_households["hh3"]
    assert hh1.household_id == "MSJ-0001"
    assert hh2.household_id == "MSJ-0002"
    assert hh3.household_id == "MSJ-0003"

    # NIC was normalized from "88123-4567 v" -> "881234567V"
    m1 = Member.objects.filter(household=hh1, nic="881234567V").first()
    assert m1 is not None

    # Duplicate normalized NIC rejected
    c = auth_client(seeded["clerk"])
    dup = c.post(
        "/api/households/members/",
        {"household": hh2.id, "full_name": "Duplicate NIC", "nic": "881234567v"},
        format="json",
    )
    assert dup.status_code == 400

    # Invalid NIC rejected
    bad = c.post(
        "/api/households/members/",
        {"household": hh2.id, "full_name": "Bad NIC", "nic": "12345"},
        format="json",
    )
    assert bad.status_code == 400

    # QR ID card endpoint
    card = c.get(f"/api/households/{hh1.id}/id-card/")
    assert card.status_code == 200
    assert card.data["qr_data_uri"].startswith("data:image/png;base64,")


@pytest.mark.django_db
def test_sandha_arrears_payment_thermal_receipt_and_trilingual_reminders(seeded, sample_households):
    treasurer_c = auth_client(seeded["treasurer"])
    clerk_c = auth_client(seeded["clerk"])

    # Run monthly job for 4 consecutive months to exceed default 3-month threshold
    for mo in (1, 2, 3, 4):
        resp = treasurer_c.post("/api/sandha/assessments/run-monthly-job/", {"year": 2026, "month": mo}, format="json")
        assert resp.status_code == 200

    # Defaulters should include hh1 (EN) & hh3 (TA), but NOT hh2 (Zakat exempt)
    defaulters_resp = clerk_c.get("/api/sandha/defaulters/")
    ids = {d["household_id"] for d in defaulters_resp.data["defaulters"]}
    assert "MSJ-0001" in ids
    assert "MSJ-0003" in ids
    assert "MSJ-0002" not in ids

    # Queue trilingual reminders
    rem = treasurer_c.post("/api/sandha/send-reminders/", {}, format="json")
    assert rem.status_code == 201
    assert rem.data["total_queued"] == 2
    langs = set(SmsOutbox.objects.values_list("language", flat=True))
    assert langs == {"EN", "TA"}

    # Clerk records payment for hh1 (2 months arrears)
    pay = clerk_c.post(
        "/api/sandha/payments/",
        {
            "household": sample_households["hh1"].id,
            "payment_type": "ARREARS",
            "payment_method": "CASH",
            "periods": [{"year": 2026, "month": 1}, {"year": 2026, "month": 2}],
        },
        format="json",
    )
    assert pay.status_code == 201
    assert Decimal(pay.data["total_amount"]) == Decimal("2000.00")

    # 80mm thermal receipt
    receipt = clerk_c.get(f"/api/sandha/payments/{pay.data['id']}/thermal-receipt/")
    assert receipt.status_code == 200
    assert receipt.data["paper_width_mm"] == 80
    assert receipt.data["receipt_no"] == pay.data["receipt_no"]


@pytest.mark.django_db
def test_janaza_marks_member_deceased_excludes_qurbani_and_broadcasts(seeded, sample_households):
    clerk_c = auth_client(seeded["clerk"])
    admin_c = auth_client(seeded["admin"])

    target_member = sample_households["hh1_member"]
    assert sample_households["hh1"].living_member_count() == 2

    jnz = clerk_c.post(
        "/api/janaza/",
        {
            "member": target_member.id,
            "date_of_death": "2026-12-10",
            "burial_ground": "Maligawatte Burial Ground",
            "burial_plot_no": "B-14",
            "welfare_payout_amount": "15000.00",
            "welfare_fund_code": "SADAKAH",
        },
        format="json",
    )
    assert jnz.status_code == 201
    target_member.refresh_from_db()
    assert target_member.living_status == Member.LivingStatus.DECEASED
    # Living count dropped from 2 -> 1 (future Qurbani counts reflect this immediately)
    assert sample_households["hh1"].living_member_count() == 1

    # One-click SMS broadcast
    bcast = clerk_c.post(f"/api/janaza/{jnz.data['id']}/broadcast-sms/", {}, format="json")
    assert bcast.status_code == 201
    assert bcast.data["total_queued"] == 3

    # Duplicate Janaza for same member rejected
    dup = clerk_c.post(
        "/api/janaza/",
        {"member": target_member.id, "date_of_death": "2026-12-11"},
        format="json",
    )
    assert dup.status_code == 400

    # Qurbani preview verifies living count = 1 for MSJ-0001
    camp = admin_c.post(
        "/api/qurbani/campaigns/",
        {"name": "Eid ul Adha 2026", "year": 2026, "total_meat_stock_kg": "50.00"},
        format="json",
    ).data
    preview = admin_c.get(f"/api/qurbani/campaigns/{camp['id']}/reconciliation-preview/").data
    by_hh = {r["household_id"]: r for r in preview["preview_rows"]}
    assert by_hh["MSJ-0001"]["living_members"] == 1
    assert Decimal(by_hh["MSJ-0001"]["allocated_weight_kg"]) == Decimal("1.00")
    assert Decimal(by_hh["MSJ-0002"]["allocated_weight_kg"]) == Decimal("2.00")  # 4 members (1.5) + zakat (0.5)
    assert Decimal(by_hh["MSJ-0003"]["allocated_weight_kg"]) == Decimal("2.00")  # 7 members (2.0)


@pytest.mark.django_db
def test_qurbani_lock_and_idempotent_qr_claim(seeded, sample_households):
    admin_c = auth_client(seeded["admin"])
    clerk_c = auth_client(seeded["clerk"])

    camp = admin_c.post(
        "/api/qurbani/campaigns/",
        {"name": "Qurbani 2026", "year": 2026, "total_meat_stock_kg": "20.00"},
        format="json",
    ).data
    admin_c.post(
        "/api/qurbani/donors/",
        {
            "campaign": camp["id"],
            "tag_number": "COW-01",
            "donor_name": "Haji Karim",
            "animal_type": "COW",
            "share_type": "FULL_ANIMAL",
            "estimated_meat_kg": "120.00",
            "contribution_amount": "180000.00",
        },
        format="json",
    )

    lock = admin_c.post(f"/api/qurbani/campaigns/{camp['id']}/lock/", {}, format="json")
    assert lock.status_code == 200
    assert lock.data["allocations_created"] == 3

    # First QR claim succeeds
    claim1 = clerk_c.post(
        f"/api/qurbani/campaigns/{camp['id']}/claim/",
        {"qr_payload": "MMWS:HH:MSJ-0002"},
        format="json",
    )
    assert claim1.status_code == 200
    assert claim1.data["already_claimed"] is False
    assert Decimal(claim1.data["allocated_weight_kg"]) == Decimal("2.00")

    # Second QR claim returns 409 idempotent already_claimed
    claim2 = clerk_c.post(
        f"/api/qurbani/campaigns/{camp['id']}/claim/",
        {"qr_payload": "MMWS:HH:MSJ-0002"},
        format="json",
    )
    assert claim2.status_code == 409
    assert claim2.data["already_claimed"] is True


@pytest.mark.django_db
def test_jumma_till_dual_signoff_and_denomination_math(seeded):
    c = auth_client(seeded["treasurer"])
    # Reject identical counter & verifier
    bad = c.post(
        "/api/jumma-till/",
        {
            "collection_date": "2026-12-18",
            "note_counts": {"5000": 2},
            "coin_counts": {"10": 5},
            "counter_name": "Mr. Kareem",
            "verifier_name": "mr. kareem",
        },
        format="json",
    )
    assert bad.status_code == 400

    # Valid dual signoff
    ok = c.post(
        "/api/jumma-till/",
        {
            "collection_date": "2026-12-18",
            "note_counts": {"5000": 2, "1000": 5, "500": 4, "100": 10, "50": 2, "20": 5},
            "coin_counts": {"20": 5, "10": 10, "5": 4, "2": 5, "1": 10},
            "counter_name": "Mr. Kareem",
            "verifier_name": "Mr. Saleem",
        },
        format="json",
    )
    assert ok.status_code == 201
    # Notes: 10000+5000+2000+1000+100+100 = 18200; Coins: 100+100+20+10+10 = 240; Total = 18440
    assert Decimal(ok.data["notes_total"]) == Decimal("18200.00")
    assert Decimal(ok.data["coins_total"]) == Decimal("240.00")
    assert Decimal(ok.data["grand_total"]) == Decimal("18440.00")


@pytest.mark.django_db
def test_certificates_pdf_and_reports_exports(seeded, sample_households):
    clerk_c = auth_client(seeded["clerk"])
    admin_c = auth_client(seeded["admin"])

    cert = clerk_c.post(
        "/api/households/certificates/",
        {
            "certificate_type": "NIKAH_CLEARANCE",
            "member": sample_households["hh1_member"].id,
            "purpose": "Nikah solemnization",
        },
        format="json",
    )
    assert cert.status_code == 201
    pdf_resp = clerk_c.get(f"/api/households/certificates/{cert.data['id']}/pdf/")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    # Public QR verify endpoint
    from rest_framework.test import APIClient

    pub = APIClient().get(f"/api/households/certificates/verify/{cert.data['certificate_no']}/")
    assert pub.status_code == 200
    assert pub.data["valid"] is True

    # Excel & PDF exports
    assert clerk_c.get("/api/ops/reports/households.xlsx").status_code == 200
    assert admin_c.get("/api/ops/reports/funds.xlsx").status_code == 200
    assert clerk_c.get("/api/ops/reports/qurbani.xlsx").status_code == 200
    assert clerk_c.get("/api/ops/reports/janaza.xlsx").status_code == 200
    summary_pdf = admin_c.get("/api/ops/reports/summary.pdf")
    assert summary_pdf.status_code == 200
    assert summary_pdf.content.startswith(b"%PDF")
