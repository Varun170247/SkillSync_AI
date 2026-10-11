from __future__ import annotations

import argparse
from pathlib import Path
import sys

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kafka_pipeline.consumers.raw_job_consumer import RawJobConsumer
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description="SkillSync AI - Kafka Raw Job Event Consumer")
    parser.add_argument(
        "--max-messages",
        type=int,
        default=None,
        help="Maximum number of messages to process before exiting (default: run indefinitely)",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Do not persist consumed events to data/consumed/jobs_stream.jsonl",
    )
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    logger = get_logger("run_kafka_consumer")
    logger.info("Starting Raw Job Consumer...")

    consumer = RawJobConsumer(save_to_disk=not args.no_save)
    try:
        consumer.start_listening(max_messages=args.max_messages)
    except KeyboardInterrupt:
        logger.info("Consumer interrupted by user.")
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
