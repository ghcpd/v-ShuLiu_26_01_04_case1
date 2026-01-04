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
    DeliveryDailyStats,
    DeliveryStatus,
    TriggerType,
    DeliveryLogCreate,
    Channel,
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


@router.post("/send/{reminder_id}", response_model=SendResult, responses={404: {"model": ErrorResponse}})
async def send_single_reminder(reminder_id: int):
    # Use repository lookup and standardized error responses.
    target = reminder_repo.get_reminder(reminder_id)
    if not target:
        # Log the failure (owner unknown -> owner_id=0)
        delivery_log_repo.add_log(
            DeliveryLogCreate(
                reminder_id=reminder_id,
                owner_id=0,
                channel=Channel.email,
                trigger=TriggerType.single,
                status=DeliveryStatus.failure,
                detail="Reminder not found",
            )
        )
        raise HTTPException(status_code=404, detail="Reminder not found")

    result = services.schedule_reminder_send(target)
    return result


@router.post("/send/immediate/{owner_id}", response_model=list[SendResult], responses={404: {"model": ErrorResponse}})
async def send_immediate_for_user(owner_id: int):
    # This endpoint uses the shared service and a proper response model.
    reminders = reminder_repo.list_reminders_for_user(owner_id)
    if not reminders:
        # Create a failure log so clients can see attempts that found no reminders.
        delivery_log_repo.add_log(
            DeliveryLogCreate(
                reminder_id=0,
                owner_id=owner_id,
                channel=Channel.email,
                trigger=TriggerType.batch,
                status=DeliveryStatus.failure,
                detail="No reminders for user",
            )
        )
        raise HTTPException(status_code=404, detail="No reminders for user")
    return services.send_reminders_immediately(reminders)


# --- History & stats endpoints ---
@router.get("/history/user/{owner_id}", response_model=DeliveryLogList)
async def get_history_for_user(
    owner_id: int,
    channel: Optional[Channel] = Query(None),
    status: Optional[DeliveryStatus] = Query(None),
    since: Optional[datetime] = Query(None),
    until: Optional[datetime] = Query(None),
):
    items = delivery_log_repo.list_logs(
        owner_id=owner_id, status=status, since=since, until=until
    )
    # optional channel filter (use enum equality)
    if channel:
        items = [i for i in items if i.channel == channel]
    return DeliveryLogList(items=items)


@router.get("/history/reminder/{reminder_id}", response_model=DeliveryLogList)
async def get_history_for_reminder(reminder_id: int):
    items = delivery_log_repo.list_logs(reminder_id=reminder_id)
    return DeliveryLogList(items=items)


@router.get("/stats/daily", response_model=DeliveryDailyStats)
async def get_daily_stats(window_days: int = Query(7, ge=1, le=90)):
    rows = delivery_log_repo.stats_daily(window_days=window_days)
    return DeliveryDailyStats(window_days=window_days, items=rows)
