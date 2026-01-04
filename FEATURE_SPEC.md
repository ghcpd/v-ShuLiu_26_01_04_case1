# Delivery History & Log System - Feature Specification

## 1. Overview & Motivation

The Team Reminder Service previously lacked any persistent record of reminder deliveries. This feature introduces a comprehensive delivery logging system that:

1. **Records every send event** with structured metadata
2. **Enables rich querying** of delivery history and trends
3. **Maintains clean architecture** through repository abstraction for future database backing
4. **Ensures thread safety** under concurrent send operations
5. **Integrates seamlessly** without breaking existing APIs

## 2. Design Principles

### 2.1 Modularity
- Delivery log functionality is encapsulated in models, repositories, and service layer methods
- Existing user and reminder endpoints remain unchanged
- New history/stats endpoints are clearly separated in the API
- Repository interface allows swapping implementations

### 2.2 Extensibility
- Repository abstraction (`DeliveryLogRepository` interface) supports future database backends
- Service layer uses the repository, not direct implementations
- Pydantic models support future field additions without breaking clients
- Response models enable API versioning if needed

### 2.3 Consistency
- All delivery logs created through central `services.log_delivery_*` functions
- Standardized `DeliveryStatus` and `TriggerType` enums prevent ad-hoc status strings
- Unified timestamp handling (UTC datetime)
- Consistent error responses across all endpoints

### 2.4 Observability
- Every reminder send (success or failure) generates a log entry
- Logs include actionable `detail` field for debugging
- Filtering capabilities support common operational queries
- Stats endpoint enables trend analysis

## 3. Data Model

### 3.1 DeliveryLog
```python
class DeliveryLog(BaseModel):
    id: int                          # Unique log ID, auto-assigned
    reminder_id: int                 # ID of the reminder sent
    owner_id: int                    # ID of the reminder owner (user)
    channel: Channel                 # Channel (email, slack, sms)
    trigger_type: TriggerType        # How send was triggered
    status: DeliveryStatus           # success or failure
    detail: str                      # Human-readable details
    created_at: datetime             # UTC timestamp
```

### 3.2 DeliveryStatus Enum
```python
class DeliveryStatus(str, Enum):
    success = "success"              # Send succeeded
    failure = "failure"              # Send failed
```

### 3.3 TriggerType Enum
```python
class TriggerType(str, Enum):
    single_send = "single_send"      # Explicit single reminder send
    batch_send = "batch_send"        # Multiple reminders sent together
    scheduled = "scheduled"          # Background scheduled send (future use)
```

### 3.4 DeliveryLogFilter
```python
class DeliveryLogFilter(BaseModel):
    owner_id: Optional[int] = None
    reminder_id: Optional[int] = None
    channel: Optional[Channel] = None
    status: Optional[DeliveryStatus] = None
    since: Optional[datetime] = None    # Inclusive lower bound
    until: Optional[datetime] = None    # Inclusive upper bound
```

Filters are combined with AND logic: all specified criteria must match.

### 3.5 Response Models

#### DeliveryLogList
```python
class DeliveryLogList(BaseModel):
    items: List[DeliveryLog]
```

#### DailyStats
```python
class DailyStats(BaseModel):
    date: str                  # ISO 8601 format (YYYY-MM-DD)
    total: int                 # Total deliveries on this date
    successes: int             # Successful deliveries
    failures: int              # Failed deliveries
```

#### DailyStatsResponse
```python
class DailyStatsResponse(BaseModel):
    stats: List[DailyStats]    # Sorted by date ascending
```

## 4. Repository Interface

### 4.1 InMemoryDeliveryLogRepository

#### Methods

**create_log** (thread-safe)
```python
def create_log(
    reminder_id: int,
    owner_id: int,
    channel: Channel,
    trigger_type: TriggerType,
    status: DeliveryStatus,
    detail: str,
) -> DeliveryLog:
    """
    Create a new delivery log entry.
    Assigns unique ID automatically.
    Captures current UTC timestamp.
    Thread-safe: multiple concurrent calls produce unique, sequential IDs.
    """
```

**list_logs**
```python
def list_logs(filter: Optional[DeliveryLogFilter] = None) -> List[DeliveryLog]:
    """
    List all logs, optionally filtered.
    If filter is None, returns all logs.
    Filters are combined with AND logic.
    Returns in insertion order.
    """
```

