import math


def calculate_eta(
    rider_latitude: float,
    rider_longitude: float,
    delivery_latitude: float,
    delivery_longitude: float,
    average_speed_kmph: float = 20,
):
    earth_radius_km = 6371

    lat1 = math.radians(rider_latitude)
    lat2 = math.radians(delivery_latitude)

    lat_difference = math.radians(
        delivery_latitude - rider_latitude
    )
    lon_difference = math.radians(
        delivery_longitude - rider_longitude
    )

    a = (
        math.sin(lat_difference / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(lon_difference / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    distance_km = earth_radius_km * c

    eta_minutes = (distance_km / average_speed_kmph) * 60

    return {
        "distance_km": round(distance_km, 2),
        "eta_minutes": max(1, round(eta_minutes)),
    }