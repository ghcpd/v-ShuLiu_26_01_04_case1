from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from app.models import User, UserCreate, Reminder, ReminderCreate, ReminderFrequency, DeliveryLog, DeliveryStatus, TriggerType, Channel, DailyStats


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


class DeliveryLogRepository:
    def create_log(self, reminder_id: int, owner_id: int, channel: Channel, trigger_type: TriggerType, status: DeliveryStatus, detail: str) -> DeliveryLog:
        raise NotImplementedError

    def get_logs_for_user(self, owner_id: int, channel: Optional[Channel] = None, status: Optional[DeliveryStatus] = None, since: Optional[datetime] = None, until: Optional[datetime] = None) -> List[DeliveryLog]:
        raise NotImplementedError

    def get_logs_for_reminder(self, reminder_id: int) -> List[DeliveryLog]:
        raise NotImplementedError

    def get_daily_stats(self, days: int = 7) -> List[dict]:
        raise NotImplementedError


class InMemoryDeliveryLogRepository(DeliveryLogRepository):
    def __init__(self) -> None:
        self._logs: Dict[int, DeliveryLog] = {}
        self._next_id = 1

    def create_log(self, reminder_id: int, owner_id: int, channel: Channel, trigger_type: TriggerType, status: DeliveryStatus, detail: str) -> DeliveryLog:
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

    def get_logs_for_user(self, owner_id: int, channel: Optional[Channel] = None, status: Optional[DeliveryStatus] = None, since: Optional[datetime] = None, until: Optional[datetime] = None) -> List[DeliveryLog]:
        logs = [log for log in self._logs.values() if log.owner_id == owner_id]
        if channel:
            logs = [log for log in logs if log.channel == channel]
        if status:
            logs = [log for log in logs if log.status == status]
        if since:
            logs = [log for log in logs if log.created_at >= since]
        if until:
            logs = [log for log in logs if log.created_at <= until]
        return sorted(logs, key=lambda x: x.created_at, reverse=True)

    def get_logs_for_reminder(self, reminder_id: int) -> List[DeliveryLog]:
        return sorted([log for log in self._logs.values() if log.reminder_id == reminder_id], key=lambda x: x.created_at, reverse=True)

    def get_daily_stats(self, days: int = 7) -> List[DailyStats]:
        from collections import defaultdict
        from datetime import timedelta

        now = datetime.utcnow()
        start_date = now - timedelta(days=days)
        stats = defaultdict(lambda: {"total": 0, "successes": 0, "failures": 0})

        for log in self._logs.values():
            if log.created_at >= start_date:
                date_str = log.created_at.date().isoformat()
                stats[date_str]["total"] += 1
                if log.status == DeliveryStatus.success:
                    stats[date_str]["successes"] += 1
                else:
                    stats[date_str]["failures"] += 1

        # Fill in missing dates with zeros
        result = []
        for i in range(days):
            date = (now - timedelta(days=i)).date().isoformat()
            day_stats = stats[date]
            result.append(DailyStats(date=date, total=day_stats["total"], successes=day_stats["successes"], failures=day_stats["failures"]))
        return result[::-1]  # Reverse to chronological order


# TODO: add a proper abstraction/interface if/when we introduce a real database


user_repo = InMemoryUserRepository()
reminder_repo = InMemoryReminderRepository()
delivery_log_repo = InMemoryDeliveryLogRepository()
