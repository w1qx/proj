import asyncio
import httpx

async def main():
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        # Login
        r = await client.post("/api/v1/auth/login", data={"username": "admin", "password": "admin123!"})
        r.raise_for_status()
        token = r.json()["access_token"]
        
        # Get stats
        r = await client.get("/api/v1/statistics", params={"period": "daily", "detections_period": "daily"}, headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        stats = r.json()
        
        print("Stats Top Detections:")
        for d in stats.get("top_detection_types", []):
            print(f"  {d['type']}: {d['count']}")

if __name__ == "__main__":
    asyncio.run(main())
