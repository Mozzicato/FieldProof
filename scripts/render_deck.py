"""Render docs/deck/deck.html to docs/FieldProof_pitch_deck.pdf and slide previews (docs/deck/slide-NN.png).

    uv run --with playwright python scripts/render_deck.py
Uses the installed Microsoft Edge. Run scripts/screenshots.py first: the deck embeds docs/screenshots.
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "docs" / "deck" / "deck.html"

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1280, "height": 720})
    pg.goto(DECK.as_uri())
    pg.wait_for_timeout(1200)
    pg.add_style_tag(content="body{background:none} .s{margin:0}")
    pg.pdf(path=str(ROOT / "docs" / "FieldProof_pitch_deck.pdf"), width="1280px", height="720px", print_background=True,
           prefer_css_page_size=True)
    for i, s in enumerate(pg.locator("section.s").all(), 1):
        s.screenshot(path=str(DECK.parent / f"slide-{i:02d}.png"))
    b.close()
print("wrote docs/FieldProof_pitch_deck.pdf and slide previews")
