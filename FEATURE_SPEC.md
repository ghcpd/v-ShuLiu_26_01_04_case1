Delivery History & Log - Feature Spec

- Models: DeliveryLog(id, reminder_id, owner_id, channel, trigger, status, detail, created_at)
- Repo: InMemoryDeliveryLogRepository with create_log, list_logs(filters), daily_stats(days)
- API:
  - GET /notifications/history/user/{owner_id}
  - GET /notifications/history/reminder/{reminder_id}
  - GET /notifications/stats/daily?days=7
- Integration: services write logs on send operations; API logs failures (missing reminder / no reminders)
