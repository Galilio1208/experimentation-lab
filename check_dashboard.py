"""Optional local browser smoke tests. See IMPLEMENTATION.md for prerequisites."""
import csv
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent


def exercise(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_content((ROOT / "dashboard.html").read_text(encoding="utf-8"))
    def value(key):
        return page.locator("#"+key).inner_text()
    def download(button):
        with page.expect_download() as info:
            page.locator("#"+button).click()
        with info.value.path().open(newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))
    assert value("effect")=="+6.30" and value("decision")=="Hold the launch"
    page.locator("#lean").click()
    assert value("decision")=="Pilot eligible" and "£761" in value("net")
    assert float(download("save")[0]["target_per_10000"])==2.5
    page.locator("#reset").click()
    assert "£261" in value("net")
    for split in ("explore","holdout"):
        page.select_option("#split",split)
        for view in ("primary","traffic","wide","narrow","stable","restore_srm"):
            page.locator(f"[data-view={view}]").click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.select_option("#sort","srm")
    assert "<0.001" in value("rows")
    page.locator("[data-view=wide]").click()
    records = download("export")
    assert len(records)==685
    page.locator("#next").click()
    assert "6–10" in value("count")
    page.locator("#search").fill("none")
    assert page.locator("#export").is_disabled()
    page.locator("#search").fill(records[0]["test_id"])
    assert "1–1 of 1" in value("count")
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for width in (1440,1120,870,760,620,390,320):
            page = browser.new_page(viewport={"width":width, "height":900}, offline=True)
            exercise(page)
            page.close()
            print(f"Controls and exports passed at {width}px")
        browser.close()
