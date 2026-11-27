from sqlalchemy import (
    DECIMAL,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.sql import func

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(100))
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="employee", server_default="employee")
    is_active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)

    # Ruta y huella digital (anti-fraude)
    image_path = Column(String(255), nullable=False)
    image_hash = Column(String(64), unique=True, index=True, nullable=False)

    status = Column(
        String(20),
        nullable=False,
        default="processing",
        server_default="processing",
        index=True,
    )

    # Datos financieros
    extracted_merchant = Column(String(255), nullable=True)
    extracted_date = Column(Date, nullable=True)
    original_amount = Column(DECIMAL(20, 2), nullable=True)
    original_currency = Column(String(3), nullable=False, default="COP", server_default="COP")
    exchange_rate = Column(DECIMAL(20, 4), nullable=False, default=1.0, server_default=text("1.0"))
    converted_amount_cop = Column(DECIMAL(20, 2), nullable=True)

    # Auditoría
    confidence_score = Column(Float, nullable=True)
    fraud_flag = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    rejection_reason = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
        onupdate=func.now(),
    )
