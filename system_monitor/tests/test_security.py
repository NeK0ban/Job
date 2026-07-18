"""Tests for security package."""

import os
import tempfile

import pytest


# ===================== auth =====================


@pytest.fixture
def auth_db():
    db = os.path.join(tempfile.gettempdir(), "test_auth.db")
    if os.path.exists(db):
        os.unlink(db)
    yield db
    if os.path.exists(db):
        os.unlink(db)


def test_register_user(auth_db):
    from security.auth import Authenticator
    a = Authenticator(auth_db)
    uid = a.register_user("admin", "Secure123")
    assert uid > 0
    a.close()


def test_login_success(auth_db):
    from security.auth import Authenticator
    a = Authenticator(auth_db)
    a.register_user("admin", "Secure123")
    token = a.login("admin", "Secure123")
    assert token is not None
    assert len(token) > 0
    a.close()


def test_login_wrong_password(auth_db):
    from security.auth import Authenticator, InvalidCredentialsError
    a = Authenticator(auth_db)
    a.register_user("admin", "Secure123")
    with pytest.raises(InvalidCredentialsError):
        a.login("admin", "WrongPass")
    a.close()


def test_validate_token(auth_db):
    from security.auth import Authenticator
    a = Authenticator(auth_db)
    a.register_user("admin", "Secure123")
    token = a.login("admin", "Secure123")
    assert a.validate_token(token) == "admin"
    a.close()


def test_logout(auth_db):
    from security.auth import Authenticator
    a = Authenticator(auth_db)
    a.register_user("admin", "Secure123")
    token = a.login("admin", "Secure123")
    a.logout(token)
    assert a.validate_token(token) is None
    a.close()


def test_account_locking(auth_db):
    from security.auth import Authenticator, AccountLockedError
    a = Authenticator(auth_db)
    a.register_user("admin", "Secure123")
    for _ in range(3):
        try:
            a.login("admin", "WrongPass")
        except Exception:
            pass
    with pytest.raises(AccountLockedError):
        a.login("admin", "Secure123")
    a.close()


def test_change_password(auth_db):
    from security.auth import Authenticator
    a = Authenticator(auth_db)
    a.register_user("admin", "Secure123")
    a.change_password("admin", "Secure123", "NewPass456")
    token = a.login("admin", "NewPass456")
    assert token is not None
    a.close()


# ===================== encryption =====================


def test_encrypt_decrypt():
    from security.encryption import Encryptor
    e = Encryptor()
    original = "hello world 123"
    encrypted = e.encrypt_string(original)
    assert encrypted != original
    decrypted = e.decrypt_string(encrypted)
    assert decrypted == original


def test_encrypt_empty():
    from security.encryption import Encryptor
    e = Encryptor()
    encrypted = e.encrypt_string("")
    decrypted = e.decrypt_string(encrypted)
    assert decrypted == ""


def test_encrypt_unicode():
    from security.encryption import Encryptor
    e = Encryptor()
    original = "Привет мир 你好"
    encrypted = e.encrypt_string(original)
    decrypted = e.decrypt_string(encrypted)
    assert decrypted == original


# ===================== process_guard =====================


def test_guard_add_rule():
    from security.process_guard import ProcessGuard, GuardRule
    pg = ProcessGuard()
    pg.add_rule(GuardRule(process_name="test.exe"))
    assert pg.is_guarded("test.exe")


def test_guard_not_protected():
    from security.process_guard import ProcessGuard
    pg = ProcessGuard()
    assert pg.is_guarded("notepad.exe") is False


def test_guard_multiple_rules():
    from security.process_guard import ProcessGuard, GuardRule
    pg = ProcessGuard()
    pg.add_rule(GuardRule(process_name="a.exe"))
    pg.add_rule(GuardRule(process_name="b.exe"))
    assert pg.is_guarded("a.exe")
    assert pg.is_guarded("b.exe")
    assert pg.is_guarded("c.exe") is False


# ===================== audit_log =====================


def test_audit_log_entries():
    from security.audit_log import AuditLogger
    al = AuditLogger()
    al.log("admin", "login", "/auth")
    entries = al.get_entries()
    assert len(entries) >= 1
    assert entries[-1].action == "login"


def test_audit_log_multiple():
    from security.audit_log import AuditLogger
    al = AuditLogger()
    al.log("admin", "login", "/auth")
    al.log("admin", "logout", "/auth")
    al.log("admin", "kill", "/process/123")
    entries = al.get_entries()
    assert len(entries) >= 3


# ===================== validator =====================


def test_validate_pid_valid():
    from security.validator import Validator
    v = Validator()
    v.validate_pid(123)


def test_validate_pid_zero():
    from security.validator import Validator
    v = Validator()
    v.validate_pid(0)


def test_validate_pid_negative():
    from security.validator import Validator
    from utils.exceptions import ValidationError
    v = Validator()
    with pytest.raises(ValidationError):
        v.validate_pid(-1)


def test_validate_pid_type_error():
    from security.validator import Validator
    from utils.exceptions import ValidationError
    v = Validator()
    with pytest.raises(ValidationError):
        v.validate_pid("abc")


def test_validate_username_valid():
    from security.validator import Validator
    v = Validator()
    v.validate_username("admin123")


def test_validate_username_too_short():
    from security.validator import Validator
    from utils.exceptions import ValidationError
    v = Validator()
    with pytest.raises(ValidationError):
        v.validate_username("ab")


def test_validate_password_valid():
    from security.validator import Validator
    v = Validator()
    v.validate_password("12345678")


def test_validate_password_too_short():
    from security.validator import Validator
    from utils.exceptions import ValidationError
    v = Validator()
    with pytest.raises(ValidationError):
        v.validate_password("1234")


def test_validate_percent_valid():
    from security.validator import Validator
    v = Validator()
    v.validate_percent(50.0)


def test_validate_percent_out_of_range():
    from security.validator import Validator
    from utils.exceptions import ValidationError
    v = Validator()
    with pytest.raises(ValidationError):
        v.validate_percent(150.0)


# ===================== permissions =====================


def test_permission_admin():
    from security.permissions import PermissionManager, Permission
    pm = PermissionManager()
    pm.assign_role("admin", "admin")
    assert pm.has_permission("admin", Permission.ADMIN)


def test_permission_viewer():
    from security.permissions import PermissionManager, Permission
    pm = PermissionManager()
    pm.assign_role("viewer", "viewer")
    assert pm.has_permission("viewer", Permission.READ)
    assert not pm.has_permission("viewer", Permission.ADMIN)


def test_permission_operator():
    from security.permissions import PermissionManager, Permission
    pm = PermissionManager()
    pm.assign_role("operator", "operator")
    assert pm.has_permission("operator", Permission.READ)
    assert pm.has_permission("operator", Permission.WRITE)
    assert not pm.has_permission("operator", Permission.ADMIN)


def test_permission_no_role():
    from security.permissions import PermissionManager, Permission
    pm = PermissionManager()
    assert pm.has_permission("unknown", Permission.READ) is False


def test_get_role():
    from security.permissions import PermissionManager
    pm = PermissionManager()
    pm.assign_role("admin", "admin")
    assert pm.get_role("admin") == "admin"
    assert pm.get_role("unknown") is None
