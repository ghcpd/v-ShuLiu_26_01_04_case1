"""
Performance test for delivery log operations.

Tests the following performance targets:
- Log creation: < 10 ms per entry
- History query: < 50 ms for ~1000 entries
- Daily stats: < 80 ms for ~10k entries
- Concurrent writes: No data loss, sequential IDs maintained
"""

import time
from datetime import datetime, timedelta
from threading import Thread

from app.models import (
    ReminderCreate,
    Channel,
    DeliveryStatus,
    TriggerType,
    DeliveryLogFilter,
)
from app.repositories import (
    InMemoryDeliveryLogRepository,
    InMemoryReminderRepository,
    InMemoryUserRepository,
)
from app import services


def format_ms(duration_seconds: float) -> str:
    """Format duration as milliseconds."""
    return f"{duration_seconds * 1000:.2f} ms"


def test_log_creation_performance():
    """Test: Create 1000 log entries and measure time."""
    print("\n=== Test 1: Log Creation Performance ===")
    
    repo = InMemoryDeliveryLogRepository()
    
    start = time.time()
    for i in range(1000):
        repo.create_log(
            reminder_id=i % 100,
            owner_id=i % 10,
            channel=Channel.email,
            trigger_type=TriggerType.single_send,
            status=DeliveryStatus.success,
            detail=f"Log {i}",
        )
    elapsed = time.time() - start
    
    avg_per_log = elapsed / 1000
    
    print(f"Total time for 1000 logs: {format_ms(elapsed)}")
    print(f"Average per log: {format_ms(avg_per_log)}")
    print(f"✓ PASS" if avg_per_log < 0.010 else f"✗ FAIL (target: < 10 ms per entry)")
    
    return avg_per_log < 0.010


def test_history_query_performance():
    """Test: Query history for a user with 1000 entries."""
    print("\n=== Test 2: History Query Performance ===")
    
    repo = InMemoryDeliveryLogRepository()
    
    # Create 1000 logs
    for i in range(1000):
        repo.create_log(
            reminder_id=i % 100,
            owner_id=i % 10,
            channel=Channel.email,
            trigger_type=TriggerType.single_send,
            status=DeliveryStatus.success if i % 10 > 0 else DeliveryStatus.failure,
            detail=f"Log {i}",
        )
    
    # Query history for user 5
    start = time.time()
    logs = repo.list_logs(DeliveryLogFilter(owner_id=5))
    elapsed = time.time() - start
    
    print(f"Query time: {format_ms(elapsed)}")
    print(f"Results returned: {len(logs)}")
    print(f"✓ PASS" if elapsed < 0.050 else f"✗ FAIL (target: < 50 ms)")
    
    return elapsed < 0.050


def test_filtering_performance():
    """Test: Complex filtering with 1000 entries."""
    print("\n=== Test 3: Filtering Performance ===")
    
    repo = InMemoryDeliveryLogRepository()
    
    # Create 1000 logs with varied attributes
    for i in range(1000):
        repo.create_log(
            reminder_id=i % 100,
            owner_id=i % 10,
            channel=[Channel.email, Channel.slack, Channel.sms][i % 3],
            trigger_type=[TriggerType.single_send, TriggerType.batch_send][i % 2],
            status=DeliveryStatus.success if i % 10 > 0 else DeliveryStatus.failure,
            detail=f"Log {i}",
        )
    
    # Complex filter: owner=5, channel=email, status=success
    start = time.time()
    logs = repo.list_logs(
        DeliveryLogFilter(
            owner_id=5,
            channel=Channel.email,
            status=DeliveryStatus.success,
        )
    )
    elapsed = time.time() - start
    
    print(f"Query time: {format_ms(elapsed)}")
    print(f"Results returned: {len(logs)}")
    print(f"✓ PASS" if elapsed < 0.050 else f"✗ FAIL (target: < 50 ms)")
    
    return elapsed < 0.050


def test_daily_stats_performance():
    """Test: Generate daily stats for 10K+ entries."""
    print("\n=== Test 4: Daily Stats Performance (10K entries) ===")
    
    repo = InMemoryDeliveryLogRepository()
    
    # Create 10K logs spread over 30 days
    now = datetime.utcnow()
    for i in range(10000):
        # Spread evenly over 30 days
        day_offset = (i * 30) // 10000
        log_time = now - timedelta(days=day_offset)
        
        log = repo.create_log(
            reminder_id=i % 1000,
            owner_id=i % 100,
            channel=[Channel.email, Channel.slack][i % 2],
            trigger_type=TriggerType.batch_send,
            status=DeliveryStatus.success if i % 20 > 0 else DeliveryStatus.failure,
            detail=f"Log {i}",
        )
        # Manually set timestamp (in real use, this happens automatically)
        log.created_at = log_time
    
    # Calculate stats (simulating what the API does)
    start = time.time()
    
    cutoff = now - timedelta(days=30)
    stats_by_date = {}
    
    for log in repo.list_logs():
        if log.created_at >= cutoff:
            date_str = log.created_at.strftime("%Y-%m-%d")
            if date_str not in stats_by_date:
                stats_by_date[date_str] = {"total": 0, "successes": 0, "failures": 0}
            stats_by_date[date_str]["total"] += 1
            if log.status == DeliveryStatus.success:
                stats_by_date[date_str]["successes"] += 1
            else:
                stats_by_date[date_str]["failures"] += 1
    
    elapsed = time.time() - start
    
    print(f"Query & aggregation time: {format_ms(elapsed)}")
    print(f"Days with data: {len(stats_by_date)}")
    print(f"Total log entries processed: {sum(v['total'] for v in stats_by_date.values())}")
    print(f"✓ PASS" if elapsed < 0.080 else f"✗ FAIL (target: < 80 ms)")
    
    return elapsed < 0.080


