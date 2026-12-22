from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    field_validator
)


Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

City = Literal[
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Pune",
    "Chennai"
]


class UserProfile(BaseModel):

    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: City
    budget: int = Field(default=500, gt=0)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values):

        aliases = {
            "peanuts": "peanut",
            "milk": "dairy",
            "eggs": "egg",
            "tree nuts": "tree_nut",
            "tree_nuts": "tree_nut",
            "soybean": "soy",
            "soya": "soy"
        }

        normalized = set()

        for value in values:
            value = value.strip().lower()

            if value:
                normalized.add(
                    aliases.get(value, value)
                )

        return sorted(normalized)


class SignupRequest(UserProfile):

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    address: str = Field(min_length=5, max_length=500)

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class LoginRequest(BaseModel):

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenRequest(UserProfile):
    pass


class TokenResponse(BaseModel):

    token: str


class ProfileResponse(UserProfile):

    id: UUID
    name: str
    email: str
    address: str
    lat: float
    lng: float

    model_config = ConfigDict(
        from_attributes=True
    )