from pydantic import BaseModel
from datetime import datetime
from typing import Optional

# Esquema base (datos comunes)
class ExpenseBase(BaseModel):
    pass

class ExpenseResponse(ExpenseBase):
    id: int
    image_path: str
    image_hash: str
    status: str
    created_at: datetime
    
    class Config:
        from_attributes = True