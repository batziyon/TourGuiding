"""Run against the isolated FastAPI browser fixture + production React build.

Install Playwright and Chromium, start e2e/route_editor_fixture.py and
e2e/serve_client.py, then run this script. Set CHROMIUM_EXECUTABLE to use
a non-default Chromium binary. No live services or actual user data.
"""
import os
import re
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

BASE = "http://localhost:3000"
API = "http://localhost:8000/api"
def login(page, email):
    page.goto(BASE + "/login")
    page.locator("#email").fill(email)
    page.locator("#password").fill("testpass123")
    page.get_by_role("button", name="התחבר לחשבון ←").click()
    page.wait_for_url("**/home")
def context(browser):
    ctx = browser.new_context()
    ctx.route("**/*", lambda r: r.continue_() if urlparse(r.request.url).hostname in {"localhost", "127.0.0.1"} else r.abort())
    return ctx
def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE") or None, args=["--no-sandbox"])
        ctx = context(browser)
        page = ctx.new_page()
        login(page, "one@example.com")
        page.goto(BASE + "/plan")
        page.get_by_placeholder("לדוגמה: ירושלים, רומא, פריז...").fill("ירושלים")
        page.locator('input[type="number"]').fill("2")
        page.get_by_role("button", name="צור מסלול טיול").click()
        stops = page.locator(".route-stop")
        expect(stops).to_have_count(3, timeout=20000)
        page.locator("textarea").last.fill("ביקורת בדיקה")
        page.get_by_role("button", name="פרסם דירוג וביקורת").click()
        expect(page.get_by_text("הדירוג והביקורת נשמרו בהצלחה.")).to_be_visible()
        # Simulate an empty alternatives response; the UI must preserve the draft.
        original_marker = page.locator('iframe[title="trip-map"]').get_attribute("src")
        no_match = "אין תחנות חלופיות מתאימות"
        pattern = "**/api/trips/alternatives"
        page.route(pattern, lambda r: r.fulfill(status=200, json={"alternatives": [], "message": no_match},
                                              headers={"Access-Control-Allow-Origin": "*"}))
        stops.first.get_by_role("button", name="החלף תחנה").click()
        expect(page.get_by_text(no_match, exact=True)).to_be_visible()
        expect(stops).to_have_count(3)
        expect(stops.first).to_contain_text("תחנה א")
        page.get_by_role("button", name="ביטול", exact=True).click()
        assert page.locator('iframe[title="trip-map"]').get_attribute("src") == original_marker
        page.unroute(pattern)

        stops.first.get_by_role("button", name="החלף תחנה").click()
        expect(page.get_by_role("button", name="בחר והחלף").first).to_be_visible()
        page.get_by_role("button", name="ביטול", exact=True).click()
        expect(stops.first).to_contain_text("תחנה א")
        stops.first.get_by_role("button", name="החלף תחנה").click()
        page.get_by_role("button", name="בחר והחלף").first.click()
        expect(stops.first).to_contain_text("חלופה א")
        expect(stops).to_have_count(3)
        expect(page.locator('iframe[title="trip-map"]')).to_have_attribute("src", 
            re.compile(r"marker=31\.771%2C35\.201"))
        expect(page.locator(".route-map-keys button").first).to_contain_text("חלופה א")
        expect(stops.first.locator(".route-time")).to_contain_text("09:00")
        page.get_by_role("button", name="הוסף תחנה", exact=True).click()
        page.get_by_role("button", name="הוסף למסלול").first.click()
        expect(stops).to_have_count(4)
        page.get_by_role("button", name="העבר למטה: חלופה א").click()
        expect(stops.first).to_contain_text("חלופה ב")
        page.get_by_role("button", name="העבר למעלה: חלופה א").click()
        expect(stops.first).to_contain_text("חלופה א")
        page.get_by_label("הצגת תחנות לפי יום").select_option("2")
        expect(stops).to_have_count(1)
        expect(page.locator(".route-map-keys button")).to_have_count(1)
        page.get_by_label("הצגת תחנות לפי יום").select_option("all")
        stops.nth(1).get_by_role("button", name="מחק תחנה").click()
        page.get_by_role("button", name="ביטול", exact=True).click()
        expect(stops).to_have_count(4)
        stops.nth(1).get_by_role("button", name="מחק תחנה").click()
        page.get_by_role("button", name="אישור מחיקה").click()
        expect(stops).to_have_count(3)
        page.get_by_role("button", name="שמור מסלול", exact=True).click()
        expect(page.get_by_text("המסלול שמור בחשבון", exact=True)).to_be_visible()
        user = page.evaluate("JSON.parse(sessionStorage.getItem('user'))")
        saved = page.request.get(API+"/trips/saved",headers={"Authorization":"Bearer "+user["token"]}).json()["trips"][0]
        assert saved["is_saved"] and saved["stops"][0]["name"]=="חלופה א"
        reviews = page.request.get(API+"/destinations/ירושלים/reviews").json()
        assert reviews["reviews_count"]==1
        # Move a stop between days, then simulate a server-side save failure.
        page.get_by_label("העבר ליום: חלופה א").select_option("2")
        page.get_by_label("הצגת תחנות לפי יום").select_option("2")
        expect(stops).to_have_count(2)
        expect(page.locator(".route-map-keys button")).to_have_count(2)
        failure = "שמירה נכשלה בבדיקת תקלה"
        pattern = "**/api/trips/save"
        page.route(pattern, lambda r: r.fulfill(status=503, json={"detail": failure},
                                              headers={"Access-Control-Allow-Origin": "*"}))
        page.get_by_role("button", name="שמור מסלול", exact=True).click()
        expect(page.get_by_role("alert").filter(has_text=failure)).to_be_visible()
        expect(page.get_by_text("יש שינויים שלא נשמרו", exact=True)).to_be_visible()
        unchanged = page.request.get(API+"/trips/saved",headers={"Authorization":"Bearer "+user["token"]}).json()["trips"][0]
        assert unchanged == saved, "A failed save must retain the last saved revision"
        page.unroute(pattern)
        # Verify the real application's logout UI, not only the API.
        page.goto(BASE+"/home")
        page.get_by_role("button", name="התנתקות").click()
        page.wait_for_url("**/login")
        ctx.close()
        ctx = context(browser)
        page = ctx.new_page()
        login(page,"one@example.com")
        page.goto(BASE+"/plan?saved=1")
        page.get_by_role("button", name="פתח מסלול שמור").click()
        expect(page.locator(".route-stop").first).to_contain_text("חלופה א")
        expect(page.get_by_text("ביקורת בדיקה", exact=True)).to_be_visible()
        new_user=page.evaluate("JSON.parse(sessionStorage.getItem('user'))")
        actual=page.request.get(API+"/trips/saved",headers={"Authorization":"Bearer "+new_user["token"]}).json()["trips"][0]
        assert actual["trip_id"]==saved["trip_id"]
        ctx.close()
        ctx=context(browser)
        page=ctx.new_page()
        login(page,"two@example.com")
        page.goto(BASE+"/plan?saved=1")
        expect(page.get_by_text("אין עדיין מסלולים שמורים בחשבון שלך.")).to_be_visible()
        ctx.close()
        browser.close()
        print("PASS: browser no-match, replacement/cancel, map marker and times, add, reorder, day/map filter, confirmed/cancelled deletion, save, move day, failed save, UI logout/re-login, review compatibility, account isolation")
if __name__ == "__main__":
    run()
