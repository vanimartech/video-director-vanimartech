#!/usr/bin/env python3
"""Video Director by vanimartech. Words in, finished MP4 out.

  python scripts/director.py quick "First line" "Second line" --out film.mp4
  python scripts/director.py ask    film.json
  python scripts/director.py plan   film.json
  python scripts/director.py make   film.json --out film.mp4
  python scripts/director.py proof  film.mp4 film.json
  python scripts/director.py looks  --out looks.jpg

Needs Python 3.9 or later, Pillow, numpy and ffmpeg.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import film  # noqa: E402
import sound  # noqa: E402
from film import FilmError  # noqa: E402
from looks import LOOKS, SHOTS  # noqa: E402

MOVES = ("push", "pull", "left", "right", "still")
SIZES = {"wide": [1920, 1080], "tall": [1080, 1920], "square": [1080, 1080]}

# Each decision waits until the ones it depends on are settled.
DECISIONS = [
    ("viewer", "Who is this for, in one sentence?", "Someone who has never heard of it", []),
    ("place", "Where will it be watched?", "On a phone, in a feed, often without sound", []),
    ("after", "What should they do when it ends?", "Open one link", ["viewer"]),
    ("message", "Which one sentence must they remember?", "The problem it removes, in the viewer's own words", ["viewer"]),
    ("shape", "wide, tall or square?", "tall for a phone feed, wide for a website or talk", ["place"]),
    ("length", "How many seconds?", "30", ["place", "message"]),
    ("rights", "Whose footage, music, faces and logos appear?", "None: drawn scenes and generated music only", []),
    ("words", "Is every claim on screen true today, and who checked?", "Name the person", ["message"]),
]


def open_questions(plan):
    """(ask now, ask later). A question is asked only when what it depends on is settled."""
    got = {k for k, v in plan.get("decisions", {}).items() if str(v).strip()}
    left = [d for d in DECISIONS if d[0] not in got]
    return [d for d in left if set(d[3]) <= got], [d for d in left if not set(d[3]) <= got]


def load(path):
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as e:
        raise FilmError(f"{path}: {e}")
    except ValueError as e:
        raise FilmError(f"{path} is not valid JSON: {e}")
    if not isinstance(raw, dict):
        raise FilmError(f"{path}: the plan must be one JSON object")
    return raw


def settle(raw, folder="."):
    """Fills the defaults, turns beats into seconds and refuses a plan that cannot work."""
    p, bad = dict(raw), []
    size = p.get("size", "wide")
    p["size"] = SIZES.get(size) if isinstance(size, str) else size
    if not (isinstance(p["size"], list) and len(p["size"]) == 2 and all(isinstance(x, int) and 240 <= x <= 3840 and x % 2 == 0 for x in p["size"])):
        raise FilmError("size must be wide, tall, square or two even numbers such as [1920, 1080]")
    p.setdefault("fps", 30)
    p.setdefault("bpm", 120)
    p.setdefault("mood", "bright")
    for key, lo, hi in (("fps", 12, 60), ("bpm", 50, 200)):
        if isinstance(p[key], bool) or not isinstance(p[key], (int, float)) or not lo <= p[key] <= hi:
            raise FilmError(f"{key} must be a number from {lo} to {hi}")
    if p["mood"] not in sound.MOODS:
        raise FilmError(f"mood must be one of {', '.join(sound.MOODS)}")
    scenes = p.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise FilmError("the plan needs at least one scene")
    edges, out = [0.0], []
    for i, s in enumerate(scenes, 1):
        s = {"shot": "wide", "move": "push", "beats": 4, **s}
        if s.get("look") not in LOOKS:
            bad.append(f"scene {i}: look must be one of {', '.join(LOOKS)}")
        if s["shot"] not in SHOTS:
            bad.append(f"scene {i}: shot must be one of {', '.join(SHOTS)}")
        if s["move"] not in MOVES:
            bad.append(f"scene {i}: move must be one of {', '.join(MOVES)}")
        if isinstance(s["beats"], bool) or not isinstance(s["beats"], int) or not 1 <= s["beats"] <= 64:
            bad.append(f"scene {i}: beats must be a whole number from 1 to 64")
            s["beats"] = 4
        edges.append(edges[-1] + s["beats"] * 60 / p["bpm"])
        out.append(s)
    if bad:
        raise FilmError("\n".join(bad))
    total = round(edges[-1], 6)
    if "seconds" in p and abs(p["seconds"] - total) > 1e-3:
        raise FilmError(f"the scenes add up to {total:g} s but the plan says {p['seconds']:g} s. "
                        f"At {p['bpm']:g} BPM one beat is {60 / p['bpm']:g} s")
    p["scenes"], p["edges"], p["seconds"] = out, [round(e, 6) for e in edges], total
    for key in ("font", "music"):
        if p.get(key) and not Path(p[key]).is_absolute():
            p[key] = str(Path(folder) / p[key])
    return p


def review(p, never=()):
    """Things that play, but weaken the film. Returned as plain sentences."""
    out, sc = [], p["scenes"]
    for i, s in enumerate(sc, 1):
        secs = s["beats"] * 60 / p["bpm"]
        text = (s.get("text", "") + s.get("sub", "")).replace("*", "").replace("\n", "")
        cjk = sum("\u3400" <= c <= "\u9fff" for c in text)
        need = cjk / 7 + len(re.findall(r"[A-Za-z0-9][A-Za-z0-9./:_-]*", text)) / 3.5 + .5
        if text and need > secs:
            out.append(f"scene {i}: {len(text)} characters need about {need:.1f} s to read, the scene lasts {secs:g} s")
        for w in never:
            if w and w.casefold() in text.casefold():
                out.append(f"scene {i}: uses '{w}', which is on your never list")
        if i > 1 and (s["look"], s["shot"]) == (sc[i - 2]["look"], sc[i - 2]["shot"]):
            out.append(f"scenes {i - 1} and {i}: same look and same shot size, the cut will feel like a mistake")
    if len(sc) > 2 and len({s["shot"] for s in sc}) == 1:
        out.append("every scene uses the same shot size")
    return out


def never_list(path):
    f = Path(path) if path else None
    if not f:
        return []
    if not f.is_file():
        raise FilmError(f"never list not found: {path}")
    return [x.strip() for x in f.read_text(encoding="utf-8-sig").splitlines() if x.strip() and not x.startswith("#")]


def quick_plan(lines, size="wide", seconds=None, bpm=120):
    """A first plan from nothing but sentences: one scene each, looks and shot sizes alternate."""
    order = ["rain-night", "paper-pop", "fog-city", "blueprint", "window-light"]
    shots, moves = ["wide", "close", "medium"], ["push", "left", "pull", "right"]
    beats = [max(4, min(12, round((len(x) / 6 + .9) * bpm / 60 / 2) * 2)) for x in lines]
    if seconds:
        total = round(seconds * bpm / 60)
        if total < len(lines) * 2 or abs(total * 60 / bpm - seconds) > 1e-6:
            raise FilmError(f"{seconds:g} s does not fit {len(lines)} scenes at {bpm:g} BPM. Use a multiple of {60 / bpm:g} s and at least 2 beats a scene")
        beats = [max(2, round(b * total / sum(beats))) for b in beats]
        while sum(beats) != total:
            i = beats.index(max(beats))
            beats[i] += 1 if sum(beats) < total else -1
    scenes = []
    for i, x in enumerate(lines):
        last = i == len(lines) - 1 and len(lines) > 1
        scenes.append({"beats": beats[i], "look": "big-type" if last else order[i % 5], "shot": "wide" if last else shots[i % 3],
                       "move": moves[i % 4], "text": x.replace("\\n", "\n")})
    return {"size": size, "bpm": bpm, "scenes": scenes}


def show(p):
    print(f"{p['size'][0]}x{p['size'][1]}, {p['fps']:g} fps, {p['bpm']:g} BPM, {p['seconds']:g} s, music: {p.get('music') or p['mood'] + ' (made here)'}")
    for i, s in enumerate(p["scenes"], 1):
        print(f"{i:2}. {p['edges'][i - 1]:6.2f} to {p['edges'][i]:6.2f} s  {s['look']:12} {s['shot']:6} {s['move']:5}  {s.get('text', '').replace(chr(10), ' / ')}")
        print(f"      prompt: {film.prompt(s)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Video Director by vanimartech")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("quick", help="sentences straight to an MP4")
    a.add_argument("lines", nargs="+")
    a.add_argument("--seconds", type=float)
    a.add_argument("--bpm", type=float, default=120)
    a.add_argument("--size", choices=SIZES, default="wide")
    a.add_argument("--keep", help="also save the plan here, so it can be edited")
    b = sub.add_parser("make", help="a plan file to an MP4")
    b.add_argument("plan")
    for x in (a, b):
        x.add_argument("--out", required=True)
        x.add_argument("--clips", help="folder with 01.mp4, 02.mp4: your own footage replaces those scenes")
        x.add_argument("--generator", help='your own video tool, such as: mytool --text "{prompt}" --time {seconds} --save {out}')
        x.add_argument("--preview", action="store_true", help="half size, for a fast look")
        x.add_argument("--never", help="text file with words that must not appear")
    for name, text in (("ask", "decisions still open, with a suggestion for each"), ("plan", "check a plan and print the storyboard")):
        c = sub.add_parser(name, help=text)
        c.add_argument("plan")
        c.add_argument("--never")
    c = sub.add_parser("proof", help="measure a finished MP4 against its plan")
    c.add_argument("video")
    c.add_argument("plan")
    c = sub.add_parser("looks", help="list the looks, or draw them all on one picture")
    c.add_argument("--out")
    args = ap.parse_args(argv)
    try:
        return act(args)
    except FilmError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


def act(a):
    if a.cmd == "looks":
        for k, v in LOOKS.items():
            print(f"{k:13} {v['zh']}")
        if a.out:
            from PIL import Image
            names = list(LOOKS)
            sheet = Image.new("RGB", (1290, 490), "#FFFFFF")
            for i, k in enumerate(names):
                job = {"scene": {"look": k, "shot": "wide", "move": "push", "text": LOOKS[k]["zh"]}, "size": (1280, 720), "fps": 30, "frames": 120, "beat": .5,
                       "font": film.find_font(), "seed": 7}
                sheet.paste(next(film.frames_of(job, {80})).resize((420, 236)), (10 + i % 3 * 425, 5 + i // 3 * 243))
            sheet.save(a.out)
        return 0
    if a.cmd == "ask":
        now, later = open_questions(load(a.plan))
        for i, (key, q, tip, _) in enumerate(now, 1):
            print(f"{i}. {q}\n   suggestion: {tip}\n   save as decisions.{key}")
        if later:
            print(f"{len(later)} more wait for these answers")
        if not now:
            print("Every decision is settled")
        return 1 if now else 0
    if a.cmd == "proof":
        rows = film.proof(a.video, settle(load(a.plan), Path(a.plan).parent))
        for name, ok, saw in rows:
            print(f"{'PASS' if ok else 'FAIL'}  {name}: {saw}")
        return 0 if all(ok for _, ok, _ in rows) else 1
    if a.cmd == "quick":
        raw, where = quick_plan(a.lines, a.size, a.seconds, a.bpm), Path(".")
        if a.keep:
            Path(a.keep).write_text(json.dumps(raw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    else:
        raw, where = load(a.plan), Path(a.plan).parent
    p = settle(raw, where)
    notes = review(p, never_list(a.never))
    for n in notes:
        print(f"note: {n}")
    if a.cmd == "plan":
        show(p)
        return 1 if notes else 0
    if any("never list" in n for n in notes):
        raise FilmError("words from your never list are on screen. Nothing was made")
    if Path(a.out).suffix.lower() != ".mp4":
        raise FilmError("--out must end in .mp4")
    film.make(p, a.out, a.clips, a.generator, a.preview)
    if a.preview:
        p["size"] = [x // 2 // 2 * 2 for x in p["size"]]
    rows = film.proof(a.out, p)
    for name, ok, saw in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {saw}")
    print(a.out)
    return 0 if all(ok for _, ok, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
