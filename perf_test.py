"""Simple perf sanity check for in-memory log creation and listing."""
from datetime import datetime
from time import perf_counter
from app.repositories import InMemoryDeliveryLogRepository, InMemoryReminderRepository

repo = InMemoryDeliveryLogRepository()
reminder_repo = InMemoryReminderRepository()
r = reminder_repo.create_reminder(type("R", (), {"owner_id": 1, "title": "t", "message": "m", "channel": None, "time_of_day": None, "frequency": None})())

N = 10000
start = perf_counter()
for i in range(N):
    repo.create_log(r.id, 1, None, __import__('app').models.TriggerType.single, __import__('app').models.DeliveryStatus.success, "ok")
write_time = perf_counter() - start
print(f"Wrote {N} logs in {write_time:.3f}s ({write_time/N*1000:.3f} ms/write)")

start = perf_counter()
_ = repo.list_logs(reminder_id=r.id)
read_time = perf_counter() - start
print(f"Read {N} logs in {read_time:.3f}s")
