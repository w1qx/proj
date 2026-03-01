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
                hashed_password=hash_password("Admin1234!"),
                role=user.UserRole.admin,
                is_active=True
            ))
            await db.commit()
            print("Admin user created successfully! (Username: admin | Password: Admin1234!)")
        else:
            print("Admin user already exists. Skipping.")

if __name__ == "__main__":
    asyncio.run(init_db())
