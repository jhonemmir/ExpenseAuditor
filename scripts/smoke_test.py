"""Smoke test E2E para CI: auth + cola + OCR + Excel.

Requiere la API y el worker ARQ corriendo, PostgreSQL y Redis disponibles,
y el paquete de idioma español de Tesseract instalado.
"""

import io
import os
import time

import httpx
from PIL import Image, ImageDraw, ImageFont

BASE_URL = os.getenv("SMOKE_BASE_URL", "http://127.0.0.1:8000")
PASSWORD = "clave-segura-123"
TIMEOUT_SECONDS = 90


def register(client: httpx.Client, email: str) -> None:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": "CI Smoke"},
    )
    assert response.status_code == 201, response.text


def login(client: httpx.Client, email: str) -> str:
    response = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def receipt_png() -> bytes:
    image = Image.new("RGB", (700, 420), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=42)
    lines = [
        "TIENDA CI",
        "NIT 123.456-7",
        "SUBTOTAL 100.00",
        "IVA 19.00",
        "TOTAL A PAGAR $ 119.00",
    ]
    for index, line in enumerate(lines):
        draw.text((30, 30 + index * 70), line, fill="black", font=font)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def main() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=20.0) as client:
        assert client.get("/health").status_code == 200

        register(client, "admin@example.com")
        register(client, "emp1@example.com")
        register(client, "emp2@example.com")

        token1 = login(client, "emp1@example.com")
        token2 = login(client, "emp2@example.com")

        response = client.post(
            "/expenses/",
            headers=auth(token1),
            files={"file": ("recibo.png", receipt_png(), "image/png")},
            data={"currency": "COP"},
        )
        assert response.status_code == 201, response.text
        expense_id = response.json()["id"]

        deadline = time.time() + TIMEOUT_SECONDS
        item = None
        while time.time() < deadline:
            response = client.get("/expenses/", headers=auth(token1))
            assert response.status_code == 200, response.text
            item = next(
                (expense for expense in response.json() if expense["id"] == expense_id),
                None,
            )
            if item and item["status"] != "processing":
                break
            time.sleep(2)

        assert item is not None, "El gasto no apareció en el listado"
        assert item["status"] == "approved", f"Estado inesperado: {item}"
        assert item["original_amount"] > 0, item
        assert item["converted_amount_cop"] > 0, item
        assert item["owner_email"] == "emp1@example.com", item

        # Aislamiento por usuario: emp2 no ve el gasto de emp1
        assert client.get("/expenses/", headers=auth(token2)).json() == []

        # Anti-duplicados
        duplicate = client.post(
            "/expenses/",
            headers=auth(token1),
            files={"file": ("recibo.png", receipt_png(), "image/png")},
            data={"currency": "COP"},
        )
        assert duplicate.status_code == 409, duplicate.text

        # Reporte Excel
        report = client.get("/expenses/export/excel", headers=auth(token1))
        assert report.status_code == 200, report.text
        assert report.content.startswith(b"PK"), "El Excel no es un ZIP válido"

        print(
            "Smoke OK:",
            item["extracted_merchant"],
            item["original_amount"],
            item["original_currency"],
            "->",
            item["converted_amount_cop"],
            "COP",
        )


if __name__ == "__main__":
    main()
