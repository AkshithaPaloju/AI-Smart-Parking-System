import os
from pathlib import Path


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-key-for-production")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + str(Path(__file__).resolve().parent / "parking.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Set PUBLIC_BASE_URL to a phone-reachable address, e.g. http://192.168.1.10:5000
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    # Set SENSOR_API_KEY before connecting real sensor hardware.
    SENSOR_API_KEY = os.environ.get("SENSOR_API_KEY", "demo-sensor-key")
