---
name: video-director-vanimartech
description: Generates finished MP4 videos from plain sentences. Plans the scenes, draws them in code in six looks, makes the music, sets the titles, cuts on the beat and measures the result before handing it over. Can also use the user's own clips or call the user's own video generator for each scene, and keeps a license ledger that blocks assets the film may not use and writes the credits. Use when someone asks to make, generate or render a video, intro film, explainer, promo, title sequence, Reels, TikTok, Shorts or Threads video, 做影片, 生成影片, 介紹影片, 宣傳片, 短影音, 分鏡.
license: MIT
compatibility: Python 3.9 or later, Pillow, numpy, ffmpeg and ffprobe.
metadata:
  author: vanimartech
  version: "1.0.0"
---

# Video Director

Created by vanimartech.

Sentences in, finished MP4 out. Nothing is handed over until the file itself has been measured.

## Which way in

| The user has | Do this |
| --- | --- |
| A few sentences and little time | `quick` |
| A brand, a launch or a fixed length | `ask`, then a plan file, then `make` |
| Their own footage | `make` with `--clips` |
| A video generator they already use | `make` with `--generator` |
| A finished file they doubt | `proof` |

```bash
pip install -r requirements.txt
python scripts/director.py quick "First line" "Second line" "Name" --seconds 15 --out film.mp4
python scripts/director.py ask    film.json
python scripts/director.py plan   film.json
python scripts/director.py make   film.json --out film.mp4 --preview
python scripts/director.py make   film.json --out film.mp4
python scripts/director.py proof  film.mp4 film.json
python scripts/credits.py  check  ledger.csv
python scripts/voicefit.py scenes.csv --srt captions.srt --filter cut.txt
python scripts/credits.py  credits ledger.csv
```

Fields and limits are in `references/plan-file.md`. Choosing looks, shot sizes and words is in `references/directing.md`. A complete plan is `examples/intro.json`.

Before a film with outside assets is delivered, run `credits.py check` on the asset ledger and ship the `CREDITS.md` it writes.

## How to work

1. **Look things up yourself.** Price, address, brand colour, product name: open what the user gave you. Ask only for choices that are theirs.
2. **Settle the open choices.** Run `ask`. It prints only the questions that can be answered now and holds back the ones that depend on them. Give your suggestion with each, so a yes is enough. Write the answers under `decisions`. If the user says to go ahead, take the suggestions and tell them which ones you took.
3. **Write the plan, then run `plan`.** Repair every note it prints. Too many words for the time is the usual one.
4. **Make a preview.** Open four or five frames and look at them. Words over faces, lines cut off and a dull opening are only visible to eyes.
5. **Make the film once.**
6. **Report what `proof` printed,** with the numbers. If a line says FAIL, say so and repair the cause. Do not run it again hoping for a different answer.
7. **Keep what the user rejects.** Words they dislike go in a text file, one to a line, and `--never` stops any film that uses them.

## Rules to keep

- Say plainly that the built-in scenes are illustrated, not filmed. For live action use `--clips` or `--generator`.
- Footage, music, fonts, faces and logos need the owner's permission. When unsure, use the drawn scenes and the generated music.
- Do not copy a named artist, film, series or advert.
- Never invent a price, a date, a result or a quote for the screen.
- A generator may cost money for each scene. Tell the user how many scenes will be sent before running it. Scenes that already have a clip are skipped.
- Keys stay in environment variables, never in a plan or a command that gets saved.
