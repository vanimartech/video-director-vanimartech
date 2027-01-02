#!/usr/bin/env python3
"""Fit a voiceover to existing footage by holding frames, and write captions and an ffmpeg filter.

Created by vanimartech. MIT License.
"""
import argparse
import csv
import json
import math
import re
import sys

CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
WORD = re.compile(r"[A-Za-z0-9]+(?:['.,][A-Za-z0-9]+)*")


def speaking_seconds(text, words_per_minute=150, characters_per_minute=240):
    """Estimate how long a line takes to say. Mixed languages are added together."""
    words = len(WORD.findall(CJK.sub(" ", text)))
    return words * 60 / words_per_minute + len(CJK.findall(text)) * 60 / characters_per_minute


def number(row, key, default=None):
    value = (row.get(key) or "").strip()
    if not value:
        return default
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{key} must be zero or more, found {value}")
    return result


def plan(rows, lead=0.4, tail=0.6, max_hold=6.0, wpm=150, cpm=240):
    scenes, clock, previous = [], 0.0, 0.0
    for position, row in enumerate(rows, 1):
        name = (row.get("scene") or "").strip() or f"scene {position}"
        start, end = number(row, "start"), number(row, "end")
        if start is None or end is None or end <= start:
            raise ValueError(f"{name}: end must be later than start")
        if start < previous - 1e-6:
            raise ValueError(f"{name}: starts before the previous scene ends")
        previous = end
        line = (row.get("line") or "").strip()
        measured = number(row, "voice_seconds")
        voice = measured if measured is not None else speaking_seconds(line, wpm, cpm)
        footage = end - start
        needed = voice + lead + tail if voice else footage
        hold = max(0.0, needed - footage)
        hold_at = number(row, "hold_at", start + footage / 2)
        if not start < hold_at <= end:
            raise ValueError(f"{name}: hold_at must fall inside the scene")
        notes = []
        if hold > max_hold:
            notes.append(f"the picture would freeze for {hold:.1f}s, shorten the line by about {hold - max_hold:.1f}s")
        if voice and footage > needed * 2:
            notes.append(f"{footage - needed:.1f}s of footage has no voice")
        if voice and measured is None:
            notes.append("voice length is an estimate")
        scenes.append({"scene": name, "source_start": start, "source_end": end, "hold_at": round(hold_at, 3),
                       "hold_seconds": round(hold, 3), "new_start": round(clock, 3),
                       "new_end": round(clock + footage + hold, 3),
                       "voice_start": round(clock + lead, 3) if voice else None,
                       "voice_end": round(clock + lead + voice, 3) if voice else None,
                       "line": line, "notes": notes})
        clock += footage + hold
    if not scenes:
        raise ValueError("no scenes found")
    return scenes


def stamp(seconds):
    total = round(seconds * 1000)
    return f"{total // 3600000:02}:{total // 60000 % 60:02}:{total // 1000 % 60:02},{total % 1000:03}"


def captions(scenes):
    """One caption per sentence, timed by its share of the line."""
    blocks = []
    for scene in scenes:
        if not scene["line"] or scene["voice_start"] is None:
            continue
        parts = [p.strip() for p in re.findall(r"[^。！？!?]+?(?:[。！？!?]+|\.(?=\s|$)|$)", scene["line"]) if p.strip()]
        weights = [max(0.1, speaking_seconds(p)) for p in parts]
        at, span = scene["voice_start"], scene["voice_end"] - scene["voice_start"]
        for part, weight in zip(parts, weights):
            until = at + span * weight / sum(weights)
            blocks.append(f"{len(blocks) + 1}\n{stamp(at)} --> {stamp(until)}\n{part}\n")
            at = until
    return "\n".join(blocks)


def ffmpeg_filter(scenes, fps=30):
    """Filter graph that freezes a frame in the middle of a scene, then carries on."""
    chains, labels = [], []

    def cut(start, end, hold):
        label = f"[p{len(labels)}]"
        freeze = f",tpad=stop_mode=clone:stop_duration={hold:.3f}" if hold else ""
        chains.append(f"trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS{freeze}{label}")
        labels.append(label)

    for scene in scenes:
        start, end, at, hold = (scene[k] for k in ("source_start", "source_end", "hold_at", "hold_seconds"))
        if hold and end - at > 1 / fps:
            cut(start, at, hold)
            cut(at, end, 0)
        else:
            cut(start, end, hold)
    inputs = "".join(f"[s{i}]" for i in range(len(chains)))
    lines = [f"[0:v]fps={fps},split={len(chains)}{inputs}"]
    lines += [f"[s{i}]{chain}" for i, chain in enumerate(chains)]
    lines.append("".join(labels) + f"concat=n={len(labels)}:v=1:a=0[v]")
    return ";\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scenes", help="CSV with scene, start, end, line and optional voice_seconds, hold_at")
    parser.add_argument("--lead", type=float, default=0.4, help="silence before each line, in seconds")
    parser.add_argument("--tail", type=float, default=0.6, help="silence after each line, in seconds")
    parser.add_argument("--max-hold", type=float, default=6.0, help="longest freeze allowed, in seconds")
    parser.add_argument("--wpm", type=float, default=150, help="words per minute for estimates")
    parser.add_argument("--cpm", type=float, default=240, help="CJK characters per minute for estimates")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--srt", help="write captions to this file")
    parser.add_argument("--filter", help="write an ffmpeg filter graph to this file")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if min(args.wpm, args.cpm, args.fps) <= 0 or min(args.lead, args.tail, args.max_hold) < 0:
        parser.error("speeds must be above zero and pauses cannot be negative")
    try:
        with open(args.scenes, encoding="utf-8-sig", newline="") as handle:
            scenes = plan(csv.DictReader(handle), args.lead, args.tail, args.max_hold, args.wpm, args.cpm)
        for path, text in ((args.srt, captions(scenes)), (args.filter, ffmpeg_filter(scenes, args.fps))):
            if path:
                with open(path, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(scenes, indent=2, ensure_ascii=False))
    else:
        for s in scenes:
            hold = f"hold {s['hold_seconds']:.1f}s at {s['hold_at']:.1f}s" if s["hold_seconds"] else "no hold"
            print(f"{s['new_start']:7.1f} to {s['new_end']:6.1f}  {s['scene']}: {hold}")
            for note in s["notes"]:
                print(f"{'':20}{note}")
        before = sum(s["source_end"] - s["source_start"] for s in scenes)
        print(f"Footage used {before:.1f}s, finished video {scenes[-1]['new_end']:.1f}s")
    return 1 if any("freeze" in n for s in scenes for n in s["notes"]) else 0


if __name__ == "__main__":
    sys.exit(main())
