from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .database import init_db, insert_measurement, get_measurements
from .ml_model import train_model, predict
from .validation import validate_measurement

app = FastAPI(title="Urban Pulse API", version="1.0")

class Measurement(BaseModel):
    device_id: str = Field(min_length=1, max_length=50)
    timestamp: datetime
    latitude: float
    longitude: float
    temperature: float
    humidity: float = Field(ge=0, le=100)

class PredictionRequest(BaseModel):
    latitude: float
    longitude: float
    humidity: float = Field(ge=0, le=100)
    hour: float = Field(ge=0, le=24)
    day_of_year: int = Field(ge=1, le=366)

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def root():
    return {"project": "Urban Pulse", "status": "online"}

@app.post("/measurements")
def add_measurement(m: Measurement):

    data = m.model_dump()

    errors = validate_measurement(data)

    if errors:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Invalid measurement",
                "errors": errors
            }
        )

    data["timestamp"] = data["timestamp"].isoformat()

    measurement_id = insert_measurement(data)

    return {
        "status": "ok",
        "id": measurement_id
    }

@app.get("/measurements")
def measurements(limit: int = 1000):
    return get_measurements(min(max(limit, 1), 10000))

@app.post("/train")
def train():
    rows = get_measurements(10000)
    try:
        metrics = train_model(rows)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return metrics

@app.post("/predict")
def make_prediction(req: PredictionRequest):
    try:
        value = predict(**req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"predicted_temperature": value}
