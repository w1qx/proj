import asyncio
from datetime import datetime, UTC
import uuid
from sqlalchemy import select
from app.core.database import async_session_factory
from app.models.telemetry import TelemetryLog, Detection
from app.models.drone import Drone

async def seed_data():
    async with async_session_factory() as db:
        drone = await db.scalar(select(Drone).limit(1))
        
        now = datetime.now(UTC)
        t = TelemetryLog(
            drone_id=drone.id,
            timestamp=now,
            lat=0, lon=0, alt=0,
            battery_level=100
        )
        db.add(t)
        await db.flush()

        d = Detection(
            telemetry_id=t.id,
            type="fire",
            confidence=0.99,
            extra_meta={"tracking_id": f"trk_live_test_{uuid.uuid4()}"}
        )
        db.add(d)

        await db.commit()
        print("Live tracking data seeded!")

if __name__ == "__main__":
    asyncio.run(seed_data())
