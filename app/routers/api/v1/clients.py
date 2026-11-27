from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.client import ClientCreate, ClientRead
from app.services import client_service

router = APIRouter()


@router.post("/clients", response_model=ClientRead)
def create_client(data: ClientCreate, db: Session = Depends(get_db)):
    return client_service.create_client(db, data)


@router.get("/clients", response_model=list[ClientRead])
def list_clients(db: Session = Depends(get_db)):
    return client_service.list_clients(db)
