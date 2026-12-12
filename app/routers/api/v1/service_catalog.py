from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.service_catalog import (
    ServiceCatalogCreate,
    ServiceCatalogRead,
    ServiceCatalogUpdate,
)
from app.services import service_catalog_service

router = APIRouter()


@router.post("/catalog/services", response_model=ServiceCatalogRead)
def create_service(data: ServiceCatalogCreate, db: Session = Depends(get_db)):
    return service_catalog_service.create_service(db, data)


@router.get("/catalog/services", response_model=list[ServiceCatalogRead])
def list_services(
    active_only: bool = Query(default=False), db: Session = Depends(get_db)
):
    return service_catalog_service.list_services(db, active_only=active_only)


@router.get("/catalog/services/{service_id}", response_model=ServiceCatalogRead)
def get_service(service_id: int, db: Session = Depends(get_db)):
    item = service_catalog_service.get_service(db, service_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Service not found")
    return item


@router.put("/catalog/services/{service_id}", response_model=ServiceCatalogRead)
def update_service(
    service_id: int, data: ServiceCatalogUpdate, db: Session = Depends(get_db)
):
    try:
        return service_catalog_service.update_service(db, service_id, data)
    except service_catalog_service.ServiceCatalogValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
