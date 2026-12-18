"""Record the ~2-minute FieldProof demo video (docs/FieldProof_demo.mp4) with a synthetic voiceover and subtitles.

    uv run --with playwright --with edge-tts python scripts/make_demo_video.py [web_url]
Needs ffmpeg/ffprobe on PATH, the installed Microsoft Edge and the web app (default http://localhost:3000) pointed at a
freshly seeded API. Read-only: it browses, it submits nothing. All data shown is SIMULATED.
"""
import asyncio
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import edge_tts
from playwright.sync_api import sync_playwright

WEB = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000").rstrip("/")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "FieldProof_demo.mp4"
VOICE, RATE = "en-NG-AbeoNeural", "+4%"
W, H = 1280, 720

SCENES = [
    ("landing", "In Nigeria, eleven thousand, eight hundred and eighty-six federal projects were once found abandoned. "
                "The money usually isn't missing. Payment follows progress certificates, written by the people who get paid for progress. "
                "FieldProof changes that."),
    ("portfolio", "A funder signs in and sees the whole portfolio, ranked by money paid ahead of independently verified work."),
    ("overview", "This is our simulated rural health centre. The contractor reports eighty percent complete. "
                 "Independent monitors observed thirty-five. A person has verified twenty. "
                 "Yet seventy million naira has already been paid. FieldProof never merges those three records."),
    ("gate", "The payment release gate turns that into a decision for every milestone. Forty-one and a half million naira "
             "has been paid ahead of verified work, and four milestones are on hold. Every blocker links to its evidence, "
             "and any override needs a written, audited reason."),
    ("timeline", "The timeline shows almost three quarters of the contract paid before anyone independent visited. "
                 "The forecast uses observed progress only, never claims. It says this clinic will be more than a year late."),
    ("discrepancies", "Nine explainable rules, plus A I signals, flag inconsistencies to investigate. "
                      "There is no fraud score. People decide what counts as verified."),
    ("community", "Every site gets a Q R sign. Residents can report what they see, and a report only becomes evidence "
                  "when an independent reviewer accepts it."),
    ("public", "This is the page behind the sign. Anyone can see what was paid and what was built, and report anonymously, "
               "in a few taps."),
    ("contractors", "Every inspection also feeds the contractor's track record, so the record follows the firm to its next contract."),
    ("impact", "In our simulation of forty projects, paying on evidence cut money paid ahead of work by ninety-five percent, "
               "at the cost of about one month's wait for honest contractors. "
               "FieldProof. Prove what was promised. Verify what was delivered."),
]


async def tts(text: str, path: Path):
    await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(path))


def duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def smooth_to(pg, selector: str, block: str = "start"):
    pg.evaluate("([s, b]) => document.querySelector(s)?.scrollIntoView({behavior: 'smooth', block: b})", [selector, block])


