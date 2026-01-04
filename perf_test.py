#!/usr/bin/env python3
"""
Performance test for Delivery History & Log System
Tests loading, querying, and writing performance against targets.
"""

import time
from datetime import datetime, timedelta
from app.models import DeliveryLog, DeliveryStatus, TriggerType, Channel
from app.repositories import InMemoryDeliveryLogRepository


def create_sample_logs(repo: InMemoryDeliveryLogRepository, count: int):
    """Create sample delivery logs for testing."""
    for i in range(count):
        status = DeliveryStatus.success if i % 10 != 0 else DeliveryStatus.failure  # 90% success rate
        channel = Channel.email if i % 3 == 0 else Channel.slack
        trigger = TriggerType.single if i % 2 == 0 else TriggerType.batch
        created_at = datetime.utcnow() - timedelta(seconds=i*10)  # Spread over time

        log = DeliveryLog(
            id=i+1,
            reminder_id=i % 100 + 1,  # 100 reminders
            owner_id=i % 10 + 1,      # 10 users
            channel=channel,
            trigger_type=trigger,
            status=status,
            detail=f"Sample log {i+1}",
            created_at=created_at
        )
        repo._logs[i+1] = log
    repo._next_id = count + 1


def test_loading_performance():
    """Test loading/reconstructing 10,000 logs."""
    print("Testing loading performance (10,000 logs)...")
    repo = InMemoryDeliveryLogRepository()

    start_time = time.time()
    create_sample_logs(repo, 10000)
    load_time = time.time() - start_time

    print(".2f")
    assert load_time < 0.08, f"Loading too slow: {load_time:.3f}s"
    print("✓ Passed")


def test_query_performance():
    """Test querying performance for 10,000 logs."""
    print("Testing query performance...")
    repo = InMemoryDeliveryLogRepository()
    create_sample_logs(repo, 10000)

    # Test user history query
    start_time = time.time()
    logs = repo.get_logs_for_user(1)
    query_time = time.time() - start_time
    print(".2f")
    assert query_time < 0.05, f"Query too slow: {query_time:.3f}s"

    # Test reminder history query
    start_time = time.time()
    logs = repo.get_logs_for_reminder(1)
    query_time = time.time() - start_time
    print(".2f")
    assert query_time < 0.05, f"Query too slow: {query_time:.3f}s"

    print("✓ Passed")


def test_write_performance():
    """Test write performance."""
    print("Testing write performance...")
    repo = InMemoryDeliveryLogRepository()

    start_time = time.time()
    for i in range(100):
        repo.create_log(
            reminder_id=1,
            owner_id=1,
            channel=Channel.email,
            trigger_type=TriggerType.single,
            status=DeliveryStatus.success,
            detail="Performance test log"
        )
    write_time = time.time() - start_time

    avg_write_time = write_time / 100
    print(".2f")
    assert avg_write_time < 0.01, f"Writes too slow: {avg_write_time:.3f}s per write"
    print("✓ Passed")


def test_concurrent_access():
    """Basic concurrent access test (single-threaded approximation)."""
    print("Testing concurrent access safety...")
    import threading

    repo = InMemoryDeliveryLogRepository()
    errors = []

    def worker(worker_id):
        try:
            for i in range(100):
                repo.create_log(
                    reminder_id=worker_id,
                    owner_id=worker_id,
                    channel=Channel.email,
                    trigger_type=TriggerType.single,
                    status=DeliveryStatus.success,
                    detail=f"Worker {worker_id} log {i}"
                )
        except Exception as e:
            errors.append(e)

    threads = []
    for i in range(5):
        t = threading.Thread(target=worker, args=(i+1,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    if errors:
        raise Exception(f"Concurrent access errors: {errors}")

    total_logs = len(repo._logs)
    assert total_logs == 500, f"Expected 500 logs, got {total_logs}"
    print("✓ Passed")


if __name__ == "__main__":
    print("Running Delivery History & Log System Performance Tests")
    print("=" * 60)

    try:
        test_loading_performance()
        test_query_performance()
        test_write_performance()
        test_concurrent_access()

        print("=" * 60)
        print("All performance tests passed! ✓")

    except Exception as e:
        print(f"Performance test failed: {e}")
        exit(1)