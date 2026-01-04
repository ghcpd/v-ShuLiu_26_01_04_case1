from typing import List, Optional

from datetime import datetime
from fastapi import APIRouter, HTTPException, Query

from app.models import (
    Reminder,
    ReminderCreate,
    ReminderList,
    SendResult,
    ErrorResponse,
    DeliveryLog,
    DeliveryLogList,
    DailyStat,
    DeliveryStatus,
    DeliveryTrigger,
    Channel,
)
from app.repositories import reminder_repo, user_repo, delivery_log_repo
from app import services


router = APIRouter()


@router.post("/", response_model=Reminder, responses={400: {"model": ErrorResponse}})
async def create_reminder(payload: ReminderCreate):
    user = user_repo.get_user(payload.owner_id)
    if not user:
        raise HTTPException(status_code=400, detail="Owner user does not exist")
    reminder = reminder_repo.create_reminder(payload)
    return reminder


@router.get("/user/{owner_id}", response_model=ReminderList)
async def list_reminders_for_user(owner_id: int):
    reminders = reminder_repo.list_reminders_for_user(owner_id)
    return ReminderList(items=reminders)


@router.post("/send/{reminder_id}")
async def send_single_reminder(reminder_id: int):
    # Keep the original external behavior but ensure a delivery log is recorded
    target = reminder_repo.get_reminder(reminder_id)
    if not target:
        # record a failure log for the missing reminder (owner unknown -> 0)
        delivery_log_repo.add_log(
            reminder_id=reminder_id,
            owner_id=0,
            channel=Channel.email,
            trigger=DeliveryTrigger.single,
            status=DeliveryStatus.failure,
            detail="Reminder not found",
            created_at=datetime.utcnow(),
        )
        return {"detail": "Reminder not found"}

    result = services.schedule_reminder_send(target)
    return {"reminder_id": result.reminder_id, "status": "scheduled", "detail": result.detail}


@router.post("/send/immediate/{owner_id}", response_model=list[SendResult])
async def send_immediate_for_user(owner_id: int):
    reminders = reminder_repo.list_reminders_for_user(owner_id)
    if not reminders:
        # record a failure log for the attempted immediate send
        delivery_log_repo.add_log(
            reminder_id=0,
            owner_id=owner_id,
            channel=Channel.email,
            trigger=DeliveryTrigger.batch,
            status=DeliveryStatus.failure,
            detail="No reminders for user",
            created_at=datetime.utcnow(),
        )
        raise HTTPException(status_code=404, detail="No reminders for user")
    return services.send_reminders_immediately(reminders)


# --- History & stats endpoints ---


@router.get(
    "/history/user/{owner_id}",
    response_model=DeliveryLogList,
    responses={400: {"model": ErrorResponse}},
)
async def get_delivery_history_for_user(
    owner_id: int,
    channel: Optional[Channel] = Query(None),
    status: Optional[DeliveryStatus] = Query(None),
    since: Optional[datetime] = Query(None),
    until: Optional[datetime] = Query(None),
):
    logs = delivery_log_repo.list_logs(
        owner_id=owner_id, status=status, channel=channel, since=since, until=until
    )
    return DeliveryLogList(items=logs)


@router.get("/history/reminder/{reminder_id}", response_model=DeliveryLogList)
async def get_delivery_history_for_reminder(reminder_id: int):
    logs = delivery_log_repo.list_logs(reminder_id=reminder_id)
    return DeliveryLogList(items=logs)


@router.get("/stats/daily", response_model=List[DailyStat])
async def get_daily_stats(days: int = Query(7, ge=1, le=30)):
    raw = delivery_log_repo.stats_daily(days=days)
    return [DailyStat(**r) for r in raw]
