from pydantic import BaseModel, EmailStr, Field


class Token(BaseModel):
    token: str


class DummyLoginRequest(BaseModel):
    role: str = Field(..., pattern="^(admin|user)$")


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)
    role: str = Field(..., pattern="^(admin|user)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
