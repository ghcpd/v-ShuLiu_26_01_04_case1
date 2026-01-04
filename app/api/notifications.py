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
    DailyStatsResponse,
    Channel,
    DeliveryStatus,
    TriggerType,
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
    reminder = reminder_repo.get_reminder(reminder_id)
    if not reminder:
        # Log failure
        delivery_log_repo.create_log(
            reminder_id=reminder_id,
            owner_id=0,  # Unknown owner
            channel=Channel.email,  # Default
            trigger_type=TriggerType.single,
            status=DeliveryStatus.failure,
            detail="Reminder not found",
        )
        # Here we again return a plain dict instead of ErrorResponse.
        return {"detail": "Reminder not found"}

    result = services.schedule_reminder_send(reminder)
    return {"reminder_id": result.reminder_id, "status": "scheduled", "detail": result.detail}


@router.post("/send/immediate/{owner_id}", response_model=list[SendResult])
async def send_immediate_for_user(owner_id: int):
    # This endpoint uses the shared service and a proper response model.
    reminders = reminder_repo.list_reminders_for_user(owner_id)
    if not reminders:
        # Another inconsistency: different status code and error shape.
        raise HTTPException(status_code=404, detail="No reminders for user")
    return services.send_reminders_immediately(reminders)


@router.get("/history/user/{owner_id}", response_model=DeliveryLogList, responses={400: {"model": ErrorResponse}})
async def get_delivery_history_for_user(
    owner_id: int,
    channel: Optional[Channel] = Query(None),
    status: Optional[DeliveryStatus] = Query(None),
    since: Optional[datetime] = Query(None),
    until: Optional[datetime] = Query(None),
):
    user = user_repo.get_user(owner_id)
    if not user:
        raise HTTPException(status_code=400, detail="User does not exist")
    logs = delivery_log_repo.get_logs_for_user(owner_id, channel, status, since, until)
    return DeliveryLogList(items=logs)


@router.get("/history/reminder/{reminder_id}", response_model=DeliveryLogList, responses={404: {"model": ErrorResponse}})
async def get_delivery_history_for_reminder(reminder_id: int):
    reminder = reminder_repo.get_reminder(reminder_id)
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    logs = delivery_log_repo.get_logs_for_reminder(reminder_id)
    return DeliveryLogList(items=logs)


@router.get("/stats/daily", response_model=DailyStatsResponse)
async def get_daily_stats(days: int = Query(7, ge=1, le=30)):
    stats = delivery_log_repo.get_daily_stats(days)
    return DailyStatsResponse(stats=stats)
