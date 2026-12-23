from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.database import get_db
from app.dependencies import get_current_user

from app.schemas.restaurant import (
    BrowseSearchRequest,
    SearchResponse,
    MenuResponse
)

from app.services.restaurant import (
    search_restaurants,
    get_menu
)

from app.guardrails.food import FoodSafetyError
from app.schemas.auth import Diet


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


@router.post(
    "/search",
    response_model=SearchResponse
)
async def search(
    filters: BrowseSearchRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        return await search_restaurants(
            db,
            user,
            filters
        )

    except FoodSafetyError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )


@router.get(
    "/{restaurant_id}/menu",
    response_model=MenuResponse
)
async def restaurant_menu(
    restaurant_id: str,
    diet: Diet | None = Query(default=None),
    excluded_allergens: list[str] | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:
        result = await get_menu(
            db,
            user,
            restaurant_id,
            requested_diet=diet,
            excluded_allergens=excluded_allergens
        )

    except FoodSafetyError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant unavailable in your city"
        )

    return result
