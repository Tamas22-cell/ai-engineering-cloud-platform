import logging

from fastapi import Depends, HTTPException, status
from models.user import User
from core.dependencies import get_current_user
from core.audit import save_audit_event

logger = logging.getLogger(__name__)

ROLES = frozenset({"admin", "developer", "viewer"})


def require_role(*allowed_roles: str):
    allowed = frozenset(allowed_roles)

    if not allowed or allowed - ROLES:
        raise ValueError("Invalid allowed roles")

    async def dependency(
        user: User = Depends(get_current_user),
    ):
        if user.role not in allowed:
            try:
                await save_audit_event(
                    event_type="rbac_access_denied",
                    user_id=str(user.id),
                )
            except Exception as exc:
                logger.warning("RBAC audit write failed: error_type=%s", type(exc).__name__)

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        return user

    return dependency
