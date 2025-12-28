from sqlalchemy import Column, Integer, String, Boolean, DECIMAL, Date, Float, Text, ForeignKey, DateTime
from sqlalchemy.sql import func
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    full_name = Column(String)
    role = Column(String, default="employee")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    
    # Ruta y Huella Digital (Anti-Fraude)
    image_path = Column(String, nullable=False)
    image_hash = Column(String, index=True, nullable=False)
    
    status = Column(String, default="processing", index=True)
    
    # Datos Financieros
    extracted_merchant = Column(String, nullable=True)
    extracted_date = Column(Date, nullable=True)
    original_amount = Column(DECIMAL(20, 2), nullable=True) 
    original_currency = Column(String, default="COP")
    exchange_rate = Column(DECIMAL(20, 4), default=1.0)
    converted_amount_cop = Column(DECIMAL(20, 2), nullable=True) 
    
    # Auditoría
    confidence_score = Column(Float, nullable=True)
    fraud_flag = Column(Boolean, default=False)
    rejection_reason = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())