from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User, Cart
from app.dependencies import get_current_user

from app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    TokenResponse,
    ProfileResponse, AllergenUpdateRequest
)

from app.services.cart import load_cart

from app.services.auth import (
    hash_password,
    verify_password,
    create_access_token
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=201
)
async def signup(
    data: SignupRequest,
    db: AsyncSession = Depends(get_db)
):

    email = str(data.email).lower()

    existing_user = await db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = User(
        name=data.name,
        email=email,
        password_hash=await hash_password(data.password),
        diet=data.diet,
        allergens=data.allergens,
        budget=data.budget,
        city=data.city,
        address=data.address,
        lat=data.lat,
        lng=data.lng
    )

    try:
        db.add(user)

        await db.flush()

        db.add(Cart(user_id=user.id))

        await db.commit()

    except IntegrityError:

        await db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to register user"
        )

    return {
        "token": create_access_token(user.id)
    }


@router.post(
    "/login",
    response_model=TokenResponse
)
async def login(
    data: LoginRequest,
    db: AsyncSession = Depends(get_db)
):

    user = await db.scalar(
        select(User).where(
            User.email == str(data.email).lower()
        )
    )

    if user is None or not await verify_password(
        data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    return {
        "token": create_access_token(user.id)
    }


@router.get(
    "/me",
    response_model=ProfileResponse
)
async def get_profile(
    user: User = Depends(get_current_user)
):

    return user

@router.patch("/me/allergens", response_model=ProfileResponse)
async def update_my_allergens(
    data: AllergenUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Only the authenticated user is modified. Lock and bump their cart
    # version to invalidate outstanding previews when restrictions change.
    # Preserve all existing cart items and order history.
    if sorted(user.allergens) != data.allergens:
        cart = await load_cart(db, user, lock=True)
        user.allergens = data.allergens
        cart.version += 1
        await db.commit()
    return user
