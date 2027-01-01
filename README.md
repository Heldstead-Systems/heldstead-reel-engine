# Heldstead Reel Engine

Heldstead Systems free reel engine: code-drawn text reels, 50 scripts, brand kit.

A small, free tool that makes short vertical reels for Heldstead Systems.
Every reel is drawn in code. There is no camera, no filming, no stock footage and no editing app.

- Output: 1080 x 1920, H.264 MP4, 30 frames per second, 20 to 35 seconds.
- **The tool makes silent videos. You add the music yourself when you post.**
- Look: Ink Navy `#0E1F33` background, Off-white `#F5F1E8` text, Amber `#F0A500` highlights, Dark Amber `#B57A00` secondary lines, Slate `#5C6F84` footnotes. Barlow is the font. Space Mono is used only for small labels.
- Brand: the Heldstead mark sits small in the top left corner of every scene, and on the end card with the wordmark. The logo files are in `brand/`.
- End card on every reel: "Heldstead Systems", heldstead08@gmail.com, WhatsApp `wa.me/27624127688`, shop `heldsteadsystems.gumroad.com`, and the call to action "Comment SYSTEM". No phone number other than the WhatsApp link. No face and no person's name on screen.
- Cost: nothing. No paid APIs, no paid fonts, no cloud rendering, no subscriptions.
- Contact on every reel: heldstead08@gmail.com, WhatsApp `wa.me/27624127688`, shop `heldsteadsystems.gumroad.com`.

---

## 1. What you need

1. Python 3.10 or newer (tested on Python 3.12).
2. ffmpeg (free). It turns the drawn frames into an MP4 file.
3. Pillow (free Python library). It draws the shapes and text.

The fonts are already in the repo: `assets/fonts/barlow` and `assets/fonts/space-mono`. Both are free and both licence files (SIL Open Font License) are next to the font files.

### Install ffmpeg (once)

- Windows: `winget install Gyan.FFmpeg` then open a new terminal.
- macOS: `brew install ffmpeg`
- Ubuntu or Debian: `sudo apt install ffmpeg`

Check it works: `ffmpeg -version`

### Install Python packages (once)

Open a terminal in this folder (`heldstead-reel-engine`).

Windows (PowerShell or Command Prompt):

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

macOS or Linux:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

You must activate the venv (`.venv\Scripts\activate` or `source .venv/bin/activate`) each time you open a new terminal in this folder.

---

## 2. Make your first reel

With the venv active, in the `heldstead-reel-engine` folder:

```
python render.py bank what-an-automation-system-does
```

The file lands in `out/reels/what-an-automation-system-does.mp4`.
A render takes about 30 to 60 seconds on a normal laptop.

See every ready script:

```
python render.py list
```

Render any script by its slug:

```
python render.py bank local-service-three-jobs-line
python render.py bank four-offers-and-prices
```

Render the three sample reels again (also copies them to `samples/`):

```
python render.py samples
```

Render the whole 50-reel batch into `out/reels/` and write the index page:

```
python render.py batch --workers 2
```

The batch skips reels that already exist in `out/reels/`. Add `--force` to render them again. It writes `out/reels/index.md`, which lists every slug, its hook line, length and file name. To rebuild only the index page:

```
python render.py index
```

Check one scene as a PNG before you render the whole reel:

```
python render.py still four-offers-and-prices --at 5.5 -o out/still.png
```

Run the tests (including a real 1080x1920 render and a silent-video check):

```
python render.py test
```

or

```
python -m unittest discover -s tests -v
```

---

## 3. Make your own reel

Copy `reels/example-custom-reel.json`, change the words, and render it:

```
python render.py render reels/example-custom-reel.json
```

The file is a small JSON file:

```json
{
  "slug": "my-first-reel",
  "topic": "Automation basics",
  "hook": {"text": "Your big first line on screen."},
  "scenes": [
    {"type": "text", "title": "A short title", "body": "One or two clear sentences."}
  ],
  "end": {"headline": "Your closing line.", "sub": "A short sub line."}
}
```

