from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, List, Optional
import threading

from app.models import (
    User,
    UserCreate,
    Reminder,
    ReminderCreate,
    ReminderFrequency,
    DeliveryLog,
    DeliveryStatus,
    TriggerType,
    Channel,
)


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
        self._lock = threading.Lock()

    def create_reminder(self, data: ReminderCreate) -> Reminder:
        with self._lock:
            # tolerate partial/legacy payloads in tests by coercing defaults
            channel = data.channel or Channel.email
            frequency = data.frequency or ReminderFrequency.once
            reminder = Reminder(
                id=self._next_id,
                owner_id=data.owner_id,
                title=data.title,
                message=data.message,
                channel=channel,
                time_of_day=data.time_of_day,
                frequency=frequency,
                created_at=datetime.utcnow(),
            )
            self._reminders[self._next_id] = reminder
            self._next_id += 1
            return reminder

    def list_reminders_for_user(self, owner_id: int) -> List[Reminder]:
        return [r for r in self._reminders.values() if r.owner_id == owner_id]

    def get_reminder(self, reminder_id: int) -> Optional[Reminder]:
        return self._reminders.get(reminder_id)


class InMemoryDeliveryLogRepository:
    """Thread-safe in-memory delivery log repository.

    Supports basic filtering and daily stats aggregation. The API is intentionally
    similar to what a small DB-backed repository would provide so callers remain
    agnostic to underlying storage.
    """

    def __init__(self) -> None:
        self._logs: Dict[int, DeliveryLog] = {}
        self._next_id = 1
        self._lock = threading.Lock()

    def create_log(
        self,
        reminder_id: Optional[int],
        owner_id: Optional[int],
        channel: Optional[Channel],
        trigger: TriggerType,
        status: DeliveryStatus,
        detail: str,
        created_at: Optional[datetime] = None,
    ) -> DeliveryLog:
        if created_at is None:
            created_at = datetime.utcnow()
        with self._lock:
            log = DeliveryLog(
                id=self._next_id,
                reminder_id=reminder_id,
                owner_id=owner_id,
                channel=channel,
                trigger=trigger,
                status=status,
                detail=detail,
                created_at=created_at,
            )
            self._logs[self._next_id] = log
            self._next_id += 1
            return log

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
            results = [l for l in results if l.owner_id == owner_id]
        if reminder_id is not None:
            results = [l for l in results if l.reminder_id == reminder_id]
        if status is not None:
            results = [l for l in results if l.status == status]
        if channel is not None:
            results = [l for l in results if l.channel == channel]
        if since is not None:
            results = [l for l in results if l.created_at >= since]
        if until is not None:
            results = [l for l in results if l.created_at <= until]
        # Sort by creation ascending to make behavior deterministic
        results.sort(key=lambda l: l.created_at)
        return results

    def daily_stats(self, days: int = 7) -> List[dict]:
        """Return simple per-day totals for the recent window (including today).

        Returns a list of dicts: {date: date, total: int, successes: int, failures: int}
        """
        end = datetime.utcnow().date()
        start = end - timedelta(days=days - 1)
        # initialize counters
        stats = {start + timedelta(days=i): {"total": 0, "successes": 0, "failures": 0} for i in range(days)}
        for l in self._logs.values():
            d = l.created_at.date()
            if d < start or d > end:
                continue
            data = stats[d]
            data["total"] += 1
            if l.status == DeliveryStatus.success:
                data["successes"] += 1
            else:
                data["failures"] += 1
        # return a deterministic list sorted by date ascending
        return [{"date": d, **stats[d]} for d in sorted(stats.keys())]


# TODO: add a proper abstraction/interface if/when we introduce a real database


user_repo = InMemoryUserRepository()
reminder_repo = InMemoryReminderRepository()
delivery_log_repo = InMemoryDeliveryLogRepository()
