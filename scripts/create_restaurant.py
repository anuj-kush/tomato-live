
from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from app.database import engine
from app.models import User, UserRole

password_hasher = PasswordHash.recommended()

with Session(engine) as db:
    email = "restaurant@test.com"

    existing = db.query(User).filter(
        User.email == email
    ).first()

    if existing:
        print("Restaurant account already exists.")
    else:
        restaurant = User(
            full_name="Test Restaurant",
            email=email,
            password_hash=password_hasher.hash("Restaurant123"),
            role=UserRole.RESTAURANT,
            is_active=True,
        )

        db.add(restaurant)
        db.commit()

        print("Restaurant account created successfully.")
        print("Restaurant ID:", restaurant.id)
