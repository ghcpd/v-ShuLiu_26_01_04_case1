from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional
from threading import Lock

from app.models import (
    User,
    UserCreate,
    Reminder,
    ReminderCreate,
    ReminderFrequency,
    DeliveryLog,
    DeliveryLogFilter,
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


class InMemoryDeliveryLogRepository:
    """Thread-safe in-memory delivery log repository."""

    def __init__(self) -> None:
        self._logs: Dict[int, DeliveryLog] = {}
        self._next_id = 1
        self._lock = Lock()

    def create_log(
        self,
        reminder_id: int,
        owner_id: int,
        channel: Channel,
        trigger_type: TriggerType,
        status: DeliveryStatus,
        detail: str,
    ) -> DeliveryLog:
        """Create and store a new delivery log entry. Thread-safe."""
        with self._lock:
            log = DeliveryLog(
                id=self._next_id,
                reminder_id=reminder_id,
                owner_id=owner_id,
                channel=channel,
                trigger_type=trigger_type,
                status=status,
                detail=detail,
                created_at=datetime.utcnow(),
            )
            self._logs[self._next_id] = log
            self._next_id += 1
            return log

    def list_logs(self, filter: Optional[DeliveryLogFilter] = None) -> List[DeliveryLog]:
        """List logs with optional filtering."""
        with self._lock:
            logs = list(self._logs.values())

        if not filter:
            return logs

        # Apply filters
        if filter.owner_id is not None:
            logs = [l for l in logs if l.owner_id == filter.owner_id]
        if filter.reminder_id is not None:
            logs = [l for l in logs if l.reminder_id == filter.reminder_id]
        if filter.channel is not None:
            logs = [l for l in logs if l.channel == filter.channel]
        if filter.status is not None:
            logs = [l for l in logs if l.status == filter.status]
        if filter.since is not None:
            logs = [l for l in logs if l.created_at >= filter.since]
        if filter.until is not None:
            logs = [l for l in logs if l.created_at <= filter.until]

        return logs

    def get_logs_by_owner(self, owner_id: int) -> List[DeliveryLog]:
        """Get all logs for a specific owner."""
        with self._lock:
            return [l for l in self._logs.values() if l.owner_id == owner_id]

    def get_logs_by_reminder(self, reminder_id: int) -> List[DeliveryLog]:
        """Get all logs for a specific reminder."""
        with self._lock:
            return [l for l in self._logs.values() if l.reminder_id == reminder_id]

    def clear(self) -> None:
        """Clear all logs. Useful for testing."""
        with self._lock:
            self._logs.clear()
            self._next_id = 1


# TODO: add a proper abstraction/interface if/when we introduce a real database


user_repo = InMemoryUserRepository()
reminder_repo = InMemoryReminderRepository()
delivery_log_repo = InMemoryDeliveryLogRepository()
