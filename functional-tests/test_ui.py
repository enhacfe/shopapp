"""Selenium tests for the main ShopApp user workflows."""
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


def test_home_page_shows_products(driver, base_url):
    driver.get(base_url)
    assert "ShopApp" in driver.title
    rows = driver.find_elements(By.CLASS_NAME, "product-row")
    assert len(rows) >= 3, "Expected the seeded products to be listed"
    names = [r.find_element(By.CLASS_NAME, "product-name").text for r in rows]
    assert "Laptop" in names


def test_navigation_between_pages(driver, base_url):
    driver.get(base_url)
    driver.find_element(By.ID, "nav-orders").click()
    WebDriverWait(driver, 10).until(EC.url_contains("/orders"))
    assert driver.find_element(By.TAG_NAME, "h2").text == "Recent orders"
    driver.find_element(By.ID, "nav-products").click()
    WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "product-table")))


def test_place_order_workflow(driver, base_url):
    """Full user journey: pick a product, order it, see it on the orders page."""
    driver.get(base_url)
    Select(driver.find_element(By.ID, "product-select")).select_by_visible_text("Keyboard")
    qty = driver.find_element(By.ID, "quantity")
    qty.clear()
    qty.send_keys("2")
    driver.find_element(By.ID, "place-order").click()

    flash = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "flash")))
    assert "Order placed" in flash.text
    assert "/orders" in driver.current_url
    products = [e.text for e in driver.find_elements(By.CLASS_NAME, "order-product")]
    assert "Keyboard" in products


def test_order_reduces_stock(driver, base_url):
    """Checks the frontend -> order-service -> product-service -> database chain."""
    def laptop_stock():
        driver.get(base_url)
        for row in driver.find_elements(By.CLASS_NAME, "product-row"):
            cells = row.find_elements(By.TAG_NAME, "td")
            if cells[1].text == "Laptop":
                return int(cells[3].text)
        raise AssertionError("Laptop not found")

    before = laptop_stock()
    Select(driver.find_element(By.ID, "product-select")).select_by_visible_text("Laptop")
    driver.find_element(By.ID, "place-order").click()
    WebDriverWait(driver, 10).until(EC.url_contains("/orders"))
    assert laptop_stock() == before - 1


def test_ordering_too_much_shows_error(driver, base_url):
    driver.get(base_url)
    qty = driver.find_element(By.ID, "quantity")
    qty.clear()
    qty.send_keys("999999")
    driver.find_element(By.ID, "place-order").click()
    flash = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "flash")))
    assert "Order failed" in flash.text


def test_version_shown_in_footer(driver, base_url):
    driver.get(base_url)
    assert "ShopApp version" in driver.find_element(By.ID, "version").text
