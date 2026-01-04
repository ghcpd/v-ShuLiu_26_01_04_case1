from datetime import datetime
from typing import List, Optional

from app.models import Reminder, SendResult, TriggerType, DeliveryStatus
from app.repositories import delivery_log_repo


# NOTE: This is intentionally simplistic and partially duplicated in
# `notifications` routes to reflect organic growth.


def schedule_reminder_send(
    reminder: Reminder, trigger_type: Optional[TriggerType] = None
) -> SendResult:
    """
    Schedule a reminder and log the delivery attempt.
    
    Args:
        reminder: The reminder to schedule
        trigger_type: Type of trigger (defaults to single_send)
    
    Returns:
        SendResult with status and details
    """
    if trigger_type is None:
        trigger_type = TriggerType.single_send
    
    now = datetime.utcnow()
    detail = f"Scheduled at {now.isoformat()}"
    success = True
    
    # Log the delivery attempt
    delivery_log_repo.create_log(
        reminder_id=reminder.id,
        owner_id=reminder.owner_id,
        channel=reminder.channel,
        trigger_type=trigger_type,
        status=DeliveryStatus.success if success else DeliveryStatus.failure,
        detail=detail,
    )
    
    return SendResult(reminder_id=reminder.id, success=success, detail=detail)


def send_reminders_immediately(
    reminders: List[Reminder], owner_id: Optional[int] = None
) -> List[SendResult]:
    """
    Send reminders immediately and log each delivery.
    
    Args:
        reminders: List of reminders to send
        owner_id: Owner ID for logging (will use reminder's owner_id if not provided)
    
    Returns:
        List of SendResult objects
    """
    results: List[SendResult] = []
    for r in reminders:
        success = True
        detail = "Sent synchronously (fake)"
        
        # Log the delivery
        delivery_log_repo.create_log(
            reminder_id=r.id,
            owner_id=r.owner_id,
            channel=r.channel,
            trigger_type=TriggerType.batch_send,
            status=DeliveryStatus.success if success else DeliveryStatus.failure,
            detail=detail,
        )
        
        results.append(SendResult(reminder_id=r.id, success=success, detail=detail))
    
    return results


def log_delivery_failure(
    reminder_id: int, owner_id: int, channel, detail: str
) -> None:
    """Log a failed delivery attempt."""
    delivery_log_repo.create_log(
        reminder_id=reminder_id,
        owner_id=owner_id,
        channel=channel,
        trigger_type=TriggerType.single_send,
        status=DeliveryStatus.failure,
        detail=detail,
    )
