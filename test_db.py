import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import select
from app.models.alert import Alert

async def main():
    engine = create_async_engine("postgresql+asyncpg://drone_user:CHANGE_ME@localhost:5432/drone_security")
    async with AsyncSession(engine) as db:
        res = await db.execute(select(Alert).where(Alert.id == "389ead7d-bafe-4d7c-98fc-22e103fb08b5"))
        print(res.scalar_one_or_none())

asyncio.run(main())
