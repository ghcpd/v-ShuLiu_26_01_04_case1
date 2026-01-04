# Performance helper — not a pytest module
import pytest
pytest.skip("perf script - not a test", allow_module_level=True)

# When executed directly this script runs a small in-memory benchmark.
if __name__ == '__main__':
    from time import perf_counter
    from datetime import datetime, timedelta

    from app.repositories import InMemoryReminderRepository, InMemoryDeliveryLogRepository
    from app.models import ReminderCreate, DeliveryLogCreate, DeliveryStatus, TriggerType, Channel

    def build_reminders(n: int):
        repo = InMemoryReminderRepository()
        for i in range(n):
            repo.create_reminder(ReminderCreate(owner_id=(i % 50) + 1, title=f"t{i}", message="m", channel=Channel.email))
        return repo

    def perf_logs(n_logs: int = 5000):
        rem_repo = build_reminders(10000)
        logs = InMemoryDeliveryLogRepository()
        now = datetime.utcnow()

        t0 = perf_counter()
        for i in range(n_logs):
            rid = (i % 1000) + 1
            logs.add_log(DeliveryLogCreate(reminder_id=rid, owner_id=(rid % 50) + 1, channel=Channel.email, trigger=TriggerType.batch, status=DeliveryStatus.success, detail="ok", created_at=now - timedelta(seconds=i)))
        write_dt = perf_counter() - t0

        t0 = perf_counter()
        _ = logs.list_logs(owner_id=1)
        read_dt = perf_counter() - t0

        print(f"wrote {n_logs} logs in {write_dt:.3f}s ({write_dt/n_logs*1000:.3f} ms/op)")
        print(f"read owner=1 in {read_dt*1000:.3f} ms")

    perf_logs(5000)
