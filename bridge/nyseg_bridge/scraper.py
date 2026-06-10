"""NYSEG scraping logic for the external bridge."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import re
import shutil
import time

from selenium import webdriver
from selenium.webdriver import ActionChains
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .config import SeleniumConfig


@dataclass(slots=True, frozen=True)
class ScrapeResult:
    """Normalized NYSEG scrape result."""

    energy: float
    usage_date: str
    daily_values: list[float]
    sample_count: int
    scraped_at: str


class NysegScraper:
    """Scrape usage data from the NYSEG customer portal."""

    def __init__(self, selenium_config: SeleniumConfig) -> None:
        """Store selenium runtime config."""

        self._config = selenium_config

    def fetch(self, username: str, password: str) -> ScrapeResult:
        """Log in to NYSEG and return normalized usage data."""

        chrome_options = Options()
        chrome_options.add_argument(
            "user-agent=Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        )
        if self._config.headless:
            chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")

        chrome_binary = _find_chrome_binary(self._config.chrome_binary)
        if chrome_binary is not None:
            chrome_options.binary_location = chrome_binary

        driver = _create_driver(chrome_options, self._config.chromedriver_path)
        driver.set_page_load_timeout(self._config.page_load_timeout_seconds)
        try:
            wait = WebDriverWait(driver, 20)
            actions = ActionChains(driver)

            driver.get(
                "https://www.nyseg.com/c/portal/login?redirect=https://portal.nyseg.com/auth"
            )

            email_input = wait.until(
                EC.presence_of_element_located(
                    (By.ID, "_com_liferay_login_web_portlet_LoginPortlet_login")
                )
            )
            email_input.send_keys(username)

            password_input = driver.find_element(
                By.ID, "_com_liferay_login_web_portlet_LoginPortlet_password"
            )
            password_input.send_keys(password)

            login_button = driver.find_element(
                By.XPATH,
                "//button[contains(@id,'_com_liferay_login_web_portlet_LoginPortlet')]",
            )
            login_button.click()

            more_data_button = wait.until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[contains(text(),'View More Energy Insights')]")
                )
            )
            driver.execute_script("arguments[0].scrollIntoView();", more_data_button)
            time.sleep(1)
            more_data_button.click()

            wait.until(lambda current: len(current.window_handles) > 1)
            original_window = driver.current_window_handle
            for window_handle in driver.window_handles:
                if window_handle != original_window:
                    driver.switch_to.window(window_handle)
                    break

            compare_usage_panel = wait.until(
                EC.presence_of_element_located((By.XPATH, "//*[@id='engage_insights_explore']"))
            )
            driver.execute_script("arguments[0].scrollIntoView();", compare_usage_panel)

            day_button = wait.until(
                EC.element_to_be_clickable(
                    (
                        By.XPATH,
                        "//*[@id='engage_insights_explore']//div[contains(text(),'Day')]",
                    )
                )
            )
            driver.execute_script("arguments[0].scrollIntoView();", day_button)
            day_button.click()

            usage_date = (datetime.today() + timedelta(days=2)).strftime("%Y-%m-%d")
            usage_values: list[float] = []

            bar_elements = wait.until(
                EC.presence_of_all_elements_located((By.XPATH, "//*[@id='engage-chart-bar']"))
            )
            for bar in bar_elements:
                actions.move_to_element(bar).perform()
                tooltip = wait.until(
                    EC.visibility_of_element_located(
                        (
                            By.XPATH,
                            "//div[@class='chart-tooltip__value' and contains(text(), 'kWh')]",
                        )
                    )
                )
                match = re.search(r"\d+\.\d+", tooltip.text)
                if match:
                    usage_values.append(float(match.group()))

            if not usage_values:
                raise ValueError("No usage values were found on the NYSEG insights page")

            return ScrapeResult(
                energy=usage_values[-1],
                usage_date=usage_date,
                daily_values=usage_values,
                sample_count=len(usage_values),
                scraped_at=datetime.now(timezone.utc).isoformat(),
            )
        finally:
            driver.quit()


def _create_driver(chrome_options: Options, configured_driver_path: str | None) -> webdriver.Chrome:
    """Create a Chrome webdriver with explicit driver resolution when possible."""

    chromedriver_path = _find_chromedriver(configured_driver_path)
    if chromedriver_path is not None:
        return webdriver.Chrome(
            service=Service(executable_path=chromedriver_path),
            options=chrome_options,
        )

    try:
        return webdriver.Chrome(options=chrome_options)
    except Exception as err:
        raise RuntimeError(
            "Unable to start Chrome WebDriver. Install chromedriver in the LXC, or set "
            "CHROMEDRIVER/WEBDRIVER_CHROME_DRIVER and optionally CHROME_BINARY/GOOGLE_CHROME_BIN."
        ) from err


def _find_chromedriver(configured_driver_path: str | None) -> str | None:
    """Find a usable chromedriver binary before falling back to Selenium Manager."""

    for candidate in (
        configured_driver_path,
        os.getenv("CHROMEDRIVER"),
        os.getenv("WEBDRIVER_CHROME_DRIVER"),
        shutil.which("chromedriver"),
        "/usr/bin/chromedriver",
        "/usr/local/bin/chromedriver",
    ):
        if path := _validate_executable_path(candidate):
            return path
    return None


def _find_chrome_binary(configured_binary_path: str | None) -> str | None:
    """Find a Chrome/Chromium browser binary when the runtime needs it explicitly."""

    for candidate in (
        configured_binary_path,
        os.getenv("CHROME_BINARY"),
        os.getenv("GOOGLE_CHROME_BIN"),
        os.getenv("CHROMIUM_BINARY"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ):
        if path := _validate_executable_path(candidate):
            return path
    return None


def _validate_executable_path(raw_path: str | None) -> str | None:
    """Return a normalized executable path when it exists."""

    if not raw_path:
        return None

    path = Path(raw_path).expanduser()
    if path.exists():
        return str(path)
    return None
