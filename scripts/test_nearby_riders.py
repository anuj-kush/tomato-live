
from sqlalchemy.orm import Session

from app.database import engine
from app.services.dispatch import find_available_nearby_riders


with Session(engine) as db:
    riders = find_available_nearby_riders(
        db=db,
        longitude=77.0266,
        latitude=28.4595,
        radius_km=5,
    )

    print("Available nearby riders:")

    for rider in riders:
        print(rider)

    if not riders:
        print("No available nearby riders found.")
