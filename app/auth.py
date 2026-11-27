from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas
from .database import get_db
from .logger import logger
from .security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    """
    Registra un usuario. El primer usuario del sistema obtiene rol `admin`
    (bootstrap); los siguientes se crean como `employee`.
    """
    email = str(payload.email).lower().strip()

    existing = db.query(models.User).filter(func.lower(models.User.email) == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El email ya está registrado.",
        )

    is_first_user = db.query(models.User).count() == 0
    user = models.User(
        email=email,
        full_name=(payload.full_name or "").strip() or None,
        hashed_password=hash_password(payload.password),
        role="admin" if is_first_user else "employee",
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        # Subida concurrente con el mismo email
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El email ya está registrado.",
        ) from None

    db.refresh(user)
    logger.info(f"👤 Usuario registrado: {user.email} ({user.role})")
    return user


@router.post("/login", response_model=schemas.TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Login compatible con OAuth2 (form: username=email, password=...)."""
    email = form_data.username.lower().strip()
    user = db.query(models.User).filter(func.lower(models.User.email) == email).first()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario inactivo.")

    logger.info(f"🔐 Login correcto: {user.email}")
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": user,
    }


@router.get("/me", response_model=schemas.UserResponse)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.get("/users", response_model=list[schemas.UserResponse])
def list_users(
    db: Session = Depends(get_db),
    _admin: models.User = Depends(require_admin),
) -> list[schemas.UserResponse]:
    """Listado de usuarios (solo administradores)."""
    return db.query(models.User).order_by(models.User.id).all()
