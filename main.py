from datetime import datetime, timedelta
from fastapi import Depends, FastAPI, status, HTTPException,Request
from pydantic import ConfigDict, Field, BaseModel
from typing import Optional
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import time

from sqlalchemy import func, select, or_
from sqlalchemy.orm import Session
from database import get_db
from models import Table as DBTable, Reservation as DBReservation, User as DBUser
from security import authenticate_user, create_access_token, get_current_user, hash_password

app = FastAPI()

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time_ms = (time.time() - start_time) * 1000
    print(f"{request.method} {request.url.path} {response.status_code} {process_time_ms:.1f}ms")
    return response

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    error = exc.errors()[0]
    field_name = error["loc"][-1] if error["loc"] else "body"
    return JSONResponse(
        status_code=400,
        content={"error": error["msg"], "field": str(field_name)}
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

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    existing_user = db.execute(
        select(DBUser).where(
            or_(
                DBUser.username == user_in.username,
                DBUser.email == user_in.email,
            )
        )
    ).scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином или почтой уже существует",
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


@app.get("/auth/me", response_model=UserResponse)
def get_me(current_user: DBUser = Depends(get_current_user)):
    return current_user

# Создать новый столик
@app.post("/api/tables", status_code=status.HTTP_201_CREATED, response_model=Table)
def create_table(
    table_in: TableCreate, 
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user), 
):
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

# Получить список столиков с возможностью фильтрации по зоне, вместимости и поиском по номеру
@app.get("/api/tables", response_model=list[Table])
def get_tables(
    limit: int = 10, 
    offset: int = 0, 
    zone: Optional[str] = None, 
    capacity: Optional[int] = None, 
    q: Optional[str] = None, 
    db: Session = Depends(get_db)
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

# Получить информацию о конкретном столике
@app.get("/api/tables/{table_id}", response_model=Table)
def get_table(table_id: int, db: Session = Depends(get_db)):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")
    return db_table

#удалить столик
@app.delete("/api/tables/{table_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_table(
    table_id: int, 
    db: Session = Depends(get_db),
    current_user: DBUser = Depends(get_current_user),
):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")

    if db_table.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав на удаление чужого столика",
        )
    
    db.delete(db_table)
    db.commit()

#обновить информацию о столике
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

    if db_table.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет прав на изменение чужого столика",
        )
    
    update_data = table_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_table, key, value)
        
    db.commit()
    db.refresh(db_table)
    return db_table

# Получить все брони для конкретного столика
@app.get("/api/tables/{table_id}/reservations", response_model=list[ReservationResponse])
def get_table_reservations(table_id: int, db: Session = Depends(get_db)):
    db_table = db.get(DBTable, table_id)
    if not db_table:
        raise HTTPException(status_code=404, detail="Столик не найден")
    
    stmt = select(DBReservation).where(DBReservation.table_id == table_id)
    result = db.execute(stmt).scalars().all()
    
    return result

#создание брони на столик с проверкой вместимости и пересечения времени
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
            detail=f"Гостей больше, чем вместимость столика. Вместимость столика: {db_table.capacity}"
        )
    
    duration = timedelta(hours=2)
    new_start = reservation_in.date_time
    new_end = new_start + duration

    overlap_stmt = select(DBReservation).where(
        DBReservation.table_id == table_id,
        DBReservation.date_time < new_end,
        DBReservation.date_time > (new_start - duration)
    )
    
    overlapping_reservation = db.execute(overlap_stmt).first()
    
    if overlapping_reservation:
        raise HTTPException(
            status_code=409, 
            detail="Столик уже забронирован на это время. Выберите другое время."
        )

    new_reservation = DBReservation(
        table_id=table_id,
        guest_name=reservation_in.guest_name,
        date_time=reservation_in.date_time,
        guests_count=reservation_in.guests_count,
        owner_id=current_user.id,
    )

    db.add(new_reservation)
    db.commit()
    db.refresh(new_reservation)
    return new_reservation

# Удалить бронь по её ID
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

# Получить статистику бронирований по дням недели
@app.get("/api/reservations/stats")
def get_reservations_stats(db: Session = Depends(get_db)):
    day_of_week = func.extract('isodow', DBReservation.date_time)
    
    stmt = select(
        day_of_week.label('day'),
        func.count(DBReservation.id).label('count')
    ).group_by(day_of_week)
    
    result = db.execute(stmt).all()

    return [{"day_of_week": int(row.day), "total_reservations": row.count} for row in result]