**get_logs_by_owner**
```python
def get_logs_by_owner(owner_id: int) -> List[DeliveryLog]:
    """Convenience method: equivalent to list_logs(DeliveryLogFilter(owner_id=...))"""
```

**get_logs_by_reminder**
```python
def get_logs_by_reminder(reminder_id: int) -> List[DeliveryLog]:
    """Convenience method: equivalent to list_logs(DeliveryLogFilter(reminder_id=...))"""
```

**clear** (testing only)
```python
def clear() -> None:
    """Clear all logs. Resets next ID counter. For testing only."""
```

### 4.2 Future Implementations

Other backend implementations (SQLite, PostgreSQL, etc.) should implement the same interface:
- Same method signatures
- Same semantics (filters combined with AND, etc.)
- Atomic writes under concurrency
- Consistent ID assignment

## 5. Service Layer Integration

### 5.1 Logging Functions

**schedule_reminder_send** (existing, enhanced)
```python
def schedule_reminder_send(
    reminder: Reminder,
    trigger_type: Optional[TriggerType] = None
) -> SendResult:
```
- Logs the send as `TriggerType.single_send` (if not specified)
- Always creates a success log entry (simplified model for now)
- Returns `SendResult` as before

**send_reminders_immediately** (existing, enhanced)
```python
def send_reminders_immediately(
    reminders: List[Reminder],
    owner_id: Optional[int] = None
) -> List[SendResult]:
```
- Logs each reminder as `TriggerType.batch_send`
- Creates success log for each reminder
- Returns list of `SendResult` as before

**log_delivery_failure** (new)
```python
def log_delivery_failure(
    reminder_id: int,
    owner_id: int,
    channel: Channel,
    detail: str
) -> None:
```
- Explicitly log a delivery failure
- Used in API endpoint error paths
- Creates failure log with provided detail

### 5.2 Logging Locations

Logs are created at:
1. `services.schedule_reminder_send()` - Always creates success log
2. `services.send_reminders_immediately()` - Creates success log for each reminder
3. `services.log_delivery_failure()` - Explicit failure logging
4. API error paths call `log_delivery_failure()` for business errors:
   - Missing reminder in `/notifications/send/{reminder_id}`
   - Missing user in `/notifications/send/immediate/{owner_id}`
   - User has no reminders in `/notifications/send/immediate/{owner_id}`

## 6. API Endpoints

### 6.1 User Delivery History

**Endpoint:** `GET /notifications/history/user/{owner_id}`

**Purpose:** Retrieve delivery logs for a specific user with optional filtering.

**Path Parameters:**
- `owner_id` (int, required): User ID

**Query Parameters:**
- `channel` (Channel, optional): Filter by channel
- `status` (DeliveryStatus, optional): Filter by status
- `since` (datetime, optional): ISO 8601 lower bound (inclusive)
- `until` (datetime, optional): ISO 8601 upper bound (inclusive)

**Success Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 1,
      "reminder_id": 10,
      "owner_id": 5,
      "channel": "email",
      "trigger_type": "single_send",
      "status": "success",
      "detail": "Email sent successfully",
      "created_at": "2024-01-04T10:30:45.123456"
    },
    ...
  ]
}
```

**Error Responses:**
- `404 Not Found`: User does not exist (check user exists first)

**Examples:**
```bash
# All history for user 5
GET /notifications/history/user/5

# Only failed sends
GET /notifications/history/user/5?status=failure

# Only email channel
GET /notifications/history/user/5?channel=email

# Last 24 hours
GET /notifications/history/user/5?since=2024-01-03T00:00:00Z

