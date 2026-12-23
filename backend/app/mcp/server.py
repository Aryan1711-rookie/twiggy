from typing import Literal
from uuid import UUID

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.fastmcp.exceptions import ToolError

from app.mcp.auth import (
    authenticated_session,
    MCPBearerMiddleware
)

from app.schemas.auth import Diet
from app.deployment import mcp_transport_security

from app.schemas.restaurant import (
    RestaurantSearchRequest,
    SearchResponse,
    MenuResponse
)

from app.schemas.cart import (
    CartUpdateRequest,
    CartResponse
)

from app.schemas.order import (
    PreviewResponse,
    OrderResponse,
    TrackOrderResponse
)

from app.services import restaurant as restaurant_service
from app.services import cart as cart_service
from app.services import order as order_service
from app.services import order_lifecycle


mcp = FastMCP(
    name="Twiggy",
    instructions=(
        "Twiggy food ordering tools. Respect dietary preferences, "
        "allergens, budget and delivery constraints. Preview every "
        "order and obtain user approval before placing it."
    ),
    stateless_http=True,
    json_response=True,
    transport_security=mcp_transport_security()
)


# ==================================================
# TOOL 1: SEARCH RESTAURANTS
# ==================================================

@mcp.tool()
async def search_restaurants(
    ctx: Context,
    restaurant_name: str | None = None,
    dish_name: str | None = None,
    cuisine: str | None = None,
    diet: Diet | None = None,
    excluded_allergens: list[str] | None = None,
    max_price: int | None = None,
    max_total: int | None = None,
    quantity: int = 1,
    min_spice: int | None = None,
    max_spice: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    limit: int = 10
) -> SearchResponse:

    """Search open restaurants and eligible dishes in the user's city.

    max_price is the maximum unit price.
    max_total is the maximum total for the requested quantity.
    Delivery ETA is measured in minutes.
    """

    filters = RestaurantSearchRequest(
        restaurant_name=restaurant_name,
        dish_name=dish_name,
        cuisine=cuisine,
        diet=diet,
        excluded_allergens=excluded_allergens or [],
        max_price=max_price,
        max_total=max_total,
        quantity=quantity,
        min_spice=min_spice,
        max_spice=max_spice,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        limit=limit
    )

    async with authenticated_session(ctx) as (db, user):

        return await restaurant_service.search_restaurants(
            db,
            user,
            filters
        )


# ==================================================
# TOOL 2: GET MENU
# ==================================================

@mcp.tool()
async def get_menu(
    ctx: Context,
    restaurant_id: str
) -> MenuResponse:

    """Retrieve eligible menu items for a restaurant."""

    async with authenticated_session(ctx) as (db, user):

        result = await restaurant_service.get_menu(
            db,
            user,
            restaurant_id
        )

        if result is None:
            raise ToolError("Restaurant not available")

        return result


# ==================================================
# TOOL 3: ADD OR MODIFY CART
# ==================================================

@mcp.tool()
async def add_to_cart(
    ctx: Context,
    dish_id: str | None = None,
    quantity: int = 1,
    operation: Literal[
        "add",
        "set",
        "remove",
        "clear"
    ] = "add",
    diet: Diet | None = None,
    excluded_allergens: list[str] | None = None,
    max_total: int | None = None,
    max_eta_minutes: int | None = None,
    expected_cart_id: UUID | None = None,
    expected_cart_version: int | None = None,
) -> CartResponse:

    """Modify the user's cart.

    add increases quantity.
    set replaces quantity.
    remove removes the dish.
    clear empties the cart. For confirmed clears/edits, provide expected_cart_id and expected_cart_version from view_cart to reject stale carts.

    Preserve the user's explicit budget and safety constraints.
    """

    request = CartUpdateRequest(
        dish_id=dish_id,
        quantity=quantity,
        operation=operation,
        diet=diet,
        excluded_allergens=excluded_allergens or [],
        max_total=max_total,
        max_eta_minutes=max_eta_minutes,
        expected_cart_id=expected_cart_id,
        expected_cart_version=expected_cart_version,
    )

    async with authenticated_session(ctx) as (db, user):

        return await cart_service.update_cart(
            db,
            user,
            request
        )


# ==================================================
# TOOL 4: VIEW CART
# ==================================================

@mcp.tool()
async def view_cart(
    ctx: Context
) -> CartResponse:

    """Retrieve the authenticated user's current cart."""

    async with authenticated_session(ctx) as (db, user):

        return await cart_service.view_cart(
            db,
            user
        )


# ==================================================
# TOOL 5: PREVIEW ORDER
# ==================================================

@mcp.tool()
async def preview_order(
    ctx: Context,
    previous_confirmation_id: UUID | None = None
) -> PreviewResponse:

    """Validate the cart and generate an expiring confirmation ID.

    Show the preview to the user and wait for approval.

    For high-value orders, supply the previous confirmation ID
    only after the user acknowledges the additional warning.
    """

    async with authenticated_session(ctx) as (db, user):

        return await order_service.preview_order(
            db,
            user,
            previous_confirmation_id
        )


# ==================================================
# TOOL 6: PLACE ORDER
# ==================================================

@mcp.tool()
async def place_order(
    ctx: Context,
    confirmation_id: UUID
) -> OrderResponse:

    """Place a previously previewed order.

    Call only after explicit user confirmation.
    Requires a valid, unused and unexpired confirmation ID.
    """

    async with authenticated_session(ctx) as (db, user):

        return await order_service.place_order(
            db,
            user,
            confirmation_id
        )


# ==================================================
# TOOL 7: TRACK ORDER
# ==================================================

@mcp.tool()
async def track_order(
    ctx: Context,
    order_id: UUID
) -> TrackOrderResponse:

    """Retrieve the user's order status and tracking history."""

    async with authenticated_session(ctx) as (db, user):

        return await order_lifecycle.track_order(
            db,
            user,
            order_id
        )


# ==================================================
# TOOL 8: CANCEL ORDER
# ==================================================

@mcp.tool()
async def cancel_order(
    ctx: Context,
    order_id: UUID
) -> TrackOrderResponse:

    """Cancel an eligible order belonging to the user."""

    async with authenticated_session(ctx) as (db, user):

        return await order_lifecycle.cancel_order(
            db,
            user,
            order_id
        )


mcp_http_app = MCPBearerMiddleware(
    mcp.streamable_http_app()
)