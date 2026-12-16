import re
from datetime import datetime
from playwright.sync_api import sync_playwright

URL = "https://www.swiggy.com/city/thiruvananthapuram/zam-zam-restaurant-ymr-ymr-junction-ymr-jn-rest78306"

PRICE_RE = re.compile(r"Costs:\s*([0-9]+(?:\.[0-9]+)?)\s*rupees", re.IGNORECASE)
NAME_RE = re.compile(r"^(?:Non-veg item\.|Veg item\.)\s*(.+?)\.\s*Costs:", re.IGNORECASE)
DESC_RE = re.compile(
    r"Description:\s*(.+?)(?:\s+This item is customizable\.|\s+Swipe right to add item to cart\.|$)",
    re.IGNORECASE,
)


def parse_summary_text(summary: str) -> dict:
    cleaned = " ".join(summary.split())

    name_match = NAME_RE.search(cleaned)
    price_match = PRICE_RE.search(cleaned)
    desc_match = DESC_RE.search(cleaned)

    price_raw = price_match.group(1) if price_match else None
    price_val = None
    if price_raw is not None:
        price_val = int(price_raw) if price_raw.isdigit() else float(price_raw)

    return {
        "name": name_match.group(1).strip() if name_match else None,
        "price": price_val,
        "dietary": (
            "Non-veg"
            if cleaned.lower().startswith("non-veg item.")
            else ("Veg" if cleaned.lower().startswith("veg item.") else None)
        ),
        "customizable": "customizable" in cleaned.lower(),
        "description": desc_match.group(1).strip() if desc_match else "",
        "raw_summary": cleaned,
    }


def main():
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] Starting menu scrape...")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"],
        )

        context = browser.new_context(
            viewport={"width": 1366, "height": 768},
            locale="en-IN",
            timezone_id="Asia/Kolkata",
        )

        page = context.new_page()
        page.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        page.goto(URL, wait_until="domcontentloaded", timeout=30000)

        # Wait for "View full menu" and click it if present
        view_menu_btn = page.get_by_text("View full menu", exact=True)
        try:
            view_menu_btn.wait_for(state="visible", timeout=15000)
            view_menu_btn.click()
            print("Clicked 'View full menu'.")
            page.wait_for_timeout(1500)
        except Exception:
            print("'View full menu' not shown or already expanded; continuing.")

        # Scroll down in steps so lazy-loaded categories render in the DOM
        for _ in range(10):
            page.mouse.wheel(0, 1400)
            page.wait_for_timeout(400)

        dish_cards = page.locator('[data-testid="normal-dish-item"]')
        count = dish_cards.count()
        print(f"Found {count} dish cards:\n")

        parsed_items = []
        seen = set()

        for i in range(count):
            card = dish_cards.nth(i)
            p_locator = card.locator("p").first
            if p_locator.count() == 0:
                continue

            summary = p_locator.inner_text().strip()
            if not summary:
                continue

            item = parse_summary_text(summary)
            key = (item["name"], item["price"])
            if key in seen:
                continue
            seen.add(key)

            parsed_items.append(item)
            print(f"{len(parsed_items)}. {item['name']} — ₹{item['price']} ({item['dietary']})")

        print(f"\nUnique parsed items: {len(parsed_items)}")
        input(">")
        #page.wait_for_timeout(3000)
        browser.close()


if __name__ == "__main__":
    main()
