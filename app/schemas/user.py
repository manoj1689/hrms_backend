from pydantic import BaseModel, EmailStr
from app.models.enums import UserRole


class UserBase(BaseModel):
    email: EmailStr
    first_name: str | None = None
    last_name: str | None = None
    phone: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None


class UserCreate(UserBase):
    tenant_id: int | None = None
    password: str


class UserUpdate(UserBase):
    password: str | None = None


class UserSelfUpdate(BaseModel):
    email: EmailStr | None = None
    first_name: str | None = None
    last_name: str | None = None
    phone: str | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class UserOut(UserBase):
    id: int
    tenant_id: int | None = None

    class Config:
        from_attributes = True
