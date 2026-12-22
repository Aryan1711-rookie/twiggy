import jwt

from contextlib import asynccontextmanager

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from mcp.server.fastmcp.exceptions import ToolError

from app.database import AsyncSessionLocal
from app.models import User
from app.services.auth import decode_access_token

from app.services.cart import CartError
from app.services.order import CheckoutError

from app.services.order_lifecycle import (
    OrderNotFoundError,
    CancellationError
)

from app.guardrails.food import FoodSafetyError


class MCPAuthError(ValueError):
    pass


def authenticate_header(header):

    if not header:
        raise MCPAuthError("Bearer token required")

    scheme, _, token = header.partition(" ")

    if scheme.lower() != "bearer" or not token.strip():
        raise MCPAuthError("Invalid authorization header")

    try:
        return decode_access_token(token.strip())

    except (jwt.InvalidTokenError, ValueError):
        raise MCPAuthError(
            "Invalid or expired access token"
        ) from None


class MCPBearerMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):

        if scope["type"] == "http":

            headers = Headers(scope=scope)

            try:
                authenticate_header(
                    headers.get("authorization")
                )

            except MCPAuthError as error:

                response = JSONResponse(
                    status_code=401,
                    content={"detail": str(error)},
                    headers={
                        "WWW-Authenticate": "Bearer"
                    }
                )

                await response(scope, receive, send)
                return

        await self.app(scope, receive, send)


@asynccontextmanager
async def authenticated_session(ctx):

    request = ctx.request_context.request

    if request is None:
        raise ToolError("Authentication required")

    try:
        user_id = authenticate_header(
            request.headers.get("authorization")
        )

    except MCPAuthError as error:
        raise ToolError(str(error)) from None

    async with AsyncSessionLocal() as db:

        user = await db.get(User, user_id)

        if user is None:
            raise ToolError("User not found")

        try:
            yield db, user

        except (
            FoodSafetyError,
            CartError,
            CheckoutError,
            OrderNotFoundError,
            CancellationError
        ) as error:

            await db.rollback()

            raise ToolError(str(error)) from None