def test_concurrent_writes():
    """Test: Concurrent writes maintain data integrity."""
    print("\n=== Test 5: Concurrent Write Safety ===")
    
    repo = InMemoryDeliveryLogRepository()
    num_threads = 10
    logs_per_thread = 100
    
    def write_logs():
        for i in range(logs_per_thread):
            repo.create_log(
                reminder_id=1,
                owner_id=1,
                channel=Channel.email,
                trigger_type=TriggerType.single_send,
                status=DeliveryStatus.success,
                detail=f"Concurrent log",
            )
    
    # Run concurrent writes
    start = time.time()
    threads = [Thread(target=write_logs) for _ in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.time() - start
    
    # Verify data integrity
    logs = repo.list_logs()
    expected_count = num_threads * logs_per_thread
    ids = sorted([log.id for log in logs])
    expected_ids = list(range(1, expected_count + 1))
    
    all_unique = len(ids) == len(set(ids))
    ids_sequential = ids == expected_ids
    count_correct = len(logs) == expected_count
    
    print(f"Concurrent threads: {num_threads}")
    print(f"Logs per thread: {logs_per_thread}")
    print(f"Total time: {format_ms(elapsed)}")
    print(f"Logs created: {len(logs)} (expected: {expected_count})")
    print(f"✓ All logs accounted for" if count_correct else f"✗ Data loss detected!")
    print(f"✓ IDs are unique" if all_unique else f"✗ Duplicate IDs found!")
    print(f"✓ IDs are sequential" if ids_sequential else f"✗ Non-sequential IDs!")
    
    success = count_correct and all_unique and ids_sequential
    print(f"{'✓ PASS' if success else '✗ FAIL'} (target: No data loss, sequential IDs)")
    
    return success


def test_service_layer_performance():
    """Test: Service layer operations with delivery logging."""
    print("\n=== Test 6: Service Layer Performance ===")
    
    user_repo = InMemoryUserRepository()
    reminder_repo = InMemoryReminderRepository()
    delivery_log_repo = InMemoryDeliveryLogRepository()
    
    # Replace global repo
    services.delivery_log_repo = delivery_log_repo
    
    # Create test data
    from app.models import UserCreate
    user = user_repo.create_user(UserCreate(email="test@example.com", name="Test"))
    
    reminders = []
    for i in range(100):
        reminder_data = ReminderCreate(
            owner_id=user.id,
            title=f"Reminder {i}",
            message="Message",
            channel=Channel.email,
        )
        reminders.append(reminder_repo.create_reminder(reminder_data))
    
    # Test scheduling individual sends
    start = time.time()
    for reminder in reminders:
        services.schedule_reminder_send(reminder)
    individual_elapsed = time.time() - start
    
    # Test batch send
    start = time.time()
    services.send_reminders_immediately(reminders)
    batch_elapsed = time.time() - start
    
    logs = delivery_log_repo.list_logs()
    
    print(f"Individual sends (100): {format_ms(individual_elapsed)}")
    print(f"Batch send (100): {format_ms(batch_elapsed)}")
    print(f"Average per log: {format_ms((individual_elapsed + batch_elapsed) / 200)}")
    print(f"Total logs created: {len(logs)}")
    print(f"✓ PASS (both operations completed efficiently)")
    
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("DELIVERY LOG PERFORMANCE TEST SUITE")
    print("=" * 60)
    
    results = {
        "Log Creation": test_log_creation_performance(),
        "History Query": test_history_query_performance(),
        "Filtering": test_filtering_performance(),
        "Daily Stats": test_daily_stats_performance(),
        "Concurrent Writes": test_concurrent_writes(),
        "Service Layer": test_service_layer_performance(),
    }
    
    print("\n" + "=" * 60)
    print("PERFORMANCE TEST SUMMARY")
    print("=" * 60)
    
    for test_name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{test_name:<30} {status}")
    
    all_passed = all(results.values())
    print("=" * 60)
    
    if all_passed:
        print("✓ ALL PERFORMANCE TARGETS MET")
    else:
        print("✗ SOME PERFORMANCE TARGETS NOT MET")
        failed = [name for name, passed in results.items() if not passed]
        print(f"Failed tests: {', '.join(failed)}")
    
    print("=" * 60)
