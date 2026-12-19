from datetime import datetime, timedelta
import json
import os
import time
from typing import Optional
import urllib.error
import urllib.request

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
import redis
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database import get_db
from models import Reservation as DBReservation, Table as DBTable, User as DBUser
from security import (
    COOKIE_SECURE,
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    authenticate_user,
    create_access_token,
    generate_csrf_token,
    get_current_user,
    hash_password,
    verify_csrf,
)

app = FastAPI()

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
BROKER_CHANNEL = os.getenv("BROKER_CHANNEL", "reservations.events")
CACHE_TTL_SECONDS = int(os.getenv("REDIS_CACHE_TTL_SECONDS", "60"))
REPORTS_SERVICE_URL = os.getenv("REPORTS_SERVICE_URL", "http://reports:8001")
REPORTS_TIMEOUT_SECONDS = float(os.getenv("REPORTS_TIMEOUT_SECONDS", "3.0"))
STATS_CACHE_KEY = "stats:reservations:by_day"

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_redis_client() -> Optional[redis.Redis]:
    try:
        return redis.Redis.from_url(REDIS_URL, decode_responses=True)
    except Exception:
        return None


def invalidate_stats_cache() -> None:
    client = get_redis_client()
    if client is None:
        return
    try:
        client.delete(STATS_CACHE_KEY)
    except Exception:
        pass


def publish_reservation_event(payload: dict) -> None:
    client = get_redis_client()
    if client is None:
        return
    try:
        client.publish(BROKER_CHANNEL, json.dumps(payload, ensure_ascii=False))
    except Exception:
        pass


