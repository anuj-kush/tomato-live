
from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from app.database import engine
from app.models import User, UserRole, Rider

password_hasher = PasswordHash.recommended()

with Session(engine) as db:
    email = "rider@test.com"

    rider_user = db.query(User).filter(User.email == email).first()

    if rider_user:
        if rider_user.role != UserRole.RIDER:
            print("This email already belongs to a non-rider account.")
            raise SystemExit(1)

        print("Rider account already exists.")

    else:
        rider_user = User(
            full_name="Test Rider",
            email=email,
            password_hash=password_hasher.hash("Rider12345"),
            role=UserRole.RIDER,
            is_active=True,
        )

        db.add(rider_user)
        db.commit()
        db.refresh(rider_user)

    rider_profile = (
        db.query(Rider)
        .filter(Rider.user_id == rider_user.id)
        .first()
    )

    if not rider_profile:
        rider_profile = Rider(
            user_id=rider_user.id,
            capacity=2,
            active_orders=0,
            is_available=True,
            is_online=True,
        )

        db.add(rider_profile)
        db.commit()
        db.refresh(rider_profile)

    print("Rider account ready!")
    print("User ID:", rider_user.id)
    print("Rider Profile ID:", rider_profile.id)
