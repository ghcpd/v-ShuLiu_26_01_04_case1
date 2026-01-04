from typing import List, Optional

from datetime import datetime
from fastapi import APIRouter, HTTPException, Query

from app.models import (
    Reminder,
    ReminderCreate,
    ReminderList,
    SendResult,
    ErrorResponse,
    DeliveryLogList,
    DeliveryStatus,
    DailyStats,
    DailyStat,
    Channel,
)
from app import services, repositories
from app.models import TriggerType


router = APIRouter()


@router.post("/", response_model=Reminder, responses={400: {"model": ErrorResponse}})
async def create_reminder(payload: ReminderCreate):
    user = repositories.user_repo.get_user(payload.owner_id)
    if not user:
        # Here we follow the structured error pattern.
        raise HTTPException(status_code=400, detail="Owner user does not exist")
    reminder = repositories.reminder_repo.create_reminder(payload)
    return reminder


@router.get("/user/{owner_id}", response_model=ReminderList)
async def list_reminders_for_user(owner_id: int):
    reminders = reminder_repo.list_reminders_for_user(owner_id)
    return ReminderList(items=reminders)


@router.post("/send/{reminder_id}")
async def send_single_reminder(reminder_id: int):
    # Find reminder by id
    target = repositories.reminder_repo.get_reminder(reminder_id)
    if not target:
        # Log a failure for the missing reminder so callers can observe this.
        repositories.delivery_log_repo.create_log(
            reminder_id=reminder_id,
            owner_id=None,
            channel=None,
            trigger=TriggerType.single,
            status=DeliveryStatus.failure,
            detail="Reminder not found",
        )
        raise HTTPException(status_code=404, detail="Reminder not found")

    result = services.schedule_reminder_send(target)
    return {"reminder_id": result.reminder_id, "status": "scheduled", "detail": result.detail}


@router.post("/send/immediate/{owner_id}", response_model=list[SendResult], responses={404: {"model": ErrorResponse}})
async def send_immediate_for_user(owner_id: int):
    # This endpoint uses the shared service and a proper response model.
    reminders = repositories.reminder_repo.list_reminders_for_user(owner_id)
    if not reminders:
        # Log the failure and return a structured error
        repositories.delivery_log_repo.create_log(
            reminder_id=None,
            owner_id=owner_id,
            channel=None,
            trigger=TriggerType.batch,
            status=DeliveryStatus.failure,
            detail="No reminders for user",
        )
        raise HTTPException(status_code=404, detail="No reminders for user")
    return services.send_reminders_immediately(reminders)


# History endpoints
@router.get("/history/user/{owner_id}", response_model=DeliveryLogList)
async def get_user_history(
    owner_id: int,
    channel: Optional[Channel] = Query(None),
    status: Optional[DeliveryStatus] = Query(None),
    since: Optional[datetime] = Query(None),
    until: Optional[datetime] = Query(None),
):
    logs = repositories.delivery_log_repo.list_logs(
        owner_id=owner_id, channel=channel, status=status, since=since, until=until
    )
    return DeliveryLogList(items=logs)


@router.get("/history/reminder/{reminder_id}", response_model=DeliveryLogList)
async def get_reminder_history(
    reminder_id: int,
    status: Optional[DeliveryStatus] = Query(None),
    since: Optional[datetime] = Query(None),
    until: Optional[datetime] = Query(None),
):
    logs = repositories.delivery_log_repo.list_logs(
        reminder_id=reminder_id, status=status, since=since, until=until
    )
    return DeliveryLogList(items=logs)


@router.get("/stats/daily", response_model=DailyStats)
async def get_daily_stats(days: int = Query(7, ge=1, le=30)):
    raw = repositories.delivery_log_repo.daily_stats(days=days)
    days_list = [DailyStat(date=r["date"], total=r["total"], successes=r["successes"], failures=r["failures"]) for r in raw]
    return DailyStats(days=days_list)
