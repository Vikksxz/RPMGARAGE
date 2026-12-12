from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.client import ClientCreate, ClientRead, ClientUpdate
from app.services import client_service

router = APIRouter()


@router.post("/clients", response_model=ClientRead)
def create_client(data: ClientCreate, db: Session = Depends(get_db)):
    return client_service.create_client(db, data)


@router.get("/clients", response_model=list[ClientRead])
def list_clients(q: str | None = Query(default=None), db: Session = Depends(get_db)):
    return client_service.list_clients(db, q=q)


@router.get("/clients/{client_id}", response_model=ClientRead)
def get_client(client_id: int, db: Session = Depends(get_db)):
    client = client_service.get_client(db, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    return client


@router.put("/clients/{client_id}", response_model=ClientRead)
def update_client(client_id: int, data: ClientUpdate, db: Session = Depends(get_db)):
    try:
        return client_service.update_client(db, client_id, data)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/clients/{client_id}/archive", response_model=ClientRead)
def archive_client(client_id: int, db: Session = Depends(get_db)):
    try:
        return client_service.set_client_archived(db, client_id, True)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/clients/{client_id}/unarchive", response_model=ClientRead)
def unarchive_client(client_id: int, db: Session = Depends(get_db)):
    try:
        return client_service.set_client_archived(db, client_id, False)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
