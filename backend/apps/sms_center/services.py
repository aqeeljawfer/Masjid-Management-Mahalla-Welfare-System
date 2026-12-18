import re
from datetime import timedelta

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.ops.services import log_audit
from apps.ops.utils import colombo_now
from apps.sms_center.models import SmsBatch, SmsOutbox, SmsProvider


def normalize_lk_phone(phone: str) -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if digits.startswith("0") and len(digits) == 10:
        return "94" + digits[1:]
    if len(digits) == 9 and digits.startswith("7"):
        return "94" + digits
    return digits


def _next_batch_no(category: str) -> str:
    stamp = colombo_now().strftime("%Y%m%d")
    prefix = f"SMS-{category[:6].upper()}-{stamp}-"
    seq = SmsBatch.all_objects.filter(batch_no__startswith=prefix).count() + 1
    while SmsBatch.all_objects.filter(batch_no=f"{prefix}{seq:03d}").exists():
        seq += 1
    return f"{prefix}{seq:03d}"


@transaction.atomic
def enqueue_sms(
    *,
    recipient_phone: str,
    message: str,
    recipient_name: str = "",
    language: str = "EN",
    provider: str | None = None,
    batch: SmsBatch | None = None,
    reference_type: str = "",
    reference_id: str = "",
) -> SmsOutbox:
    selected_provider = provider or settings.SMS_DEFAULT_PROVIDER or SmsProvider.NOTIFYLK
    normalized_phone = normalize_lk_phone(recipient_phone)
    row = SmsOutbox.objects.create(
        batch=batch,
        recipient_phone=normalized_phone,
        recipient_name=recipient_name,
        message=message,
        language=language,
        provider=selected_provider,
        status=SmsOutbox.Status.PENDING,
        next_retry_at=timezone.now(),
        reference_type=reference_type,
        reference_id=str(reference_id),
    )
    return row


@transaction.atomic
def enqueue_bulk_sms(
    *,
    title: str,
    category: str,
    recipients: list[dict],
    language: str = "EN",
    provider: str | None = None,
    actor=None,
    reference_type: str = "",
    reference_id: str = "",
) -> SmsBatch:
    selected_provider = provider or settings.SMS_DEFAULT_PROVIDER or SmsProvider.NOTIFYLK
    batch = SmsBatch.objects.create(
        batch_no=_next_batch_no(category),
        title=title,
        category=category,
        language=language,
        provider=selected_provider,
        total_count=len(recipients),
        created_by=actor if (actor and actor.is_authenticated) else None,
    )
    outbox_rows = []
    for item in recipients:
        phone = normalize_lk_phone(item.get("phone", ""))
        if not phone:
            continue
        outbox_rows.append(
            SmsOutbox(
                batch=batch,
                recipient_phone=phone,
                recipient_name=item.get("name", ""),
                message=item["message"],
                language=item.get("language", language),
                provider=selected_provider,
                status=SmsOutbox.Status.PENDING,
                next_retry_at=timezone.now(),
                reference_type=reference_type,
                reference_id=str(reference_id),
            )
        )
    if outbox_rows:
        SmsOutbox.objects.bulk_create(outbox_rows)
    batch.total_count = len(outbox_rows)
    batch.save(update_fields=["total_count", "updated_at"])

    log_audit(
        user=actor,
        action="SMS_BATCH_QUEUED",
        entity_type="SmsBatch",
        entity_id=batch.batch_no,
        new_value={
            "category": category,
            "total_count": batch.total_count,
            "provider": selected_provider,
            "reference_type": reference_type,
            "reference_id": str(reference_id),
        },
    )
    return batch


def _send_via_notifylk(row: SmsOutbox) -> tuple[bool, str]:
    if not settings.NOTIFYLK_USER_ID or not settings.NOTIFYLK_API_KEY:
        return False, "Notify.lk credentials are not configured."
    payload = {
        "user_id": settings.NOTIFYLK_USER_ID,
        "api_key": settings.NOTIFYLK_API_KEY,
        "sender_id": settings.NOTIFYLK_SENDER_ID,
        "to": row.recipient_phone,
        "message": row.message,
    }
    response = requests.post("https://app.notify.lk/api/v1/send", data=payload, timeout=15)
    body = response.text[:500]
    return response.status_code == 200 and '"status":"success"' in body.replace(" ", ""), body


def _send_via_smsgo(row: SmsOutbox) -> tuple[bool, str]:
    if not settings.SMSGO_API_KEY:
        return False, "SMSGo.lk API key is not configured."
    payload = {
        "recipient": row.recipient_phone,
        "sender_id": settings.SMSGO_SENDER_ID,
        "message": row.message,
        "type": "unicode",
    }
    headers = {
        "Authorization": f"Bearer {settings.SMSGO_API_KEY}",
        "Accept": "application/json",
    }
    response = requests.post("https://app.smsgo.lk/api/v3/sms/send", json=payload, headers=headers, timeout=15)
    body = response.text[:500]
    return response.status_code in (200, 201), body


def _refresh_batch_counters(batch: SmsBatch | None) -> None:
    if not batch:
        return
    batch.sent_count = batch.messages.filter(status=SmsOutbox.Status.SENT).count()
    batch.failed_count = batch.messages.filter(status=SmsOutbox.Status.FAILED).count()
    batch.save(update_fields=["sent_count", "failed_count", "updated_at"])


def dispatch_single_sms(row: SmsOutbox) -> SmsOutbox:
    """Attempt to deliver one queued SMS outbox entry with exponential retry backoff."""
    row.attempts += 1
    try:
        if row.provider == SmsProvider.SMSGO:
            ok, detail = _send_via_smsgo(row)
        else:
            ok, detail = _send_via_notifylk(row)
    except requests.RequestException as exc:
        ok, detail = False, f"Network error: {exc}"

    row.gateway_response = detail
    if ok:
        row.status = SmsOutbox.Status.SENT
        row.sent_at = timezone.now()
    elif row.attempts >= row.max_attempts:
        row.status = SmsOutbox.Status.FAILED
    else:
        row.status = SmsOutbox.Status.PENDING
        row.next_retry_at = timezone.now() + timedelta(minutes=5 * row.attempts)

    row.save(update_fields=["attempts", "status", "sent_at", "next_retry_at", "gateway_response", "updated_at"])
    _refresh_batch_counters(row.batch)
    return row


def process_pending_outbox(limit: int = 100) -> dict[str, int]:
    due = list(
        SmsOutbox.objects.alive()
        .filter(status=SmsOutbox.Status.PENDING, next_retry_at__lte=timezone.now())
        .order_by("next_retry_at", "id")[:limit]
    )
    sent = 0
    failed = 0
    retried = 0
    for row in due:
        updated = dispatch_single_sms(row)
        if updated.status == SmsOutbox.Status.SENT:
            sent += 1
        elif updated.status == SmsOutbox.Status.FAILED:
            failed += 1
        else:
            retried += 1
    return {"processed": len(due), "sent": sent, "failed": failed, "queued_retry": retried}
