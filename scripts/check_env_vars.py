import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

required_vars = [
    "DATABASE_URL",
    "DB_NAME",
    "DB_PORT",
    "KAFKA_BOOTSTRAP_SERVERS",
    "KAFKA_TOPIC_JOBS_RAW",
    "KAFKA_CONSUMER_GROUP",
]

for var in required_vars:
    val = os.getenv(var)
    status = "Configured" if (val and len(val.strip()) > 0) else "Missing/Empty"
    print(f" {var:<25}: {status}")
