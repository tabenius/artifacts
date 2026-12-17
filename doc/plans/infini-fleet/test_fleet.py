"""Run with python test_fleet.py after installing Playwright and its Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def check(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(Path(__file__).with_name("fleet.html").resolve().as_uri())
    canvas = page.locator("svg:visible")
    expect(canvas).to_be_focused()
    expect(page.locator("#skin")).to_have_text("Solarized Light")
    for key, name in (("2", "p"), ("1", "s")):
        page.keyboard.press(key)
        expect(page.locator("#" + name)).to_have_attribute("aria-pressed", "true")
        expect(canvas).to_be_focused()
        page.keyboard.press("h")
        expect(canvas).not_to_have_attribute("viewBox", "0 0 1240 825")
        page.keyboard.press("f")
        expect(canvas).to_have_attribute("viewBox", "0 0 1240 825")
        page.keyboard.press("n")
        picker = page.locator("#nodes")
        expect(picker).to_be_focused()
        page.keyboard.press("ArrowDown")
        expect(picker).to_be_focused()
        page.keyboard.press("Enter")
        expect(canvas).to_be_focused()
        for button in ("plus", "minus", "fit", "reset", "theme"):
            page.locator("#" + button).click()
            expect(canvas).to_be_focused()
        previous = page.locator("#skin").text_content()
        page.keyboard.press("t")
        expect(page.locator("#skin")).not_to_have_text(previous)
        page.keyboard.press("r")
        expect(canvas).to_be_focused()
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch()
        try:
            check(browser.new_page(color_scheme="light", viewport={"width": 1280, "height": 720}))
        finally:
            browser.close()
