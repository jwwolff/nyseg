# NYSEG Home Assistant Bridge

This repo now includes a standalone NYSEG bridge intended to run outside Home Assistant, ideally in a Debian LXC. The bridge logs into the NYSEG portal with Selenium, scrapes daily energy usage, and publishes the result to Home Assistant through MQTT discovery.

## Recommended architecture

- Run `bridge/nyseg_bridge` in its own LXC with Chromium and `chromedriver`
- Connect it to the same MQTT broker Home Assistant already uses
- Let Home Assistant auto-discover the sensor through MQTT discovery

This avoids trying to run Chrome inside HAOS or inside the Home Assistant container.

## What Home Assistant gets

The bridge publishes one MQTT-discovered sensor:

- `sensor.nyseg_energy`

The sensor state is the latest scraped `kWh` value. Attributes include:

- `usage_date`
- `daily_values`
- `sample_count`
- `scraped_at`
- `bridge_host`
- `last_error`

## LXC setup

Recommended base image: Debian 12.

1. Install system packages inside the LXC:

```bash
apt update
apt install -y python3 python3-venv chromium chromium-driver
```

2. Create a service user and directories:

```bash
useradd --system --create-home --home-dir /opt/nyseg-bridge nyseg
mkdir -p /etc/nyseg-bridge
```

3. Copy this repo's `bridge/` directory to `/opt/nyseg-bridge/`.

4. Create the virtual environment and install Python dependencies:

```bash
python3 -m venv /opt/nyseg-bridge/.venv
/opt/nyseg-bridge/.venv/bin/pip install --upgrade pip
/opt/nyseg-bridge/.venv/bin/pip install -r /opt/nyseg-bridge/requirements.txt
```

5. Copy and edit the config:

```bash
cp /opt/nyseg-bridge/config.example.yaml /etc/nyseg-bridge/config.yaml
```

6. Install the systemd unit from `deploy/systemd/nyseg-bridge.service` to `/etc/systemd/system/nyseg-bridge.service`, then enable it:

```bash
systemctl daemon-reload
systemctl enable --now nyseg-bridge
```

## Bridge config

Example config lives at `bridge/config.example.yaml`.

Important fields:

- `nyseg.username`
- `nyseg.password`
- `mqtt.host`
- `mqtt.port`
- `mqtt.username`
- `mqtt.password`
- `bridge.scan_interval_minutes`
- `selenium.chromedriver_path`
- `selenium.chrome_binary`

The bridge also supports env var overrides for common secrets and executable paths:

- `NYSEG_USERNAME`
- `NYSEG_PASSWORD`
- `MQTT_HOST`
- `MQTT_PORT`
- `MQTT_USERNAME`
- `MQTT_PASSWORD`
- `CHROMEDRIVER`
- `WEBDRIVER_CHROME_DRIVER`
- `CHROME_BINARY`
- `GOOGLE_CHROME_BIN`
- `CHROMIUM_BINARY`

## Local test inside the LXC

Run one scrape/publish cycle:

```bash
cd /opt/nyseg-bridge
.venv/bin/python -m nyseg_bridge --config /etc/nyseg-bridge/config.yaml --once
```

## Repo layout

- `bridge/nyseg_bridge/`: standalone scraper and MQTT bridge
- `bridge/config.example.yaml`: sample bridge config
- `bridge/requirements.txt`: Python dependencies for the LXC service
- `deploy/systemd/nyseg-bridge.service`: systemd unit for the LXC
- `custom_components/nyseg/`: legacy in-Home-Assistant integration kept for reference

## Current limitations

- NYSEG page structure changes can break the scraper.
- Multi-factor auth or login changes are not handled.
- The bridge depends on the customer portal opening the energy insights window and exposing the current chart elements.
- MQTT discovery must be enabled in Home Assistant.
