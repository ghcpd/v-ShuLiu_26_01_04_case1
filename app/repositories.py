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


# --- Delivery log repository (in-memory, swappable) ---
from threading import Lock
from collections import defaultdict
from app.models import (
    DeliveryLog,
    DeliveryLogCreate,
    DeliveryStatus,
    TriggerType,
)


class InMemoryDeliveryLogRepository:
    """A very small, fast in-memory delivery log store with basic indexes
    and a Lock to provide safety under concurrent access. Designed to be
    replaced by a DB-backed implementation later.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._next_id = 1
        self._logs: list[DeliveryLog] = []
        self._by_owner: Dict[int, list[DeliveryLog]] = defaultdict(list)
        self._by_reminder: Dict[int, list[DeliveryLog]] = defaultdict(list)

    def add_log(self, data: DeliveryLogCreate) -> DeliveryLog:
        from datetime import datetime

        created_at = data.created_at or datetime.utcnow()
        with self._lock:
            log = DeliveryLog(
                id=self._next_id,
                reminder_id=data.reminder_id,
                owner_id=data.owner_id,
                channel=data.channel,
                trigger=data.trigger,
                status=data.status,
                detail=data.detail,
                created_at=created_at,
            )
            self._next_id += 1
            self._logs.append(log)
            self._by_owner[log.owner_id].append(log)
            self._by_reminder[log.reminder_id].append(log)
        return log

    def list_logs(
        self,
        owner_id: Optional[int] = None,
        reminder_id: Optional[int] = None,
        status: Optional[DeliveryStatus] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
    ) -> List[DeliveryLog]:
        # Narrow search using indexes when possible
        if owner_id is not None:
            candidates = list(self._by_owner.get(owner_id, []))
        elif reminder_id is not None:
            candidates = list(self._by_reminder.get(reminder_id, []))
        else:
            candidates = list(self._logs)

        def keep(l: DeliveryLog) -> bool:
            if reminder_id is not None and l.reminder_id != reminder_id:
                return False
            if status is not None and l.status != status:
                return False
            if since is not None and l.created_at < since:
                return False
            if until is not None and l.created_at > until:
                return False
            return True

        return [l for l in candidates if keep(l)]

    def stats_daily(self, window_days: int = 7) -> List[dict]:
        from datetime import datetime, timedelta

        now = datetime.utcnow()
        start = (now - timedelta(days=window_days - 1)).date()
        # build a map date->counters
        counts: Dict[str, dict] = {}
        for i in range(window_days):
            d = (start + timedelta(days=i)).isoformat()
            counts[d] = {"total": 0, "successes": 0, "failures": 0}

        with self._lock:
            for l in self._logs:
                d = l.created_at.date().isoformat()
                if d in counts:
                    counts[d]["total"] += 1
                    if l.status == DeliveryStatus.success:
                        counts[d]["successes"] += 1
                    else:
                        counts[d]["failures"] += 1

        return [
            {"date": d, **counts[d]} for d in sorted(counts.keys())
        ]

    # Test helper: reset in-memory state
    def clear(self) -> None:
        with self._lock:
            self._next_id = 1
            self._logs.clear()
            self._by_owner.clear()
            self._by_reminder.clear()


# A minimal repository Protocol to make the delivery-log store swappable in
# tests and future DB-backed implementations. Keeps the existing globals
# for simplicity but allows replacement via `set_delivery_log_repo`.
from typing import Protocol, Iterable


class DeliveryLogRepository(Protocol):
    def add_log(self, data) -> object:  # DeliveryLogCreate -> DeliveryLog (runtime-only import)
        ...

    def list_logs(
        self,
        owner_id: int | None = None,
        reminder_id: int | None = None,
        status: object | None = None,
        since: object | None = None,
        until: object | None = None,
    ) -> Iterable[object]:
        ...

    def stats_daily(self, window_days: int = 7) -> list[dict]:
        ...

    def clear(self) -> None:
        ...


# repo instances (default to the in-memory implementations)
user_repo = InMemoryUserRepository()
reminder_repo = InMemoryReminderRepository()
delivery_log_repo: DeliveryLogRepository = InMemoryDeliveryLogRepository()


def set_delivery_log_repo(repo: DeliveryLogRepository) -> None:
    """Replace the global delivery log repository (useful for tests).

    Example:
        old = delivery_log_repo
        set_delivery_log_repo(MyDBRepo())
        ...
        set_delivery_log_repo(old)
    """
    global delivery_log_repo
    delivery_log_repo = repo
