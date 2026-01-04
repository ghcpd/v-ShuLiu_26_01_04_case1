"""Tests for delivery history and stats API endpoints."""

import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient

from app.main import app
from app.repositories import (
    user_repo,
    reminder_repo,
    delivery_log_repo,
)
from app.models import (
    UserCreate,
    ReminderCreate,
    Channel,
    DeliveryStatus,
    TriggerType,
)
from app import services


client = TestClient(app)


@pytest.fixture(autouse=True)
def cleanup():
    """Clean up repositories before and after each test."""
    user_repo._users.clear()
    user_repo._next_id = 1
    reminder_repo._reminders.clear()
    reminder_repo._next_id = 1
    delivery_log_repo.clear()
    yield
    user_repo._users.clear()
    user_repo._next_id = 1
    reminder_repo._reminders.clear()
    reminder_repo._next_id = 1
    delivery_log_repo.clear()


def test_get_delivery_history_for_user(cleanup):
    """Test getting delivery history for a specific user."""
    # Create a user
    user = user_repo.create_user(UserCreate(email="test@example.com", name="Test User"))
    
    # Create a reminder and send it
    reminder_data = ReminderCreate(
        owner_id=user.id,
        title="Test Reminder",
        message="Test message",
        channel=Channel.email,
    )
    reminder = reminder_repo.create_reminder(reminder_data)
    services.schedule_reminder_send(reminder)
    
    # Get history
    response = client.get(f"/notifications/history/user/{user.id}")
    
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert len(data["items"]) == 1
    assert data["items"][0]["owner_id"] == user.id
    assert data["items"][0]["reminder_id"] == reminder.id


def test_get_delivery_history_nonexistent_user(cleanup):
    """Test getting history for a nonexistent user."""
    response = client.get("/notifications/history/user/99999")
    assert response.status_code == 404


def test_get_delivery_history_with_channel_filter(cleanup):
    """Test filtering history by channel."""
    user = user_repo.create_user(UserCreate(email="test@example.com", name="Test User"))
    
    # Create reminders with different channels
    for channel in [Channel.email, Channel.slack, Channel.email]:
        reminder_data = ReminderCreate(
            owner_id=user.id,
            title="Test",
            message="Message",
            channel=channel,
        )
        reminder = reminder_repo.create_reminder(reminder_data)
        services.schedule_reminder_send(reminder)
    
    # Filter by email
    response = client.get(f"/notifications/history/user/{user.id}?channel=email")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    assert all(item["channel"] == "email" for item in data["items"])


def test_get_delivery_history_with_status_filter(cleanup):
    """Test filtering history by status."""
    user = user_repo.create_user(UserCreate(email="test@example.com", name="Test User"))
    reminder_data = ReminderCreate(
        owner_id=user.id,
        title="Test",
        message="Message",
        channel=Channel.email,
    )
    reminder = reminder_repo.create_reminder(reminder_data)
    
    # Create success and failure logs
    services.schedule_reminder_send(reminder)
    services.log_delivery_failure(reminder.id, user.id, Channel.email, "Failed")
    
    # Filter by failure
    response = client.get(f"/notifications/history/user/{user.id}?status=failure")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["status"] == "failure"


def test_get_delivery_history_for_reminder(cleanup):
    """Test getting delivery history for a specific reminder."""
    user = user_repo.create_user(UserCreate(email="test@example.com", name="Test User"))
    
    reminder_data = ReminderCreate(
        owner_id=user.id,
        title="Test",
        message="Message",
        channel=Channel.email,
    )
    reminder = reminder_repo.create_reminder(reminder_data)
    
    # Send the reminder multiple times
    for _ in range(3):
        services.schedule_reminder_send(reminder)
    
    # Get history for reminder
    response = client.get(f"/notifications/history/reminder/{reminder.id}")
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 3
    assert all(item["reminder_id"] == reminder.id for item in data["items"])


def test_get_daily_stats(cleanup):
    """Test getting daily stats."""
    user = user_repo.create_user(UserCreate(email="test@example.com", name="Test User"))
    
    reminder_data = ReminderCreate(
        owner_id=user.id,
        title="Test",
        message="Message",
        channel=Channel.email,
    )
    reminder = reminder_repo.create_reminder(reminder_data)
    
    # Create some success and failure logs
    for _ in range(2):
        services.schedule_reminder_send(reminder)
    
    services.log_delivery_failure(reminder.id, user.id, Channel.email, "Failed")
    
    # Get stats
    response = client.get("/notifications/stats/daily")
    
    assert response.status_code == 200
    data = response.json()
    assert "stats" in data
    assert len(data["stats"]) >= 1
    
    today_stat = data["stats"][0]
    assert today_stat["total"] == 3
    assert today_stat["successes"] == 2
    assert today_stat["failures"] == 1


def test_get_daily_stats_with_days_parameter(cleanup):
    """Test daily stats with custom days parameter."""
    response = client.get("/notifications/stats/daily?days=30")
    assert response.status_code == 200
    data = response.json()
    assert "stats" in data


def test_daily_stats_empty(cleanup):
    """Test daily stats when no logs exist."""
    response = client.get("/notifications/stats/daily")
    assert response.status_code == 200
    data = response.json()
    assert len(data["stats"]) == 0


def test_delivery_history_multiple_users_isolation(cleanup):
    """Test that delivery history is isolated per user."""
    user1 = user_repo.create_user(UserCreate(email="user1@example.com", name="User 1"))
    user2 = user_repo.create_user(UserCreate(email="user2@example.com", name="User 2"))
    
    # Create reminders for both users
    reminder1_data = ReminderCreate(
        owner_id=user1.id,
        title="Test 1",
        message="Message 1",
        channel=Channel.email,
    )
    reminder1 = reminder_repo.create_reminder(reminder1_data)
    
    reminder2_data = ReminderCreate(
        owner_id=user2.id,
        title="Test 2",
        message="Message 2",
        channel=Channel.slack,
    )
    reminder2 = reminder_repo.create_reminder(reminder2_data)
    
    # Send reminders
    services.schedule_reminder_send(reminder1)
    services.schedule_reminder_send(reminder2)
    
    # Get history for user1
    response1 = client.get(f"/notifications/history/user/{user1.id}")
    data1 = response1.json()
    
    # Get history for user2
    response2 = client.get(f"/notifications/history/user/{user2.id}")
    data2 = response2.json()
    
    # Verify isolation
    assert len(data1["items"]) == 1
    assert len(data2["items"]) == 1
    assert data1["items"][0]["owner_id"] == user1.id
    assert data2["items"][0]["owner_id"] == user2.id
