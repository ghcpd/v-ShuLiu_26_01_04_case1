import time
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import DeliveryStatus, DeliveryTrigger
from app.repositories import (
    delivery_log_repo,
    reminder_repo,
    user_repo,
)
from app.models import ReminderCreate, UserCreate, Channel

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_logs():
    # ensure delivery log repository is reset between tests
    delivery_log_repo.reset()
    yield
    delivery_log_repo.reset()


def test_successful_send_creates_delivery_log():
    user = user_repo.create_user(UserCreate(email="u1@example.com", name="User 1"))
    reminder = reminder_repo.create_reminder(ReminderCreate(owner_id=user.id, title="R1", message="m"))

    resp = client.post(f"/notifications/send/{reminder.id}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "scheduled"

    history = client.get(f"/notifications/history/reminder/{reminder.id}")
    assert history.status_code == 200
    items = history.json()["items"]
    assert len(items) == 1
    log = items[0]
    assert log["reminder_id"] == reminder.id
    assert log["status"] == DeliveryStatus.success
    assert log["trigger"] == DeliveryTrigger.single


def test_send_missing_reminder_creates_failure_log():
    missing_id = 9999
    resp = client.post(f"/notifications/send/{missing_id}")
    assert resp.status_code == 200
    assert resp.json()["detail"] == "Reminder not found"

    # the failure log should be recorded with reminder_id == missing_id
    history = client.get(f"/notifications/history/reminder/{missing_id}")
    assert history.status_code == 200
    items = history.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] == DeliveryStatus.failure
    assert "not found" in items[0]["detail"].lower()


def test_immediate_send_no_reminders_creates_failure_log():
    user = user_repo.create_user(type("C", (), {"email": "u2@example.com", "name": "User 2"})())
    resp = client.post(f"/notifications/send/immediate/{user.id}")
    assert resp.status_code == 404

    history = client.get(f"/notifications/history/user/{user.id}")
    assert history.status_code == 200
    items = history.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] == DeliveryStatus.failure
    assert "no reminders for user" in items[0]["detail"].lower()


def test_filtering_by_user_reminder_and_time_range():
    user = user_repo.create_user(UserCreate(email="u3@example.com", name="User 3"))
    r1 = reminder_repo.create_reminder(ReminderCreate(owner_id=user.id, title="R1", message="m"))
    r2 = reminder_repo.create_reminder(ReminderCreate(owner_id=user.id, title="R2", message="m"))

    now = datetime.utcnow()
    older = now - timedelta(days=2)
    newer = now - timedelta(hours=1)

    # add logs for different reminders and times
    delivery_log_repo.add_log(
        reminder_id=r1.id,
        owner_id=user.id,
        channel=Channel.email,
        trigger=DeliveryTrigger.batch,
        status=DeliveryStatus.success,
        detail="old success",
        created_at=older,
    )
    delivery_log_repo.add_log(
        reminder_id=r2.id,
        owner_id=user.id,
        channel=Channel.email,
        trigger=DeliveryTrigger.batch,
        status=DeliveryStatus.failure,
        detail="recent failure",
        created_at=newer,
    )

    # filter by since -> should only return the newer failure
    since_iso = (now - timedelta(days=1)).isoformat()
    q = f"/notifications/history/user/{user.id}?since={since_iso}"
    resp = client.get(q)
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["reminder_id"] == r2.id

    # filter by status=success -> only the older success appears
    resp2 = client.get(f"/notifications/history/user/{user.id}?status=success")
    assert resp2.status_code == 200
    items2 = resp2.json()["items"]
    assert len(items2) == 1
    assert items2[0]["reminder_id"] == r1.id


def test_daily_stats_empty_and_sample_days():
    # empty -> all zeros
    resp = client.get("/notifications/stats/daily?days=3")
    assert resp.status_code == 200
    stats = resp.json()
    assert len(stats) == 3
    for s in stats:
        assert s["total"] == 0
        assert s["success"] == 0
        assert s["failure"] == 0

    # add logs across 3 days
    base = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    delivery_log_repo.add_log(
        reminder_id=1, owner_id=1, channel=Channel.email, trigger=DeliveryTrigger.single, status=DeliveryStatus.success, detail="d1", created_at=base - timedelta(days=2)
    )
    delivery_log_repo.add_log(
        reminder_id=1, owner_id=1, channel=Channel.email, trigger=DeliveryTrigger.single, status=DeliveryStatus.failure, detail="d2", created_at=base - timedelta(days=1)
    )
    delivery_log_repo.add_log(
        reminder_id=2, owner_id=1, channel=Channel.email, trigger=DeliveryTrigger.single, status=DeliveryStatus.success, detail="d3", created_at=base
    )

    resp2 = client.get("/notifications/stats/daily?days=3")
    assert resp2.status_code == 200
    stats2 = resp2.json()
    totals = [s["total"] for s in stats2]
    assert totals == [1, 1, 1]
    successes = [s["success"] for s in stats2]
    assert successes == [1, 0, 1]
    failures = [s["failure"] for s in stats2]
    assert failures == [0, 1, 0]
