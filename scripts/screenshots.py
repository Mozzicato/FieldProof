"""Capture README screenshots from a running FieldProof (SIMULATED DATA). Read-only: nothing is submitted.

    uv run --with playwright python scripts/screenshots.py [web_url]
Needs the web app (default http://localhost:3000) pointed at a freshly seeded API. Uses the installed Microsoft Edge.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000").rstrip("/")
OUT = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
errors: list[str] = []


def watch(pg):
    pg.on("console", lambda m: m.type == "error" and "tile" not in m.text.lower() and errors.append(m.text))
    pg.on("pageerror", lambda e: errors.append(str(e)))
    return pg


def shot(pg, name, full=False, wait=900):
    pg.wait_for_timeout(wait)
    pg.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    print("shot", name)


def login(ctx, email):
    pg = watch(ctx.new_page())
    pg.goto(WEB + "/login")
    pg.fill("input[type=email]", email)
    pg.fill("input[type=password]", "fieldproof-demo")
    pg.click("button:has-text('Sign in')")
    pg.wait_for_url("**/dashboard")
    pg.wait_for_timeout(1500)
    return pg


with sync_playwright() as p:
    hm = os.environ.get("FIELDPROOF_HOST_MAP")  # e.g. "MAP host ip" when the local network drops an edge IP
    b = p.chromium.launch(channel="msedge", args=[f"--host-resolver-rules={hm}"] if hm else [])
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = watch(ctx.new_page())
    pg.goto(WEB + "/")
    pg.get_by_text("Paid ahead of verified").first.wait_for()
    shot(pg, "01-landing", wait=1800)
    pg.locator("#impact").scroll_into_view_if_needed()
    pg.get_by_text("Return on inspection").wait_for(timeout=180000)
    pg.locator("#impact").screenshot(path=str(OUT / "09-impact-model.png"))
    ref = pg.locator("a[href^='/p/']").first.get_attribute("href")

    pg = login(ctx, "amaka@northbridge.demo")
    shot(pg, "02-portfolio", wait=1500)
    pg.get_by_text("Rural Primary Healthcare").first.click()
    pg.get_by_text("Payment release gate").first.wait_for(timeout=30000)
    shot(pg, "03-assurance-position", wait=2500)
    pg.locator("[data-tour=position]").screenshot(path=str(OUT / "panel-verdict.png"))
    pg.locator("[data-tour=gate]").scroll_into_view_if_needed()
    shot(pg, "04-release-gate")
    pg.locator("[data-tour=gate]").screenshot(path=str(OUT / "panel-release-gate.png"))
    tl = pg.locator("[data-tour=timeline] svg").first
    tl.scroll_into_view_if_needed()
    box = tl.bounding_box()
    pg.mouse.move(box["x"] + box["width"] * 0.62, box["y"] + box["height"] / 2)
    shot(pg, "05-timeline-forecast", wait=600)
    pg.locator("[data-tour=timeline]").screenshot(path=str(OUT / "panel-timeline.png"))
    base = pg.url.split("?")[0]
    pg.goto(base + "?tab=discrepancies")
    pg.locator("[data-tour=discrepancies]").wait_for()
    shot(pg, "06-discrepancies", wait=1500)
    pg.goto(base + "?tab=community")
    pg.get_by_role("heading", name="Public site page").wait_for()
    shot(pg, "07-community-reports", wait=1500)
    pg.goto(WEB + "/contractors")
    pg.get_by_text("Gombe Civil Works").wait_for()
    shot(pg, "08-contractor-records", wait=1000)
    pg.locator("main").screenshot(path=str(OUT / "panel-contractors.png"))

    m = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pm = watch(m.new_page())
    pm.goto(WEB + ref)
    pm.get_by_text("Report what you see").wait_for()
    shot(pm, "10-mobile-public-page", wait=1500)
    pm.get_by_text("Report what you see").scroll_into_view_if_needed()
    shot(pm, "11-mobile-report-form", wait=600)
    pm2 = login(m, "grace@sentinel.demo")
    pm2.goto(WEB + "/capture?project=" + base.rstrip("/").split("/")[-1])
    pm2.locator("[data-tour=voice]").wait_for(timeout=30000)
    shot(pm2, "12-mobile-field-capture", wait=2000)
    b.close()

print("console errors:", errors[:6] or "none")
