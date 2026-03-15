from functools import wraps
from fastapi import HTTPException, status
from app.models.user import UserRole

ROLE_PERMISSIONS = {
    UserRole.SUPER_ADMIN: {"*"},  # all
    UserRole.HR_ADMIN: {
        "employee:read", "employee:write", "employee:delete",
        "training:read", "reports:read"
    },
    UserRole.TRAINING_COORDINATOR: {
        "training:read", "training:write",
        "application:read", "nomination:write",
        "reports:read"
    },
    UserRole.RESEARCH_COORDINATOR: {
        "research:read", "research:write",
        "participant:read", "participant:write",
        "reports:read"
    },
    UserRole.APPROVER_L1: {
        "approval:read", "approval:write:l1",
        "employee:read", "training:read", "research:read"
    },
    UserRole.APPROVER_L2: {
        "approval:read", "approval:write:l2",
        "employee:read", "training:read", "research:read"
    },
    UserRole.EMPLOYEE: {
        "employee:read:self", "training:read",
        "application:write:self", "research:read"
    },
    UserRole.AUDITOR: {
        "employee:read", "training:read", "research:read",
        "reports:read", "audit:read"
    },
}

def require_permission(permission: str):
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, current_user=None, **kwargs):
            user_perms = ROLE_PERMISSIONS.get(current_user.role, set())
            if "*" not in user_perms and permission not in user_perms:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions"
                )
            return await func(*args, current_user=current_user, **kwargs)
        return wrapper
    return decorator