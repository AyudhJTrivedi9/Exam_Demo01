"""
scraper.py
----------
Selenium 4 automation for https://agmarknet.gov.in/home

Responsibilities:
  * Launch Chrome (auto-managed driver via webdriver-manager, with a
    local chromedriver.exe fallback)
  * Open the site and select State / District / Market / Commodity Group /
    Commodity / Variety / Grade exactly as configured in config.py
  * Click "Go" and wait for the results table
  * Walk through every page of results and parse them with BeautifulSoup
  * Take a screenshot automatically whenever something goes wrong

Usage:
    from scraper import AgmarknetScraper
    with AgmarknetScraper() as scraper:
        df = scraper.scrape_all()
"""

import os
import time
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, StaleElementReferenceException,
    WebDriverException,
)

import config
from logger import get_logger

log = get_logger(__name__)


class ScraperError(Exception):
    """Raised when the scraper cannot recover from a website/automation error."""


class AgmarknetScraper:
    def __init__(self):
        self.driver = None
        self.wait = None

    # ------------------------------------------------------------------
    # Context manager support -> `with AgmarknetScraper() as s:`
    # ------------------------------------------------------------------
    def __enter__(self):
        self.start_driver()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.screenshot("unhandled_exception")
        self.close()

    # ------------------------------------------------------------------
    # Driver lifecycle
    # ------------------------------------------------------------------
    def start_driver(self):
        log.info("Starting Chrome WebDriver...")
        options = Options()
        if config.SELENIUM_CONFIG["headless"]:
            options.add_argument("--headless=new")
        options.add_argument(f"--window-size={config.SELENIUM_CONFIG['window_size']}")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--log-level=3")
        options.add_experimental_option("excludeSwitches", ["enable-logging"])

        service = self._build_service()
        self.driver = webdriver.Chrome(service=service, options=options)
        self.driver.set_page_load_timeout(config.SELENIUM_CONFIG["page_load_timeout"])
        self.driver.implicitly_wait(config.SELENIUM_CONFIG["implicit_wait"])
        self.wait = WebDriverWait(self.driver, config.SELENIUM_CONFIG["explicit_wait"])
        log.info("Chrome WebDriver started successfully.")

    def _build_service(self) -> Service:
        """Prefer webdriver-manager (auto-downloads the matching driver).
        Fall back to a local chromedriver.exe if webdriver-manager is
        unavailable (e.g. no internet access on the scheduled machine)."""
        try:
            from webdriver_manager.chrome import ChromeDriverManager
            driver_path = ChromeDriverManager().install()
            log.info("Using webdriver-manager driver at %s", driver_path)
            return Service(driver_path)
        except Exception as exc:  # noqa: BLE001 - deliberate broad fallback
            log.warning("webdriver-manager unavailable (%s); falling back to local chromedriver.", exc)
            if os.path.exists(config.CHROMEDRIVER_PATH):
                return Service(config.CHROMEDRIVER_PATH)
            raise ScraperError(
                "No chromedriver available: webdriver-manager failed and "
                f"{config.CHROMEDRIVER_PATH} does not exist."
            ) from exc

    def close(self):
        if self.driver:
            log.info("Closing Chrome WebDriver.")
            self.driver.quit()
            self.driver = None

    # ------------------------------------------------------------------
    # Error screenshots
    # ------------------------------------------------------------------
    def screenshot(self, label: str) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{label}_{timestamp}.png"
        filepath = os.path.join(config.SCREENSHOTS_DIR, filename)
        try:
            if self.driver:
                self.driver.save_screenshot(filepath)
                log.info("Screenshot saved: %s", filepath)
        except WebDriverException as exc:
            log.error("Could not save screenshot: %s", exc)
        return filepath

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------
    def open_website(self):
        log.info("Opening %s", config.AGMARKNET_URL)
        try:
            self.driver.get(config.AGMARKNET_URL)
            self.wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        except TimeoutException as exc:
            self.screenshot("open_website_timeout")
            raise ScraperError("Timed out loading Agmarknet home page.") from exc

    # ------------------------------------------------------------------
    # Dropdown selection
    # ------------------------------------------------------------------
    def _select_dropdown(self, field_key: str, visible_text: str):
        """Select an option by visible text, with a same-value fallback for
        select2/searchable dropdowns and a screenshot on failure."""
        locator = config.SELECTORS[field_key]
        try:
            element = self.wait.until(EC.presence_of_element_located((By.ID, locator["id"])))
            select = Select(element)
            try:
                select.select_by_visible_text(visible_text)
            except NoSuchElementException:
                # Try a case-insensitive / partial match against available options
                matched = False
                for option in select.options:
                    if visible_text.strip().lower() in option.text.strip().lower():
                        select.select_by_visible_text(option.text)
                        matched = True
                        break
                if not matched:
                    raise
            log.info("Selected '%s' = '%s'", field_key, visible_text)
            # Give the page a brief moment for any dependent AJAX postback
            # (e.g. District list repopulating after State changes).
            time.sleep(1.2)
        except (TimeoutException, NoSuchElementException, StaleElementReferenceException) as exc:
            self.screenshot(f"dropdown_{field_key}_failed")
            raise ScraperError(
                f"Could not select '{visible_text}' in the '{field_key}' dropdown. "
                f"The site's element id ('{locator['id']}') may have changed - "
                f"check config.SELECTORS['{field_key}']."
            ) from exc

    def select_all_filters(self):
        """Select State, District, Market, Commodity Group, Commodity,
        Variety and Grade in the correct dependency order (each one can
        repopulate the next dropdown via AJAX)."""
        criteria = config.SELECTION_CRITERIA
        self._select_dropdown("state", criteria["state"])
        self._select_dropdown("district", criteria["district"])
        self._select_dropdown("market", criteria["market"])
        self._select_dropdown("commodity_group", criteria["commodity_group"])
        self._select_dropdown("commodity", criteria["commodity"])
        self._select_dropdown("variety", criteria["variety"])
        self._select_dropdown("grade", criteria["grade"])

    def click_go(self):
        locator = config.SELECTORS["go_button"]
        try:
            try:
                btn = self.wait.until(EC.element_to_be_clickable((By.ID, locator["id"])))
            except TimeoutException:
                btn = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, locator["text_xpath"]))
                )
            btn.click()
            log.info("Clicked 'Go'.")
        except (TimeoutException, NoSuchElementException) as exc:
            self.screenshot("click_go_failed")
            raise ScraperError("Could not find/click the 'Go' button.") from exc

    def wait_for_results_table(self):
        locator = config.SELECTORS["results_table"]
        try:
            self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, locator["css_fallback"]))
            )
            log.info("Results table loaded.")
        except TimeoutException as exc:
            self.screenshot("results_table_timeout")
            raise ScraperError(
                "Results table did not load in time (possibly no data for "
                "the selected filters, or the site is slow/down)."
            ) from exc

    # ------------------------------------------------------------------
    # Table extraction
    # ------------------------------------------------------------------
    def _parse_current_page(self) -> list:
        """Parse the currently-loaded results table with BeautifulSoup and
        return a list of row dicts."""
        soup = BeautifulSoup(self.driver.page_source, "lxml")
        table = soup.select_one(config.SELECTORS["results_table"]["css_fallback"])
        if table is None:
            return []

        rows = []
        header_cells = [th.get_text(strip=True) for th in table.select("thead th")]
        if not header_cells:
            first_row = table.find("tr")
            header_cells = [td.get_text(strip=True) for td in first_row.find_all(["th", "td"])]

        body_rows = table.select("tbody tr") or table.find_all("tr")[1:]
        for tr in body_rows:
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if not cells or len(cells) < 3:
                continue  # skip empty / "no records" rows
            row_dict = dict(zip(header_cells, cells))
            rows.append(row_dict)
        return rows

    def _go_to_next_page(self) -> bool:
        """Click the pagination 'Next' link if it exists and is enabled.
        Returns True if it navigated to a new page, False if we're on the
        last page already."""
        try:
            next_locator = config.SELECTORS["next_page"]["text_xpath"]
            next_links = self.driver.find_elements(By.XPATH, next_locator)
            if not next_links:
                return False

            next_link = next_links[0]
            classes = (next_link.get_attribute("class") or "").lower()
            if "disabled" in classes or not next_link.is_enabled():
                return False

            self.driver.execute_script("arguments[0].scrollIntoView(true);", next_link)
            next_link.click()
            # Wait for the table to refresh after pagination postback.
            time.sleep(1.5)
            self.wait_for_results_table()
            return True
        except (NoSuchElementException, StaleElementReferenceException, TimeoutException):
            return False

    def extract_all_pages(self) -> pd.DataFrame:
        """Extract every page of the results table (Agmarknet paginates
        long result sets), returning a single combined, cleaned DataFrame."""
        all_rows = []
        page_num = 1
        while True:
            log.info("Extracting page %d...", page_num)
            page_rows = self._parse_current_page()
            log.info("Page %d: %d rows extracted.", page_num, len(page_rows))
            all_rows.extend(page_rows)

            if not self._go_to_next_page():
                break
            page_num += 1

        raw_df = pd.DataFrame(all_rows)
        return self._clean_dataframe(raw_df)

    # ------------------------------------------------------------------
    # Cleaning / normalising into the schema database.py expects
    # ------------------------------------------------------------------
    @staticmethod
    def _clean_dataframe(raw_df: pd.DataFrame) -> pd.DataFrame:
        if raw_df.empty:
            log.warning("No rows scraped - returning empty DataFrame.")
            return raw_df

        # Agmarknet's typical column headers - map flexibly since header text
        # can vary slightly (spacing/case) between page versions.
        col_map = {}
        for col in raw_df.columns:
            key = col.strip().lower()
            if "state" in key:
                col_map[col] = "state"
            elif "district" in key:
                col_map[col] = "district"
            elif "market" in key:
                col_map[col] = "market"
            elif "commodity" in key:
                col_map[col] = "commodity"
            elif "variety" in key:
                col_map[col] = "variety"
            elif "grade" in key:
                col_map[col] = "grade"
            elif "arrival" in key and "date" in key:
                col_map[col] = "arrival_date"
            elif "min" in key and "price" in key:
                col_map[col] = "min_price"
            elif "max" in key and "price" in key:
                col_map[col] = "max_price"
            elif "modal" in key and "price" in key:
                col_map[col] = "modal_price"

        df = raw_df.rename(columns=col_map)

        # Ensure every expected column exists even if the site omitted one.
        expected = ["state", "district", "market", "commodity", "variety",
                    "grade", "arrival_date", "min_price", "max_price", "modal_price"]
        for col in expected:
            if col not in df.columns:
                df[col] = None

        df = df[expected].copy()

        # Fill state/district if the site left them blank for "All" selections.
        df["state"] = df["state"].replace("", None).fillna(config.SELECTION_CRITERIA["state"])
        df["district"] = df["district"].replace("", None)

        # Parse dates (Agmarknet format is typically DD/MM/YYYY).
        df["arrival_date"] = pd.to_datetime(df["arrival_date"], format="%d/%m/%Y", errors="coerce").dt.date

        # Convert price columns to numeric, stripping commas.
        for price_col in ("min_price", "max_price", "modal_price"):
            df[price_col] = (
                df[price_col].astype(str)
                .str.replace(",", "", regex=False)
                .str.extract(r"([\d.]+)")[0]
            )
            df[price_col] = pd.to_numeric(df[price_col], errors="coerce")

        before = len(df)
        df = df.dropna(subset=["market", "commodity", "arrival_date"])
        dropped = before - len(df)
        if dropped:
            log.warning("Dropped %d rows with missing market/commodity/date after cleaning.", dropped)

        df = df.drop_duplicates(subset=["market", "commodity", "variety", "grade", "arrival_date"])
        log.info("Cleaned DataFrame ready: %d rows.", len(df))
        return df.reset_index(drop=True)

    # ------------------------------------------------------------------
    # Full pipeline
    # ------------------------------------------------------------------
    def scrape_all(self) -> pd.DataFrame:
        """Run the entire scrape: open site -> select filters -> click Go ->
        wait -> extract all pages -> return cleaned DataFrame."""
        try:
            self.open_website()
            self.select_all_filters()
            self.click_go()
            self.wait_for_results_table()
            df = self.extract_all_pages()
            return df
        except ScraperError:
            raise
        except Exception as exc:  # noqa: BLE001 - catch-all so we always screenshot
            self.screenshot("scrape_all_unexpected_error")
            log.exception("Unexpected error during scrape: %s", exc)
            raise ScraperError(f"Unexpected scraping error: {exc}") from exc
