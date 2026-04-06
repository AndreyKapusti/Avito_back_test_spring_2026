from typing import Generic, TypeVar

from pydantic import Field

from src.schemas.base import CamelModel

T = TypeVar("T")


class ErrorDetail(CamelModel):
    code: str
    message: str


class ErrorResponse(CamelModel):
    error: ErrorDetail


class InternalErrorResponse(CamelModel):
    error: ErrorDetail = Field(
        default_factory=lambda: ErrorDetail(
            code="INTERNAL_ERROR", message="internal server error"
        )
    )


class Pagination(CamelModel):
    page: int = Field(..., description="Текущая страница (начиная с 1)")
    page_size: int = Field(..., description="Размер страницы")
    total: int = Field(..., description="Общее количество записей")


class PaginatedResponse(CamelModel, Generic[T]):
    items: list[T]
    pagination: Pagination
