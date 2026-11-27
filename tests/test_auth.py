from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import models
from app.security import ALGORITHM, SECRET_KEY

PASSWORD = "clave-segura-123"


def register(client, email, full_name="Usuario Test", password=PASSWORD):
    return client.post(
        "/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )


def login(client, email, password=PASSWORD):
    return client.post("/auth/login", data={"username": email, "password": password})


def token_for(client, email, password=PASSWORD):
    response = login(client, email, password)
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def headers(token):
    return {"Authorization": f"Bearer {token}"}


def add_expense(db_session, user_id, image_hash):
    expense = models.Expense(
        user_id=user_id,
        image_path=f"/tmp/{image_hash}.jpg",
        image_hash=image_hash,
        status="approved",
        original_currency="COP",
        original_amount=100,
        exchange_rate=1,
        converted_amount_cop=100,
    )
    db_session.add(expense)
    db_session.commit()
    db_session.refresh(expense)
    return expense


def test_first_user_is_admin_and_second_is_employee(client):
    first = register(client, "admin@example.com")
    second = register(client, "empleado@example.com")

    assert first.status_code == 201
    assert first.json()["role"] == "admin"
    assert second.status_code == 201
    assert second.json()["role"] == "employee"


def test_register_does_not_expose_password(client):
    data = register(client, "seguro@example.com").json()
    assert "hashed_password" not in data
    assert "password" not in data


def test_duplicate_email_is_rejected_case_insensitive(client):
    assert register(client, "dup@example.com").status_code == 201
    assert register(client, "DUP@example.com").status_code == 409


def test_short_password_is_rejected(client):
    assert register(client, "corta@example.com", password="123").status_code == 422


def test_email_is_case_insensitive(client):
    register(client, "User@Example.com")
    assert login(client, "user@example.com").status_code == 200


def test_login_and_me(client):
    register(client, "user@example.com", full_name="Ana")
    response = login(client, "user@example.com")

    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]

    me = client.get("/auth/me", headers=headers(data["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "user@example.com"
    assert me.json()["full_name"] == "Ana"


def test_wrong_password_is_rejected(client):
    register(client, "user@example.com")
    assert login(client, "user@example.com", "incorrecta").status_code == 401


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401


def test_expired_token_is_rejected(client):
    register(client, "user@example.com")
    expired = jwt.encode(
        {
            "sub": "1",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    assert client.get("/auth/me", headers=headers(expired)).status_code == 401


def test_expenses_are_isolated_between_users(client, db_session):
    register(client, "admin@example.com")  # id 1 (admin)
    register(client, "a@example.com")  # id 2 (employee)
    register(client, "b@example.com")  # id 3 (employee)
    a_token = token_for(client, "a@example.com")
    b_token = token_for(client, "b@example.com")

    exp_a = add_expense(db_session, 2, "hash-a")
    exp_b = add_expense(db_session, 3, "hash-b")

    a_list = client.get("/expenses/", headers=headers(a_token)).json()
    b_list = client.get("/expenses/", headers=headers(b_token)).json()

    assert [e["id"] for e in a_list] == [exp_a.id]
    assert [e["id"] for e in b_list] == [exp_b.id]
    assert a_list[0]["owner_email"] == "a@example.com"


def test_admin_sees_all_expenses(client, db_session):
    register(client, "admin@example.com")
    register(client, "emp@example.com")
    admin_token = token_for(client, "admin@example.com")

    add_expense(db_session, 1, "hash-1")
    add_expense(db_session, 2, "hash-2")

    data = client.get("/expenses/", headers=headers(admin_token)).json()

    assert len(data) == 2
    assert {e["owner_email"] for e in data} == {
        "admin@example.com",
        "emp@example.com",
    }


def test_employee_cannot_delete_another_users_expense(client, db_session):
    register(client, "admin@example.com")  # id 1 (admin)
    register(client, "a@example.com")  # id 2 (employee)
    register(client, "b@example.com")  # id 3 (employee)
    a_token = token_for(client, "a@example.com")
    b_token = token_for(client, "b@example.com")

    expense = add_expense(db_session, 3, "hash-b")

    denied = client.delete(f"/expenses/{expense.id}", headers=headers(a_token))
    assert denied.status_code == 403

    allowed = client.delete(f"/expenses/{expense.id}", headers=headers(b_token))
    assert allowed.status_code == 204


def test_admin_can_delete_any_expense(client, db_session):
    register(client, "admin@example.com")
    register(client, "emp@example.com")
    admin_token = token_for(client, "admin@example.com")
    expense = add_expense(db_session, 2, "hash-emp")

    response = client.delete(f"/expenses/{expense.id}", headers=headers(admin_token))
    assert response.status_code == 204


def test_users_endpoint_is_admin_only(client):
    register(client, "admin@example.com")
    register(client, "emp@example.com")
    admin_token = token_for(client, "admin@example.com")
    emp_token = token_for(client, "emp@example.com")

    assert client.get("/auth/users", headers=headers(admin_token)).status_code == 200
    assert client.get("/auth/users", headers=headers(emp_token)).status_code == 403


@pytest.mark.parametrize("path", ["/expenses/", "/expenses/export/excel"])
def test_expense_endpoints_require_auth(client, path):
    assert client.get(path).status_code == 401


def test_upload_requires_auth(client):
    response = client.post("/expenses/", data={"currency": "COP"})
    assert response.status_code == 401