# Combination
GET /notifications/history/user/5?channel=slack&status=success&since=2024-01-01T00:00:00Z
```

### 6.2 Reminder Delivery History

**Endpoint:** `GET /notifications/history/reminder/{reminder_id}`

**Purpose:** Retrieve all delivery attempts for a specific reminder.

**Path Parameters:**
- `reminder_id` (int, required): Reminder ID

**Query Parameters:** None

**Success Response:** `200 OK`
```json
{
  "items": [
    {
      "id": 1,
      "reminder_id": 10,
      "owner_id": 5,
      "channel": "email",
      "trigger_type": "batch_send",
      "status": "success",
      "detail": "Sent as part of batch for user 5",
      "created_at": "2024-01-04T10:30:45.123456"
    },
    {
      "id": 2,
      "reminder_id": 10,
      "owner_id": 5,
      "channel": "email",
      "trigger_type": "single_send",
      "status": "success",
      "detail": "Sent synchronously",
      "created_at": "2024-01-04T11:00:00.000000"
    },
    ...
  ]
}
```

**Error Responses:** None (returns empty list if reminder has no logs)

**Examples:**
```bash
# All sends for reminder 10
GET /notifications/history/reminder/10
```

### 6.3 Daily Delivery Statistics

**Endpoint:** `GET /notifications/stats/daily`

**Purpose:** Retrieve aggregated delivery statistics by day.

**Query Parameters:**
- `days` (int, optional, default=7, range=1-90): Number of recent days to include

**Success Response:** `200 OK`
```json
{
  "stats": [
    {
      "date": "2024-01-01",
      "total": 150,
      "successes": 148,
      "failures": 2
    },
    {
      "date": "2024-01-02",
      "total": 165,
      "successes": 165,
      "failures": 0
    },
    {
      "date": "2024-01-04",
      "total": 42,
      "successes": 40,
      "failures": 2
    }
  ]
}
```

**Notes:**
- Only includes days with at least one log entry
- Results are sorted by date ascending
- All logs within the date window are included (not time-windowed)

**Examples:**
```bash
# Last 7 days (default)
GET /notifications/stats/daily

# Last 30 days
GET /notifications/stats/daily?days=30

