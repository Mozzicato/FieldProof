"""Record the ~3-minute FieldProof demo video (docs/FieldProof_demo.mp4) with a Nigerian English voiceover and small burned-in captions.

    uv run --with playwright --with edge-tts python scripts/make_demo_video.py [web_url]

Voice: ElevenLabs when ELEVENLABS_API_KEY is set (in the environment or backend/.env; never printed), otherwise the
free Microsoft en-NG neural voices. Pick ElevenLabs voices with ELEVENLABS_VOICE_NARRATOR / ELEVENLABS_VOICE_RESIDENT;
if unset, the script looks for Nigerian-accent voices in your library, then in the shared Voice Library.
Needs ffmpeg/ffprobe on PATH, the installed Microsoft Edge and the web app (default http://localhost:3000) pointed at a
freshly seeded API. Read-only: it browses, it submits nothing. All data shown is SIMULATED.
"""
import asyncio
import json
import os
import urllib.parse
import urllib.request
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
# Nigerian English neural voices: a narrator, and a resident who reports through the QR sign in Pidgin.
VOICES = {"narrator": ("en-NG-AbeoNeural", "+3%"), "resident": ("en-NG-EzinneNeural", "-4%")}
GENDER = {"narrator": "male", "resident": "female"}
W, H = 1280, 720
GAP = 0.35  # pause between two voices in one scene

N, R = "narrator", "resident"
SCENES = [
    ("landing", [(N, "For Nigeria, we know this story. The signboard is up, the money has gone, but the clinic is not finished. "
                     "Over eleven thousand federal projects were once found abandoned, because we pay on certificates "
                     "written by the same people collecting the money. FieldProof changes that.")]),
    ("portfolio", [(N, "The funder sees every project with one clear call: hold, check, or ready to pay.")]),
    ("alerts", [(N, "And the moment a project turns red, an alert goes out, in the app, by email, or on WhatsApp.")]),
    ("overview", [(N, "Take this health centre in Tudun Alheri. Simulated data, familiar story. "
                      "The contractor says eighty percent is done. The inspector saw thirty-five. "
                      "Only twenty is verified, yet seventy million naira has gone out. "
                      "So FieldProof says it plainly: hold further payment, and here is what to do next.")]),
    ("gate", [(N, "Forty-one and a half million naira has been paid for work nobody independent has confirmed, "
                  "so four payments are on hold. To pay anyway, an official must write a reason, and it is recorded for good.")]),
    ("memo", [(N, "The person who approves the money gets one page to sign: the call, the reasons, and a Q R code anyone can check.")]),
    ("timeline", [(N, "Almost three quarters of the money was paid before any independent person visited. "
                      "By what inspectors actually saw, this clinic will finish over a year late.")]),
    ("discrepancies", [(N, "Simple, explainable rules and A I flag where the records disagree, like a roof photo copied from another project. "
                           "No fraud score. People decide.")]),
    ("community", [(N, "Every site gets a Q R sign, so anybody nearby can report what they see."),
                   (R, "Dem say di clinic don almost finish, but na only wall dey. No roof, and builders never come for three weeks."),
                   (N, "No smartphone? Send the project number by WhatsApp or SMS, in Pidgin, Hausa or English. "
                       "It counts as evidence only when an independent reviewer accepts it.")]),
    ("public", [(N, "Behind the sign, anybody can see what was paid and what was built, on any phone, "
                    "in English, Hausa, Yoruba, Igbo or Pidgin.")]),
    ("real", [(N, "And this is not only a demo. Here is a real health centre in Gwagwalada, loaded from published reports, "
                  "waiting for its first independent inspection.")]),
    ("contractors", [(N, "And every inspection builds the contractor's track record, which follows the firm to its next contract.")]),
    ("impact", [(N, "In our simulation of forty projects, paying on evidence cut money paid ahead of work by ninety-five percent, "
                    "for about one month's extra wait. FieldProof. Prove what was promised. Verify what was delivered.")]),
]

