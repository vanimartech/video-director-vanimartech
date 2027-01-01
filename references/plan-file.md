# The plan file

One JSON file describes the whole film.

| Field | Values | Default |
| --- | --- | --- |
| `size` | `wide` 1920x1080, `tall` 1080x1920, `square` 1080x1080, or two even numbers | `wide` |
| `bpm` | 50 to 200 | 120 |
| `fps` | 12 to 60 | 30 |
| `seconds` | If given, the scenes must add up to it exactly | the sum of the scenes |
| `mood` | `bright`, `night`, `calm` | `bright` |
| `music` | Path to a file you may use. It is cut or padded with silence to fit | made here |
| `font` | Path to a font file | a Chinese font found on the computer |
| `seed` | Any whole number. Change it for a different street | 7 |
| `decisions` | Answers to `ask` | none |
| `scenes` | A list, in order | required |

## A scene

| Field | Values | Default |
| --- | --- | --- |
| `beats` | 1 to 64. At 120 BPM, 2 beats are one second | 4 |
| `look` | `rain-night`, `fog-city`, `paper-pop`, `window-light`, `blueprint`, `big-type` | required |
| `shot` | `wide`, `medium`, `close` | `wide` |
| `move` | `push`, `pull`, `left`, `right`, `still` | `push` |
| `text` | `\n` starts a new line, `*stars*` mark the accent colour | none |
| `sub` | Smaller text that arrives one beat later | none |
| `colour`, `ink`, `accent` | Hex colours for the scene, the words and the marked words | from the look |
| `word` | Large letters behind a `big-type` scene | first letters of `text` |
| `prompt` | Sent to your generator instead of the prepared one | built from look, shot and move |

## Clips

`--clips folder` looks for `01.mp4`, `02.mp4` and so on. The number is the scene. Clips are cropped to fill the frame, and a clip that is too short starts again. Their sound is not used.

## Generator

`--generator` takes the command you would type yourself. These words are replaced for each scene: `{prompt}`, `{seconds}`, `{out}`, `{width}`, `{height}`. The command must save a video at `{out}`. It runs without a shell, so a prompt cannot turn into a command.

## Proof

| Line | Measured from the file |
| --- | --- |
| length | Frames counted one by one, and the duration |
| size | Width and height |
| plays anywhere | H.264 with yuv420p |
| sound | Loudness from -17 to -11 LUFS, peak at or below 0 dBFS |
| no black frames | Any frame with nothing brighter than near black |
| cuts land on the beat | The picture must change most at the exact frame where the plan cuts |
