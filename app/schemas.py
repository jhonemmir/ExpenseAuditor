from pydantic import BaseModel
from datetime import datetime
from typing import Optional

# Esquema base
class ExpenseBase(BaseModel):
    pass

class ExpenseResponse(ExpenseBase):
    id: int
    image_path: str
    image_hash: str
    status: str
    created_at: datetime
    
    extracted_merchant: Optional[str] = None
    original_amount: Optional[float] = None
    original_currency: Optional[str] = None
    converted_amount_cop: Optional[float] = None
    exchange_rate: Optional[float] = None
    rejection_reason: Optional[str] = None

    class Config:
        from_attributes = True