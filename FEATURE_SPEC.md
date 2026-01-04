# Feature Spec — Delivery History & Log

Overview
- Record an append-only DeliveryLog for every send operation.
- Provide repository abstraction (in-memory implementation now) so callers don't change when switching to a DB.
- Expose read-only history and stats endpoints.

Model (Pydantic)
- DeliveryLog: id, reminder_id, owner_id, channel, trigger, status, detail, created_at
- DeliveryTrigger: single | batch
- DeliveryStatus: success | failure

Repository
- InMemoryDeliveryLogRepository: thread-safe add_log, list_logs, stats_daily, reset (for tests)

API Endpoints
- GET /notifications/history/user/{owner_id}?channel=&status=&since=&until=
- GET /notifications/history/reminder/{reminder_id}
- GET /notifications/stats/daily?days=N

Integration
- `services.schedule_reminder_send` and `services.send_reminders_immediately` create delivery logs.
- Send endpoints also produce failure logs for common error cases (missing reminder, no reminders).

Performance
- Designed for in-memory speed with simple locking. Repository operations are O(n) scans but sufficient for demo and unit tests.

Future
- Add a DB-backed DeliveryLogRepository implementing the same interface.
- Add pagination and indexes for large-scale history queries.
