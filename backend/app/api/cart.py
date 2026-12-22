from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

from app.schemas.cart import (
    CartUpdateRequest,
    CartResponse
)

from app.services.cart import (
    view_cart,
    update_cart,
    CartError
)

from app.guardrails.food import FoodSafetyError


router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"]
)


@router.get("", response_model=CartResponse)
async def get_cart(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        return await view_cart(db, user)

    except CartError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.post("/items", response_model=CartResponse)
async def change_cart(
    request: CartUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        return await update_cart(db, user, request)

    except (CartError, FoodSafetyError) as error:

        await db.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )