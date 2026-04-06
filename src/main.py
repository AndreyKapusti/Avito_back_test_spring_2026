import asyncio
import logging
import sys
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from jose import JWTError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.api.api import api_router
from src.core.config import settings
from src.core.database import AsyncSessionLocal
from src.core.security import get_password_hash

# Windows fix for asyncio
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Настраиваем логирование
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


def format_validation_error(exc: RequestValidationError) -> str:
    """Форматирует ошибки валидации в человекочитаемое сообщение"""
    errors = []

    for error in exc.errors():
        # Получаем путь к полю (исключаем "body" из пути)
        loc = error["loc"]
        if loc and loc[0] == "body" and len(loc) > 1:
            field_path = " -> ".join(str(l) for l in loc[1:])
        elif loc:
            field_path = " -> ".join(str(l) for l in loc)
        else:
            field_path = "unknown"

        error_type = error["type"]
        msg = error["msg"]

        # Создаём понятные сообщения для разных типов ошибок
        if error_type == "missing":
            errors.append(f"Field '{field_path}' is required")
        elif error_type == "string_too_short":
            min_length = error.get("ctx", {}).get("min_length", 1)
            errors.append(
                f"Field '{field_path}' must be at least {min_length} characters"
            )
        elif error_type == "string_too_long":
            max_length = error.get("ctx", {}).get("max_length")
            errors.append(
                f"Field '{field_path}' must be at most {max_length} characters"
            )
        elif error_type == "greater_than_equal":
            min_value = error.get("ctx", {}).get("ge")
            errors.append(
                f"Field '{field_path}' must be greater than or equal to {min_value}"
            )
        elif error_type == "less_than_equal":
            max_value = error.get("ctx", {}).get("le")
            errors.append(
                f"Field '{field_path}' must be less than or equal to {max_value}"
            )
        elif error_type == "int_parsing":
            errors.append(f"Field '{field_path}' must be a valid integer")
        elif error_type == "uuid_parsing":
            errors.append(f"Field '{field_path}' must be a valid UUID")
        elif error_type == "bool_parsing":
            errors.append(f"Field '{field_path}' must be a valid boolean")
        elif error_type == "enum":
            allowed = error.get("ctx", {}).get("enum_values", [])
            errors.append(
                f"Field '{field_path}' must be one of: {', '.join(str(a) for a in allowed)}"
            )
        else:
            # Для остальных ошибок используем стандартное сообщение
            errors.append(f"Field '{field_path}': {msg}")

    # Возвращаем первое сообщение об ошибке
    return errors[0] if errors else "Validation failed"


async def create_user_if_not_exists(
    db, user_id: str, email: str, password: str, role: str, user_type: str
):
    """Создание пользователя с использованием ON CONFLICT (без updated_at)"""
    try:
        # Используем raw SQL без updated_at
        query = text(
            """
            INSERT INTO users (id, email, hashed_password, role, created_at)
            VALUES (:id, :email, :hashed_password, :role, NOW())
            ON CONFLICT (id) DO NOTHING
            RETURNING id
        """
        )

        result = await db.execute(
            query,
            {
                "id": uuid.UUID(user_id),
                "email": email,
                "hashed_password": get_password_hash(password),
                "role": role,
            },
        )

        if result.rowcount > 0:
            logger.info(f"✅ Created {user_type}: {email}")
            return True
        else:
            logger.info(f"ℹ️ {user_type} already exists: {email}")
            return False

    except IntegrityError:
        logger.warning(
            f"⚠️ {user_type} integrity error (likely already exists): {email}"
        )
        return False
    except Exception as e:
        logger.error(f"❌ Unexpected error creating {user_type}: {e}")
        return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown events"""

    logger.info(f"🚀 Starting {settings.PROJECT_NAME} v{settings.VERSION}")

    # Инициализация пользователей с обработкой конкурентности
    async with AsyncSessionLocal() as db:
        async with db.begin():
            # Создаем админа
            await create_user_if_not_exists(
                db=db,
                user_id=settings.ADMIN_USER_ID,
                email=settings.ADMIN_EMAIL,
                password="admin123",
                role="admin",
                user_type="Admin",
            )

            # Создаем обычного пользователя
            await create_user_if_not_exists(
                db=db,
                user_id=settings.USER_USER_ID,
                email=settings.USER_EMAIL,
                password="user123",
                role="user",
                user_type="User",
            )

    logger.info("📊 Metrics available at /api/v1/metrics/dashboard")
    logger.info("📚 API Docs available at /docs")

    yield

    # Shutdown
    logger.info(f"👋 Shutting down {settings.PROJECT_NAME}")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url="/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)


# Глобальный обработчик HTTP исключений
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """
    Обработка HTTP исключений в формате OpenAPI.
    Приоритет:
    1. Если ошибка уже в формате {error: {code, message}} - сохраняем как есть
    2. Иначе преобразуем в стандартный формат с общими кодами
    """

    # Случай 1: ошибка уже структурирована (из бизнес-логики)
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        error_detail = exc.detail["error"]
        if "code" in error_detail and "message" in error_detail:
            # Сохраняем оригинальный специфичный код (SLOT_NOT_FOUND, BOOKING_NOT_FOUND и т.д.)
            logger.warning(
                f"HTTP {exc.status_code}: {error_detail['code']} - {error_detail['message']}"
            )
            return JSONResponse(
                status_code=exc.status_code, content={"error": error_detail}
            )

    # Случай 2: стандартная HTTP ошибка (например, из middleware или dependencies)
    # Используем общие коды для стандартных ситуаций
    error_code_map = {
        400: "INVALID_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        500: "INTERNAL_ERROR",
    }

    error_code = error_code_map.get(exc.status_code, "INTERNAL_ERROR")

    # Извлекаем сообщение из разных форматов detail
    if isinstance(exc.detail, str):
        message = exc.detail
    elif isinstance(exc.detail, dict):
        message = exc.detail.get("message", str(exc.detail))
    else:
        message = str(exc.detail)

    # Специальная обработка для аутентификации
    if exc.status_code == 401 or (
        exc.status_code == 403 and message == "Not authenticated"
    ):
        error_code = "UNAUTHORIZED"
        message = "Invalid or expired token"

    logger.warning(f"HTTP {exc.status_code}: {error_code} - {message}")

    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": error_code, "message": message}},
    )


# Глобальный обработчик ошибок валидации (422 -> 400)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Преобразуем 422 ошибки валидации в 400 с форматом как в OpenAPI спецификации"""
    error_message = format_validation_error(exc)

    logger.warning(f"Validation error: {error_message}")

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": {"code": "INVALID_REQUEST", "message": error_message}},
    )


# Обработчик ошибок JWT (для auth)
@app.exception_handler(JWTError)
async def jwt_exception_handler(request: Request, exc: JWTError):
    """Обработка ошибок JWT"""
    logger.warning(f"JWT error: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={
            "error": {"code": "UNAUTHORIZED", "message": "Invalid or expired token"}
        },
        headers={"WWW-Authenticate": "Bearer"},
    )


# Общий обработчик для необработанных исключений
@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Обработка всех непредвиденных ошибок"""
    logger.error(f"Unexpected error: {type(exc).__name__}: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {"code": "INTERNAL_ERROR", "message": "internal server error"}
        },
    )


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(api_router, prefix="")


@app.get("/_info")
async def info():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
    }
