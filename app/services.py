from datetime import datetime
from typing import List

from app.models import Reminder, SendResult, DeliveryStatus, DeliveryTrigger
from app.repositories import delivery_log_repo


# NOTE: This is intentionally simplistic and partially duplicated in
# `notifications` routes to reflect organic growth. Services now also
# create delivery-log entries via the delivery_log_repo.


def schedule_reminder_send(reminder: Reminder) -> SendResult:
    # Pretend to schedule a reminder. In reality we just return success.
    now = datetime.utcnow()
    result = SendResult(reminder_id=reminder.id, success=True, detail=f"Scheduled at {now.isoformat()}")

    # Record delivery log (single-trigger)
    delivery_log_repo.add_log(
        reminder_id=reminder.id,
        owner_id=reminder.owner_id,
        channel=reminder.channel,
        trigger=DeliveryTrigger.single,
        status=DeliveryStatus.success if result.success else DeliveryStatus.failure,
        detail=result.detail,
        created_at=now,
    )

    return result


def send_reminders_immediately(reminders: List[Reminder]) -> List[SendResult]:
    # In a real system, this might fan out to external providers.
    results: List[SendResult] = []
    now = datetime.utcnow()
    for r in reminders:
        res = SendResult(reminder_id=r.id, success=True, detail="Sent synchronously (fake)")
        results.append(res)
        delivery_log_repo.add_log(
            reminder_id=r.id,
            owner_id=r.owner_id,
            channel=r.channel,
            trigger=DeliveryTrigger.batch,
            status=DeliveryStatus.success if res.success else DeliveryStatus.failure,
            detail=res.detail,
            created_at=now,
        )
    return results
