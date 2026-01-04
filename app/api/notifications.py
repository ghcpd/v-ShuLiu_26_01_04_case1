from datetime import datetime, timedelta
from typing import List, Optional
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Query

from app.models import (
    Reminder,
    ReminderCreate,
    ReminderList,
    SendResult,
    ErrorResponse,
    DeliveryLogFilter,
    DeliveryLogList,
    DeliveryStatus,
    Channel,
    DailyStatsResponse,
    DailyStats,
)
from app.repositories import reminder_repo, user_repo, delivery_log_repo
from app import services


router = APIRouter()


@router.post("/", response_model=Reminder, responses={400: {"model": ErrorResponse}})
async def create_reminder(payload: ReminderCreate):
    user = user_repo.get_user(payload.owner_id)
    if not user:
        # Here we follow the structured error pattern.
        raise HTTPException(status_code=400, detail="Owner user does not exist")
    reminder = reminder_repo.create_reminder(payload)
    return reminder


@router.get("/user/{owner_id}", response_model=ReminderList)
async def list_reminders_for_user(owner_id: int):
    reminders = reminder_repo.list_reminders_for_user(owner_id)
    return ReminderList(items=reminders)


@router.post("/send/{reminder_id}")
async def send_single_reminder(reminder_id: int):
    # NOTE: this endpoint intentionally does not use response_model.
    # It also duplicates some logic from services to reflect organic growth.
    reminders: List[Reminder] = reminder_repo.list_reminders_for_user(owner_id=0)
    target = None
    for r in reminders:
        if r.id == reminder_id:
            target = r
            break
    if not target:
        # Log the failure
        services.log_delivery_failure(
            reminder_id=reminder_id,
            owner_id=0,  # Unknown owner
            channel=Channel.email,
            detail="Reminder not found",
        )
        # Here we again return a plain dict instead of ErrorResponse.
        return {"detail": "Reminder not found"}

    result = services.schedule_reminder_send(target)
    return {"reminder_id": result.reminder_id, "status": "scheduled", "detail": result.detail}


@router.post("/send/immediate/{owner_id}", response_model=list[SendResult])
async def send_immediate_for_user(owner_id: int):
    # This endpoint uses the shared service and a proper response model.
    user = user_repo.get_user(owner_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    reminders = reminder_repo.list_reminders_for_user(owner_id)
    if not reminders:
        # Log the failure for this user
        services.log_delivery_failure(
            reminder_id=0,  # No specific reminder
            owner_id=owner_id,
            channel=Channel.email,
            detail="No reminders for user",
        )
        # Another inconsistency: different status code and error shape.
        raise HTTPException(status_code=404, detail="No reminders for user")
    
    return services.send_reminders_immediately(reminders, owner_id)


# History and Stats Endpoints


@router.get(
    "/history/user/{owner_id}",
    response_model=DeliveryLogList,
    responses={404: {"model": ErrorResponse}},
)
async def get_delivery_history_for_user(
    owner_id: int,
    channel: Optional[Channel] = Query(None),
    status: Optional[DeliveryStatus] = Query(None),
    since: Optional[datetime] = Query(None),
    until: Optional[datetime] = Query(None),
) -> DeliveryLogList:
    """Get delivery history for a specific user with optional filtering."""
    user = user_repo.get_user(owner_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    filter = DeliveryLogFilter(
        owner_id=owner_id,
        channel=channel,
        status=status,
        since=since,
        until=until,
    )
    logs = delivery_log_repo.list_logs(filter)
    return DeliveryLogList(items=logs)


@router.get(
    "/history/reminder/{reminder_id}",
    response_model=DeliveryLogList,
    responses={404: {"model": ErrorResponse}},
)
async def get_delivery_history_for_reminder(reminder_id: int):
    """Get delivery history for a specific reminder."""
    logs = delivery_log_repo.get_logs_by_reminder(reminder_id)
    return DeliveryLogList(items=logs)


@router.get("/stats/daily", response_model=DailyStatsResponse)
async def get_daily_stats(days: int = Query(7, ge=1, le=90)):
    """Get daily delivery statistics for the last N days."""
    all_logs = delivery_log_repo.list_logs()
    
    # Group by date
    now = datetime.utcnow()
    cutoff = now - timedelta(days=days)
    
    stats_by_date: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "successes": 0, "failures": 0}
    )
    
    for log in all_logs:
        if log.created_at >= cutoff:
            date_str = log.created_at.strftime("%Y-%m-%d")
            stats_by_date[date_str]["total"] += 1
            if log.status == DeliveryStatus.success:
                stats_by_date[date_str]["successes"] += 1
            else:
                stats_by_date[date_str]["failures"] += 1
    
    # Build response sorted by date
    stats_list = [
        DailyStats(
            date=date_str,
            total=data["total"],
            successes=data["successes"],
            failures=data["failures"],
        )
        for date_str, data in sorted(stats_by_date.items())
    ]
    
    return DailyStatsResponse(stats=stats_list)
