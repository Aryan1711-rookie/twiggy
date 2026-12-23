from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.auth import Diet


class RestaurantSearchRequest(BaseModel):

    restaurant_name: str | None = None
    dish_name: str | None = None
    cuisine: str | None = None

    diet: Diet | None = None

    excluded_allergens: list[str] = Field(
        default_factory=list
    )

    max_price: int | None = Field(default=None, gt=0)

    max_total: int | None = Field(default=None, gt=0)

    quantity: int = Field(default=1, ge=1, le=100)

    min_spice: int | None = Field(
        default=None,
        ge=0,
        le=5
    )

    max_spice: int | None = Field(
        default=None,
        ge=0,
        le=5
    )

    min_rating: float | None = Field(
        default=None,
        ge=0,
        le=5
    )

    max_eta_minutes: int | None = Field(
        default=None,
        gt=0
    )

    limit: int = Field(default=10, ge=1, le=20)

    @model_validator(mode="after")
    def validate_spice_range(self):

        if (
            self.min_spice is not None
            and self.max_spice is not None
            and self.min_spice > self.max_spice
        ):
            raise ValueError("Invalid spice range")

        return self


class BrowseSearchRequest(RestaurantSearchRequest):
    """REST-only discovery filters; MCP's existing typed contract is unchanged."""
    min_price: int | None = Field(default=None, ge=0)
    sort_by: Literal["recommended", "price", "rating", "eta"] = "recommended"

    @model_validator(mode="after")
    def validate_price_range(self):
        if self.min_price is not None and self.max_price is not None:
            if self.min_price > self.max_price:
                raise ValueError("Minimum price cannot exceed maximum price")
        return self


class RestaurantResponse(BaseModel):

    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    


class DishResponse(BaseModel):

    id: str
    restaurant_id: str
    name: str

    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]

    price: int
    quantity: int
    total_price: int

    rating: float
    eta_minutes: int

    within_default_budget: bool


class RestaurantMatch(BaseModel):

    restaurant: RestaurantResponse

    dishes: list[DishResponse]

    matching_dish_count: int


class SearchResponse(BaseModel):

    matched_restaurants: int
    matched_dishes: int

    results: list[RestaurantMatch]


class MenuResponse(BaseModel):

    restaurant: RestaurantResponse
    dishes: list[DishResponse]
    orderable: bool
