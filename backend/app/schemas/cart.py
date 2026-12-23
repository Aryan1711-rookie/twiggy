from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.auth import Diet


class CartUpdateRequest(BaseModel):

    operation: Literal[
        "add",
        "set",
        "remove",
        "clear"
    ] = "add"

    expected_cart_id: UUID | None = None
    expected_cart_version: int | None = Field(default=None, ge=0)
    dish_id: str | None = None

    quantity: int = Field(default=1, ge=0, le=100)

    diet: Diet | None = None

    excluded_allergens: list[str] = Field(
        default_factory=list
    )

    max_total: int | None = Field(default=None, gt=0)

    max_eta_minutes: int | None = Field(
        default=None,
        gt=0
    )

    @model_validator(mode="after")
    def validate_operation(self):

        if self.operation != "clear" and not self.dish_id:
            raise ValueError("dish_id is required")

        if self.operation == "add" and self.quantity < 1:
            raise ValueError("Quantity must be positive")

        return self


class CartItemResponse(BaseModel):

    dish_id: str
    name: str
    quantity: int
    unit_price: int
    total_price: int
    allergens: list[str]
    veg_type: str


class CartResponse(BaseModel):

    cart_id: UUID
    restaurant_id: str | None

    version: int

    items: list[CartItemResponse]

    total_amount: int
    eta_minutes: int | None

    max_total: int | None
    max_eta_minutes: int | None

    requested_diet: str | None
    excluded_allergens: list[str]

    over_default_budget: bool
    requires_high_value_confirmation: bool