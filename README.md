# Team Reminder Service with Delivery History & Log System

This is a small FastAPI + Pydantic backend for managing users and reminders, with the ability to send notifications and track delivery history.

## Features

- User management (create, list)
- Reminder management (create, list per user)
- Synchronous "fake" notification sending
- **New:** Delivery History & Log System
  - Logs every send operation with structured data
  - Query delivery history by user, reminder, filters
  - Daily statistics for successes/failures

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   ```

2. Run the server:
   ```bash
   uvicorn app.main:app --reload
   ```

3. Access the API docs at http://localhost:8000/docs

## API Endpoints

### Users
- `POST /users/` - Create user
- `GET /users/` - List users

### Notifications/Reminders
- `POST /notifications/` - Create reminder
- `GET /notifications/user/{owner_id}` - List reminders for user
- `POST /notifications/send/{reminder_id}` - Send single reminder
- `POST /notifications/send/immediate/{owner_id}` - Send all reminders for user

### Delivery History (New)
- `GET /notifications/history/user/{owner_id}` - Get delivery logs for user (with optional filters: channel, status, since, until)
- `GET /notifications/history/reminder/{reminder_id}` - Get delivery logs for reminder
- `GET /notifications/stats/daily` - Get daily stats for last 7 days (configurable with `days` query param)

## Example Requests

### Create User
```bash
curl -X POST "http://localhost:8000/users/" \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "name": "John Doe"}'
```

### Create Reminder
```bash
curl -X POST "http://localhost:8000/notifications/" \
  -H "Content-Type: application/json" \
  -d '{
    "owner_id": 1,
    "title": "Meeting Reminder",
    "message": "Team meeting at 3 PM",
    "channel": "email"
  }'
```

### Send Reminder
```bash
curl -X POST "http://localhost:8000/notifications/send/1"
```

### Get Delivery History for User
```bash
curl "http://localhost:8000/notifications/history/user/1?status=success"
```

### Get Daily Stats
```bash
curl "http://localhost:8000/notifications/stats/daily?days=7"
```

## Running Tests

Use the provided scripts:
- Linux/Mac: `./run_tests.sh`
- Windows: `.\run_tests.ps1`

Or manually:
```bash
pytest tests/ -v
```

## Architecture

- **Models**: Pydantic models in `app/models.py`
- **Repositories**: In-memory data stores in `app/repositories.py` (easily swappable for DB)
- **Services**: Business logic in `app/services.py`
- **API**: FastAPI routes in `app/api/`

The delivery log system uses a repository abstraction for easy future migration to a database.