from datetime import datetime
from typing import List

from app.models import Reminder, SendResult, DeliveryStatus, TriggerType, Channel
from app.repositories import delivery_log_repo


# NOTE: This is intentionally simplistic and partially duplicated in
# `notifications` routes to reflect organic growth.


def schedule_reminder_send(reminder: Reminder) -> SendResult:
    # Pretend to schedule a reminder. In reality we just return success.
    # TODO: integrate with a real task queue or scheduler.
    now = datetime.utcnow()
    # This function does not actually check schedule; it's a placeholder.
    result = SendResult(reminder_id=reminder.id, success=True, detail=f"Scheduled at {now.isoformat()}")
    delivery_log_repo.create_log(
        reminder_id=reminder.id,
        owner_id=reminder.owner_id,
        channel=reminder.channel,
        trigger_type=TriggerType.single,
        status=DeliveryStatus.success if result.success else DeliveryStatus.failure,
        detail=result.detail,
    )
    return result


def send_reminders_immediately(reminders: List[Reminder]) -> List[SendResult]:
    # In a real system, this might fan out to external providers.
    results: List[SendResult] = []
    for r in reminders:
        result = SendResult(reminder_id=r.id, success=True, detail="Sent synchronously (fake)")
        results.append(result)
        delivery_log_repo.create_log(
            reminder_id=r.id,
            owner_id=r.owner_id,
            channel=r.channel,
            trigger_type=TriggerType.batch,
            status=DeliveryStatus.success if result.success else DeliveryStatus.failure,
            detail=result.detail,
        )
    return results
