from datetime import datetime, timedelta
import uuid

from fastapi.testclient import TestClient

import main
from main import app

client = TestClient(app)


def test_create_reservation_unauthorized_401():
    """Без токена/сессии создание брони должно возвращать 401."""
    payload = {
        "guest_name": "Unauthorized Guest",
        "date_time": (datetime.utcnow() + timedelta(days=2)).isoformat(),
        "guests_count": 2,
    }
    response = client.post("/api/tables/1/reservations", json=payload)
    assert response.status_code == 401


def test_get_nonexistent_table_404():
    """Запрос несуществующего столика должен возвращать 404."""
    response = client.get("/api/tables/999999")
    assert response.status_code == 404


def test_register_user_create_201():
    """Регистрация нового пользователя должна возвращать 201."""
    unique = uuid.uuid4().hex[:8]
    payload = {
        "username": f"ci_user_{unique}",
        "email": f"ci_{unique}@example.com",
        "password": "TestPassword123!",
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == payload["username"]
    assert data["role"] == "user"
