# Delivery History & Log — Team Reminder Service

Brief: this service records a DeliveryLog for every reminder send and exposes history and daily stats APIs.

Key endpoints (examples):

- GET /notifications/history/user/{owner_id}?channel=email&status=success&since=2026-01-01T00:00:00Z
- GET /notifications/history/reminder/{reminder_id}
- GET /notifications/stats/daily?window_days=7

Example: record created after sending a reminder

Request
POST /notifications/send/1

Response (200)
{
  "reminder_id": 1,
  "success": true,
  "detail": "Sent synchronously (fake)"
}

History response (GET /notifications/history/user/1)
{
  "items": [
    {
      "id": 1,
      "reminder_id": 1,
      "owner_id": 1,
      "channel": "email",
      "trigger": "single",
      "status": "success",
      "detail": "Sent synchronously (fake)",
      "created_at": "2026-01-04T12:00:00.000000"
    }
  ]
}

Running tests

- Linux/macOS: `./run_tests.sh`
- Windows (PowerShell): `./run_tests.ps1`

See `FEATURE_SPEC.md` for design notes and `perf_test.py` for a quick in-memory performance sanity check.
