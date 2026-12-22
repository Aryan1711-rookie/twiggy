import secrets

from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User, Cart

from app.schemas.auth import (
    EvalTokenRequest,
    TokenResponse
)

from app.services.auth import (
    hash_password,
    create_access_token
)


router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"]
)


CITY_COORDINATES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Chennai": (13.0827, 80.2707)
}


@router.post(
    "/token",
    response_model=TokenResponse
)
async def create_eval_token(
    data: EvalTokenRequest,
    db: AsyncSession = Depends(get_db)
):

    lat, lng = CITY_COORDINATES[data.city]

    user = User(
        name="Evaluation User",
        email=f"eval-{uuid4().hex}@example.com",
        password_hash=await hash_password(
            secrets.token_urlsafe(32)
        ),
        diet=data.diet,
        allergens=data.allergens,
        budget=data.budget,
        city=data.city,
        address=f"Evaluation address, {data.city}",
        lat=lat,
        lng=lng,
        is_eval_user=True
    )

    db.add(user)

    await db.flush()

    db.add(Cart(user_id=user.id))

    await db.commit()

    return {
        "token": create_access_token(user.id)
    }