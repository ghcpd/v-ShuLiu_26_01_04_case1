from datetime import datetime
from typing import List

from app.models import (
    Reminder,
    SendResult,
    DeliveryLogCreate,
    DeliveryStatus,
    TriggerType,
)
from app.repositories import delivery_log_repo


# NOTE: This is intentionally simplistic and partially duplicated in
# `notifications` routes to reflect organic growth.


def schedule_reminder_send(reminder: Reminder) -> SendResult:
    # Pretend to schedule a reminder. In reality we just return success.
    # Also record a delivery log entry for observability.
    now = datetime.utcnow()
    try:
        result = SendResult(reminder_id=reminder.id, success=True, detail=f"Scheduled at {now.isoformat()}")
        delivery_log_repo.add_log(
            DeliveryLogCreate(
                reminder_id=reminder.id,
                owner_id=reminder.owner_id,
                channel=reminder.channel,
                trigger=TriggerType.single,
                status=DeliveryStatus.success,
                detail=result.detail,
                created_at=now,
            )
        )
        return result
    except Exception as exc:  # pragma: no cover - defensive
        detail = f"Internal error scheduling: {exc}"
        delivery_log_repo.add_log(
            DeliveryLogCreate(
                reminder_id=reminder.id,
                owner_id=reminder.owner_id,
                channel=reminder.channel,
                trigger=TriggerType.single,
                status=DeliveryStatus.failure,
                detail=detail,
                created_at=datetime.utcnow(),
            )
        )
        return SendResult(reminder_id=reminder.id, success=False, detail=detail)


def send_reminders_immediately(reminders: List[Reminder]) -> List[SendResult]:
    # In a real system, this might fan out to external providers.
    results: List[SendResult] = []
    for r in reminders:
        try:
            res = SendResult(reminder_id=r.id, success=True, detail="Sent synchronously (fake)")
            results.append(res)
            delivery_log_repo.add_log(
                DeliveryLogCreate(
                    reminder_id=r.id,
                    owner_id=r.owner_id,
                    channel=r.channel,
                    trigger=TriggerType.batch,
                    status=DeliveryStatus.success,
                    detail=res.detail,
                    created_at=datetime.utcnow(),
                )
            )
        except Exception as exc:  # pragma: no cover - defensive
            detail = f"Send error: {exc}"
            results.append(SendResult(reminder_id=r.id, success=False, detail=detail))
            delivery_log_repo.add_log(
                DeliveryLogCreate(
                    reminder_id=r.id,
                    owner_id=r.owner_id,
                    channel=r.channel,
                    trigger=TriggerType.batch,
                    status=DeliveryStatus.failure,
                    detail=detail,
                    created_at=datetime.utcnow(),
                )
            )
    return results
