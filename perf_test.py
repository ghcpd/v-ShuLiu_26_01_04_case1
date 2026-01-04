"""Simple perf sanity check for in-memory delivery log operations."""
import time
from datetime import datetime

from app.repositories import reminder_repo, delivery_log_repo
from app.models import DeliveryStatus, DeliveryTrigger


def perf_bulk_logs(n_reminders: int = 10000, n_logs: int = 10000):
    reminder_repo._reminders.clear()
    reminder_repo._next_id = 1
    delivery_log_repo.reset()

    # create reminders
    for i in range(n_reminders):
        reminder_repo.create_reminder(
            type("C", (), {"owner_id": 1, "title": f"r{i}", "message": "m", "channel": None, "time_of_day": None, "frequency": None})()
        )

    start = time.perf_counter()
    for i in range(n_logs):
        delivery_log_repo.add_log(
            reminder_id=(i % max(1, n_reminders)) + 1,
            owner_id=1,
            channel=None,
            trigger=DeliveryTrigger.batch,
            status=DeliveryStatus.success,
            detail="perf",
            created_at=datetime.utcnow(),
        )
    duration = (time.perf_counter() - start) * 1000
    print(f"Wrote {n_logs} logs in {duration:.2f} ms ({duration / n_logs:.4f} ms/log)")


if __name__ == "__main__":
    perf_bulk_logs(1000, 5000)
