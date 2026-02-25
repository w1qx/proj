#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════
# Drone Security Platform — Sample API Requests
# ═══════════════════════════════════════════════════════════
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"

echo "═══ 1. Health Check ═══"
curl -s "$BASE_URL/health" | python3 -m json.tool

echo -e "\n═══ 2. Readiness Check ═══"
curl -s "$BASE_URL/ready" | python3 -m json.tool

echo -e "\n═══ 3. Login ═══"
TOKEN_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123!"}')
echo "$TOKEN_RESPONSE" | python3 -m json.tool

ACCESS_TOKEN=$(echo "$TOKEN_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $ACCESS_TOKEN"

echo -e "\n═══ 4. Register a Drone (admin only) ═══"
DRONE_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/drones" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{
    "name": "Falcon-01",
    "serial_number": "FLC-2024-001",
    "facility_id": "facility-alpha",
    "region": "zone-north",
    "model": "DJI Matrice 350"
  }')
echo "$DRONE_RESPONSE" | python3 -m json.tool

DRONE_ID=$(echo "$DRONE_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")

echo -e "\n═══ 5. Start a Mission ═══"
MISSION_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/missions/start" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d "{
    \"drone_id\": \"$DRONE_ID\",
    \"notes\": \"Perimeter patrol - north sector\"
  }")
echo "$MISSION_RESPONSE" | python3 -m json.tool

MISSION_ID=$(echo "$MISSION_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")

echo -e "\n═══ 6. Ingest Telemetry ═══"
curl -s -X POST "$BASE_URL/api/v1/drone/telemetry" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d "{
    \"drone_id\": \"$DRONE_ID\",
    \"timestamp\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",
    \"mission_id\": \"$MISSION_ID\",
    \"gps\": {\"lat\": 25.276987, \"lon\": 55.296249, \"alt\": 120.5, \"hdop\": 0.8},
    \"battery_level\": 78.5,
    \"velocity\": 15.2,
    \"heading\": 270.0,
    \"detections\": [
      {\"type\": \"person\", \"confidence\": 0.94, \"bbox\": {\"x\": 120, \"y\": 80, \"w\": 60, \"h\": 150}},
      {\"type\": \"vehicle\", \"confidence\": 0.88, \"bbox\": {\"x\": 300, \"y\": 200, \"w\": 180, \"h\": 120}}
    ]
  }" | python3 -m json.tool

echo -e "\n═══ 7. Ingest Low-Battery Telemetry (triggers alert) ═══"
curl -s -X POST "$BASE_URL/api/v1/drone/telemetry" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d "{
    \"drone_id\": \"$DRONE_ID\",
    \"timestamp\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",
    \"mission_id\": \"$MISSION_ID\",
    \"gps\": {\"lat\": 25.277, \"lon\": 55.297, \"alt\": 115.0},
    \"battery_level\": 12.0,
    \"velocity\": 8.0,
    \"heading\": 90.0,
    \"detections\": [
      {\"type\": \"fire\", \"confidence\": 0.97}
    ]
  }" | python3 -m json.tool

echo -e "\n═══ 8. List Alerts ═══"
curl -s "$BASE_URL/api/v1/alerts?page=1&page_size=10" \
  -H "$AUTH" | python3 -m json.tool

echo -e "\n═══ 9. List Drones ═══"
curl -s "$BASE_URL/api/v1/drones" \
  -H "$AUTH" | python3 -m json.tool

echo -e "\n═══ 10. Get Statistics ═══"
curl -s "$BASE_URL/api/v1/statistics?period=daily" \
  -H "$AUTH" | python3 -m json.tool

echo -e "\n═══ 11. End Mission ═══"
curl -s -X POST "$BASE_URL/api/v1/missions/$MISSION_ID/end" \
  -H "Content-Type: application/json" \
  -H "$AUTH" \
  -d '{"notes": "Patrol completed successfully"}' | python3 -m json.tool

echo -e "\n═══ 12. Mission Report ═══"
curl -s "$BASE_URL/api/v1/missions/$MISSION_ID/report" \
  -H "$AUTH" | python3 -m json.tool

echo -e "\n═══ 13. WebSocket Connection (using websocat) ═══"
echo "Run: websocat 'ws://localhost:8000/ws/alerts?token=$ACCESS_TOKEN'"
echo "Or:  websocat 'ws://localhost:8000/ws/alerts?token=$ACCESS_TOKEN&drone_id=$DRONE_ID'"
