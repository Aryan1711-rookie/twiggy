import math


EARTH_RADIUS_KM = 6371
AVERAGE_SPEED_KMPH = 25


def haversine_distance(lat1, lng1, lat2, lng2):

    lat1, lng1, lat2, lng2 = map(
        math.radians,
        [lat1, lng1, lat2, lng2]
    )

    delta_lat = lat2 - lat1
    delta_lng = lng2 - lng1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return (
        EARTH_RADIUS_KM
        * 2
        * math.asin(math.sqrt(a))
    )


def calculate_delivery_eta(
    restaurant,
    user,
    prep_minutes: int
) -> int:

    distance = haversine_distance(
        restaurant.lat,
        restaurant.lng,
        user.lat,
        user.lng
    )

    travel_minutes = max(
        1,
        math.ceil(
            distance / AVERAGE_SPEED_KMPH * 60
        )
    )

    return prep_minutes + travel_minutes