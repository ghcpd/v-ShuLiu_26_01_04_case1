# Team Reminder Service — Delivery History & Log

This small FastAPI service implements reminders and a Delivery History & Log feature.

Key points
- Delivery logs are recorded for every send (success or failure).
- `InMemoryDeliveryLogRepository` provides a simple, thread-safe store and can be replaced later with a DB-backed implementation.
- APIs to query history and daily stats are exposed under `/notifications`.

Example requests
- POST /notifications/send/{reminder_id} — schedule single send (creates log)
- POST /notifications/send/immediate/{owner_id} — send all reminders for a user (creates logs)
- GET /notifications/history/user/{owner_id} — filterable history
- GET /notifications/history/reminder/{reminder_id}
- GET /notifications/stats/daily?days=7

See `FEATURE_SPEC.md` for design and `tests/` for usage examples.  
