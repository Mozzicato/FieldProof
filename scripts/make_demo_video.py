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


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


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
    with sync_playwright() as p:
        # FIELDPROOF_HOST_MAP="MAP host ip": pin a host to a reachable edge IP when the local network drops some.
        hm = os.environ.get("FIELDPROOF_HOST_MAP")
        b = p.chromium.launch(channel="msedge", args=[f"--host-resolver-rules={hm}"] if hm else [])
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(work), record_video_size={"width": W, "height": H})
        pg = ctx.new_page()
        t0 = time.monotonic()
        state = {"i": 0}

        def hold():
            """Stay on the current page until its narration has finished."""
            if state["i"]:
                prev = clips[state["i"] - 1]
                end = starts[prev[0]] + prev[3] + 0.4
                while time.monotonic() - t0 < end:
                    pg.wait_for_timeout(100)

        def scene(name):
            """Mark the start of this scene's narration (after the previous one has ended)."""
            hold()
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

        hold()
        pg.goto(WEB + "/login")
        pg.fill("input[type=email]", "amaka@northbridge.demo")
        pg.fill("input[type=password]", "fieldproof-demo")
        pg.click("button:has-text('Sign in')")
        pg.wait_for_url("**/dashboard")
        pg.get_by_text("Rural Primary Healthcare").first.wait_for(timeout=30000)
        scene("portfolio")
        pg.wait_for_timeout(4000)

        hold()
        pg.goto(WEB + "/alerts")
        pg.get_by_text("Hold further payment").first.wait_for(timeout=30000)
        scene("alerts")
        pg.wait_for_timeout(2500)
        hold()
        pg.goto(WEB + "/dashboard")
        pg.get_by_text("Rural Primary Healthcare").first.wait_for(timeout=30000)

        hold()
        pg.get_by_text("Rural Primary Healthcare").first.click()
        pg.get_by_text("Payment release gate").first.wait_for(timeout=30000)
        scene("overview")
        base = pg.url.split("?")[0]
        pg.wait_for_timeout(6000)
        glide(pg, 260)

        scene("gate")
        smooth_to(pg, "[data-tour=gate]")
        pg.wait_for_timeout(9000)

        scene("memo")
        pg.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        pg.wait_for_timeout(900)
        memo = pg.locator("[data-tour=memo]").first
        if memo.count():
            memo.hover()
        pg.wait_for_timeout(3000)
        pg.locator("[data-tour=timeline]").scroll_into_view_if_needed()

        scene("timeline")
        smooth_to(pg, "[data-tour=timeline]")
        pg.wait_for_timeout(1500)
        svg = pg.locator("[data-tour=timeline] svg").first
        box = svg.bounding_box()
        if box:
            for k in range(36):
                pg.mouse.move(box["x"] + box["width"] * (0.15 + 0.6 * k / 35), box["y"] + box["height"] / 2)
                pg.wait_for_timeout(110)

        hold()
        pg.goto(base + "?tab=discrepancies")
        pg.locator("[data-tour=discrepancies]").wait_for()
        scene("discrepancies")
        pg.wait_for_timeout(4000)
        glide(pg, 300)

        hold()
        pg.goto(base + "?tab=community")
        pg.get_by_text("Download QR site sign").wait_for(timeout=60000)
        pg.get_by_text("Accept as evidence").first.wait_for(timeout=60000)
        scene("community")
        pg.wait_for_timeout(4500)
        glide(pg, 340)

        hold()
        pg.goto(WEB + ref)
        pg.get_by_text("Report what you see").wait_for(timeout=60000)
        scene("public")
        pg.wait_for_timeout(3000)
        for lang in ("Hausa", "Yorùbá", "Pidgin"):
            pg.get_by_text(lang, exact=True).first.click()
            pg.wait_for_timeout(1700)

        hold()
        pg.goto(WEB + "/dashboard")
        pg.get_by_text("Kaida Sabo").first.wait_for(timeout=30000)
        pg.get_by_text("Kaida Sabo").first.click()
        pg.get_by_text("Published sources").first.wait_for(timeout=30000)
        scene("real")
        pg.wait_for_timeout(3500)
        smooth_to(pg, "[data-tour=sources]")

        hold()
        pg.goto(WEB + "/contractors")
        pg.get_by_text("Gombe Civil Works").wait_for(timeout=60000)
        scene("contractors")
        pg.wait_for_timeout(3000)
        glide(pg, 400)

        hold()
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
    inputs, filters, labels, cues = [], [], [], []
    for k, (name, segs, audio, dur) in enumerate(clips):
        at = starts[name] - lead
        inputs += ["-i", str(audio)]
        filters.append(f"[{k + 1}:a]adelay={int(at * 1000)}:all=1[a{k}]")
        labels.append(f"[a{k}]")
        for off, sdur, text in segs:  # captions: short lines, timed by their share of the spoken text
            lines = chunks(text.replace("A I", "AI").replace("Q R", "QR"))  # spelled out only for the voice
            total_chars = sum(len(x) for x in lines)
            t = at + off
            for line in lines:
                d = sdur * len(line) / total_chars
                cues.append((t, t + d, line)); t += d
    total = starts["_end"] - lead + 1.0
    srt = [f"{i + 1}\n{srt_time(a)} --> {srt_time(b)}\n{x}\n" for i, (a, b, x) in enumerate(cues)]
    (ROOT / "docs" / "FieldProof_demo.srt").write_text("\n".join(srt), encoding="utf-8")
    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
           "Style: Cap,Segoe UI,21,&H00FFFFFF,&H00141E2B,&H5A141E2B,0,3,6,0,2,40,40,22", "",
           "[Events]", "Format: Layer, Start, End, Style, Text"]
    ass += [f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Cap,{x}" for a, b, x in cues]
    (work / "subs.ass").write_text("\n".join(ass), encoding="utf-8")
    mix = ";".join(filters) + f";{''.join(labels)}amix=inputs={len(clips)}:normalize=0,apad[aout]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{lead:.2f}", "-i", str(video), *inputs,
                    "-filter_complex", f"[0:v]subtitles=subs.ass[vout];{mix}",
                    "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.2f}",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(OUT)], check=True, cwd=work)
    print(f"wrote {OUT.relative_to(ROOT)} ({total:.0f}s)")


if __name__ == "__main__":
    main()
