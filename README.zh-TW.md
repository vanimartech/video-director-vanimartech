# Video Director

**video-director-vanimartech 是免費、MIT 授權的技能，打幾句話就能直接生成剪好的 MP4 影片。**它會排分鏡、畫場景、做配樂、上字幕，每一刀剪在拍子上，交給你之前先量過檔案

由 [vanimartech](https://github.com/vanimartech) 製作與維護，作者是 [凡尼 Vani](https://vani-martech.com/) 的行銷顧問。[English](README.md)

![程式畫出來的六種畫風](assets/looks.jpg)

## 要解決的問題

文案早就寫好了，接著要找素材、買音樂授權、上字幕、輸出，一個晚上就沒了

## 現在就做一支

```bash
pip install -r requirements.txt
python scripts/director.py quick "麵包涼了\n還是好吃" "放進烤箱\n3 分鐘" "每週五出爐" --seconds 10 --out film.mp4
```

需要 Python 3.9 以上和 [ffmpeg](https://ffmpeg.org)。影片在你的電腦上產生，不會上傳，也不用註冊帳號

## 它會做什麼

- 一句話一個場景，自動配好畫風、鏡頭大小和運鏡
- 場景全部用程式畫，有六種畫風
- 做三種情緒的背景音樂，時間跟著你的剪點走
- 橫式、直式、方形都能輸出
- 字太多、觀眾來不及看，會先提醒你
- 把自己拍的片放進來，一個場景換一段
- 接上你正在用的影片生成工具，缺哪一段就生成哪一段
- 數影格、量音量、找黑畫面，再確認每一刀都剪在拍子上

## 照自己的想法做

```bash
python scripts/director.py ask   examples/intro.json
python scripts/director.py plan  examples/intro.json
python scripts/director.py make  examples/intro.json --out intro.mp4
python scripts/director.py proof intro.mp4 examples/intro.json
```

`examples/intro.json` 就是這個專案的 30 秒介紹影片，做完會印出：

```text
PASS  length: 900 frames, 30.000 s, planned 900 frames, 30 s
PASS  size: 1920x1080
PASS  plays anywhere: h264, yuv420p
PASS  sound: -14.0 LUFS, peak -0.7 dBFS
PASS  no black frames: 0 black
PASS  cuts land on the beat: 8 of 8 cuts found at their beat
```

## 用自己的片，或接生成工具

```bash
python scripts/director.py make film.json --out film.mp4 --clips my-clips
python scripts/director.py make film.json --out film.mp4 --generator 'mytool --text "{prompt}" --time {seconds} --save {out}'
```

片段資料夾裡放 `01.mp4`、`02.mp4`，號碼對應場景。第二行是示範，把 `mytool` 換成你平常用的指令

## 長旁白配短影片

`python scripts/voicefit.py examples/scenes.csv --srt captions.srt --filter cut.txt` 估算每句旁白要講多久，英文、中文、日文、韓文都行，算出畫面要在哪裡停、停多久，產生對齊新剪輯的字幕，再寫出一行 ffmpeg 指令直接剪好

## 每個素材從哪裡來都記清楚

`credits.py` 用一個 CSV 檔記錄每張圖、每套字型、每段影片與音效。授權不明、商用作品用了非商用授權、修改了禁止改作的素材，它都會擋下來，也會找出沒有登記的檔案，再產生一份 `CREDITS.md`，保留每位創作者的名字、授權和修改內容

```bash
python scripts/credits.py check examples/ledger.csv
python scripts/credits.py credits examples/ledger.csv
```

## 當作 AI Agent 技能使用

把資料夾放進 Agent 存放技能的位置，再對它說：

- 「用這三句話做一支 15 秒影片」
- 「先問我該決定的事，再幫我的店做 30 秒介紹」
- 「用這個資料夾裡的片段，字幕留著」

## 常見問題

### 它能生成像實拍的畫面嗎？

單靠它自己不行，內建場景是插畫。要實拍感，就放自己的片段，或接影片生成工具

### 做出來的影片可以商用嗎？

程式是 MIT 授權，內建畫面和配樂沒有用到圖庫素材。你自己加進去的片段、字型、音樂和標誌，要各自取得授權

### 做一支要多久？

30 秒的範例在雙核心電腦上大約一分鐘。加上 `--preview` 可以先看小尺寸版本

### 可以用中文嗎？

可以。它會找電腦裡的中文字型，也可以在企劃檔指定

## 測試

```bash
python -m unittest discover tests
```

## 限制

歌曲速度要固定，剪點才對得上。人物刻意不畫五官。畫面上的名稱、價格和日期請自己核對，程式不會知道那是不是事實

## 授權

MIT，詳見 [LICENSE](LICENSE)。這是獨立專案