def glide(pg, px: int, steps: int = 30, pause: int = 40):
    for _ in range(steps):
        pg.mouse.wheel(0, px / steps)
        pg.wait_for_timeout(pause)


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main():
    work = Path(tempfile.mkdtemp(prefix="fieldproof-video-"))
    clips = []
    for name, text in SCENES:
        mp3 = work / f"{name}.mp3"
        asyncio.run(tts(text, mp3))
        clips.append((name, text, mp3, duration(mp3)))
        print(f"voice {name}: {clips[-1][3]:.1f}s")

    starts: dict[str, float] = {}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(work), record_video_size={"width": W, "height": H})
        pg = ctx.new_page()
        t0 = time.monotonic()
        state = {"i": 0}

        def scene(name):
            """Hold the previous scene until its narration ends, then mark this one's start."""
            if state["i"]:
                prev = clips[state["i"] - 1]
                end = starts[prev[0]] + prev[3] + 0.5
                while time.monotonic() - t0 < end:
                    pg.wait_for_timeout(100)
            starts[name] = time.monotonic() - t0
            state["i"] += 1

        pg.goto(WEB + "/")
        pg.get_by_text("Paid ahead of verified").first.wait_for(timeout=60000)
        pg.wait_for_timeout(800)
        lead = time.monotonic() - t0  # blank frames before the page appears; trimmed off later
        scene("landing")
        pg.wait_for_timeout(5000)
        glide(pg, 520, steps=40, pause=60)
        ref = pg.locator("a[href^='/p/']").first.get_attribute("href")

        pg.goto(WEB + "/login")
        pg.fill("input[type=email]", "amaka@northbridge.demo")
        pg.fill("input[type=password]", "fieldproof-demo")
        pg.click("button:has-text('Sign in')")
        pg.wait_for_url("**/dashboard")
        pg.get_by_text("Rural Primary Healthcare").first.wait_for(timeout=30000)
        scene("portfolio")
        pg.wait_for_timeout(4000)

        pg.get_by_text("Rural Primary Healthcare").first.click()
        pg.get_by_text("Payment release gate").first.wait_for(timeout=30000)
        scene("overview")
        base = pg.url.split("?")[0]
        pg.wait_for_timeout(6000)
        glide(pg, 260)

        scene("gate")
        smooth_to(pg, "[data-tour=gate]")
        pg.wait_for_timeout(9000)
        glide(pg, 200)

        scene("timeline")
        smooth_to(pg, "[data-tour=timeline]")
        pg.wait_for_timeout(1500)
        svg = pg.locator("[data-tour=timeline] svg").first
        box = svg.bounding_box()
        if box:
            for k in range(36):
                pg.mouse.move(box["x"] + box["width"] * (0.15 + 0.6 * k / 35), box["y"] + box["height"] / 2)
                pg.wait_for_timeout(110)

        pg.goto(base + "?tab=discrepancies")
        pg.locator("[data-tour=discrepancies]").wait_for()
        scene("discrepancies")
        pg.wait_for_timeout(4000)
        glide(pg, 300)

        pg.goto(base + "?tab=community")
        pg.get_by_text("Download QR site sign").wait_for(timeout=60000)
        pg.get_by_text("Accept as evidence").first.wait_for(timeout=60000)
        scene("community")
        pg.wait_for_timeout(3500)
        glide(pg, 300)

        pg.goto(WEB + ref)
        pg.get_by_text("Report what you see").wait_for(timeout=60000)
        scene("public")
        pg.wait_for_timeout(3500)
        smooth_to(pg, "form", "center")

        pg.goto(WEB + "/contractors")
        pg.get_by_text("Gombe Civil Works").wait_for(timeout=60000)
        scene("contractors")
        pg.wait_for_timeout(3000)
        glide(pg, 400)

        pg.goto(WEB + "/#impact")
        pg.get_by_text("Return on inspection").wait_for(timeout=180000)
        smooth_to(pg, "#impact")
        pg.wait_for_timeout(700)
        scene("impact")
        pg.wait_for_timeout(500)
        scene("_end")
        pg.wait_for_timeout(1200)
        video = pg.video.path()
        ctx.close()
        b.close()

    # Narration placed at each scene's start, shifted so the trimmed video starts at the landing page.
    inputs, filters, labels, srt = [], [], [], []
    for k, (name, text, mp3, dur) in enumerate(clips):
        at = starts[name] - lead
        inputs += ["-i", str(mp3)]
        filters.append(f"[{k + 1}:a]adelay={int(at * 1000)}:all=1[a{k}]")
        labels.append(f"[a{k}]")
        srt.append(f"{k + 1}\n{srt_time(at)} --> {srt_time(at + dur)}\n{text}\n")
    total = starts["_end"] - lead + 1.0
    (work / "subs.srt").write_text("\n".join(srt), encoding="utf-8")
    (ROOT / "docs" / "FieldProof_demo.srt").write_text("\n".join(srt), encoding="utf-8")
    mix = ";".join(filters) + f";{''.join(labels)}amix=inputs={len(clips)}:normalize=0,apad[aout]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{lead:.2f}", "-i", str(video), *inputs,
                    "-i", str(work / "subs.srt"), "-filter_complex", mix,
                    "-map", "0:v", "-map", "[aout]", "-map", f"{len(clips) + 1}:s", "-t", f"{total:.2f}",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "160k", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng",
                    "-movflags", "+faststart", str(OUT)], check=True)
    print(f"wrote {OUT.relative_to(ROOT)} ({total:.0f}s)")


if __name__ == "__main__":
    main()
