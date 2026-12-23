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


def validate_catalogue_allergens(values):
    # Use the same canonicalization and allowlist as checkout. Do not silently
    # guess what an unknown food allergy means.
    from app.guardrails.food import normalize_allergens, KNOWN_ALLERGENS
    normalized = normalize_allergens(values)
    unknown = normalized - KNOWN_ALLERGENS
    if unknown:
        raise ValueError("Cannot verify allergens: " + ", ".join(sorted(unknown)))
    return sorted(normalized)


class ValidatedUserProfile(UserProfile):
    @field_validator("allergens")
    @classmethod
    def validate_known_allergens(cls, values):
        return validate_catalogue_allergens(values)


class AllergenUpdateRequest(BaseModel):
    allergens: list[str]

    @field_validator("allergens")
    @classmethod
    def validate_known_allergens(cls, values):
        return validate_catalogue_allergens(values)


class SignupRequest(ValidatedUserProfile):

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    address: str = Field(min_length=5, max_length=500)

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class LoginRequest(BaseModel):

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenRequest(ValidatedUserProfile):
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