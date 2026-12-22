from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.cart import CartResponse


class PreviewRequest(BaseModel):

    previous_confirmation_id: UUID | None = None


class PreviewResponse(BaseModel):

    confirmation_id: UUID
    expires_at: datetime
    cart: CartResponse
    delivery_address: str
    requires_additional_confirmation: bool


class PlaceOrderRequest(BaseModel):

    confirmation_id: UUID


class OrderItemResponse(BaseModel):

    dish_id: str
    name: str
    quantity: int
    unit_price: int
    total_price: int


class OrderResponse(BaseModel):

    order_id: UUID
    restaurant_id: str
    status: str
    total_amount: int
    eta_minutes: int
    delivery_address: str
    items: list[OrderItemResponse]
    created_at: datetime


class OrderStatusResponse(BaseModel):

    status: str
    changed_at: datetime


class TrackOrderResponse(OrderResponse):

    can_cancel: bool
    simulated_remaining_seconds: int
    status_history: list[OrderStatusResponse]