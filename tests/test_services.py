"""Tests for delivery log integration in services."""

import pytest
from datetime import datetime, time

from app.models import (
    ReminderCreate,
    Channel,
    ReminderFrequency,
    DeliveryStatus,
    TriggerType,
)
from app.repositories import (
    InMemoryUserRepository,
    InMemoryReminderRepository,
    InMemoryDeliveryLogRepository,
)
from app import services


@pytest.fixture
def setup_services():
    """Set up fresh repositories and services for each test."""
    user_repo = InMemoryUserRepository()
    reminder_repo = InMemoryReminderRepository()
    delivery_log_repo = InMemoryDeliveryLogRepository()
    
    # Replace the module-level repos
    services.delivery_log_repo = delivery_log_repo
    
    yield {
        "user_repo": user_repo,
        "reminder_repo": reminder_repo,
        "delivery_log_repo": delivery_log_repo,
    }


def test_schedule_reminder_send_creates_log(setup_services):
    """Test that scheduling a reminder creates a delivery log entry."""
    repos = setup_services
    delivery_log_repo = repos["delivery_log_repo"]
    
    # Create a reminder directly
    reminder_data = ReminderCreate(
        owner_id=100,
        title="Test",
        message="Test message",
        channel=Channel.email,
    )
    reminder = repos["reminder_repo"].create_reminder(reminder_data)
    
    # Schedule the reminder
    result = services.schedule_reminder_send(reminder)
    
    assert result.success is True
    assert result.reminder_id == reminder.id
    
    # Check that a log entry was created
    logs = delivery_log_repo.list_logs()
    assert len(logs) == 1
    
    log = logs[0]
    assert log.reminder_id == reminder.id
    assert log.owner_id == 100
    assert log.status == DeliveryStatus.success
    assert log.channel == Channel.email


def test_schedule_reminder_send_with_trigger_type(setup_services):
    """Test scheduling with specific trigger type."""
    repos = setup_services
    delivery_log_repo = repos["delivery_log_repo"]
    
    reminder_data = ReminderCreate(
        owner_id=100,
        title="Test",
        message="Test message",
        channel=Channel.slack,
    )
    reminder = repos["reminder_repo"].create_reminder(reminder_data)
    
    # Schedule with batch trigger
    services.schedule_reminder_send(reminder, trigger_type=TriggerType.batch_send)
    
    logs = delivery_log_repo.list_logs()
    assert len(logs) == 1
    assert logs[0].trigger_type == TriggerType.batch_send


def test_send_reminders_immediately_creates_logs(setup_services):
    """Test that sending reminders immediately creates log entries for each."""
    repos = setup_services
    delivery_log_repo = repos["delivery_log_repo"]
    reminder_repo = repos["reminder_repo"]
    
    # Create multiple reminders
    reminders = []
    for i in range(3):
        reminder_data = ReminderCreate(
            owner_id=100,
            title=f"Test {i}",
            message=f"Message {i}",
            channel=Channel.email,
        )
        reminder = reminder_repo.create_reminder(reminder_data)
        reminders.append(reminder)
    
    # Send all immediately
    results = services.send_reminders_immediately(reminders)
    
    assert len(results) == 3
    assert all(r.success for r in results)
    
    # Check that logs were created for each
    logs = delivery_log_repo.list_logs()
    assert len(logs) == 3
    assert all(log.status == DeliveryStatus.success for log in logs)
    assert all(log.trigger_type == TriggerType.batch_send for log in logs)


def test_send_reminders_immediately_empty_list(setup_services):
    """Test sending with empty reminder list."""
    repos = setup_services
    delivery_log_repo = repos["delivery_log_repo"]
    
    results = services.send_reminders_immediately([])
    
    assert len(results) == 0
    assert len(delivery_log_repo.list_logs()) == 0


def test_log_delivery_failure(setup_services):
    """Test logging a delivery failure."""
    repos = setup_services
    delivery_log_repo = repos["delivery_log_repo"]
    
    services.log_delivery_failure(
        reminder_id=1,
        owner_id=100,
        channel=Channel.email,
        detail="Failed to send email",
    )
    
    logs = delivery_log_repo.list_logs()
    assert len(logs) == 1
    
    log = logs[0]
    assert log.reminder_id == 1
    assert log.owner_id == 100
    assert log.status == DeliveryStatus.failure
    assert log.detail == "Failed to send email"
    assert log.channel == Channel.email


def test_multiple_sends_different_channels(setup_services):
    """Test sending reminders with different channels."""
    repos = setup_services
    delivery_log_repo = repos["delivery_log_repo"]
    reminder_repo = repos["reminder_repo"]
    
    # Create reminders with different channels
    for channel in [Channel.email, Channel.slack, Channel.sms]:
        reminder_data = ReminderCreate(
            owner_id=100,
            title="Test",
            message="Test message",
            channel=channel,
        )
        reminder = reminder_repo.create_reminder(reminder_data)
        services.schedule_reminder_send(reminder)
    
    logs = delivery_log_repo.list_logs()
    assert len(logs) == 3
    
    channels = {log.channel for log in logs}
    assert channels == {Channel.email, Channel.slack, Channel.sms}


def test_send_reminders_for_different_owners(setup_services):
    """Test that logs correctly attribute reminders to different owners."""
    repos = setup_services
    delivery_log_repo = repos["delivery_log_repo"]
    reminder_repo = repos["reminder_repo"]
    
    # Create reminders for different owners
    for owner_id in [100, 200, 300]:
        for i in range(2):
            reminder_data = ReminderCreate(
                owner_id=owner_id,
                title=f"Test {i}",
                message="Message",
                channel=Channel.email,
            )
            reminder = reminder_repo.create_reminder(reminder_data)
            services.schedule_reminder_send(reminder)
    
    # Verify logs
    logs = delivery_log_repo.list_logs()
    assert len(logs) == 6
    
    # Check that each owner has 2 logs
    for owner_id in [100, 200, 300]:
        owner_logs = [log for log in logs if log.owner_id == owner_id]
        assert len(owner_logs) == 2
