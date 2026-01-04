from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from app.models import User, UserCreate, Reminder, ReminderCreate, ReminderFrequency


# NOTE: This is a very naive in-memory store. Some other parts of the codebase
# assume a relational database exists, but that integration is not finished yet.


class InMemoryUserRepository:
    def __init__(self) -> None:
        self._users: Dict[int, User] = {}
        self._next_id = 1

    def create_user(self, data: UserCreate) -> User:
        user = User(id=self._next_id, email=data.email, name=data.name)
        self._users[self._next_id] = user
        self._next_id += 1
        return user

    def list_users(self) -> List[User]:
        return list(self._users.values())

    def get_user(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)


class InMemoryReminderRepository:
    def __init__(self) -> None:
        self._reminders: Dict[int, Reminder] = {}
        self._next_id = 1

    def create_reminder(self, data: ReminderCreate) -> Reminder:
        reminder = Reminder(
            id=self._next_id,
            owner_id=data.owner_id,
            title=data.title,
            message=data.message,
            channel=data.channel,
            time_of_day=data.time_of_day,
            frequency=data.frequency,
            created_at=datetime.utcnow(),
        )
        self._reminders[self._next_id] = reminder
        self._next_id += 1
        return reminder

    def list_reminders_for_user(self, owner_id: int) -> List[Reminder]:
        return [r for r in self._reminders.values() if r.owner_id == owner_id]

    def get_reminder(self, reminder_id: int) -> Optional[Reminder]:
        return self._reminders.get(reminder_id)


# Delivery log repository (in-memory, thread-safe)
import threading
from app.models import DeliveryLog, DeliveryStatus, DeliveryTrigger, Channel


class InMemoryDeliveryLogRepository:
    def __init__(self) -> None:
        self._logs: Dict[int, DeliveryLog] = {}
        self._next_id = 1
        self._lock = threading.Lock()

    def add_log(
        self,
        *,
        reminder_id: int,
        owner_id: int,
        channel: Channel,
        trigger: DeliveryTrigger,
        status: DeliveryStatus,
        detail: str,
        created_at: Optional[datetime] = None,
    ) -> DeliveryLog:
        with self._lock:
            cid = self._next_id
            self._next_id += 1
            entry = DeliveryLog(
                id=cid,
                reminder_id=reminder_id,
                owner_id=owner_id,
                channel=channel,
                trigger=trigger,
                status=status,
                detail=detail,
                created_at=(created_at or datetime.utcnow()),
            )
            self._logs[cid] = entry
            return entry

    def list_logs(
        self,
        owner_id: Optional[int] = None,
        reminder_id: Optional[int] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        status: Optional[DeliveryStatus] = None,
        channel: Optional[Channel] = None,
    ) -> List[DeliveryLog]:
        results = list(self._logs.values())
        if owner_id is not None:
            results = [r for r in results if r.owner_id == owner_id]
        if reminder_id is not None:
            results = [r for r in results if r.reminder_id == reminder_id]
        if status is not None:
            results = [r for r in results if r.status == status]
        if channel is not None:
            results = [r for r in results if r.channel == channel]
        if since is not None:
            results = [r for r in results if r.created_at >= since]
        if until is not None:
            results = [r for r in results if r.created_at <= until]
        # return newest first
        return sorted(results, key=lambda x: x.created_at, reverse=True)

    def stats_daily(self, days: int = 7) -> List[dict]:
        # produce stats for the last `days` days (including today)
        from datetime import timedelta

        end = datetime.utcnow().date()
        start = end - timedelta(days=days - 1)
        buckets = {}
        for i in range(days):
            d = (start + timedelta(days=i)).isoformat()
            buckets[d] = {"total": 0, "success": 0, "failure": 0}

        for log in self._logs.values():
            d = log.created_at.date().isoformat()
            if d < start.isoformat() or d > end.isoformat():
                continue
            buckets[d]["total"] += 1
            if log.status == DeliveryStatus.success:
                buckets[d]["success"] += 1
            else:
                buckets[d]["failure"] += 1

        result = [
            {"date": day, "total": v["total"], "success": v["success"], "failure": v["failure"]}
            for day, v in sorted(buckets.items())
        ]
        return result

    # helper for tests
    def reset(self) -> None:
        with self._lock:
            self._logs.clear()
            self._next_id = 1


# TODO: add a proper abstraction/interface if/when we introduce a real database


user_repo = InMemoryUserRepository()
reminder_repo = InMemoryReminderRepository()
delivery_log_repo = InMemoryDeliveryLogRepository()
