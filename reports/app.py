from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Reports Service")


class ReservationReportIn(BaseModel):
    reservation_id: int
    table_id: int
    guest_name: str
    guests_count: int
    date_time: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reports/reservations", status_code=200)
def record_reservation(payload: ReservationReportIn):
    print(
        f"[reports] recorded reservation_id={payload.reservation_id} "
        f"table_id={payload.table_id} guest_name={payload.guest_name}",
        flush=True,
    )
    return {"status": "recorded", "reservation_id": payload.reservation_id}
