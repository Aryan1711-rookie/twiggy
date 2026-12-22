import math

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import settings

from app.models import (
    Order,
    OrderItem,
    OrderStatusHistory
)

from app.schemas.order import (
    TrackOrderResponse,
    OrderItemResponse,
    OrderStatusResponse
)


STATUS_SEQUENCE = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED"
]

TERMINAL_STATUSES = {
    "DELIVERED",
    "CANCELLED"
}

CANCELLABLE_STATUSES = {
    "PLACED",
    "ACCEPTED",
    "PREPARING"
}


class OrderNotFoundError(ValueError):
    pass


class CancellationError(ValueError):
    pass


def simulation_duration(order):

    return max(
        settings.order_simulation_min_duration_seconds,
        order.eta_minutes
        * settings.order_simulation_seconds_per_minute
    )


def status_schedule(order):

    duration = simulation_duration(order)

    return [
        ("ACCEPTED", duration * 0.10),
        ("PREPARING", duration * 0.20),
        ("OUT_FOR_DELIVERY", duration * 0.70),
        ("DELIVERED", duration)
    ]


def advance_order(db, order, now=None):

    if order.status in TERMINAL_STATUSES:
        return

    now = now or datetime.now(timezone.utc)

    current_index = STATUS_SEQUENCE.index(
        order.status
    )

    for status, offset in status_schedule(order):

        next_index = STATUS_SEQUENCE.index(status)

        if next_index <= current_index:
            continue

        transition_time = (
            order.created_at
            + timedelta(seconds=offset)
        )

        if now < transition_time:
            break

        order.status = status

        current_index = next_index

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                status=status,
                changed_at=transition_time
            )
        )


async def get_owned_order(db, user, order_id):

    order = await db.scalar(
        select(Order)
        .where(
            Order.id == order_id,
            Order.user_id == user.id
        )
        .with_for_update()
    )

    if order is None:
        raise OrderNotFoundError(
            "Order not found"
        )

    return order


async def build_tracking_response(db, order):

    await db.flush()

    items = (
        await db.scalars(
            select(OrderItem)
            .where(OrderItem.order_id == order.id)
        )
    ).all()

    history = (
        await db.scalars(
            select(OrderStatusHistory)
            .where(
                OrderStatusHistory.order_id == order.id
            )
            .order_by(
                OrderStatusHistory.changed_at
            )
        )
    ).all()

    elapsed = (
        datetime.now(timezone.utc)
        - order.created_at
    ).total_seconds()

    remaining = max(
        0,
        math.ceil(
            simulation_duration(order) - elapsed
        )
    )

    if order.status in TERMINAL_STATUSES:
        remaining = 0

    return TrackOrderResponse(
        order_id=order.id,
        restaurant_id=order.restaurant_id,
        status=order.status,
        total_amount=order.total_amount,
        eta_minutes=order.eta_minutes,
        delivery_address=order.delivery_address,
        created_at=order.created_at,

        can_cancel=(
            order.status in CANCELLABLE_STATUSES
        ),

        simulated_remaining_seconds=remaining,

        items=[
            OrderItemResponse(
                dish_id=item.dish_id,
                name=item.dish_name,
                quantity=item.quantity,
                unit_price=item.unit_price,
                total_price=item.quantity * item.unit_price
            )
            for item in items
        ],

        status_history=[
            OrderStatusResponse(
                status=record.status,
                changed_at=record.changed_at
            )
            for record in history
        ]
    )


async def track_order(db, user, order_id):

    order = await get_owned_order(
        db,
        user,
        order_id
    )

    advance_order(db, order)

    response = await build_tracking_response(
        db,
        order
    )

    await db.commit()

    return response


async def cancel_order(db, user, order_id):

    order = await get_owned_order(
        db,
        user,
        order_id
    )

    advance_order(db, order)

    if order.status == "CANCELLED":

        response = await build_tracking_response(
            db,
            order
        )

        await db.commit()

        return response

    if order.status not in CANCELLABLE_STATUSES:

        raise CancellationError(
            f"Cannot cancel order with status {order.status}"
        )

    order.status = "CANCELLED"

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="CANCELLED",
            changed_at=datetime.now(timezone.utc)
        )
    )

    response = await build_tracking_response(
        db,
        order
    )

    await db.commit()

    return response