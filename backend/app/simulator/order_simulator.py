import asyncio
import logging

from datetime import datetime, timezone

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models import Order
from app.config import settings

from app.services.order_lifecycle import (
    advance_order,
    TERMINAL_STATUSES
)


logger = logging.getLogger(__name__)


async def simulate_orders():

    while True:

        try:

            async with AsyncSessionLocal() as db:

                async with db.begin():

                    orders = (
                        await db.scalars(
                            select(Order)
                            .where(
                                Order.status.not_in(
                                    TERMINAL_STATUSES
                                )
                            )
                            .order_by(Order.created_at)
                            .limit(100)
                            .with_for_update(
                                skip_locked=True
                            )
                        )
                    ).all()

                    now = datetime.now(timezone.utc)

                    for order in orders:
                        advance_order(db, order, now)

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception(
                "Order simulator encountered an error"
            )

        await asyncio.sleep(
            settings.order_simulation_poll_seconds
        )