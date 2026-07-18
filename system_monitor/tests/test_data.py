"""Tests for data package."""

import os
import tempfile
from datetime import datetime, timedelta, timezone

import pytest


@pytest.fixture
def storage_db():
    db = os.path.join(tempfile.gettempdir(), "test_storage.db")
    if os.path.exists(db):
        os.unlink(db)
    yield db
    if os.path.exists(db):
        os.unlink(db)


# ===================== storage: system_stats =====================


def test_insert_system_stats(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    sid = s.insert_system_stats({"cpu_usage": 45.2, "ram_usage": 67.8})
    assert sid > 0
    s.close()


def test_insert_system_stats_empty(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    sid = s.insert_system_stats({})
    assert sid > 0
    s.close()


def test_insert_system_stats_partial(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    sid = s.insert_system_stats({"cpu_usage": 50.0, "disk_read": 1024})
    assert sid > 0
    s.close()


def test_get_stats_by_period(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_system_stats({"cpu_usage": 45.0})
    now = datetime.now(timezone.utc)
    rows = s.get_stats_by_period(now - timedelta(hours=1), now)
    assert len(rows) >= 1
    assert "cpu_usage" in rows[0]
    s.close()


def test_get_stats_empty(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    now = datetime.now(timezone.utc)
    rows = s.get_stats_by_period(now - timedelta(hours=1), now)
    assert len(rows) == 0
    s.close()


# ===================== storage: process_snapshots =====================


def test_insert_process_snapshot(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    count = s.insert_process_snapshot([
        {"pid": 1, "name": "python", "status": "running", "cpu_percent": 5.0, "memory_percent": 2.0},
        {"pid": 2, "name": "node", "status": "sleeping", "cpu_percent": 0.5, "memory_percent": 1.0},
    ])
    assert count == 2
    s.close()


def test_insert_process_snapshot_empty(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    count = s.insert_process_snapshot([])
    assert count == 0
    s.close()


def test_get_process_snapshots(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_process_snapshot([{"pid": 1, "name": "python", "status": "running"}])
    now = datetime.now(timezone.utc)
    rows = s.get_process_snapshots(now - timedelta(hours=1), now)
    assert len(rows) >= 1
    s.close()


def test_get_process_snapshots_by_pid(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_process_snapshot([
        {"pid": 1, "name": "a"},
        {"pid": 2, "name": "b"},
    ])
    now = datetime.now(timezone.utc)
    rows = s.get_process_snapshots(now - timedelta(hours=1), now, pid=1)
    assert all(r["pid"] == 1 for r in rows)
    s.close()


# ===================== storage: users =====================


def test_insert_user(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    uid = s.insert_user("testuser", "hash123")
    assert uid > 0
    s.close()


def test_get_user(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_user("testuser", "hash123")
    user = s.get_user("testuser")
    assert user is not None
    assert user["username"] == "testuser"
    s.close()


def test_get_user_not_found(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    user = s.get_user("nonexistent")
    assert user is None
    s.close()


def test_update_user(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_user("testuser", "hash123")
    result = s.update_user("testuser", failed_attempts=3)
    assert result is True
    user = s.get_user("testuser")
    assert user["failed_attempts"] == 3
    s.close()


def test_update_user_invalid_field(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_user("testuser", "hash123")
    with pytest.raises(ValueError):
        s.update_user("testuser", cpu_usage=50)
    s.close()


def test_update_user_not_found(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    result = s.update_user("nonexistent", failed_attempts=1)
    assert result is False
    s.close()


def test_delete_user(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_user("testuser", "hash123")
    result = s.delete_user("testuser")
    assert result is True
    assert s.get_user("testuser") is None
    s.close()


def test_delete_user_not_found(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    result = s.delete_user("nonexistent")
    assert result is False
    s.close()


def test_list_users(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_user("user1", "hash1")
    s.insert_user("user2", "hash2")
    users = s.list_users()
    assert len(users) >= 2
    s.close()


def test_duplicate_username(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_user("dup", "hash1")
    with pytest.raises(Exception):
        s.insert_user("dup", "hash2")
    s.close()


# ===================== storage: audit_log =====================


def test_insert_audit_log(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    lid = s.insert_audit_log("login", user_id=1, username="admin", details="success")
    assert lid > 0
    s.close()


def test_get_audit_log(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_audit_log("login", username="admin")
    s.insert_audit_log("logout", username="admin")
    logs = s.get_audit_log()
    assert len(logs) >= 2
    s.close()


def test_get_audit_log_filter_action(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_audit_log("login", username="admin")
    s.insert_audit_log("logout", username="admin")
    logs = s.get_audit_log(action="login")
    assert all(l["action"] == "login" for l in logs)
    s.close()


# ===================== storage: cleanup =====================


def test_cleanup(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_system_stats({"cpu_usage": 50.0})
    result = s.cleanup_old_data(days=0)
    assert "system_stats" in result
    assert "process_snapshots" in result
    assert "audit_log" in result
    s.close()


# ===================== storage: stats =====================


def test_get_table_stats(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_system_stats({"cpu_usage": 50.0})
    stats = s.get_table_stats()
    assert "system_stats" in stats
    assert stats["system_stats"] >= 1
    s.close()


def test_get_db_size(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    size = s.get_db_size()
    assert size > 0
    s.close()


def test_vacuum(storage_db):
    from data.storage import Storage
    s = Storage(storage_db)
    s.insert_system_stats({"cpu_usage": 50.0})
    s.vacuum()
    s.close()


# ===================== storage: thread safety =====================


def test_concurrent_access(storage_db):
    import threading
    from data.storage import Storage
    s = Storage(storage_db)
    errors = []

    def worker():
        try:
            for i in range(10):
                s.insert_system_stats({"cpu_usage": float(i)})
        except Exception as e:
            errors.append(str(e))

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(errors) == 0
    s.close()
