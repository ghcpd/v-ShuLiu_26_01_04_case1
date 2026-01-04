from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import repositories
from app.models import (
    DeliveryLogCreate,
    DeliveryStatus,
    TriggerType,
    Channel,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_repos():
    # ensure clean state for each test
    repositories.delivery_log_repo.clear()


def create_user(email: str = "u@example.com", name: str = "User") -> dict:
    r = client.post("/users/", json={"email": email, "name": name})
    assert r.status_code == 200
    return r.json()


def create_reminder(owner_id: int) -> dict:
    payload = {
        "owner_id": owner_id,
        "title": "T",
        "message": "M",
        "channel": "email",
    }
    r = client.post("/notifications/", json=payload)
    assert r.status_code == 200
    return r.json()


def test_successful_single_send_creates_log():
    user = create_user()
    rem = create_reminder(user["id"])

    r = client.post(f"/notifications/send/{rem['id']}")
    assert r.status_code == 200
    assert r.json()["reminder_id"] == rem["id"]

    logs = repositories.delivery_log_repo.list_logs(reminder_id=rem["id"])
    assert any(l.status == DeliveryStatus.success for l in logs)
    assert any(l.trigger == TriggerType.single for l in logs)


def test_missing_reminder_logs_failure_and_404():
    r = client.post("/notifications/send/9999")
    assert r.status_code == 404

    logs = repositories.delivery_log_repo.list_logs(reminder_id=9999)
    # owner_id==0 is used for unknown-owner failure logs
    assert any(l.status == DeliveryStatus.failure and l.owner_id == 0 for l in logs)


def test_send_immediate_no_reminders_logs_and_404():
    user = create_user("no@rem.com", "NoRem")
    r = client.post(f"/notifications/send/immediate/{user['id']}")
    assert r.status_code == 404

    logs = repositories.delivery_log_repo.list_logs(owner_id=user["id"])
    assert any(l.status == DeliveryStatus.failure and l.reminder_id == 0 for l in logs)


def test_send_immediate_batch_creates_logs_and_filters():
    user = create_user("batch@ex.com", "Batch")
    r1 = create_reminder(user["id"])
    r2 = create_reminder(user["id"])

    resp = client.post(f"/notifications/send/immediate/{user['id']}")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

    logs = repositories.delivery_log_repo.list_logs(owner_id=user["id"])
    assert len([l for l in logs if l.trigger == TriggerType.batch]) >= 2

    # test API filtering by status
    res = client.get(f"/notifications/history/user/{user['id']}?status=success")
    assert res.status_code == 200
    items = res.json()["items"]
    assert all(it["status"] == "success" for it in items)


def test_history_time_range_and_status_filtering():
    user = create_user("time@ex.com", "Time")
    # create three logs on different dates
    now = datetime.utcnow()
    older = now - timedelta(days=5)
    middle = now - timedelta(days=2)

    repositories.delivery_log_repo.add_log(
        DeliveryLogCreate(reminder_id=1, owner_id=user["id"], channel=Channel.email, trigger=TriggerType.single, status=DeliveryStatus.success, detail="old", created_at=older)
    )
    repositories.delivery_log_repo.add_log(
        DeliveryLogCreate(reminder_id=1, owner_id=user["id"], channel=Channel.email, trigger=TriggerType.single, status=DeliveryStatus.failure, detail="mid", created_at=middle)
    )
    repositories.delivery_log_repo.add_log(
        DeliveryLogCreate(reminder_id=2, owner_id=user["id"], channel=Channel.email, trigger=TriggerType.single, status=DeliveryStatus.success, detail="now", created_at=now)
    )

    since = (now - timedelta(days=3)).isoformat()
    r = client.get(f"/notifications/history/user/{user['id']}?since={since}&status=success")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["detail"] == "now"


def test_stats_daily_window_counts():
    user = create_user("stats@ex.com", "Stats")
    now = datetime.utcnow()
    yesterday = now - timedelta(days=1)

    repositories.delivery_log_repo.add_log(
        DeliveryLogCreate(reminder_id=1, owner_id=user["id"], channel=Channel.email, trigger=TriggerType.single, status=DeliveryStatus.success, detail="now", created_at=now)
    )
    repositories.delivery_log_repo.add_log(
        DeliveryLogCreate(reminder_id=2, owner_id=user["id"], channel=Channel.email, trigger=TriggerType.single, status=DeliveryStatus.failure, detail="y", created_at=yesterday)
    )

    res = client.get("/notifications/stats/daily?window_days=2")
    assert res.status_code == 200
    body = res.json()
    assert body["window_days"] == 2
    assert sum(item["total"] for item in body["items"]) == 2
