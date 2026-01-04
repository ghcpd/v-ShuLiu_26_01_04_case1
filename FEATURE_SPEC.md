Feature spec — Delivery History & Log

Goals
- Produce a DeliveryLog for every send attempt (success or failure).
- Keep a small repository abstraction so the in-memory store can be swapped for a DB.
- Provide query/filter endpoints and daily aggregation.

Models
- DeliveryLog: id, reminder_id, owner_id, channel, trigger, status, detail, created_at
- DeliveryLogCreate: same as above but `created_at` optional for tests

Repository
- `DeliveryLogRepository` Protocol with `add_log`, `list_logs`, `stats_daily`, `clear`.
- `InMemoryDeliveryLogRepository` implements the protocol and uses a Lock + simple indexes.

APIs
- GET /notifications/history/user/{owner_id}?channel&status&since&until
- GET /notifications/history/reminder/{reminder_id}
- GET /notifications/stats/daily?window_days=7

Behavior notes
- Missing reminder/user produces a failure DeliveryLog (owner_id=0 or reminder_id=0) and returns 4xx.
- The in-memory repo exposes `clear()` and can be replaced via `set_delivery_log_repo` for tests.

Performance targets (in-memory)
- Reconstructing ~10k reminders+logs: < 80ms (single process)
- Query on a few thousand logs: < 50ms
- Single log write: < 10ms under light concurrency
