import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.repositories import user_repo, reminder_repo, delivery_log_repo


client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_repos():
    # Reset in-memory repos before each test
    user_repo._users.clear()
    user_repo._next_id = 1
    reminder_repo._reminders.clear()
    reminder_repo._next_id = 1
    delivery_log_repo._logs.clear()
    delivery_log_repo._next_id = 1


def test_send_single_reminder_success():
    # Create user and reminder
    user_response = client.post("/users/", json={"email": "test@example.com", "name": "Test User"})
    assert user_response.status_code == 200
    user_id = user_response.json()["id"]

    reminder_response = client.post("/notifications/", json={
        "owner_id": user_id,
        "title": "Test Reminder",
        "message": "Test Message",
        "channel": "email"
    })
    assert reminder_response.status_code == 200
    reminder_id = reminder_response.json()["id"]

    # Send reminder
    send_response = client.post(f"/notifications/send/{reminder_id}")
    assert send_response.status_code == 200

    # Check log was created
    logs_response = client.get(f"/notifications/history/reminder/{reminder_id}")
    assert logs_response.status_code == 200
    logs = logs_response.json()["items"]
    assert len(logs) == 1
    assert logs[0]["status"] == "success"
    assert logs[0]["trigger_type"] == "single"


def test_send_single_reminder_not_found():
    send_response = client.post("/notifications/send/999")
    assert send_response.status_code == 200
    data = send_response.json()
    assert "detail" in data

    # Check log was created for failure
    # Since owner_id unknown, but log should exist
    # Actually, since we don't know owner, and filtering by user, but for reminder 999, it should have a log
    logs_response = client.get("/notifications/history/reminder/999")
    assert logs_response.status_code == 404  # Reminder not found for history


def test_send_immediate_for_user_success():
    # Create user and reminders
    user_response = client.post("/users/", json={"email": "test@example.com", "name": "Test User"})
    user_id = user_response.json()["id"]

    client.post("/notifications/", json={
        "owner_id": user_id,
        "title": "Test Reminder 1",
        "message": "Test Message 1",
        "channel": "email"
    })
    client.post("/notifications/", json={
        "owner_id": user_id,
        "title": "Test Reminder 2",
        "message": "Test Message 2",
        "channel": "email"
    })

    # Send immediate
    send_response = client.post(f"/notifications/send/immediate/{user_id}")
    assert send_response.status_code == 200
    results = send_response.json()
    assert len(results) == 2

    # Check logs
    logs_response = client.get(f"/notifications/history/user/{user_id}")
    assert logs_response.status_code == 200
    logs = logs_response.json()["items"]
    assert len(logs) == 2
    for log in logs:
        assert log["status"] == "success"
        assert log["trigger_type"] == "batch"


def test_send_immediate_for_user_no_reminders():
    # Create user
    user_response = client.post("/users/", json={"email": "test@example.com", "name": "Test User"})
    user_id = user_response.json()["id"]

    # Send immediate
    send_response = client.post(f"/notifications/send/immediate/{user_id}")
    assert send_response.status_code == 404  # No reminders


def test_get_delivery_history_for_user():
    # Create user
    user_response = client.post("/users/", json={"email": "test@example.com", "name": "Test User"})
    user_id = user_response.json()["id"]

    # Create reminder and send
    reminder_response = client.post("/notifications/", json={
        "owner_id": user_id,
        "title": "Test Reminder",
        "message": "Test Message",
        "channel": "email"
    })
    reminder_id = reminder_response.json()["id"]
    client.post(f"/notifications/send/{reminder_id}")

    # Get history
    response = client.get(f"/notifications/history/user/{user_id}")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1


def test_get_delivery_history_for_reminder():
    # Create user and reminder
    user_response = client.post("/users/", json={"email": "test@example.com", "name": "Test User"})
    user_id = user_response.json()["id"]
    reminder_response = client.post("/notifications/", json={
        "owner_id": user_id,
        "title": "Test Reminder",
        "message": "Test Message",
        "channel": "email"
    })
    reminder_id = reminder_response.json()["id"]

    # Send multiple times
    client.post(f"/notifications/send/{reminder_id}")
    client.post(f"/notifications/send/immediate/{user_id}")

    # Get history for reminder
    response = client.get(f"/notifications/history/reminder/{reminder_id}")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2  # One single, one batch


def test_get_daily_stats():
    response = client.get("/notifications/stats/daily")
    assert response.status_code == 200
    data = response.json()
    assert "stats" in data
    assert len(data["stats"]) == 7  # Default 7 days