"""RBAC regression tests: deny unauthorized roles and accept authorized roles."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from core.rbac import require_role


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["viewer", "developer"])
async def test_admin_only_rejects_non_admin(role):
    check = require_role("admin")
    with pytest.raises(HTTPException) as exc:
        await check(user=SimpleNamespace(role=role))
    assert exc.value.status_code == 403
    assert exc.value.detail == "Insufficient permissions"


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["admin", "developer", "viewer"])
async def test_authorized_roles_are_accepted(role):
    check = require_role("admin", "developer", "viewer")
    user = SimpleNamespace(role=role)
    assert await check(user=user) is user


@pytest.mark.asyncio
async def test_viewer_cannot_access_developer_only():
    check = require_role("admin", "developer")
    with pytest.raises(HTTPException) as exc:
        await check(user=SimpleNamespace(role="viewer"))
    assert exc.value.status_code == 403


def test_invalid_role_configuration_is_rejected():
    with pytest.raises(ValueError):
        require_role("superuser")
    with pytest.raises(ValueError):
        require_role()


@pytest.mark.asyncio
async def test_denial_survives_audit_failure_without_logging_private_details(monkeypatch, caplog):
    from unittest.mock import AsyncMock
    from core import rbac
    audit = AsyncMock(side_effect=RuntimeError("private synthetic audit detail"))
    monkeypatch.setattr(rbac, "save_audit_event", audit)
    with pytest.raises(HTTPException) as exc:
        await require_role("admin")(user=SimpleNamespace(id="fixture", role="viewer"))
    assert exc.value.status_code == 403
    audit.assert_awaited_once_with(event_type="rbac_access_denied", user_id="fixture")
    assert "error_type=RuntimeError" in caplog.text
    assert "private synthetic audit detail" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["", "Admin", "superuser", None])
async def test_unknown_roles_denied(monkeypatch, role):
    from unittest.mock import AsyncMock
    from core import rbac
    audit = AsyncMock()
    monkeypatch.setattr(rbac, "save_audit_event", audit)
    with pytest.raises(HTTPException) as exc:
        await require_role("admin", "developer", "viewer")(user=SimpleNamespace(id="fixture", role=role))
    assert exc.value.status_code == 403
    audit.assert_awaited_once()


@pytest.mark.asyncio
async def test_allowed_role_does_not_write_denial_audit(monkeypatch):
    from unittest.mock import AsyncMock
    from core import rbac
    audit = AsyncMock()
    monkeypatch.setattr(rbac, "save_audit_event", audit)
    user = SimpleNamespace(id="fixture", role="developer")
    assert await require_role("developer")(user=user) is user
    audit.assert_not_awaited()
