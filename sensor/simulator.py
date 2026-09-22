"""
Urban Pulse sensor simulator.
Creates realistic-looking temperature/humidity observations and sends them
to the local FastAPI server. No ESP32 is required for this stage.
"""

import math
import random
import time
from datetime import datetime, timezone
import requests

API = "http://127.0.0.1:8000/measurements"

LOCATIONS = [
    ("school", 10.7769, 106.7009, 0.0),
    ("dense_urban", 10.7820, 106.6950, 1.3),
    ("park", 10.7730, 106.7040, -1.8),
    ("residential", 10.7680, 106.6920, -0.5),
]

def generate_measurement(device_id, lat, lon, offset):
    now = datetime.now(timezone.utc)
    local_hour = (now.hour + 7) % 24

    # Synthetic daily cycle: warmer in the afternoon.
    daily = 3.8 * math.sin((local_hour - 8) / 24 * 2 * math.pi)
    noise = random.gauss(0, 0.35)

    temperature = 29.0 + daily + offset + noise
    humidity = 72 - 10 * math.sin((local_hour - 8) / 24 * 2 * math.pi) + random.gauss(0, 1.5)

    return {
        "device_id": device_id,
        "timestamp": now.isoformat(),
        "latitude": lat,
        "longitude": lon,
        "temperature": round(temperature, 2),
        "humidity": round(max(20, min(100, humidity)), 2),
    }

def main():
    print("Urban Pulse simulator started. Press Ctrl+C to stop.")
    while True:
        for name, lat, lon, offset in LOCATIONS:
            payload = generate_measurement(name, lat, lon, offset)
            try:
                r = requests.post(API, json=payload, timeout=5)
                print(r.status_code, payload)
            except requests.RequestException as e:
                print("Server unavailable:", e)

        time.sleep(10)

if __name__ == "__main__":
    main()
