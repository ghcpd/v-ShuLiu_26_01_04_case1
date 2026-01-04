# Delivery History & Log - Team Reminder Service

This project adds a small Delivery History & Log system to the Team Reminder Service.

Highlights
- DeliveryLog Pydantic model and thread-safe in-memory repository
- History endpoints: /notifications/history/user/{owner_id}, /notifications/history/reminder/{reminder_id}
- Daily stats endpoint: /notifications/stats/daily
- Logs are written for both successful sends and common failure scenarios

Run tests: `./run_tests.sh` or `.\run_tests.ps1`