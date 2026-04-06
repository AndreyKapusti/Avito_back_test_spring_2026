import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.database import get_db
from src.core.security import (
    create_access_token,
    get_password_hash,
    get_user_by_email,
    verify_password,
)
from src.models.user import User
from src.schemas.auth import DummyLoginRequest, LoginRequest, RegisterRequest, Token
from src.schemas.common import ErrorResponse
from src.schemas.user import User as UserSchema

# Создаем логгер
logger = logging.getLogger(__name__)


router = APIRouter()


@router.post("/dummyLogin", response_model=Token)
async def dummy_login(request: DummyLoginRequest):
    """
    Get test JWT by role (admin/user).
    Returns fixed UUID for each role for stable testing.
    """
    if request.role == "admin":
        user_id = settings.ADMIN_USER_ID
        email = settings.ADMIN_EMAIL
    elif request.role == "user":
        user_id = settings.USER_USER_ID
        email = settings.USER_EMAIL
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error={
                    "code": "INVALID_REQUEST",
                    "message": "Invalid role. Must be 'admin' or 'user'",
                }
            ).dict(),
        )

    token = create_access_token(
        data={"user_id": user_id, "role": request.role, "email": email}
    )

    return Token(token=token)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Register new user (optional task).
    Creates user with hashed password.
    """
    # Check if user exists
    existing_user = await get_user_by_email(db, request.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error={"code": "INVALID_REQUEST", "message": "Email already registered"}
            ).dict(),
        )

    # Create new user
    hashed_password = get_password_hash(request.password)
    user = User(
        email=request.email,
        hashed_password=hashed_password,
        role=request.role,
    )

    db.add(user)
    await db.commit()
    await db.refresh(user)

    return {
        "user": UserSchema(
            id=user.id, email=user.email, role=user.role, created_at=user.created_at
        )
    }


@router.post("/login", response_model=Token)
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    Login with email and password (optional task).
    Returns JWT token.
    """
    user = await get_user_by_email(db, request.email)

    if not user or not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorResponse(
                error={"code": "UNAUTHORIZED", "message": "Invalid credentials"}
            ).dict(),
        )

    if not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ErrorResponse(
                error={"code": "UNAUTHORIZED", "message": "Invalid credentials"}
            ).dict(),
        )

    token = create_access_token(
        data={"user_id": str(user.id), "role": user.role, "email": user.email}
    )

    return Token(token=token)
