import asyncio
from app.core.database import engine, async_session_factory
from app.models.base import Base
from app.models import alert, audit, drone, mission, telemetry, user
from app.core.security import hash_password
from sqlalchemy import select

async def init_db():
    print("Creating tables if they don't exist...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Tables created successfully!")

    print("Seeding default admin user...")
    async with async_session_factory() as db:
        admin = await db.scalar(select(user.User).where(user.User.username == "admin"))
        if not admin:
            db.add(user.User(
                username="admin",
                email="admin@droneguard.local",
                hashed_password=hash_password(__import__("os").environ["ADMIN_PASSWORD"]),
                role=user.UserRole.admin,
                is_active=True
            ))
            await db.commit()

        else:
            print("Admin user already exists. Skipping.")

        print("Seeding default drones...")
        # Check if drones exist
        drone_count = await db.scalar(select(drone.Drone).limit(1))
        if not drone_count:
            drones = [
                drone.Drone(name="Alpha-1", serial_number="SN-A1-001", status=drone.DroneStatus.active, model="DJI Mavic 3 Enterprise"),
                drone.Drone(name="Bravo-2", serial_number="SN-B2-042", status=drone.DroneStatus.active, model="Parrot Anafi USA"),
                drone.Drone(name="Charlie-3", serial_number="SN-C3-118", status=drone.DroneStatus.maintenance, model="Skydio X2E")
            ]
            db.add_all(drones)
            await db.commit()
            print("Successfully added 3 default drones to the registry!")
        else:
            print("Drones already exist. Skipping.")

if __name__ == "__main__":
    asyncio.run(init_db())
