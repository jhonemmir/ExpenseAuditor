import os
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import Optional

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth, models, ocr_service, report_service, schemas, task_queue, utils
from .database import get_db
from .logger import logger
from .security import get_current_user


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.arq_pool = None

    if task_queue.QUEUE_ENABLED:
        try:
            application.state.arq_pool = await task_queue.create_redis_pool()
            logger.info("✅ Cola Redis conectada")
        except Exception as exc:
            logger.error(f"❌ No se pudo conectar a la cola Redis: {exc}")

    yield

    pool = application.state.arq_pool
    if pool is not None:
        try:
            close = getattr(pool, "aclose", None) or pool.close
            await close()
            logger.info("🔌 Cola Redis cerrada")
        except Exception as exc:
            logger.warning(f"No se pudo cerrar la cola Redis: {exc}")


app = FastAPI(
    title="Sistema de Auditoría de Gastos",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(auth.router)

# Orígenes permitidos configurables; el frontend se sirve desde el mismo host.
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(
        ","
    )
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", BASE_DIR / "uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

FRONTEND_DIR = BASE_DIR / "frontend"

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}

# Evita imágenes "bomba" de descompresión
Image.MAX_IMAGE_PIXELS = 40_000_000


if FRONTEND_DIR.is_dir():
    app.mount("/frontend", StaticFiles(directory=FRONTEND_DIR), name="frontend")


@app.get("/", include_in_schema=False)
def root():
    index = FRONTEND_DIR / "index.html"
    if index.is_file():
        return FileResponse(index)
    return JSONResponse({"mensaje": "API de Auditoría de Gastos", "docs": "/docs"})


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"estado_bd": "conectado", "status": "ok"}
    except Exception as exc:
        logger.error(f"Healthcheck de BD falló: {exc}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"estado_bd": "error", "detalle": str(exc)},
        )


def _validate_image(content: bytes, content_type: Optional[str], filename: Optional[str]) -> str:
    """Valida tamaño y tipo real de la imagen. Devuelve la extensión a usar."""
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="El archivo está vacío."
        )

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="El archivo supera el límite de 5 MB.",
        )

    suffix = Path(filename or "").suffix.lower()
    extension = ALLOWED_IMAGES.get(content_type or "")
    if not extension and suffix in ALLOWED_SUFFIXES:
        extension = ".jpg" if suffix in (".jpg", ".jpeg") else suffix

    if not extension:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Formato no soportado. Usa JPG, PNG o WebP.",
        )

    # Verificación real del contenido (el Content-Type se puede falsificar)
    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo no es una imagen válida.",
        ) from None

    return extension


@app.post("/expenses/", response_model=schemas.ExpenseResponse, status_code=201)
async def upload_expense(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    currency: str = Form(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    currency = currency.upper().strip()
    if currency not in {"COP", "USD", "EUR"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Moneda no soportada. Usa COP, USD o EUR.",
        )

    content = await file.read()
    extension = _validate_image(content, file.content_type, file.filename)

    image_hash = utils.calculate_image_hash(content)

    existing_expense = (
        db.query(models.Expense).filter(models.Expense.image_hash == image_hash).first()
    )
    if existing_expense:
        detail = (
            f"Duplicado detectado (ID: {existing_expense.id})."
            if current_user.role == "admin" or existing_expense.user_id == current_user.id
            else "Este recibo ya fue registrado."
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        )

    file_location = UPLOAD_DIR / f"{image_hash}{extension}"
    file_location.write_bytes(content)

    new_expense = models.Expense(
        user_id=current_user.id,
        image_path=str(file_location),
        image_hash=image_hash,
        status="processing",
        original_currency=currency,
        exchange_rate=1.0 if currency == "COP" else 0.0,
    )
    db.add(new_expense)

    try:
        db.commit()
    except IntegrityError:
        # Carrera entre dos subidas simultáneas del mismo archivo.
        # No borramos el archivo: la petición ganadora usa esa misma ruta.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicado detectado (subida concurrente).",
        ) from None
    except Exception:
        db.rollback()
        file_location.unlink(missing_ok=True)
        raise

    db.refresh(new_expense)
    new_expense.owner_email = current_user.email

    if task_queue.QUEUE_ENABLED:
        try:
            await task_queue.enqueue_receipt(
                getattr(app.state, "arq_pool", None),
                new_expense.id,
                str(file_location),
            )
            logger.info(f"📥 Gasto {new_expense.id} encolado en Redis")
        except Exception as exc:
            logger.error(f"❌ No se pudo encolar el gasto {new_expense.id}: {exc}")
            # No dejamos un registro a medias que bloquee un reintento por hash
            try:
                db.delete(new_expense)
                db.commit()
                file_location.unlink(missing_ok=True)
            except Exception:
                db.rollback()
                logger.exception(
                    f"No se pudo limpiar el gasto {new_expense.id} tras fallar el encolado"
                )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "El servicio de procesamiento no está disponible. "
                    "Intenta de nuevo en unos segundos."
                ),
            ) from exc
    else:
        # Fallback para desarrollo/tests sin Redis
        background_tasks.add_task(
            ocr_service.process_receipt_inline, new_expense.id, str(file_location)
        )

    return new_expense


@app.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Elimina un gasto propio (o cualquiera, si es admin) y su imagen."""
    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")

    if expense.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para eliminar este gasto.",
        )

    try:
        if expense.image_path:
            Path(expense.image_path).unlink(missing_ok=True)
    except Exception as exc:
        logger.error(f"No se pudo borrar el archivo {expense.image_path}: {exc}")

    db.delete(expense)
    db.commit()
    return None


@app.get("/expenses/", response_model=list[schemas.ExpenseResponse])
def read_expenses(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Historial de gastos: el admin ve todos; el empleado solo los suyos."""
    limit = min(max(limit, 1), 500)
    skip = max(skip, 0)

    query = db.query(models.Expense)
    if current_user.role != "admin":
        query = query.filter(models.Expense.user_id == current_user.id)

    expenses = query.order_by(models.Expense.id.desc()).offset(skip).limit(limit).all()

    if current_user.role == "admin":
        emails = {user.id: user.email for user in db.query(models.User).all()}
    else:
        emails = {current_user.id: current_user.email}

    for expense in expenses:
        expense.owner_email = emails.get(expense.user_id)

    return expenses


@app.get("/expenses/export/excel")
def export_expenses_excel(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Genera y descarga el reporte Excel (admin: todos; empleado: los suyos)."""
    user_id_filter = None if current_user.role == "admin" else current_user.id
    excel_file = report_service.generate_excel_report(db, user_id=user_id_filter)

    filename = "reporte_gastos_auditados.xlsx"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

    return StreamingResponse(
        excel_file,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )
