"""MQTT publishing for the NYSEG external bridge."""

from __future__ import annotations

from dataclasses import asdict
import json
import logging
import socket

import paho.mqtt.client as mqtt

from .config import MqttConfig
from .scraper import ScrapeResult

LOGGER = logging.getLogger(__name__)


class NysegMqttBridge:
    """Publish NYSEG scrape results to MQTT with Home Assistant discovery."""

    def __init__(self, config: MqttConfig) -> None:
        """Initialize the MQTT client."""

        self._config = config
        self._availability_topic = f"{config.topic_prefix}/status"
        self._state_topic = f"{config.topic_prefix}/energy/state"
        self._attributes_topic = f"{config.topic_prefix}/energy/attributes"
        self._discovery_topic = (
            f"{config.discovery_prefix}/sensor/nyseg_energy/config"
        )
        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=config.client_id,
        )
        self._client.enable_logger(LOGGER)
        self._client.will_set(
            self._availability_topic,
            payload="offline",
            qos=1,
            retain=True,
        )
        if config.username:
            self._client.username_pw_set(config.username, config.password)

    def connect(self) -> None:
        """Connect to MQTT and start the network loop."""

        self._client.connect(self._config.host, self._config.port, keepalive=60)
        self._client.loop_start()

    def disconnect(self) -> None:
        """Disconnect cleanly from MQTT."""

        try:
            self._publish(self._availability_topic, "offline", retain=True)
        finally:
            self._client.loop_stop()
            self._client.disconnect()

    def publish_discovery(self) -> None:
        """Publish Home Assistant MQTT discovery."""

        payload = {
            "name": "NYSEG Energy",
            "object_id": "nyseg_energy",
            "unique_id": "nyseg_bridge_energy",
            "state_topic": self._state_topic,
            "json_attributes_topic": self._attributes_topic,
            "availability_topic": self._availability_topic,
            "payload_available": "online",
            "payload_not_available": "offline",
            "device_class": "energy",
            "state_class": "measurement",
            "unit_of_measurement": "kWh",
            "icon": "mdi:flash",
            "device": {
                "identifiers": ["nyseg_bridge"],
                "name": "NYSEG Bridge",
                "manufacturer": "Custom",
                "model": "NYSEG LXC Bridge",
                "sw_version": "0.1.0",
            },
        }
        self._publish(self._discovery_topic, json.dumps(payload), retain=True)
        self._publish(self._availability_topic, "online", retain=True)

    def publish_result(self, result: ScrapeResult) -> None:
        """Publish a successful scrape result."""

        attributes = {
            **asdict(result),
            "bridge_host": socket.gethostname(),
            "last_error": None,
        }
        self._publish(self._state_topic, str(result.energy), retain=self._config.retain)
        self._publish(
            self._attributes_topic,
            json.dumps(attributes),
            retain=self._config.retain,
        )

    def publish_error(self, error: Exception) -> None:
        """Publish a scrape failure without deleting the last good state."""

        payload = {
            "bridge_host": socket.gethostname(),
            "last_error": str(error),
        }
        self._publish(
            self._attributes_topic,
            json.dumps(payload),
            retain=self._config.retain,
        )

    def _publish(self, topic: str, payload: str, *, retain: bool) -> None:
        info = self._client.publish(topic, payload=payload, qos=1, retain=retain)
        info.wait_for_publish()
