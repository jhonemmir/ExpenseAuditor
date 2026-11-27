from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Autenticación ----------
class UserCreate(BaseModel):
    email: EmailStr
    full_name: Optional[str] = Field(default=None, max_length=100)
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------- Gastos ----------
class ExpenseBase(BaseModel):
    pass


class ExpenseResponse(ExpenseBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int] = None
    owner_email: Optional[str] = None
    image_hash: str
    status: str
    created_at: datetime

    extracted_merchant: Optional[str] = None
    extracted_date: Optional[date] = None
    original_amount: Optional[float] = None
    original_currency: Optional[str] = None
    converted_amount_cop: Optional[float] = None
    exchange_rate: Optional[float] = None
    confidence_score: Optional[float] = None
    fraud_flag: Optional[bool] = None
    rejection_reason: Optional[str] = None
    updated_at: Optional[datetime] = None