Rules the validator checks for you:

- `slug`: lowercase letters, numbers and single hyphens. It becomes the output file name.
- `hook`: the typed first screen. Optional `kicker` (small line above the hook). Without a kicker it uses `topic`.
- `scenes`: 3 to 6 scenes.
- Total length: 20 to 35 seconds. Each scene has a default length. If the total is too short or too long, the engine scales the lengths to fit. You can set `"duration"` in seconds on any scene to fix it, but then the total must stay between 20 and 35 seconds.
- `end`: optional. The defaults are set for Heldstead Systems and the contact panel is always added.

### Scene types

| Type | What it draws | Fields |
| --- | --- | --- |
| `text` | Short label, big title, accent rule, body text | `title`, `body` |
| `bullets` | Title and numbered rows that slide in | `title`, `items` (2 to 5 strings) |
| `counter` | A big number that counts up | `title`, `label`, `from`, `to`, optional `prefix`, `suffix`, `format` (`"comma"`) |
| `bars` | Horizontal bars that grow | `title`, `bars` (`[{"label": "...", "value": 10}]`), optional `caption`, `value_prefix`, `value_suffix`, `value_format` |
| `flow` | Boxes with icons and arrows that draw in | optional `title`, `steps` (`[{"icon": "chat", "label": "..."}]` or plain strings) |
| `prices` | Price cards that slide in | `title`, `items` (`[{"name": "...", "price": "...", "note": "...", "tag": "...", "featured": true}]`), optional `caption` |

Icons you can use in a flow: `chat`, `calendar`, `doc`, `invoice`, `bell`, `globe`, `search`, `check`, `clock`, `mail`, `rand`, `person`.

Optional top level fields: `title`, `topic`, `theme` (override colours, for example `{"accent": "#F0A500"}`), `contact` (`{"email": "...", "whatsapp": "...", "shop": "..."}`).

### Heldstead brand colours

| Use | Colour | Hex |
| --- | --- | --- |
| Background | Ink Navy | `#0E1F33` |
| Text and body | Off-white | `#F5F1E8` |
| Highlights, numbers, icons | Amber | `#F0A500` |
| Secondary lines and rules | Dark Amber | `#B57A00` |
| Footnotes, captions, counters | Slate | `#5C6F84` |

The end card contact panel and the footer are drawn by the renderer. Every reel gets the email, the WhatsApp link, the shop link and the mark, whatever the JSON file says.

---

## 4. Script bank

`scripts/script_bank.json` holds 50 ready reel scripts in your voice. `scripts/script_bank.md` is the same bank in a readable page.

- 32 scripts from the first release.
- 2 scripts added on 1 January: `seven-features-you-are-paying-monthly-for` (monthly software a business can replace with tools it owns) and `where-agency-money-really-comes-from` (the website build brings the first sale on purpose, then chatbots, review management, missed-call answering and SEO bring the monthly money).
- 16 scripts added for the 50-reel batch: the missed message at 21:40, the quote that takes three days, the same question ten times, the booking that double-books, the invoice that goes out late, the follow-up nobody sends, the review nobody asks for, the old lead from 90 days ago, the support email in the inbox, the pop-up that asks two questions, the website that loads slowly, the WhatsApp order lost in a chat, the report the client never gets, the testimonial no one records, the five software bills a small business pays, and what an automation system does in one day.

All 50 scripts end with the Heldstead call to action: **Comment SYSTEM**.

Topics covered:

- Automation basics: what a system does for a business owner (6 scripts).
- Local service businesses: movers, cleaners, roofers, tree removal, with the outreach line (6 scripts).
- Demo first: how you build a demo before the pitch (4 scripts).
- Price objections: how to answer without cutting your price (5 scripts).
- Offers and prices: R4,500, R7,500, R2,500, R2,500 a month, and the free basic site (6 scripts).
- Websites, SEO and extras, and how you work (5 scripts).

