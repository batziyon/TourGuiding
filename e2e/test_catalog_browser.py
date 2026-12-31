"""Browser regression using catalog_integration_fixture.py and serve_client.py."""
from test_route_editor_browser import context, login, BASE
from playwright.sync_api import sync_playwright, expect
import os

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None, args=["--no-sandbox"])
        ctx = context(browser)
        page = ctx.new_page()
        login(page, "one@example.com")
        page.get_by_role("link", name="מאגר מסלולים ציבוריים").click()
        expect(page.get_by_role("heading", name="מאגר מסלולים ציבוריים")).to_be_visible()
        expect(page.get_by_text("נמצאו 4 מסלולים ציבוריים")).to_be_visible()
        expect(page.get_by_text("פרטי סודי", exact=True)).to_have_count(0)
        with page.expect_response(lambda r: "/api/trips/public" in r.url and "duration_asc" in r.url):
            page.locator("select").last.select_option("duration_asc")
        expect(page.locator("h3").nth(0)).to_have_text("ציבורי ארבע שעות")
        expect(page.locator("h3").nth(1)).to_have_text("ציבורי שש שעות")
        expect(page.locator("h3").nth(2)).to_have_text("ציבורי יום")
        expect(page.locator("h3").nth(3)).to_have_text("ציבורי יומיים")
        q = page.get_by_placeholder("לדוגמה: ירושלים, כותל, מוזיאון...")
        q.fill("ארבע שעות")
        expect(page.get_by_text("נמצאו 1 מסלולים ציבוריים")).to_be_visible()
        page.get_by_role("button", name="צפייה בפרטי המסלול").click()
        expect(page.get_by_role("heading", name="ציבורי ארבע שעות – ירושלים")).to_be_visible()
        expect(page.get_by_text("יעד ציבורי ארבע שעות", exact=True)).to_be_visible()
        expect(page.get_by_text("ביקורת ציבורי ארבע שעות", exact=True)).to_be_visible()
        q.fill("NO_MATCH")
        expect(page.get_by_role("heading", name="לא נמצאו מסלולים מתאימים")).to_be_visible()
        page.get_by_role("button", name="איפוס סינונים").first.click()
        expect(page.get_by_text("נמצאו 4 מסלולים ציבוריים")).to_be_visible()
        page.goto(BASE+"/plan?saved=1")
        expect(page.get_by_role("button", name="פתח מסלול שמור").first).to_be_visible()
        ctx.close()
        browser.close()
        print("PASS: combined browser home, catalog, search/sort, detail, reviews, empty/reset, saved routes")

if __name__ == "__main__":
    run()
