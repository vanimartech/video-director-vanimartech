# Video Director

**video-director-vanimartech is a free, MIT-licensed skill that generates finished MP4 videos from plain sentences.** It plans the scenes, draws them, makes the music, sets the titles, cuts on the beat and measures the file before handing it over.

Created and maintained by [vanimartech](https://github.com/vanimartech), the marketing consultant behind [Vani](https://vani-martech.com/en/). [繁體中文](README.zh-TW.md)

![Six looks drawn by the program](assets/looks.jpg)

## The problem

The words are ready. Then come the footage, the music licence, the titles and the export, and the evening is gone.

## Make one now

```bash
pip install -r requirements.txt
python scripts/director.py quick "Bread gone cold?" "Three minutes\nin the oven" "Fresh every Friday" --seconds 10 --out film.mp4
```

You need Python 3.9 or later and [ffmpeg](https://ffmpeg.org). The film is made on your computer. Nothing is uploaded and no account is needed.

## What it does

- Turns each sentence into a scene with a look, a shot size and a camera move
- Draws every scene in code, in six looks
- Writes background music in three moods, timed to your cuts
- Makes wide, tall and square videos
- Warns you when a line is too long to read in time
- Swaps in your own clips, scene by scene
- Calls the video generator you already use, once for each scene that has no clip
- Counts frames, checks loudness, looks for black frames and confirms each cut sits on its beat

## Make it exactly your way

```bash
python scripts/director.py ask   examples/intro.json
python scripts/director.py plan  examples/intro.json
python scripts/director.py make  examples/intro.json --out intro.mp4
python scripts/director.py proof intro.mp4 examples/intro.json
```

`examples/intro.json` is the 30 second film that introduces this project. Making it prints:

```text
PASS  length: 900 frames, 30.000 s, planned 900 frames, 30 s
PASS  size: 1920x1080
PASS  plays anywhere: h264, yuv420p
PASS  sound: -14.0 LUFS, peak -0.7 dBFS
PASS  no black frames: 0 black
PASS  cuts land on the beat: 8 of 8 cuts found at their beat
```

## Use your own footage or generator

```bash
python scripts/director.py make film.json --out film.mp4 --clips my-clips
python scripts/director.py make film.json --out film.mp4 --generator 'mytool --text "{prompt}" --time {seconds} --save {out}'
```

Put `01.mp4`, `02.mp4` and so on in the clips folder. The second command is an example, so replace `mytool` with the command you normally run.

## Fit a long voiceover to a short clip

`python scripts/voicefit.py examples/scenes.csv --srt captions.srt --filter cut.txt` estimates how long each line takes to say, in English, Chinese, Japanese or Korean, works out where to hold the picture and for how long, writes captions timed to the new cut, and writes one ffmpeg filter that makes it.

## Know where every asset came from

`credits.py` keeps one row per image, font, clip or sound in a CSV file. It blocks assets with an unknown license, a noncommercial license in commercial work and a no-derivatives license on an edited file, finds files nobody recorded, and writes a `CREDITS.md` that keeps each creator's name, license and changes.

```bash
python scripts/credits.py check examples/ledger.csv
python scripts/credits.py credits examples/ledger.csv
```

## Use it as an agent skill

Copy this folder to where your AI agent keeps its skills, then ask:

- "Make a 15 second video from these three sentences."
- "Ask me what you need to know, then make a 30 second intro for my shop."
- "Use the clips in this folder and keep the titles."

## Questions people ask

### Does it create realistic footage?

Not by itself. The built-in scenes are illustrations. For realistic footage, add your own clips or connect a generator.

### Can I use the videos commercially?

The code is MIT, and the drawn scenes and generated music contain no stock material. Anything you add, such as clips, fonts, music or logos, needs its own permission.

### How long does it take?

The 30 second sample took about one minute on a computer with two processor cores. Use `--preview` for a faster look.

### Does it write Chinese?

Yes. It looks for a Chinese font on your computer, or uses the one you name in the plan.

## Tests

```bash
python -m unittest discover tests
```

## Limits

Songs need a steady tempo for cuts to match. Figures have no faces on purpose. Check names, prices and dates on screen yourself, because the program cannot know whether they are true.

## License

MIT. See [LICENSE](LICENSE). This is an independent project.
