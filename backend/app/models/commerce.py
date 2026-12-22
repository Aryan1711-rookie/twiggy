from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    Index,
    Uuid,
    func,
    text
)

from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


# ==================================================
# USER
# ==================================================

class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    name: Mapped[str] = mapped_column(String(100))

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True
    )

    password_hash: Mapped[str] = mapped_column(String(255))

    diet: Mapped[str] = mapped_column(String(20))

    allergens: Mapped[list[str]] = mapped_column(
        ARRAY(String(50)),
        default=list,
        server_default=text("'{}'")
    )

    budget: Mapped[int] = mapped_column(
        Integer,
        default=500
    )

    city: Mapped[str] = mapped_column(String(50))

    address: Mapped[str] = mapped_column(Text)

    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)

    is_eval_user: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "diet IN ('veg', 'jain', 'eggetarian', 'nonveg')",
            name="ck_user_diet"
        ),
        CheckConstraint("budget > 0", name="ck_user_budget"),
    )


# ==================================================
# RESTAURANT
# ==================================================

class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(
        String(10),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(String(150))

    city: Mapped[str] = mapped_column(String(50))

    cuisine: Mapped[str] = mapped_column(String(50))

    description: Mapped[str] = mapped_column(Text)

    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)

    rating: Mapped[float] = mapped_column(Float)

    open_hours: Mapped[str] = mapped_column(String(30))

    is_open: Mapped[bool] = mapped_column(Boolean)

    price_band: Mapped[int] = mapped_column(Integer)

    __table_args__ = (
        CheckConstraint(
            "rating BETWEEN 0 AND 5",
            name="ck_restaurant_rating"
        ),
        CheckConstraint(
            "price_band BETWEEN 1 AND 4",
            name="ck_restaurant_price_band"
        ),
        Index("ix_restaurant_city_open", "city", "is_open"),
    )


# ==================================================
# DISH
# ==================================================

class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[str] = mapped_column(
        String(10),
        primary_key=True
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id"),
        index=True
    )

    name: Mapped[str] = mapped_column(String(150))

    veg_type: Mapped[str] = mapped_column(String(20))

    jain_friendly: Mapped[bool] = mapped_column(Boolean)

    spice_level: Mapped[int] = mapped_column(Integer)

    allergens: Mapped[list[str]] = mapped_column(
        ARRAY(String(50)),
        default=list,
        server_default=text("'{}'")
    )

    price: Mapped[int] = mapped_column(Integer)

    prep_minutes: Mapped[int] = mapped_column(Integer)

    rating: Mapped[float] = mapped_column(Float)

    __table_args__ = (
        CheckConstraint(
            "veg_type IN ('veg', 'egg', 'nonveg')",
            name="ck_dish_veg_type"
        ),
        CheckConstraint(
            "spice_level BETWEEN 0 AND 5",
            name="ck_dish_spice"
        ),
        CheckConstraint("price > 0", name="ck_dish_price"),
        CheckConstraint(
            "prep_minutes > 0",
            name="ck_dish_prep_time"
        ),
        CheckConstraint(
            "rating BETWEEN 0 AND 5",
            name="ck_dish_rating"
        ),
        CheckConstraint(
            "NOT jain_friendly OR veg_type = 'veg'",
            name="ck_dish_jain"
        ),
    )


# ==================================================
# CART
# ==================================================

class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        unique=True
    )

    restaurant_id: Mapped[str | None] = mapped_column(
        ForeignKey("restaurants.id"),
        nullable=True
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1
    )

    max_total: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    max_eta_minutes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    excluded_allergens: Mapped[list[str]] = mapped_column(
        ARRAY(String(50)),
        default=list,
        server_default=text("'{}'")
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )
    requested_diet: Mapped[str | None] = mapped_column(
    String(20),
    nullable=True
    )

    __table_args__ = (
        CheckConstraint("version > 0", name="ck_cart_version"),
        CheckConstraint(
            "max_total IS NULL OR max_total > 0",
            name="ck_cart_max_total"
        ),
        CheckConstraint(
            "max_eta_minutes IS NULL OR max_eta_minutes > 0",
            name="ck_cart_max_eta"
        ),
    )


# ==================================================
# CART ITEM
# ==================================================

class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    cart_id: Mapped[UUID] = mapped_column(
        ForeignKey("carts.id", ondelete="CASCADE")
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id")
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        default=1
    )

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "dish_id",
            name="uq_cart_dish"
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_cart_item_quantity"
        ),
    )


# ==================================================
# ORDER CONFIRMATION
# ==================================================

class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        index=True
    )

    cart_id: Mapped[UUID] = mapped_column(
        ForeignKey("carts.id")
    )

    cart_version: Mapped[int] = mapped_column(Integer)

    snapshot_hash: Mapped[str] = mapped_column(String(64))

    total_amount: Mapped[int] = mapped_column(Integer)

    high_value_acknowledged: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "total_amount > 0",
            name="ck_confirmation_total"
        ),
    )


# ==================================================
# ORDER
# ==================================================

class Order(Base):
    __tablename__ = "orders"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        index=True
    )

    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id")
    )

    confirmation_id: Mapped[UUID] = mapped_column(
        ForeignKey("order_confirmations.id"),
        unique=True
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="PLACED"
    )

    total_amount: Mapped[int] = mapped_column(Integer)

    eta_minutes: Mapped[int] = mapped_column(Integer)

    delivery_address: Mapped[str] = mapped_column(Text)

    delivery_lat: Mapped[float] = mapped_column(Float)
    delivery_lng: Mapped[float] = mapped_column(Float)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            """
            status IN (
                'PLACED',
                'ACCEPTED',
                'PREPARING',
                'OUT_FOR_DELIVERY',
                'DELIVERED',
                'CANCELLED'
            )
            """,
            name="ck_order_status"
        ),
        CheckConstraint(
            "total_amount > 0",
            name="ck_order_total"
        ),
        CheckConstraint(
            "eta_minutes > 0",
            name="ck_order_eta"
        ),
    )


# ==================================================
# ORDER ITEM
# ==================================================

class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    order_id: Mapped[UUID] = mapped_column(
        ForeignKey("orders.id"),
        index=True
    )

    dish_id: Mapped[str] = mapped_column(
        ForeignKey("dishes.id")
    )

    dish_name: Mapped[str] = mapped_column(String(150))

    quantity: Mapped[int] = mapped_column(Integer)

    unit_price: Mapped[int] = mapped_column(Integer)

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_order_item_quantity"
        ),
        CheckConstraint(
            "unit_price > 0",
            name="ck_order_item_price"
        ),
    )


# ==================================================
# ORDER STATUS HISTORY
# ==================================================

class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4
    )

    order_id: Mapped[UUID] = mapped_column(
        ForeignKey("orders.id"),
        index=True
    )

    status: Mapped[str] = mapped_column(String(30))

    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )