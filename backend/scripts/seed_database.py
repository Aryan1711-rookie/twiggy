import asyncio
import json

from pathlib import Path
from collections import Counter

from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert

from app.database import AsyncSessionLocal, engine
from app.models import Restaurant, Dish


DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_json(filename):
    path = DATA_DIR / filename

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def validate_dataset(restaurants, dishes):

    if len(restaurants) != 120:
        raise ValueError("Expected 120 restaurants")

    if len(dishes) != 3000:
        raise ValueError("Expected 3000 dishes")

    restaurant_ids = {r["id"] for r in restaurants}
    dish_ids = {d["id"] for d in dishes}

    if len(restaurant_ids) != 120:
        raise ValueError("Duplicate restaurant IDs detected")

    if len(dish_ids) != 3000:
        raise ValueError("Duplicate dish IDs detected")

    for dish in dishes:
        if dish["restaurant_id"] not in restaurant_ids:
            raise ValueError(
                f"Invalid restaurant reference: {dish['id']}"
            )

    counts = Counter(d["restaurant_id"] for d in dishes)

    if any(counts[rid] != 25 for rid in restaurant_ids):
        raise ValueError("Expected 25 dishes per restaurant")

    print("Dataset validation successful")


async def upsert_records(session, model, records, batch_size=250):

    for start in range(0, len(records), batch_size):

        batch = records[start:start + batch_size]

        stmt = insert(model).values(batch)

        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={
                key: stmt.excluded[key]
                for key in batch[0]
                if key != "id"
            }
        )

        await session.execute(stmt)


async def seed_database():

    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    validate_dataset(restaurants, dishes)

    async with AsyncSessionLocal() as session:

        async with session.begin():

            print("Importing restaurants...")

            await upsert_records(
                session,
                Restaurant,
                restaurants
            )

            print("Importing dishes...")

            await upsert_records(
                session,
                Dish,
                dishes
            )

            restaurant_count = await session.scalar(
                select(func.count()).select_from(Restaurant)
            )

            dish_count = await session.scalar(
                select(func.count()).select_from(Dish)
            )

        print("\nDatabase seeded successfully!")
        print(f"Total restaurants: {restaurant_count}")
        print(f"Total dishes: {dish_count}")


async def main():
    try:
        await seed_database()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(
        main(),
        loop_factory=asyncio.SelectorEventLoop
    )