def notify_reports_service(payload: dict) -> None:
    url = f"{REPORTS_SERVICE_URL.rstrip('/')}/reports/reservations"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=REPORTS_TIMEOUT_SECONDS) as resp:
            if resp.status >= 500:
                raise RuntimeError(f"reports status {resp.status}")
    except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
        raise RuntimeError(f"reports unavailable: {exc}") from exc


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time_ms = (time.time() - start_time) * 1000
    print(
        f"{request.method} {request.url.path} {response.status_code} {process_time_ms:.1f}ms",
        flush=True,
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    error = exc.errors()[0]
    field_name = error["loc"][-1] if error["loc"] else "body"
    return JSONResponse(
        status_code=400,
        content={"error": error["msg"], "field": str(field_name)},
    )


class TableCreate(BaseModel):
    number: str = Field(..., min_length=1)
    capacity: int = Field(..., gt=0)
    zone: str = Field(..., min_length=1)


class TableUpdate(BaseModel):
    number: Optional[str] = Field(None, min_length=1)
    capacity: Optional[int] = Field(None, gt=0)
    zone: Optional[str] = Field(None, min_length=1)


class Table(TableCreate):
    id: int
    owner_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class ReservationCreate(BaseModel):
    guest_name: str = Field(..., min_length=1)
    date_time: datetime
    guests_count: int = Field(..., gt=0)


class ReservationResponse(ReservationCreate):
    id: int
    table_id: int
    owner_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class UserRegister(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str
    model_config = ConfigDict(from_attributes=True)


class UserLogin(BaseModel):
    username: str
    password: str


class SessionResponse(BaseModel):
    user: UserResponse
    csrf_token: str


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    existing_user = db.execute(
        select(DBUser).where(DBUser.username == user_in.username)
    ).scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        )

    new_user = DBUser(
        username=user_in.username,
        email=user_in.email,
        hashed_password=hash_password(user_in.password),
        role="user",
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@app.post("/auth/login")
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    user = authenticate_user(credentials.username, credentials.password, db)
    token = create_access_token(user.id, user.username)
    return {"access_token": token, "token_type": "bearer"}


@app.post("/auth/session", response_model=SessionResponse)
def login_session(
    credentials: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    user = authenticate_user(credentials.username, credentials.password, db)
    token = create_access_token(user.id, user.username)
    csrf_token = generate_csrf_token()

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )

    return {"user": user, "csrf_token": csrf_token}


@app.post("/auth/logout")
def logout_session(request: Request, response: Response):
    verify_csrf(request)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="lax")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", samesite="lax")
    return {"status": "logged_out"}


@app.get("/auth/me", response_model=UserResponse)
def get_me(current_user: DBUser = Depends(get_current_user)):
    return current_user


@app.post("/api/tables", status_code=status.HTTP_201_CREATED, response_model=Table)
def create_table(
    table_in: TableCreate,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Только администратор может создавать столики",
        )
    new_table = DBTable(
        number=table_in.number,
        capacity=table_in.capacity,
        zone=table_in.zone,
        owner_id=current_user.id,
    )
    db.add(new_table)
    db.commit()
    db.refresh(new_table)
    return new_table


@app.get("/api/tables", response_model=list[Table])
def get_tables(
    limit: int = 10,
    offset: int = 0,
    zone: Optional[str] = None,
    capacity: Optional[int] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    stmt = select(DBTable)

    if zone is not None:
        stmt = stmt.where(DBTable.zone == zone)
    if capacity is not None:
        stmt = stmt.where(DBTable.capacity == capacity)
    if q is not None:
        stmt = stmt.where(DBTable.number.ilike(f"%{q}%"))

    stmt = stmt.offset(offset).limit(limit)
    result = db.execute(stmt).scalars().all()
    return result


@app.get("/api/tables/{table_id}", response_model=Table)
def get_table(table_id: int, db: Session = Depends(get_db)):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")
    return db_table


@app.delete("/api/tables/{table_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_table(
    table_id: int,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")

    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав на удаление столика",
        )

    db.delete(db_table)
    db.commit()
    invalidate_stats_cache()


@app.patch("/api/tables/{table_id}", response_model=Table)
def update_table(
    table_id: int,
    table_in: TableUpdate,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")

    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав на изменение столика",
        )

    update_data = table_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_table, key, value)

    db.commit()
    db.refresh(db_table)
    return db_table


@app.get("/api/tables/{table_id}/reservations", response_model=list[ReservationResponse])
def get_table_reservations(table_id: int, db: Session = Depends(get_db)):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")

    stmt = select(DBReservation).where(DBReservation.table_id == table_id)
    result = db.execute(stmt).scalars().all()
    return result


@app.post("/api/tables/{table_id}/reservations", status_code=status.HTTP_201_CREATED, response_model=ReservationResponse)
def create_reservation(
    table_id: int,
    reservation_in: ReservationCreate,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")

    if reservation_in.guests_count > db_table.capacity:
        raise HTTPException(
            status_code=409,
            detail=f"Гостей больше, чем вместимость столика. Вместимость столика: {db_table.capacity}",
        )

    duration = timedelta(hours=2)
    new_start = reservation_in.date_time
    new_end = new_start + duration

    overlap_stmt = select(DBReservation).where(
        DBReservation.table_id == table_id,
        DBReservation.date_time < new_end,
        DBReservation.date_time > (new_start - duration),
    )

    overlapping_reservation = db.execute(overlap_stmt).first()
    if overlapping_reservation:
        raise HTTPException(
            status_code=409,
            detail="Столик уже забронирован на это время. Выберите другое время.",
        )

    new_reservation = DBReservation(
        table_id=table_id,
        guest_name=reservation_in.guest_name,
        date_time=reservation_in.date_time,
        guests_count=reservation_in.guests_count,
        owner_id=current_user.id,
    )

    db.add(new_reservation)
    db.flush()

    try:
        notify_reports_service(
            {
                "reservation_id": new_reservation.id,
                "table_id": table_id,
                "guest_name": new_reservation.guest_name,
                "guests_count": new_reservation.guests_count,
                "date_time": new_reservation.date_time.isoformat(),
            }
        )
    except RuntimeError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Сервис отчётов недоступен",
        ) from exc

    db.commit()
    db.refresh(new_reservation)

    invalidate_stats_cache()
    publish_reservation_event(
        {
            "event": "reservation.created",
            "reservation_id": new_reservation.id,
            "table_id": table_id,
            "guest_name": new_reservation.guest_name,
        }
    )

    return new_reservation


@app.delete("/api/reservations/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reservation(
    reservation_id: int,
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    db_reservation = db.get(DBReservation, reservation_id)
    if not db_reservation:
        raise HTTPException(status_code=404, detail="Бронь не найдена")

    if db_reservation.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав на удаление чужой брони",
        )

    db.delete(db_reservation)
    db.commit()
    invalidate_stats_cache()


@app.get("/api/reservations/stats")
def get_reservations_stats(db: Session = Depends(get_db)):
    client = get_redis_client()
    if client is not None:
        try:
            cached = client.get(STATS_CACHE_KEY)
            if cached is not None:
                return JSONResponse(
                    content=json.loads(cached),
                    headers={"X-Cache": "HIT"},
                )
        except Exception:
            pass

    day_of_week = func.extract("isodow", DBReservation.date_time)
    stmt = (
        select(
            day_of_week.label("day"),
            func.count(DBReservation.id).label("count"),
        )
        .group_by(day_of_week)
    )
    result = db.execute(stmt).all()
    payload = [
        {"day_of_week": int(row.day), "total_reservations": row.count}
        for row in result
    ]

    if client is not None:
        try:
            client.setex(STATS_CACHE_KEY, CACHE_TTL_SECONDS, json.dumps(payload))
        except Exception:
            pass

    return JSONResponse(content=payload, headers={"X-Cache": "MISS"})
