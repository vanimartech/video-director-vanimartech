"""Turns a checked plan into an MP4, then measures the MP4 that came out."""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import sound
from looks import LOOKS, Scene, rgb


class FilmError(Exception):
    pass


FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Black.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc", "/Library/Fonts/Arial Unicode.ttf",
    "C:/Windows/Fonts/msjhbd.ttc", "C:/Windows/Fonts/msjh.ttc",
]


def find_font(wanted=None):
    for f in [wanted] if wanted else FONTS:
        if Path(f).is_file():
            return str(f)
    if wanted:
        raise FilmError(f"font not found: {wanted}")
    try:
        f = subprocess.run(["fc-match", "-f", "%{file}", "sans:lang=zh-tw:weight=210"], capture_output=True, text=True).stdout
        if Path(f).is_file():
            return f
    except OSError:
        pass
    raise FilmError('no font found. Put a font file path in the plan: "font": "/path/to/font.ttf"')


@lru_cache(maxsize=64)
def font(path, size):
    index = 0
    if path.endswith(".ttc"):  # pick the Traditional Chinese face when the file holds several
        for i in range(12):
            try:
                if ImageFont.truetype(path, 20, index=i).getname()[0].endswith((" TC", "TC")):
                    index = i
                    break
            except OSError:
                break
    return ImageFont.truetype(path, max(8, int(size)), index=index)


def runs(line):
    """'keep *this* word' becomes pieces, marked ones in the accent colour."""
    return [(x, i % 2 == 1) for i, x in enumerate(line.split("*")) if x]


def width(line, f):
    return sum(f.getlength(x) for x, _ in runs(line))


def title(size, scene, look, path, clip):
    """Each headline line as its own picture, with the place it settles in."""
    W, H = size
    u, tall = min(size) / 1080, H > W
    centred = look == "big-type" and not clip
    room = (900 if tall else 1640 if centred else 1010) * u
    lines = scene["text"].split("\n")
    z = (150 if tall else 190 if centred else 148) * u
    while z > 30 * u and max(width(x, font(path, z)) for x in lines) > room:
        z -= 3 * u
    small = min(z * .6, 62 * u)
    subs = scene.get("sub", "").split("\n") if scene.get("sub") else []
    while subs and small > 20 * u and max(width(x, font(path, small)) for x in subs) > room:
        small -= 2 * u
    ink, accent = (("#FFFFFF", "#FFD34D") if clip else (scene.get("ink") or LOOKS[look]["ink"], scene.get("accent") or LOOKS[look]["accent"]))
    block = len(lines) * z * 1.22 + (small * .9 + len(subs) * small * 1.5 if subs else 0)
    y = 250 * u if tall else (H - block) / 2
    out = []
    for group, size_, beat0 in ((lines, z, 0), (subs, small, 1)):
        f = font(path, size_)
        if group is subs and subs:
            y += small * .9
        for i, line in enumerate(group):
            w, h = int(width(line, f)) + 8, int(size_ * 1.34)
            im = Image.new("RGBA", (max(1, w), h))
            d, x = ImageDraw.Draw(im), 0
            for text, hot in runs(line):
                d.text((x, h * .47), text, font=f, fill=rgb(accent if hot else ink), anchor="lm")
                x += f.getlength(text)
            px = (W - w) / 2 if centred or tall else 120 * u
            out.append((im, int(px), int(y), beat0 + i * .5))
            y += size_ * (1.22 if group is lines else 1.5)
    return out


def scrim(size, tone, strength, tall):
    """A soft shade behind the words so they can be read."""
    g = Image.linear_gradient("L").transpose(Image.FLIP_TOP_BOTTOM)
    g = g if tall else g.transpose(Image.ROTATE_90)
    g = g.point(lambda v: int(max(0, v - 70) / 185 * strength)).resize(size, Image.BICUBIC)
    return Image.new("RGB", size, rgb(tone)[:3]), g


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise FilmError(f"{Path(cmd[0]).name} failed: {(r.stderr or r.stdout).strip()[-400:]}")
    return r


