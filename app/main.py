from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import asc, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from .database import get_db
from .models import Item, ItemCreate, ItemRead, ItemUpdate

app = FastAPI(title="FastAPI CRUD")


@app.post("/items/", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
async def create_item(item_data: ItemCreate, db: AsyncSession = Depends(get_db)):
    item = Item(**item_data.model_dump())
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


@app.get("/items/", response_model=list[ItemRead])
async def get_items(
    owner_id: int | None = None,
    search: str | None = None,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: Literal["id", "title", "price", "owner_id"] = "id",
    order: Literal["asc", "desc"] = "asc",
    db: AsyncSession = Depends(get_db),
):
    query = select(Item)

    if owner_id is not None:
        query = query.where(Item.owner_id == owner_id)

    if search:
        query = query.where(Item.title.ilike(f"%{search}%"))

    sort_column = getattr(Item, sort_by)

    if order == "desc":
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(asc(sort_column))

    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    return result.scalars().all()


@app.get("/items/{item_id}/", response_model=ItemRead)
async def get_item(item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(Item, item_id)

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Item not found.",
        )

    return item


@app.patch("/items/{item_id}/", response_model=ItemRead)
async def update_item(
    item_id: int,
    owner_id: int,
    item_data: ItemUpdate,
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(Item, item_id)

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Item not found.",
        )

    if item.owner_id != owner_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only owner can update this item.",
        )

    update_data = item_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(item, field, value)

    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


@app.delete("/items/{item_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: int,
    owner_id: int,
    db: AsyncSession = Depends(get_db),
):
    item = await db.get(Item, item_id)

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Item not found.",
        )

    if item.owner_id != owner_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only owner can delete this item.",
        )

    await db.delete(item)
    await db.commit()
