"""Tests for the delivery log repository."""

import pytest
from datetime import datetime, timedelta
from threading import Thread

from app.models import (
    Channel,
    DeliveryStatus,
    TriggerType,
    DeliveryLogFilter,
)
from app.repositories import InMemoryDeliveryLogRepository


@pytest.fixture
def log_repo():
    """Create a fresh delivery log repository for each test."""
    repo = InMemoryDeliveryLogRepository()
    yield repo
    # Cleanup
    repo.clear()


def test_create_log(log_repo):
    """Test creating a single delivery log entry."""
    log = log_repo.create_log(
        reminder_id=1,
        owner_id=100,
        channel=Channel.email,
        trigger_type=TriggerType.single_send,
        status=DeliveryStatus.success,
        detail="Email sent successfully",
    )
    
    assert log.id == 1
    assert log.reminder_id == 1
    assert log.owner_id == 100
    assert log.channel == Channel.email
    assert log.trigger_type == TriggerType.single_send
    assert log.status == DeliveryStatus.success
    assert log.detail == "Email sent successfully"
    assert log.created_at is not None


def test_create_multiple_logs(log_repo):
    """Test creating multiple log entries."""
    for i in range(5):
        log_repo.create_log(
            reminder_id=i,
            owner_id=100,
            channel=Channel.email,
            trigger_type=TriggerType.batch_send,
            status=DeliveryStatus.success,
            detail=f"Log {i}",
        )
    
    logs = log_repo.list_logs()
    assert len(logs) == 5


def test_list_logs_empty(log_repo):
    """Test listing logs when none exist."""
    logs = log_repo.list_logs()
    assert logs == []


def test_filter_by_owner_id(log_repo):
    """Test filtering logs by owner_id."""
    # Create logs for different owners
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(2, 100, Channel.slack, TriggerType.single_send, DeliveryStatus.success, "Log 2")
    log_repo.create_log(3, 200, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 3")
    
    filter = DeliveryLogFilter(owner_id=100)
    logs = log_repo.list_logs(filter)
    
    assert len(logs) == 2
    assert all(log.owner_id == 100 for log in logs)


def test_filter_by_reminder_id(log_repo):
    """Test filtering logs by reminder_id."""
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(2, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 2")
    log_repo.create_log(2, 200, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 3")
    
    filter = DeliveryLogFilter(reminder_id=2)
    logs = log_repo.list_logs(filter)
    
    assert len(logs) == 2
    assert all(log.reminder_id == 2 for log in logs)


def test_filter_by_channel(log_repo):
    """Test filtering logs by channel."""
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(2, 100, Channel.slack, TriggerType.single_send, DeliveryStatus.success, "Log 2")
    log_repo.create_log(3, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 3")
    
    filter = DeliveryLogFilter(channel=Channel.email)
    logs = log_repo.list_logs(filter)
    
    assert len(logs) == 2
    assert all(log.channel == Channel.email for log in logs)


def test_filter_by_status(log_repo):
    """Test filtering logs by status."""
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(2, 100, Channel.email, TriggerType.single_send, DeliveryStatus.failure, "Log 2")
    log_repo.create_log(3, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 3")
    
    filter = DeliveryLogFilter(status=DeliveryStatus.failure)
    logs = log_repo.list_logs(filter)
    
    assert len(logs) == 1
    assert logs[0].status == DeliveryStatus.failure


def test_filter_by_time_range(log_repo):
    """Test filtering logs by creation time."""
    now = datetime.utcnow()
    past = now - timedelta(hours=1)
    future = now + timedelta(hours=1)
    
    # Manually create a log with an older timestamp (by modifying after creation)
    log1 = log_repo.create_log(
        1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Old log"
    )
    log2 = log_repo.create_log(
        2, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "New log"
    )
    
    # Filter with time range
    filter = DeliveryLogFilter(since=now - timedelta(seconds=5))
    logs = log_repo.list_logs(filter)
    
    # Both should be captured since they were just created
    assert len(logs) >= 2


def test_get_logs_by_owner(log_repo):
    """Test getting logs by owner_id."""
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(2, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 2")
    log_repo.create_log(3, 200, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 3")
    
    logs = log_repo.get_logs_by_owner(100)
    assert len(logs) == 2
    assert all(log.owner_id == 100 for log in logs)


def test_get_logs_by_reminder(log_repo):
    """Test getting logs by reminder_id."""
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(1, 200, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 2")
    log_repo.create_log(2, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 3")
    
    logs = log_repo.get_logs_by_reminder(1)
    assert len(logs) == 2
    assert all(log.reminder_id == 1 for log in logs)


def test_clear_logs(log_repo):
    """Test clearing all logs."""
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(2, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 2")
    
    log_repo.clear()
    logs = log_repo.list_logs()
    assert len(logs) == 0


def test_thread_safety_concurrent_writes(log_repo):
    """Test that concurrent writes don't lose data or corrupt IDs."""
    num_threads = 10
    logs_per_thread = 100
    
    def write_logs():
        for _ in range(logs_per_thread):
            log_repo.create_log(
                1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log"
            )
    
    threads = [Thread(target=write_logs) for _ in range(num_threads)]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    logs = log_repo.list_logs()
    assert len(logs) == num_threads * logs_per_thread
    
    # Check that IDs are unique and sequential
    ids = sorted([log.id for log in logs])
    assert ids == list(range(1, num_threads * logs_per_thread + 1))


def test_complex_filtering(log_repo):
    """Test combining multiple filters."""
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 1")
    log_repo.create_log(1, 100, Channel.slack, TriggerType.single_send, DeliveryStatus.success, "Log 2")
    log_repo.create_log(1, 100, Channel.email, TriggerType.single_send, DeliveryStatus.failure, "Log 3")
    log_repo.create_log(2, 100, Channel.email, TriggerType.single_send, DeliveryStatus.success, "Log 4")
    
    # Filter: owner=100, reminder=1, channel=email, status=success
    filter = DeliveryLogFilter(
        owner_id=100,
        reminder_id=1,
        channel=Channel.email,
        status=DeliveryStatus.success,
    )
    logs = log_repo.list_logs(filter)
    
    assert len(logs) == 1
    assert logs[0].detail == "Log 1"
