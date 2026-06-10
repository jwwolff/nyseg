# NYSEG Home Assistant Integration

Home Assistant custom integration that logs into the NYSEG portal with Selenium and exposes scraped daily energy usage as a sensor.

## Install

1. Copy `custom_components/nyseg/` into your Home Assistant config directory under `custom_components/`.
2. Restart Home Assistant.
3. In Home Assistant, go to `Settings -> Devices & Services -> Add Integration`.
4. Add `NYSEG` and enter your NYSEG username and password.

## Entity behavior

- Creates one sensor: `sensor.nyseg_energy`
- Sensor state is the latest scraped `kWh` value
- Sensor attributes include:
  - `usage_date`
  - `daily_values`
  - `sample_count`

## Runtime requirement

This integration uses Selenium with headless Chrome. Your Home Assistant environment must be able to run Chrome/Chromium in the same container or host where Home Assistant executes the integration.

If Home Assistant is running in a container or HAOS, browser automation may require additional setup or may not be practical. In that case, the better architecture is usually:

- run the scraper externally on another machine
- publish the result to Home Assistant via MQTT or REST

## Current limitations

- NYSEG page structure changes can break the scraper.
- Multi-factor auth or login changes are not handled.
- The integration depends on the customer portal opening the energy insights window and exposing the current chart elements.
