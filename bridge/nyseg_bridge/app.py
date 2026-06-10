"""Application entry point for the NYSEG LXC bridge."""

from __future__ import annotations

import argparse
import logging
import time

from .config import BridgeConfig, load_config
from .mqtt_bridge import NysegMqttBridge
from .scraper import NysegScraper

LOGGER = logging.getLogger(__name__)


def main() -> int:
    """Run the bridge."""

    args = _parse_args()
    config = load_config(args.config)
    _configure_logging(config)

    scraper = NysegScraper(config.selenium)
    bridge = NysegMqttBridge(config.mqtt)

    bridge.connect()
    bridge.publish_discovery()
    try:
        if args.once:
            _run_once(scraper, bridge, config)
            return 0

        while True:
            cycle_started = time.monotonic()
            _run_once(scraper, bridge, config)
            sleep_seconds = max(
                0,
                config.bridge.scan_interval_minutes * 60
                - (time.monotonic() - cycle_started),
            )
            time.sleep(sleep_seconds)
    finally:
        bridge.disconnect()


def _run_once(
    scraper: NysegScraper,
    bridge: NysegMqttBridge,
    config: BridgeConfig,
) -> None:
    try:
        result = scraper.fetch(config.nyseg.username, config.nyseg.password)
    except Exception as err:
        LOGGER.exception("NYSEG scrape failed")
        bridge.publish_error(err)
        return

    LOGGER.info(
        "Scrape succeeded for %s with %s samples",
        result.usage_date,
        result.sample_count,
    )
    bridge.publish_result(result)


def _configure_logging(config: BridgeConfig) -> None:
    logging.basicConfig(
        level=getattr(logging, config.bridge.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="NYSEG MQTT bridge")
    parser.add_argument(
        "--config",
        default="/etc/nyseg-bridge/config.yaml",
        help="Path to YAML config file",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run one scrape/publish cycle and exit",
    )
    return parser.parse_args()
