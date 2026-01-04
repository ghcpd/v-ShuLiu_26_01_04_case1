from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import repositories
from app.models import DeliveryStatus

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_repos():
    # Replace global repositories with fresh in-memory instances for test isolation
    repositories.user_repo = repositories.InMemoryUserRepository()
    repositories.reminder_repo = repositories.InMemoryReminderRepository()
    repositories.delivery_log_repo = repositories.InMemoryDeliveryLogRepository()
    yield


def test_successful_send_creates_delivery_log():
    # create user and reminder
    user = repositories.user_repo.create_user(
        type("D", (), {"email": "u@example.com", "name": "u"})()
    )
    # create reminder via repo
    reminder = repositories.reminder_repo.create_reminder(
        type("R", (), {"owner_id": user.id, "title": "t", "message": "m", "channel": None, "time_of_day": None, "frequency": None})()
    )

    resp = client.post(f"/notifications/send/{reminder.id}")
    assert resp.status_code == 200

    # check history
    h = client.get(f"/notifications/history/reminder/{reminder.id}")
    assert h.status_code == 200
    items = h.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] == DeliveryStatus.success.value


def test_missing_reminder_creates_failure_log():
    resp = client.post("/notifications/send/9999")
    assert resp.status_code == 404

    h = client.get("/notifications/history/reminder/9999")
    assert h.status_code == 200
    items = h.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] == DeliveryStatus.failure.value


def test_send_immediate_no_reminders_creates_failure_log():
    user = repositories.user_repo.create_user(
        type("D", (), {"email": "a@example.com", "name": "a"})()
    )
    resp = client.post(f"/notifications/send/immediate/{user.id}")
    assert resp.status_code == 404

    h = client.get(f"/notifications/history/user/{user.id}")
    assert h.status_code == 200
    items = h.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] == DeliveryStatus.failure.value


def test_filtering_and_time_range():
    user = repositories.user_repo.create_user(
        type("D", (), {"email": "b@example.com", "name": "b"})()
    )
    r = repositories.reminder_repo.create_reminder(
        type("R", (), {"owner_id": user.id, "title": "t", "message": "m", "channel": None, "time_of_day": None, "frequency": None})()
    )
    now = datetime.utcnow()
    # create logs spanning several days
    repositories.delivery_log_repo.create_log(
        reminder_id=r.id,
        owner_id=user.id,
        channel=None,
        trigger=__import__('app').models.TriggerType.single,
        status=DeliveryStatus.success,
        detail="ok",
        created_at=now - timedelta(days=2),
    )
    repositories.delivery_log_repo.create_log(
        reminder_id=r.id,
        owner_id=user.id,
        channel=None,
        trigger=__import__('app').models.TriggerType.single,
        status=DeliveryStatus.failure,
        detail="fail",
        created_at=now - timedelta(days=1),
    )
    # filter since yesterday (should match one)
    since = (now - timedelta(days=1, hours=1)).isoformat()
    h = client.get(f"/notifications/history/user/{user.id}?since={since}")
    assert h.status_code == 200
    items = h.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] == DeliveryStatus.failure.value


def test_daily_stats():
    user = repositories.user_repo.create_user(
        type("D", (), {"email": "c@example.com", "name": "c"})()
    )
    r = repositories.reminder_repo.create_reminder(
        type("R", (), {"owner_id": user.id, "title": "t", "message": "m", "channel": None, "time_of_day": None, "frequency": None})()
    )
    now = datetime.utcnow()
    # day 0: 2 successes
    repositories.delivery_log_repo.create_log(r.id, user.id, None, __import__('app').models.TriggerType.single, DeliveryStatus.success, "s1", created_at=now)
    repositories.delivery_log_repo.create_log(r.id, user.id, None, __import__('app').models.TriggerType.single, DeliveryStatus.success, "s2", created_at=now)
    # day -1: 1 failure
    repositories.delivery_log_repo.create_log(r.id, user.id, None, __import__('app').models.TriggerType.single, DeliveryStatus.failure, "f", created_at=now - timedelta(days=1))

    resp = client.get("/notifications/stats/daily?days=2")
    assert resp.status_code == 200
    data = resp.json()
    days = data["days"]
    assert len(days) == 2
    # check totals
    assert days[1]["total"] == 2 or days[0]["total"] == 2
    assert any(d["failures"] == 1 for d in days)
