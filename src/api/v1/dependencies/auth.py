from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import decode_access_token, get_user_by_id
from src.schemas.common import ErrorResponse

# 👇 Добавляем auto_error=False
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
):
    """Get current user from JWT token"""
    # 👇 Обрабатываем случай отсутствия токена
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorResponse(
                error={"code": "UNAUTHORIZED", "message": "Not authenticated"}
            ).dict(),
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    payload = decode_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorResponse(
                error={"code": "UNAUTHORIZED", "message": "Invalid or expired token"}
            ).dict(),
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("user_id")
    role = payload.get("role")

    if not user_id or not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorResponse(
                error={"code": "UNAUTHORIZED", "message": "Invalid token payload"}
            ).dict(),
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await get_user_by_id(db, UUID(user_id))

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorResponse(
                error={"code": "UNAUTHORIZED", "message": "User not found"}
            ).dict(),
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_active_user(current_user=Depends(get_current_user)):
    """Get current active user"""
    return current_user


def require_admin(current_user=Depends(get_current_user)):
    """Require admin role"""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error={"code": "FORBIDDEN", "message": "Admin role required"}
            ).dict(),
        )
    return current_user


def require_user(current_user=Depends(get_current_user)):
    """Require user role (not admin)"""
    if current_user.role != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorResponse(
                error={"code": "FORBIDDEN", "message": "User role required"}
            ).dict(),
        )
    return current_user
