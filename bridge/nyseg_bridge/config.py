"""Configuration loading for the NYSEG MQTT bridge."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    """Raised when the bridge config is invalid."""


@dataclass(slots=True, frozen=True)
class NysegConfig:
    """NYSEG portal credentials."""

    username: str
    password: str


@dataclass(slots=True, frozen=True)
class MqttConfig:
    """MQTT connection settings."""

    host: str
    port: int
    username: str | None
    password: str | None
    discovery_prefix: str
    topic_prefix: str
    client_id: str
    retain: bool


@dataclass(slots=True, frozen=True)
class BridgeRuntimeConfig:
    """Bridge polling and logging settings."""

    scan_interval_minutes: int
    log_level: str


@dataclass(slots=True, frozen=True)
class SeleniumConfig:
    """Browser and driver settings."""

    chromedriver_path: str | None
    chrome_binary: str | None
    headless: bool
    page_load_timeout_seconds: int


@dataclass(slots=True, frozen=True)
class BridgeConfig:
    """Full application config."""

    nyseg: NysegConfig
    mqtt: MqttConfig
    bridge: BridgeRuntimeConfig
    selenium: SeleniumConfig


def load_config(path: str | Path) -> BridgeConfig:
    """Load configuration from a YAML file with env var fallbacks."""

    config_path = Path(path)
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as err:
        raise ConfigError(f"Config file not found: {config_path}") from err
    except yaml.YAMLError as err:
        raise ConfigError(f"Invalid YAML in config file: {config_path}") from err

    if not isinstance(raw, dict):
        raise ConfigError("Root config must be a YAML mapping")

    nyseg_raw = _get_section(raw, "nyseg")
    mqtt_raw = _get_section(raw, "mqtt")
    bridge_raw = _get_section(raw, "bridge")
    selenium_raw = _get_section(raw, "selenium")

    username = _required_string(
        _first_non_empty(nyseg_raw.get("username"), os.getenv("NYSEG_USERNAME")),
        "nyseg.username",
    )
    password = _required_string(
        _first_non_empty(nyseg_raw.get("password"), os.getenv("NYSEG_PASSWORD")),
        "nyseg.password",
    )

    host = _required_string(
        _first_non_empty(mqtt_raw.get("host"), os.getenv("MQTT_HOST")),
        "mqtt.host",
    )
    port = _coerce_int(_first_non_empty(mqtt_raw.get("port"), os.getenv("MQTT_PORT"), 1883), "mqtt.port")
    scan_interval_minutes = _coerce_int(
        _first_non_empty(
            bridge_raw.get("scan_interval_minutes"),
            os.getenv("NYSEG_SCAN_INTERVAL_MINUTES"),
            60,
        ),
        "bridge.scan_interval_minutes",
    )
    page_load_timeout_seconds = _coerce_int(
        _first_non_empty(
            selenium_raw.get("page_load_timeout_seconds"),
            os.getenv("NYSEG_PAGE_LOAD_TIMEOUT_SECONDS"),
            60,
        ),
        "selenium.page_load_timeout_seconds",
    )

    if scan_interval_minutes < 1:
        raise ConfigError("bridge.scan_interval_minutes must be at least 1")
    if page_load_timeout_seconds < 1:
        raise ConfigError("selenium.page_load_timeout_seconds must be at least 1")

    return BridgeConfig(
        nyseg=NysegConfig(username=username, password=password),
        mqtt=MqttConfig(
            host=host,
            port=port,
            username=_optional_string(_first_non_empty(mqtt_raw.get("username"), os.getenv("MQTT_USERNAME"))),
            password=_optional_string(_first_non_empty(mqtt_raw.get("password"), os.getenv("MQTT_PASSWORD"))),
            discovery_prefix=_required_string(
                _first_non_empty(mqtt_raw.get("discovery_prefix"), "homeassistant"),
                "mqtt.discovery_prefix",
            ),
            topic_prefix=_required_string(
                _first_non_empty(mqtt_raw.get("topic_prefix"), "nyseg_bridge"),
                "mqtt.topic_prefix",
            ),
            client_id=_required_string(
                _first_non_empty(mqtt_raw.get("client_id"), "nyseg-bridge"),
                "mqtt.client_id",
            ),
            retain=_coerce_bool(_first_non_empty(mqtt_raw.get("retain"), True), "mqtt.retain"),
        ),
        bridge=BridgeRuntimeConfig(
            scan_interval_minutes=scan_interval_minutes,
            log_level=_required_string(
                _first_non_empty(bridge_raw.get("log_level"), "INFO"),
                "bridge.log_level",
            ).upper(),
        ),
        selenium=SeleniumConfig(
            chromedriver_path=_optional_string(
                _first_non_empty(
                    selenium_raw.get("chromedriver_path"),
                    os.getenv("CHROMEDRIVER"),
                    os.getenv("WEBDRIVER_CHROME_DRIVER"),
                )
            ),
            chrome_binary=_optional_string(
                _first_non_empty(
                    selenium_raw.get("chrome_binary"),
                    os.getenv("CHROME_BINARY"),
                    os.getenv("GOOGLE_CHROME_BIN"),
                    os.getenv("CHROMIUM_BINARY"),
                )
            ),
            headless=_coerce_bool(_first_non_empty(selenium_raw.get("headless"), True), "selenium.headless"),
            page_load_timeout_seconds=page_load_timeout_seconds,
        ),
    )


def _get_section(raw: dict[str, Any], name: str) -> dict[str, Any]:
    section = raw.get(name, {})
    if not isinstance(section, dict):
        raise ConfigError(f"{name} must be a mapping")
    return section


def _required_string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{name} is required")
    return value.strip()


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ConfigError("Expected a string value")
    stripped = value.strip()
    return stripped or None


def _coerce_int(value: Any, name: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as err:
        raise ConfigError(f"{name} must be an integer") from err


def _coerce_bool(value: Any, name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off"}:
            return False
    raise ConfigError(f"{name} must be a boolean")


def _first_non_empty(*values: Any) -> Any:
    for value in values:
        if value not in (None, ""):
            return value
    return None
