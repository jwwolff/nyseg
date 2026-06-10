from datetime import datetime, timedelta
import re
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver import ActionChains


class NysegScraper:
    """Scrape usage data from the NYSEG customer portal."""

    @staticmethod
    def fetch(username: str, password: str) -> dict[str, object]:
        """Log in to NYSEG and return normalized usage data."""

        chrome_options = Options()
        chrome_options.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36"
        )
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")

        driver = webdriver.Chrome(options=chrome_options)
        try:
            wait = WebDriverWait(driver, 20)
            actions = ActionChains(driver)

            login_page = (
                "https://www.nyseg.com/c/portal/login?redirect=https://portal.nyseg.com/auth"
            )
            driver.get(login_page)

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

            wait.until(lambda d: len(d.window_handles) > 1)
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

            latest_usage = usage_values[-1]
            return {
                "energy": latest_usage,
                "usage_date": usage_date,
                "daily_values": usage_values,
                "sample_count": len(usage_values),
            }
        finally:
            driver.quit()