# The 2-minute cut (FIELDPROOF_VIDEO=short) for platforms with a length limit: shorter lines, no timeline or contractor scenes.
_SHORT = {
    "landing": [(N, "In Nigeria, the money goes out, but the clinic is never finished, because we pay on certificates "
                    "written by the people collecting the money. FieldProof changes that.")],
    "overview": [(N, "Take this simulated health centre. The contractor says eighty percent is done. Inspectors saw thirty-five. "
                     "Only twenty is verified, yet seventy million naira is gone. So FieldProof says: hold further payment.")],
    "community": [(N, "Anyone near the site can report what they see, through the Q R sign,"),
                  (R, "Dem say di clinic don almost finish, but na only wall dey. No roof, and builders never come for three weeks."),
                  (N, "or by WhatsApp and SMS. A report counts only when an independent reviewer accepts it.")],
}
SHORT = os.environ.get("FIELDPROOF_VIDEO", "").lower() == "short"
if SHORT:
    SCENES = [(n, _SHORT.get(n, parts)) for n, parts in SCENES if n not in ("timeline", "contractors")]
    OUT = ROOT / "docs" / "FieldProof_demo_2min.mp4"


def _eleven_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    env = ROOT / "backend" / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("ELEVENLABS_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    return key


ELEVEN = _eleven_key()
ELEVEN_MODEL = os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")
# Delivery per voice: the narrator steady and warm, the resident looser and more expressive.
ELEVEN_SETTINGS = {"narrator": {"stability": 0.5, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True},
                   "resident": {"stability": 0.35, "similarity_boost": 0.8, "style": 0.5, "use_speaker_boost": True}}


def _eleven(method: str, path: str, body: dict | None = None, query: dict | None = None):
    url = "https://api.elevenlabs.io" + path + ("?" + urllib.parse.urlencode(query) if query else "")
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"xi-api-key": ELEVEN, "Content-Type": "application/json", "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    return data if path.startswith("/v1/text-to-speech") else json.loads(data or b"{}")


# Chosen Nigerian voices from the ElevenLabs Voice Library (library voices need a paid plan for API use):
# narrator "Ola - Nigerian Storyteller" (male), resident "Ify - Clear, Confident, Expressive" (female).
# Narrator: ElevenLabs premade "Brian - Deep, Resonant and Comforting" (works on the free plan).
# Resident: the Pidgin line stays on the Microsoft en-NG voice, since the free plan has no Nigerian ElevenLabs voice.
# For a Nigerian ElevenLabs narrator on a paid plan: ELEVENLABS_VOICE_NARRATOR=8P18CIVcRlwP98FOjZDm (Ola).
DEFAULT_VOICES = {"narrator": ("nPczCjzI2devNBz1zQrb", "")}
ELEVEN_ROLES = set(os.environ.get("ELEVENLABS_ROLES", "narrator").split(","))


def _pick_voice(role: str, gender: str) -> tuple[str, str]:
    """A Nigerian-accent voice: from the env, the chosen default, your own library, or the shared Voice Library."""
    env = os.environ.get(f"ELEVENLABS_VOICE_{role.upper()}")
    if env:
        return env, env
    mine = _eleven("GET", "/v1/voices").get("voices", [])
    want, owner = DEFAULT_VOICES.get(role, ("", ""))
    for v in mine:
        if v["voice_id"] == want:
            return want, v["name"]
    if want and owner:
        added = _eleven("POST", f"/v1/voices/add/{owner}/{want}", {"new_name": f"FieldProof {role}"})
        return added.get("voice_id", want), f"FieldProof {role}"
    for v in mine:
        lab = {k: str(x).lower() for k, x in (v.get("labels") or {}).items()}
        if "nigeria" in lab.get("accent", "") + v.get("name", "").lower() and lab.get("gender", gender) == gender:
            return v["voice_id"], v["name"]
    shared = _eleven("GET", "/v1/shared-voices", query={"accent": "nigerian", "gender": gender, "language": "en",
                                                         "page_size": 30, "sort": "usage_character_count_1y"}).get("voices", [])
    if not shared:
        shared = _eleven("GET", "/v1/shared-voices", query={"search": "nigerian", "gender": gender, "page_size": 30}).get("voices", [])
    if not shared:
        raise SystemExit(f"No Nigerian {gender} voice found on ElevenLabs; set ELEVENLABS_VOICE_{role.upper()}")
    v = shared[0]
    added = _eleven("POST", f"/v1/voices/add/{v['public_owner_id']}/{v['voice_id']}", {"new_name": f"FieldProof {role} ({v['name']})"})
    return added.get("voice_id", v["voice_id"]), v["name"]


_chosen: dict[str, str] = {}


CACHE = Path(tempfile.gettempdir()) / "fieldproof-tts"  # reuse paid narration across runs


def _cache_key(text: str, voice: str) -> str:
    import hashlib
    engine = f"eleven:{os.environ.get(f'ELEVENLABS_VOICE_{voice.upper()}') or DEFAULT_VOICES.get(voice, ('',))[0]}:{ELEVEN_MODEL}" \
        if ELEVEN and voice in ELEVEN_ROLES else f"edge:{VOICES[voice]}"
    return hashlib.sha256(f"{engine}|{json.dumps(ELEVEN_SETTINGS.get(voice))}|{text}".encode()).hexdigest()[:24]


def tts(text: str, voice: str, path: Path):
    CACHE.mkdir(exist_ok=True)
    hit = CACHE / f"{_cache_key(text, voice)}.mp3"
    if hit.exists():
        path.write_bytes(hit.read_bytes())
        return
    _tts(text, voice, path)
    hit.write_bytes(path.read_bytes())


def _tts(text: str, voice: str, path: Path):
    if ELEVEN and voice in ELEVEN_ROLES:
        if voice not in _chosen:
            vid, name = _pick_voice(voice, GENDER[voice])
            _chosen[voice] = vid
            print(f"ElevenLabs {voice}: {name}")
        audio = _eleven("POST", f"/v1/text-to-speech/{_chosen[voice]}", {"text": text, "model_id": ELEVEN_MODEL,
                        "voice_settings": ELEVEN_SETTINGS[voice]}, query={"output_format": "mp3_44100_128"})
        path.write_bytes(audio)
        return
    name, rate = VOICES[voice]
    asyncio.run(edge_tts.Communicate(text, name, rate=rate).save(str(path)))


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


def chunks(text: str, limit: int = 70) -> list[str]:
    """Short caption lines: split at sentence ends, then at commas, then by words."""
    import re
    out = []
    for sent in re.split(r"(?<=[.?!:])\s+", text.strip()):
        parts = re.split(r"(?<=,)\s+", sent) if len(sent) > limit else [sent]
        for part in parts:
            words, line = part.split(), ""
            for w in words:
                if line and len(line) + 1 + len(w) > limit:
                    out.append(line); line = w
                else:
                    line = f"{line} {w}".strip()
            if line:
                out.append(line)
    merged = []  # glue very short pieces to the previous line when they fit
    for c in out:
        if merged and len(c) < 18 and len(merged[-1]) + len(c) + 1 <= limit:
            merged[-1] += " " + c
        else:
            merged.append(c)
    return merged


def ass_time(t: float) -> str:
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


# Spotlight: an orange outline (and a light dim around it) on whatever the narrator is talking about.
# Args: [scope selector, text, up ("^N" = N parents, or a selector for closest()), scroll block, scroll?]
SPOT_JS = r"""
([scope, text, up, block, scroll]) => {
  const root = scope ? document.querySelector(scope) : document.body;
  if (!root) return false;
  let el = root;
  if (text) {
    el = null;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n, first = null;
    while ((n = w.nextNode())) {
      if (!n.textContent.includes(text) || !n.parentElement) continue;
      const r = n.parentElement.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) { el = n.parentElement; break; }
      first = first || n.parentElement;
    }
    el = el || first;
  }
  if (!el) return false;
  if (up && up.startsWith("^")) { for (let i = 0; i < +up.slice(1) && el.parentElement; i++) el = el.parentElement; }
  else if (up) el = el.closest(up) || el;
  if (scroll) el.scrollIntoView({behavior: "smooth", block: block || "center"});
  let box = document.getElementById("__fp_spot");
  if (!box) {
    box = document.createElement("div"); box.id = "__fp_spot";
    box.style.cssText = "position:fixed;z-index:2147483647;pointer-events:none;border:3px solid #e8590c;border-radius:8px;" +
      "box-shadow:0 0 0 9999px rgba(15,23,32,.18),0 0 16px rgba(232,89,12,.5);transition:opacity .25s;opacity:0";
    document.body.appendChild(box);
    const tick = () => {
      const t = window.__fpSpotEl;
      if (t && t.isConnected) { const r = t.getBoundingClientRect();
        box.style.left = (r.left - 6) + "px"; box.style.top = (r.top - 6) + "px";
        box.style.width = (r.width + 12) + "px"; box.style.height = (r.height + 12) + "px"; }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
  window.__fpSpotEl = el; box.style.opacity = "1";
  return true;
}
"""


def main():
    work = Path(tempfile.mkdtemp(prefix="fieldproof-video-"))
    silence = work / "gap.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono", "-t", str(GAP), str(silence)], check=True)
    clips = []  # (scene, [(offset_in_scene, duration, text)], audio, duration)
    for name, parts in SCENES:
        segs, files, offset = [], [], 0.0
        for i, (voice, text) in enumerate(parts):
            mp3 = work / f"{name}-{i}.mp3"
            tts(text, voice, mp3)
            dur = duration(mp3)
            if i:
                files.append(silence); offset += GAP
            segs.append((offset, dur, text)); files.append(mp3); offset += dur
        audio = work / f"{name}.wav"
        inputs = [x for f in files for x in ("-i", str(f))]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex",
                        "".join(f"[{k}:a]aresample=24000,aformat=channel_layouts=mono[s{k}];" for k in range(len(files)))
                        + "".join(f"[s{k}]" for k in range(len(files))) + f"concat=n={len(files)}:v=0:a=1[o]",
                        "-map", "[o]", str(audio)], check=True)
        clips.append((name, segs, audio, duration(audio)))
        print(f"voice {name}: {clips[-1][3]:.1f}s")

    starts: dict[str, float] = {}
    clipmap = {c[0]: c for c in clips}
    with sync_playwright() as p:
        # FIELDPROOF_HOST_MAP="MAP host ip": pin a host to a reachable edge IP when the local network drops some.
        hm = os.environ.get("FIELDPROOF_HOST_MAP")
        b = p.chromium.launch(channel="msedge", args=[f"--host-resolver-rules={hm}"] if hm else [])
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(work), record_video_size={"width": W, "height": H})
        # Sign in off camera (this page's recording is discarded), so the sign-in form never appears in the video.
        pre = ctx.new_page()
        pre.goto(WEB + "/login")
        pre.fill("input[type=email]", "amaka@northbridge.demo")
        pre.fill("input[type=password]", "fieldproof-demo")
        pre.click("button:has-text('Sign in')")
        pre.wait_for_url("**/dashboard")
        pre.get_by_text("Rural Primary Healthcare").first.wait_for(timeout=60000)
        hc = pre.locator("a:has-text('Rural Primary Healthcare')").first.get_attribute("href")
        real = pre.locator("a:has-text('Kaida Sabo')").first.get_attribute("href")
        pre.close()

        pg = ctx.new_page()
        t0 = time.monotonic()
        state = {"i": 0, "cur": ""}

        def now():
            return time.monotonic() - t0

        def hold():
            """Stay on the current page until its narration has finished."""
            if state["cur"]:
                c = clipmap[state["cur"]]
                while now() < starts[c[0]] + c[3] + 0.4:
                    pg.wait_for_timeout(80)

        def scene(name):
            """Start this scene's narration (after the previous one has ended)."""
            hold()
            starts[name] = now()
            state["cur"] = name

        def cue(*phrases, early=0.4):
            """Wait until the narrator reaches this phrase (the first one present in this cut's narration),
            estimated from its position in the spoken text."""
            c = clipmap[state["cur"]]
            target = None
            for phrase in phrases:
                for off, dur, text in c[1]:
                    k = text.find(phrase)
                    if k >= 0:
                        target = starts[c[0]] + off + dur * k / len(text) - early
                        break
                if target is not None:
                    break
            if target is None:
                raise SystemExit(f"cue not in narration: {phrases}")
            while now() < target:
                pg.wait_for_timeout(50)

        def go(url):
            """Navigate, retrying when the network drops the connection (the wait is cut from the video)."""
            for attempt in range(4):
                try:
                    pg.goto(url, timeout=45000, wait_until="domcontentloaded")
                    return
                except Exception as e:  # noqa: BLE001
                    print(f"  retry {attempt + 1} for {url}: {str(e).splitlines()[0][:80]}")
                    pg.wait_for_timeout(2000)
            raise SystemExit(f"could not load {url}")

        def spot(text=None, scope=None, up=None, block="center", scroll=True):
            if not pg.evaluate(SPOT_JS, [scope, text, up, block, scroll]):
                print("  ! spotlight target not found:", scope, text)

        def unspot():
            pg.evaluate("() => { const b = document.getElementById('__fp_spot'); if (b) b.style.opacity = '0'; window.__fpSpotEl = null; }")

        # 1. Landing: the problem, in Nigeria's numbers
        go(WEB + "/")
        pg.get_by_text("Paid ahead of verified").first.wait_for(timeout=60000)
        pg.wait_for_timeout(600)
        ref = pg.locator("a[href^='/p/']").first.get_attribute("href")
        scene("landing")
        cue("the money has gone", "the money goes out")
        spot(None, scope="h1", scroll=False)
        if "Over eleven thousand" in str(clipmap["landing"][1]):
            cue("Over eleven thousand")
            spot("federal projects found abandoned", up="^1")
        cue("because we pay on certificates")
        spot("payment follows the progress certificate", up="p")
        cue("FieldProof changes that")
        spot("From the site to the payment decision", block="start")

        # 2. Portfolio: one call per project
        hold()
        go(WEB + "/dashboard")
        pg.get_by_text("Rural Primary Healthcare").first.wait_for(timeout=60000)
        pg.wait_for_timeout(300)
        scene("portfolio")
        cue("one clear call")
        spot("Hold further payment")
        cue("check, or ready")
        spot("Check before paying")
        cue("ready to pay")
        spot("Evidence supports payments")

        # 3. Alerts
        hold()
        go(WEB + "/alerts")
        pg.get_by_text("Hold further payment").first.wait_for(timeout=60000)
        scene("alerts")
        spot("has been paid for work nobody independent", up=".card")
        cue("in the app, by email")
        spot("Delivered by", up=".card")

        # 4. The health centre: verdict
        hold()
        go(WEB + hc)
        pg.get_by_text("Payment release gate").first.wait_for(timeout=60000)
        pg.wait_for_timeout(300)
        scene("overview")
        spot("Construction of a Rural Primary", up="h1", block="start")
        cue("The contractor says")
        spot("Contractor says", scope="[data-tour=position]", up="^1")
        cue("The inspector saw", "Inspectors saw")
        spot("Inspector saw", scope="[data-tour=position]", up="^1")
        cue("Only twenty")
        spot("Verified", scope="[data-tour=position]", up="^1")
        cue("seventy million naira")
        spot("PAID", scope="[data-tour=position]")
        cue("hold further payment")
        spot("Hold further payment", scope="[data-tour=position]")
        if "what to do next" in str(clipmap["overview"][1]):
            cue("here is what to do next")
            spot("What to do next", scope="[data-tour=position]", up="^1")

        # 5. Release gate
        scene("gate")
        spot("Paid ahead of verified work", scope="[data-tour=gate]", up="^1")
        cue("so four payments")
        spot(None, scope="[data-tour=gate] table")
        cue("To pay anyway")
        spot("A recommendation for a person", scope="[data-tour=gate]")

        # 6. Payment memo
        scene("memo")
        spot(None, scope="[data-tour=memo]")

        # 7. Timeline
        if "timeline" in clipmap:
            scene("timeline")
            spot("of the contract was paid before the first independent", scope="[data-tour=timeline]")
            cue("By what inspectors actually saw")
            spot("days late", scope="[data-tour=timeline]", up="^2")

        # 8. Discrepancies
        hold()
        go(WEB + hc + "?tab=discrepancies")
        pg.locator("[data-tour=discrepancies]").wait_for(timeout=60000)
        pg.get_by_text("Image in").first.wait_for(timeout=60000)
        scene("discrepancies")
        spot("Project reported", scope="[data-tour=discrepancies]", up="button")
        cue("like a roof photo")
        spot("Image in", scope="[data-tour=discrepancies]", up="button")
        cue("No fraud score")
        spot("not findings of misconduct", scope="[data-tour=discrepancies]", block="start")

        # 9. Community: QR sign, a resident's report, WhatsApp, review
        hold()
        go(WEB + hc + "?tab=community")
        pg.get_by_text("Download QR site sign").wait_for(timeout=60000)
        pg.get_by_text("Accept as evidence").first.wait_for(timeout=60000)
        scene("community")
        spot("Download QR site sign")
        cue("Dem say di clinic")
        spot("No builders have come", up=".card")
        if "No smartphone?" in str(clipmap["community"][1]):
            cue("No smartphone?")
            spot("Today one lorry", up=".card")
        cue("by WhatsApp or SMS", "or by WhatsApp")
        spot(None, scope="[data-tour=phone]")
        cue("It counts as evidence only", "A report counts only")
        spot("Accept as evidence")

        # 10. Public page in five languages
        hold()
        go(WEB + ref)
        pg.get_by_text("Report what you see").wait_for(timeout=60000)
        scene("public")
        cue("what was paid")
        spot(None, scope="main .card, main > div > div")
        cue("what was built")
        spot(None, scope="main section.card")
        cue("in English")
        spot(None, scope="[role=group]")
        for spoken, label in (("Hausa", "Hausa"), ("Yoruba", "Yorùbá"), ("Igbo", "Igbo"), ("or Pidgin", "Pidgin")):
            cue(spoken, early=0.1)
            pg.locator("[role=group] button", has_text=label).first.click()
            spot(None, scope="[role=group]", scroll=False)

        # 11. A real project
        hold()
        go(WEB + real)
        pg.get_by_text("Published sources").first.wait_for(timeout=60000)
        pg.wait_for_timeout(300)
        scene("real")
        cue("Here is a real")
        spot("Real project", block="start")
        cue("loaded from published reports")
        spot("2024-09", scope="[data-tour=sources]", up=".card")
        cue("waiting for its first")
        spot("Awaiting first inspection", block="start")

        # 12. Contractor records
        if "contractors" in clipmap:
            hold()
            go(WEB + "/contractors")
            pg.get_by_text("Gombe Civil Works").wait_for(timeout=60000)
            scene("contractors")
            spot("Sahel BuildWorks", up=".card", block="start")
            cue("which follows the firm")
            spot("Rehabilitation of Two-Classroom", scope="main", up="^1")

        # 13. Impact model
        hold()
        go(WEB + "/#impact")
        pg.get_by_text("Return on inspection").wait_for(timeout=180000)
        smooth_to(pg, "#impact")
        pg.wait_for_timeout(900)
        scene("impact")
        spot("random worlds", scope="#impact", up="table", block="start")
        cue("cut money paid ahead")
        spot("Money paid ahead of physical work, on average", scope="#impact", up="tr", scroll=False)
        cue("one month's extra wait")
        spot("Extra wait for an honest", scope="#impact", up="tr", scroll=False)
        cue("FieldProof. Prove")
        unspot()
        hold()
        pg.wait_for_timeout(800)
        end_at = now()
        video = pg.video.path()
        ctx.close()
        b.close()

    # Keep each scene from its start to the end of its narration (or the next scene); cut the loading in between.
    order = [c[0] for c in clips]
    keep = []
    pre, post = (0.15, 0.35) if SHORT else (0.25, 0.6)  # padding around each scene's narration
    for k, name in enumerate(order):
        a = max(0.0, starts[name] - pre)
        nxt = starts[order[k + 1]] - pre if k + 1 < len(order) else end_at
        e = min(nxt, starts[name] + clipmap[name][3] + post) if k + 1 < len(order) else end_at
        keep.append((name, a, e))
    vf, pos, at = [], 0.0, {}
    for k, (name, a, e) in enumerate(keep):
        vf.append(f"[0:v]trim=start={a:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{k}]")
        at[name] = pos + (starts[name] - a)
        pos += e - a
    total = pos
    vf.append("".join(f"[v{k}]" for k in range(len(keep))) + f"concat=n={len(keep)}:v=1:a=0,subtitles=subs.ass[vout]")

    inputs, filters, labels, cues = [], [], [], []
    for k, (name, segs, audio, dur) in enumerate(clips):
        inputs += ["-i", str(audio)]
        filters.append(f"[{k + 1}:a]adelay={int(at[name] * 1000)}:all=1[a{k}]")
        labels.append(f"[a{k}]")
        for off, sdur, text in segs:  # captions: short lines, timed by their share of the spoken text
            lines = chunks(text.replace("A I", "AI").replace("Q R", "QR"))  # spelled out only for the voice
            total_chars = sum(len(x) for x in lines)
            t = at[name] + off
            for line in lines:
                d = sdur * len(line) / total_chars
                cues.append((t, t + d, line)); t += d
    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
           "Style: Cap,Segoe UI,21,&H00FFFFFF,&H00141E2B,&H5A141E2B,0,3,6,0,2,40,40,22", "",
           "[Events]", "Format: Layer, Start, End, Style, Text"]
    ass += [f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Cap,{x}" for a, b, x in cues]
    (work / "subs.ass").write_text("\n".join(ass), encoding="utf-8")
    mix = ";".join(filters) + f";{''.join(labels)}amix=inputs={len(clips)}:normalize=0,apad[aout]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), *inputs,
                    "-filter_complex", ";".join(vf) + ";" + mix,
                    "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.2f}",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(OUT)], check=True, cwd=work)
    print(f"wrote {OUT.relative_to(ROOT)} ({total:.0f}s)")


if __name__ == "__main__":
    main()