Every script follows the rules: no hype words, no em dashes, no exclamation marks in headings, no invented results, no fake reviews and no income promises.

After you edit `scripts/script_bank.json`, rebuild the readable page:

```
python render.py bank-md
```

Check the whole bank:

```
python render.py validate scripts/script_bank.json
```

---

## 5. YouTube skills (free, offline)

The repo now carries the free YouTube skills from [Jakeschincariol/youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) (MIT). It reached Heldstead through a free Facebook reel by Eric Socal (@ericsocal). Credit is in [CREDITS.md](CREDITS.md).

One command line tool runs everything. It uses plain Python 3 only: no installs, no API keys, no network.

```
python3 engine.py hooks --formulas
python3 engine.py hooks "An automation system answers the message you missed at 21:40."
python3 engine.py package "7 features you are paying monthly for" --thumb "MONTHLY BILL"
python3 engine.py comment engine/examples/comments.txt
python3 engine.py plan --hours 6
```

The 11 skills and their commands:

| Skill | Command |
| --- | --- |
| yt-script | `python3 engine.py hooks "hook one" "hook two"` |
| yt-package | `python3 engine.py title "Your title" --thumb "THUMB WORDS"` and `python3 engine.py package "Your title" --thumb "THUMB WORDS"` |
| yt-edit | `python3 engine.py edit engine/examples/transcript.srt` |
| yt-chapters | `python3 engine.py chapters engine/examples/transcript.srt --target 5` |
| yt-comment | `python3 engine.py comment engine/examples/comments.txt` |
| yt-plan | `python3 engine.py plan --hours 6 --ideas "anchor idea;cheap idea"` |
| yt-viral | `python3 engine.py viral engine/examples/collected.json --min 2.0` |
| yt-retention | `python3 engine.py retention engine/examples/retention.csv --duration 60` |
| yt-shorts | `python3 engine.py shorts engine/examples/transcript.srt` |
| yt-seo | `python3 engine.py seo "Your title" --topic "Automation basics"` |
| yt-audit | `python3 engine.py audit engine/examples/titles.txt` |

- `engine/voice.md`: the Heldstead voice. Automation systems first, then websites with automation, WhatsApp and email only (no phone calls), South African English, plain words, no income promises, no fake reviews. Call to action: **Comment SYSTEM**.
- `hooks.json`: the 21 hook formulas with 2 to 3 Heldstead examples under each formula.
- `docs/YOUTUBE-SKILLS.md`: one line per skill, the input it needs and what it checks.
- `vendor/youtube-agent-skill/`: the MIT repo with its `LICENSE` and `README.md` kept.

Run the YouTube skills tests on their own:

```
python3 -m unittest tests.test_youtube_skills -v
```

---

## 6. Winner tracker

The tracker is a plain CSV file: `tracker/winners.csv`.

Columns: `date, slug, hook, topic, views, saves, enquiries, example, notes`

`tracker/winners.csv` ships with 4 rows marked `example = yes`. They are sample rows only. They are never ranked and never used for advice. Delete them when you start tracking real reels.

After you post a reel and check its numbers, add it:

```
python tracker.py add --slug what-an-automation-system-does --hook "An automation system answers the message you missed at 21:40." --topic "Automation basics" --views 1200 --saves 30 --enquiries 2
```

Rank your reels by views, saves and enquiries, and see the top hooks and topics:

```
python tracker.py rank
```

Show only the top 5:

```
python tracker.py rank --top 5
```

Read the top hooks and topics, then make more reels that look like the winners.

---

## 7. Music and posting rules

**The engine makes silent videos.** There is no sound in the MP4 file. You add the sound when you post.

### Add music inside Instagram (phone)

