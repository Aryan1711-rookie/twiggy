import asyncio
import jwt

from datetime import datetime, timedelta, timezone
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

from app.config import settings


password_hasher = PasswordHasher()

ALGORITHM = "HS256"
ISSUER = "twiggy"
AUDIENCE = "twiggy-api"


async def hash_password(password: str) -> str:

    return await asyncio.to_thread(
        password_hasher.hash,
        password
    )


async def verify_password(
    password: str,
    hashed_password: str
) -> bool:

    try:
        return await asyncio.to_thread(
            password_hasher.verify,
            hashed_password,
            password
        )

    except (VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: UUID) -> str:

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(
            minutes=settings.access_token_minutes
        ),
        "iss": ISSUER,
        "aud": AUDIENCE
    }

    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=ALGORITHM
    )


def decode_access_token(token: str) -> UUID:

    payload = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        audience=AUDIENCE,
        options={
            "require": ["sub", "iat", "exp"]
        }
    )

    return UUID(payload["sub"])