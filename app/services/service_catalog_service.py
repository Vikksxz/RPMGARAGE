from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.service_catalog import ServiceCatalog
from app.schemas.service_catalog import ServiceCatalogCreate, ServiceCatalogUpdate


class ServiceCatalogValidationError(ValueError):
    pass


def create_service(db: Session, data: ServiceCatalogCreate) -> ServiceCatalog:
    item = ServiceCatalog(
        name=data.name.strip(),
        default_price_cents=data.default_price_cents,
        active=data.active,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def list_services(db: Session, *, active_only: bool = False) -> list[ServiceCatalog]:
    stmt = select(ServiceCatalog).order_by(ServiceCatalog.name, ServiceCatalog.id)
    if active_only:
        stmt = stmt.where(ServiceCatalog.active.is_(True))
    return list(db.scalars(stmt))


def get_service(db: Session, service_id: int) -> ServiceCatalog | None:
    return db.get(ServiceCatalog, service_id)


def update_service(db: Session, service_id: int, data: ServiceCatalogUpdate) -> ServiceCatalog:
    item = db.get(ServiceCatalog, service_id)
    if item is None:
        raise ServiceCatalogValidationError("Service not found")
    item.name = data.name.strip()
    item.default_price_cents = data.default_price_cents
    item.active = data.active
    db.commit()
    db.refresh(item)
    return item
