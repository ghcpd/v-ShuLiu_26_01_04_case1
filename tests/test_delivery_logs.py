import pytest
from datetime import datetime, timedelta
from app.models import DeliveryLog, DeliveryStatus, TriggerType, Channel
from app.repositories import InMemoryDeliveryLogRepository


class TestInMemoryDeliveryLogRepository:
    def setup_method(self):
        self.repo = InMemoryDeliveryLogRepository()

    def test_create_log(self):
        log = self.repo.create_log(
            reminder_id=1,
            owner_id=1,
            channel=Channel.email,
            trigger_type=TriggerType.single,
            status=DeliveryStatus.success,
            detail="Test log"
        )
        assert log.id == 1
        assert log.reminder_id == 1
        assert log.owner_id == 1
        assert log.channel == Channel.email
        assert log.trigger_type == TriggerType.single
        assert log.status == DeliveryStatus.success
        assert log.detail == "Test log"
        assert isinstance(log.created_at, datetime)

    def test_get_logs_for_user(self):
        # Create logs
        self.repo.create_log(1, 1, Channel.email, TriggerType.single, DeliveryStatus.success, "Log 1")
        self.repo.create_log(2, 1, Channel.slack, TriggerType.batch, DeliveryStatus.failure, "Log 2")
        self.repo.create_log(3, 2, Channel.email, TriggerType.single, DeliveryStatus.success, "Log 3")

        # Get logs for user 1
        logs = self.repo.get_logs_for_user(1)
        assert len(logs) == 2
        assert logs[0].reminder_id == 2  # Most recent first
        assert logs[1].reminder_id == 1

        # Filter by channel
        logs = self.repo.get_logs_for_user(1, channel=Channel.email)
        assert len(logs) == 1
        assert logs[0].reminder_id == 1

        # Filter by status
        logs = self.repo.get_logs_for_user(1, status=DeliveryStatus.failure)
        assert len(logs) == 1
        assert logs[0].reminder_id == 2

    def test_get_logs_for_reminder(self):
        self.repo.create_log(1, 1, Channel.email, TriggerType.single, DeliveryStatus.success, "Log 1")
        self.repo.create_log(1, 1, Channel.slack, TriggerType.batch, DeliveryStatus.failure, "Log 2")
        self.repo.create_log(2, 1, Channel.email, TriggerType.single, DeliveryStatus.success, "Log 3")

        logs = self.repo.get_logs_for_reminder(1)
        assert len(logs) == 2
        assert logs[0].created_at >= logs[1].created_at

    def test_get_daily_stats_empty(self):
        stats = self.repo.get_daily_stats(3)
        assert len(stats) == 3
        for stat in stats:
            assert stat.total == 0
            assert stat.successes == 0
            assert stat.failures == 0

    def test_get_daily_stats_with_data(self):
        now = datetime.utcnow()
        # Create logs for today and yesterday
        yesterday = now - timedelta(days=1)
        self.repo._logs[1] = DeliveryLog(
            id=1, reminder_id=1, owner_id=1, channel=Channel.email,
            trigger_type=TriggerType.single, status=DeliveryStatus.success,
            detail="Success", created_at=now
        )
        self.repo._logs[2] = DeliveryLog(
            id=2, reminder_id=2, owner_id=1, channel=Channel.email,
            trigger_type=TriggerType.single, status=DeliveryStatus.failure,
            detail="Failure", created_at=now
        )
        self.repo._logs[3] = DeliveryLog(
            id=3, reminder_id=3, owner_id=1, channel=Channel.email,
            trigger_type=TriggerType.single, status=DeliveryStatus.success,
            detail="Yesterday", created_at=yesterday
        )

        stats = self.repo.get_daily_stats(3)
        assert len(stats) == 3
        today_stat = stats[-1]  # Last one should be today
        assert today_stat.date == now.date().isoformat()
        assert today_stat.total == 2
        assert today_stat.successes == 1
        assert today_stat.failures == 1

        yesterday_stat = stats[-2]
        assert yesterday_stat.date == yesterday.date().isoformat()
        assert yesterday_stat.total == 1
        assert yesterday_stat.successes == 1
        assert yesterday_stat.failures == 0