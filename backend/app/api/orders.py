from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

from app.schemas.order import (
    PreviewRequest,
    PreviewResponse,
    PlaceOrderRequest,
    OrderResponse,
    TrackOrderResponse
)

from app.services.order_lifecycle import (
    track_order,
    cancel_order,
    OrderNotFoundError,
    CancellationError
)

from app.services.order_lifecycle import (
    track_order,
    cancel_order,
    OrderNotFoundError,
    CancellationError
)

from app.services.cart import CartError
from app.services.order import preview_order, place_order, CheckoutError
from app.guardrails.food import FoodSafetyError


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)


# ==================================================
# PREVIEW ORDER
# ==================================================

@router.post("/preview", response_model=PreviewResponse)
async def preview(
    request: PreviewRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        return await preview_order(
            db,
            user,
            request.previous_confirmation_id
        )

    except (CheckoutError, CartError, FoodSafetyError) as error:

        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


# ==================================================
# PLACE ORDER
# ==================================================

@router.post(
    "/place",
    response_model=OrderResponse,
    status_code=201
)
async def place(
    request: PlaceOrderRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        return await place_order(
            db,
            user,
            request.confirmation_id
        )

    except (CheckoutError, CartError, FoodSafetyError) as error:

        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


# ==================================================
# TRACK ORDER
# ==================================================

@router.get(
    "/{order_id}",
    response_model=TrackOrderResponse
)
async def track(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        return await track_order(
            db,
            user,
            order_id
        )

    except OrderNotFoundError as error:

        await db.rollback()

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


# ==================================================
# CANCEL ORDER
# ==================================================

@router.post(
    "/{order_id}/cancel",
    response_model=TrackOrderResponse
)
async def cancel(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        return await cancel_order(
            db,
            user,
            order_id
        )

    except OrderNotFoundError as error:

        await db.rollback()

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except CancellationError as error:

        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )