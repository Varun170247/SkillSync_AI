from __future__ import annotations

import argparse
from pathlib import Path
import sys
import time

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kafka_pipeline.producers.greenhouse_producer import GreenhouseJobProducer
from kafka_pipeline.producers.lever_producer import LeverJobProducer
from kafka_pipeline.producers.scraper_producer import ScraperJobProducer
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description="SkillSync AI - Kafka Job Event Producer")
    parser.add_argument(
        "--source",
        choices=["all", "greenhouse", "lever", "scraped"],
        default="all",
        help="Source to collect and publish to Kafka (default: all)",
    )
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    logger = get_logger("run_kafka_producer")
    logger.info("Starting Kafka Job Producer pipeline (source: %s)...", args.source)

    start_time = time.time()
    total_published = 0

    producers = []
    if args.source in ("all", "greenhouse"):
        producers.append(("Greenhouse", GreenhouseJobProducer()))
    if args.source in ("all", "lever"):
        producers.append(("Lever", LeverJobProducer()))
    if args.source in ("all", "scraped"):
        producers.append(("Scraped", ScraperJobProducer()))

    for name, producer in producers:
        try:
            logger.info("Executing %s Producer...", name)
            count = producer.stream_jobs()
            total_published += count
        except Exception as err:
            logger.error("Error executing %s Producer: %s", name, err)
        finally:
            producer.close()

    duration = time.time() - start_time
    logger.info("Producer run completed: streamed %s events to Kafka in %.2f seconds.", total_published, duration)


if __name__ == "__main__":
    main()
