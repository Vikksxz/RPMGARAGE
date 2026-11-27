from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.vehicle import VehicleCreate, VehicleRead
from app.services import vehicle_service

router = APIRouter()


@router.post("/vehicles", response_model=VehicleRead)
def create_vehicle(data: VehicleCreate, db: Session = Depends(get_db)):
    try:
        return vehicle_service.create_vehicle(db, data)
    except vehicle_service.PlateAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/vehicles", response_model=list[VehicleRead])
def list_vehicles(db: Session = Depends(get_db)):
    return vehicle_service.list_vehicles(db)
