from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError

from app.repositories import catalog
from app.repositories.users import get_engine
from app.schemas.catalog import ClassType, Hall, Membership, Trainer

router = APIRouter(tags=["Каталоги"], responses={503: {"description": "Каталог недоступен"}})
missing = {404: {"description": "Запись не найдена"}}


def get_catalog() -> Iterator[catalog.CatalogRepository]:
    try:
        engine = get_engine()
        if engine is None:
            raise HTTPException(503, "Каталог временно недоступен")
        yield catalog.CatalogRepository(engine)
    except (SQLAlchemyError, ImportError):
        raise HTTPException(503, "Каталог временно недоступен") from None


CatalogId = Annotated[int, Field(gt=0, le=2147483647)]
Repository = Annotated[catalog.CatalogRepository, Depends(get_catalog)]
Limit = Annotated[int, Query(ge=1, le=100, description="Размер страницы")]
Offset = Annotated[int, Query(ge=0, le=2147483647, description="Сколько записей пропустить")]


@router.get("/trainers", summary="Список тренеров")
def list_trainers(
    repository: Repository, limit: Limit = 20, offset: Offset = 0
) -> list[Trainer]:
    rows = repository.page(catalog.trainers, limit, offset)
    return [Trainer.model_validate(row) for row in rows]


@router.get("/trainers/{trainer_id}", summary="Карточка тренера", responses=missing)
def get_trainer(trainer_id: CatalogId, repository: Repository) -> Trainer:
    row = repository.find(catalog.trainers, catalog.trainer.c.trainer_id == trainer_id)
    if row is None:
        raise HTTPException(404, "Запись не найдена")
    return Trainer.model_validate(row)


@router.get("/halls", summary="Список залов")
def list_halls(
    repository: Repository, limit: Limit = 20, offset: Offset = 0
) -> list[Hall]:
    rows = repository.page(catalog.halls, limit, offset)
    return [Hall.model_validate(row) for row in rows]


@router.get("/halls/{hall_id}", summary="Карточка зала", responses=missing)
def get_hall(hall_id: CatalogId, repository: Repository) -> Hall:
    row = repository.find(catalog.halls, catalog.hall.c.hall_id == hall_id)
    if row is None:
        raise HTTPException(404, "Запись не найдена")
    return Hall.model_validate(row)


@router.get("/class-types", summary="Список типов тренировок")
def list_class_types(
    repository: Repository, limit: Limit = 20, offset: Offset = 0
) -> list[ClassType]:
    rows = repository.page(catalog.class_types, limit, offset)
    return [ClassType.model_validate(row) for row in rows]


@router.get("/class-types/{type_id}", summary="Карточка типа тренировки", responses=missing)
def get_class_type(type_id: CatalogId, repository: Repository) -> ClassType:
    row = repository.find(catalog.class_types, catalog.class_type.c.type_id == type_id)
    if row is None:
        raise HTTPException(404, "Запись не найдена")
    return ClassType.model_validate(row)


@router.get("/memberships", summary="Список абонементов")
def list_memberships(
    repository: Repository, limit: Limit = 20, offset: Offset = 0
) -> list[Membership]:
    rows = repository.page(catalog.memberships, limit, offset)
    return [Membership.model_validate(row) for row in rows]


@router.get("/memberships/{membership_id}", summary="Карточка абонемента", responses=missing)
def get_membership(membership_id: CatalogId, repository: Repository) -> Membership:
    row = repository.find(catalog.memberships, catalog.membership.c.membership_id == membership_id)
    if row is None:
        raise HTTPException(404, "Запись не найдена")
    return Membership.model_validate(row)