def clip_frames(path, size, fps, frames):
    """Frames of the user's own clip, filled to the frame. A short clip plays again from the start."""
    W, H = size
    cmd = ["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", str(path), "-an", "-vf",
           f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}", "-frames:v", str(frames),
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    for _ in range(frames):
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            raise FilmError(f"could not read enough frames from {path}")
        yield Image.frombytes("RGB", size, b)
    p.stdout.close()
    p.wait()


def frames_of(job, only=None):
    """Yields the finished frames of one scene, or just the numbers in only."""
    s, size, fps, n, beat = job["scene"], tuple(job["size"]), job["fps"], job["frames"], job["beat"]
    clip, look, tall = job.get("clip"), s["look"], size[1] > size[0]
    words = title(size, s, look, job["font"], clip) if s.get("text") else []
    shade = None
    if words and (clip or look in {"rain-night", "window-light", "fog-city"}):
        shade = scrim(size, "#05090E" if clip or LOOKS[look]["dark"] else "#DDE4E7", 215, tall)
    drawn = None if clip else Scene(look, s["shot"], size, seed=job["seed"], colour=s.get("colour"))
    source = clip_frames(clip, size, fps, n) if clip else None
    behind = re.sub(r"[*\n\W]+", "", s.get("word") or s.get("text", ""))[:4]
    for i in range(n):
        im = next(source) if clip else None
        if only is not None and i not in only:
            continue
        t = i / fps
        if im is None:
            im = drawn.frame(t, n / fps, s["move"], beat, behind, lambda z: font(job["font"], z))
        if shade:
            im.paste(shade[0], (0, 0), shade[1])
        for pic, x, y, b in words:
            p = max(0, min(1, (t - b * beat) / .36))
            if p > 0:
                drop = int((1 - (1 - (1 - p) ** 4)) * pic.height)
                if drop < pic.height:
                    part = pic.crop((0, 0, pic.width, pic.height - drop))
                    im.paste(part, (x, y + drop), part)
        yield im