1. Open Instagram and start a new Reel. Choose the MP4 from your phone's gallery.
2. On the preview screen, tap the music note (Audio) icon at the top.
3. Pick a track from Instagram's music library. Use a track marked as available for Reels in your country.
4. Use the speaker icon on the clip to lower the original sound to zero. The clip is already silent, so this only keeps the music clean.
5. Add your caption and post it by hand.

### Add music inside Facebook (phone or computer)

1. Create a Reel on your Facebook Page or profile and upload the MP4.
2. In the editor, tap Audio or Music and pick a track from Facebook's library (Meta's sound collection is free for Facebook and Instagram).
3. Check the preview with sound on. Then publish it by hand.

### Posting rule

- Post **1 to 2 reels a day maximum**, by hand.
- **Never bulk post.** Do not upload many reels in one go from a scheduling or bulk tool.
- Mass posting risks the account. Slow, steady, hand posted reels keep the account safe.
- Do not post the same file again and again. Make a fresh reel, or leave it.
- Read the numbers 2 or 3 days later, then add the row to `tracker.py`.

---

## 8. Free tools and licences

| Item | Licence | Where |
| --- | --- | --- |
| Barlow font family | SIL Open Font License 1.1 | `assets/fonts/barlow/OFL.txt` |
| Space Mono font family | SIL Open Font License 1.1 | `assets/fonts/space-mono/OFL.txt` |
| Pillow (Python imaging library) | MIT-CMU | installed with `pip install -r requirements.txt` |
| ffmpeg | LGPL / GPL (free build) | installed on your computer |
| youtube-agent-skill (11 skills, 6 tools) | MIT, Copyright (c) 2026 Jake Schincariol | `vendor/youtube-agent-skill/LICENSE` and `CREDITS.md` |

No paid service is used anywhere in this repo. Everything runs on your own machine.

---

## 9. Folders

```
heldstead-reel-engine/
  render.py                  main command line tool for reels
  tracker.py                 winner tracker (rank and add)
  engine.py                  free YouTube skills tool (no installs, offline)
  hooks.json                 21 hook formulas with Heldstead examples
  CREDITS.md                 credit for the MIT YouTube skills and Eric Socal's reel
  requirements.txt           Pillow only
  engine/
    voice.md                 Heldstead voice profile
    examples/                sample inputs for every engine.py command
  docs/
    YOUTUBE-SKILLS.md        one line per YouTube skill, command and input
  vendor/
    youtube-agent-skill/     MIT repo (11 skills, 6 tools, LICENSE, README)
  reel_engine/
    spec.py                  reel validation and timing (20 to 35 seconds)
    draw.py                  colours, fonts, text fit, icons, background
    renderer.py              scene drawing and ffmpeg encoding
    bank.py                  script bank loader and markdown export
  reels/
    example-custom-reel.json template you can copy
  scripts/
    script_bank.json         50 ready scripts (used by render.py bank)
    script_bank.md           the same scripts in a readable page
  tracker/
    winners.csv              your reel numbers (ships with example rows only)
  samples/
    *.mp4                    three finished sample reels
  assets/fonts/              Barlow and Space Mono with their licence files
  brand/
    heldstead-mark.svg       Heldstead mark (source)
    heldstead-mark.png       Heldstead mark (used by the renderer)
  tests/
    test_reel.py             validation, render, brand, sample and tracker tests
    test_youtube_skills.py   tests for the 6 tools, engine.py, hooks and voice
  out/
    reels/<slug>.mp4         rendered reels (50 after the batch)
    reels/index.md           slug, hook, length and file name for each reel
```

---

## 10. What would help next (from you)

Nothing here blocks you. The brand mark, the brand colours, the WhatsApp link, the shop link and the 50-reel batch are all in place. Send these only if they change:

- A new mark file or new brand hex codes, if the brand changes.
- A new shop link or WhatsApp number, if either changes. The defaults are `heldsteadsystems.gumroad.com` and `wa.me/27624127688` in `reel_engine/spec.py`.
- Real numbers from the tracker, so the next batch can lean on the hooks that work.