# Last 1 day
GET /notifications/stats/daily?days=1
```

## 7. Error Handling

### 7.1 Standardized Errors

All endpoints return structured error responses:

```json
{
  "detail": "User not found"
}
```

### 7.2 HTTP Status Codes

- `200 OK`: Successful retrieval (even if result is empty)
- `400 Bad Request`: Invalid input (invalid datetime format, out-of-range days parameter)
- `404 Not Found`: Resource not found (user doesn't exist, but note: empty reminder history is 200 OK)
- `500 Internal Server Error`: Unexpected server errors

### 7.3 Implementation Notes

- History endpoints check user existence before querying logs
- Invalid datetime formats are rejected by Pydantic
- Invalid days parameter (< 1 or > 90) is rejected by Pydantic validators
- All other queries that might return empty results return 200 OK with empty list

## 8. Performance Requirements

### 8.1 Targets

| Operation | Target | Notes |
|-----------|--------|-------|
| Log creation | < 10 ms | Per entry, thread-safe |
| History query (user, 1000 entries) | < 50 ms | In-memory filter/scan |
| History query (reminder, 1000 entries) | < 50 ms | Single reminder's logs |
| Daily stats (10K logs, 30 days) | < 80 ms | Grouping and aggregation |
| Concurrent writes (10 threads × 100) | No data loss | Unique IDs maintained |

### 8.2 In-Memory Implementation Characteristics

- Suitable for ~100K logs before memory becomes a concern
- O(n) queries (full scan with filter)
- Lock contention minimal (lock held only during read/write)
- Thread safety guaranteed via Python GIL + explicit lock

### 8.3 Scalability Path

When performance becomes an issue:
1. **SQLite** (< 1M logs): Add file-backed storage, keep in-memory reads
2. **PostgreSQL** (> 1M logs): Distributed database with indexing
3. **Time-series DB** (streaming analytics): Purpose-built for metrics

## 9. Testing Strategy

### 9.1 Unit Tests (test_delivery_log_repository.py)

**Scope:** Repository layer

Tests:
- ✓ Create single log entry
- ✓ Create multiple entries (ID uniqueness)
- ✓ List empty repository
- ✓ Filter by owner_id
- ✓ Filter by reminder_id
- ✓ Filter by channel
- ✓ Filter by status
- ✓ Filter by time range
- ✓ Complex multi-filter queries
- ✓ Convenience methods (get_logs_by_owner, etc.)
- ✓ Clear operation (reset)
- ✓ Thread safety: concurrent writes produce unique sequential IDs
- ✓ No data loss under concurrent load (10 threads × 100 entries)

### 9.2 Integration Tests (test_services.py)

**Scope:** Service layer with repository

Tests:
- ✓ schedule_reminder_send creates log entry
- ✓ send_reminders_immediately creates logs for each reminder
- ✓ log_delivery_failure explicitly logs failures
- ✓ Multiple sends over same reminder
- ✓ Different channels correctly logged
- ✓ Multi-user isolation in logs

### 9.3 API Tests (test_api_history.py)

**Scope:** HTTP endpoints

Tests:
- ✓ GET /notifications/history/user/{owner_id} - success
- ✓ GET /notifications/history/user/{owner_id} - 404 for nonexistent user
- ✓ GET /notifications/history/user/{owner_id}?channel=... - filtering
- ✓ GET /notifications/history/user/{owner_id}?status=... - filtering
- ✓ GET /notifications/history/reminder/{reminder_id} - success
- ✓ GET /notifications/stats/daily - aggregation
- ✓ GET /notifications/stats/daily?days=... - parameter handling
- ✓ Stats endpoint with empty data
- ✓ Multi-user data isolation
- ✓ Consistent error responses

### 9.4 Test Coverage Goals

- Line coverage: > 90%
- Branch coverage: > 85%
- All critical paths tested
- Concurrent scenarios validated

## 10. Migration & Rollout

### 10.1 Backward Compatibility

- ✓ Existing endpoints unchanged (users, reminders)
- ✓ Existing send endpoints still work (POST /notifications/send/*)
- ✓ New history/stats endpoints are purely additive
- ✓ No database migrations needed (in-memory only)

### 10.2 Deployment

- Deploy with new code (models, repositories, services, API)
- History endpoints available immediately
- Logs accumulate from first deployment
- No data loss on restart (in-memory only; for persistence, use database backend)

### 10.3 Monitoring

- Query endpoints for per-user delivery success rates
- Use stats endpoint for operational dashboards
- Monitor failure logs for error patterns
- Performance tracking: measure query latencies

## 11. Future Enhancements

### 11.1 Short-term (weeks)
- SQLite file persistence
- Log retention policies (e.g., keep 90 days)
- Export functionality (CSV, JSON)

### 11.2 Medium-term (months)
- PostgreSQL backend with indexing
- Async/await for I/O operations
- Advanced filtering (regex on detail field)
- Performance analytics (latency distributions)

### 11.3 Long-term (quarters)
- Multi-tenant support (organization-level stats)
- Webhook integrations (alert on failures)
- Background job processing (scheduled sends)
- Machine learning anomaly detection

## 12. Appendix: Code Examples

### 12.1 Implementing a Custom Repository

```python
from abc import ABC, abstractmethod
from typing import List, Optional
from app.models import DeliveryLog, DeliveryLogFilter

class DeliveryLogRepository(ABC):
    @abstractmethod
    def create_log(self, ...) -> DeliveryLog:
        pass
    
    @abstractmethod
    def list_logs(self, filter: Optional[DeliveryLogFilter] = None) -> List[DeliveryLog]:
        pass

class PostgresDeliveryLogRepository(DeliveryLogRepository):
    def __init__(self, connection_string: str):
        self.conn_str = connection_string
    
    def create_log(self, ...) -> DeliveryLog:
        # Insert into PostgreSQL
        pass
    
    def list_logs(self, filter: Optional[DeliveryLogFilter] = None) -> List[DeliveryLog]:
        # Query PostgreSQL with filter
        pass
```

Then update `app/repositories.py`:
```python
# Swap implementations
if USE_DATABASE:
    delivery_log_repo = PostgresDeliveryLogRepository(DATABASE_URL)
else:
    delivery_log_repo = InMemoryDeliveryLogRepository()
```

### 12.2 Querying Logs in Tests

```python
from app.repositories import delivery_log_repo
from app.models import DeliveryStatus

# Get all failure logs for user 5
failures = delivery_log_repo.list_logs(
    DeliveryLogFilter(owner_id=5, status=DeliveryStatus.failure)
)

# Get recent logs for a reminder
from datetime import datetime, timedelta
recent = delivery_log_repo.list_logs(
    DeliveryLogFilter(
        reminder_id=10,
        since=datetime.utcnow() - timedelta(days=1)
    )
)
```