def encode(job):
    """One scene, one file. It gets its real name only when it is complete."""
    out, (W, H) = Path(job["out"]), job["size"]
    tmp = out.with_name(out.stem + ".part.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(job["fps"]), "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", job["preset"], "-crf", "18",
                          "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "90000", str(tmp)],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for im in frames_of(job):
            p.stdin.write(im.tobytes())
        p.stdin.close()
    except BrokenPipeError:
        pass
    err = p.stderr.read().decode()
    if p.wait():
        raise FilmError(f"scene {job['n']} failed: {err[-300:]}")
    os.replace(tmp, out)
    return job["n"]


def jobs(plan, folder, clips=None, preview=False):
    size = [x // 2 // 2 * 2 for x in plan["size"]] if preview else plan["size"]
    path, out = find_font(plan.get("font")), []
    edge = [round(t * plan["fps"]) for t in plan["edges"]]
    for i, s in enumerate(plan["scenes"]):
        clip = next((str(f) for f in sorted(Path(clips).glob(f"{i + 1:02d}.*")) if f.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv"}), None) if clips else None
        out.append({"n": i + 1, "scene": s, "size": size, "fps": plan["fps"], "frames": edge[i + 1] - edge[i], "beat": 60 / plan["bpm"],
                    "font": path, "seed": plan.get("seed", 7) + i, "clip": clip, "out": str(Path(folder) / f"{i + 1:02d}.mp4"),
                    "preset": "veryfast" if preview else "medium"})
    return out


def prompt(s):
    shot = {"wide": "wide shot", "medium": "medium shot", "close": "close-up"}[s["shot"]]
    move = {"push": "slow push in", "pull": "slow pull back", "left": "camera drifts left", "right": "camera drifts right", "still": "locked camera"}[s["move"]]
    return s.get("prompt") or f"{LOOKS[s['look']]['prompt']}, {shot}, {move}, no text, no logo"


def generate(plan, command, clips):
    """Runs the user's own video generator once for each scene that has no clip yet."""
    Path(clips).mkdir(parents=True, exist_ok=True)
    have = {j["n"] for j in jobs(plan, ".", clips) if j["clip"]}
    for i, s in enumerate(plan["scenes"], 1):
        if i in have:
            continue
        out = Path(clips) / f"{i:02d}.mp4"
        vals = {"prompt": prompt(s), "seconds": f"{plan['edges'][i] - plan['edges'][i - 1]:.2f}", "out": str(out), "width": plan["size"][0], "height": plan["size"][1]}
        cmd = [re.sub(r"\{(prompt|seconds|out|width|height)\}", lambda m: str(vals[m[1]]), part) for part in shlex.split(command)]
        run(cmd)
        if not out.is_file():
            raise FilmError(f"the generator finished but did not write {out}")


def make(plan, out, clips=None, generator=None, preview=False, workers=None):
    out = Path(out)
    with tempfile.TemporaryDirectory(prefix="film-") as tmp:
        if generator:
            clips = clips or str(out.with_suffix("")) + "-clips"
            generate(plan, generator, clips)
        todo = jobs(plan, tmp, clips, preview)
        with ProcessPoolExecutor(max_workers=workers or max(1, os.cpu_count() or 1)) as pool:
            for n in pool.map(encode, todo):
                print(f"scene {n}/{len(todo)} done", file=sys.stderr)
        Path(tmp, "list.txt").write_text("".join(f"file '{j['out']}'\n" for j in todo), encoding="utf-8")
        music = plan.get("music")
        if music:
            if not Path(music).is_file():
                raise FilmError(f"music file not found: {music}")
        else:
            music = Path(tmp, "music.wav")
            sound.compose(music, plan["seconds"], plan["bpm"], plan["edges"][1:-1], plan["mood"])
        part = out.with_name(out.stem + ".part.mp4")
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(Path(tmp, "list.txt")), "-i", str(music), "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-af", f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:{plan['seconds']}", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", str(part)])
        os.replace(part, out)


def proof(path, plan):
    """Every line is measured from the finished file, never from the plan's promises."""
    from PIL import ImageChops, ImageStat
    info = json.loads(run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    want, rows = round(plan["seconds"] * plan["fps"]), []
    add = lambda name, ok, saw: rows.append((name, bool(ok), saw))
    if not v:
        return [("picture", False, "no video stream")]
    n = int(v["nb_read_frames"])
    add("length", n == want and abs(float(info["format"]["duration"]) - plan["seconds"]) < 1.5 / plan["fps"],
        f"{n} frames, {float(info['format']['duration']):.3f} s, planned {want} frames, {plan['seconds']:g} s")
    add("size", [v["width"], v["height"]] == list(plan["size"]), f"{v['width']}x{v['height']}")
    add("plays anywhere", v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p", f"{v['codec_name']}, {v['pix_fmt']}")
    if a:
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
        loud, peak = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", log)[-1], re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", log)[-1]
        add("sound", -17 <= float(loud) <= -11 and float(peak) <= 0, f"{loud} LUFS, peak {peak} dBFS")
    else:
        add("sound", False, "no audio stream")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=96:54", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    small = [Image.frombytes("L", (96, 54), raw[i:i + 5184]) for i in range(0, len(raw) - 5183, 5184)]
    dark = [i for i, im in enumerate(small) if ImageStat.Stat(im).extrema[0][1] < 40]
    add("no black frames", not dark, f"{len(dark)} black" + (f", first at {dark[0] / plan['fps']:.2f} s" if dark else ""))
    jump = [0] + [ImageStat.Stat(ImageChops.difference(x, y)).mean[0] for x, y in zip(small, small[1:])]
    missed = []
    for t in plan["edges"][1:-1]:
        f = round(t * plan["fps"])
        near = [jump[i] for i in range(max(1, f - 4), min(len(jump), f + 5)) if i != f]
        if f >= len(jump) or jump[f] <= max(near):
            missed.append(f"{t:g} s")
    add("cuts land on the beat", not missed, f"{len(plan['edges']) - 2 - len(missed)} of {len(plan['edges']) - 2} cuts found at their beat" + (f", missing {', '.join(missed)}" if missed else ""))
    return rows
