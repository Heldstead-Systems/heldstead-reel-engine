# YouTube skills for Heldstead Systems

Free YouTube skills from the MIT repo [Jakeschincariol/youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill),
shared by Eric Socal (@ericsocal) in a free Facebook reel. Credit is in [CREDITS.md](../CREDITS.md).

Run every command from the `heldstead-reel-engine` folder with plain Python 3. Nothing installs, nothing
needs a key, and nothing uses the network. `engine.py` wraps the 6 MIT tools in
`vendor/youtube-agent-skill/` and follows the Heldstead voice in `engine/voice.md`.

All commands print plain text. Nothing here uploads or posts. You post by hand.

## One line per skill

| # | Skill | Exact command | Input it needs |
| --- | --- | --- | --- |
| 1 | `yt-script` | `python3 engine.py hooks "hook one" "hook two"` or `python3 engine.py hooks --formulas` | One or more spoken hook lines, or a text file with one per line (`--file hooks.txt`). `--formulas` lists the 21 formulas with Heldstead examples. |
| 2 | `yt-package` | `python3 engine.py title "Your title here" --thumb "THUMB WORDS"` | A title, or a file with one title per line. Add `--thumb` to lint the title and thumbnail as one pairing. |
| 3 | `yt-package` | `python3 engine.py package "Your title here" --thumb "THUMB WORDS"` | One title and the thumbnail words (three words maximum). |
| 4 | `yt-edit` | `python3 engine.py edit engine/examples/transcript.srt` | An `.srt`, `.vtt` or whisper `.json` transcript. Optional `--floor 0.45` for the dead-air floor. |
| 5 | `yt-chapters` | `python3 engine.py chapters engine/examples/transcript.srt --target 5` | A timestamped transcript. Optional `--target` for how many chapters. |
| 6 | `yt-comment` | `python3 engine.py comment engine/examples/comments.txt` | A text file with comments, one per line or block. |
| 7 | `yt-plan` | `python3 engine.py plan --hours 6 --ideas "anchor idea;cheap idea" --best-day Thursday` | The real hours you have. Optional ideas and your best upload day. |
| 8 | `yt-viral` | `python3 engine.py viral engine/examples/collected.json --min 2.0` | `collected.json`: at least 4 videos per channel with `channel`, `title`, `views`. Optional `--min` multiple. |
| 9 | `yt-retention` | `python3 engine.py retention engine/examples/retention.csv --duration 60 --transcript engine/examples/transcript.srt` | The retention CSV from YouTube Studio. Optional video length in seconds and a transcript to name what was said at each cliff. |
| 10 | `yt-shorts` | `python3 engine.py shorts engine/examples/transcript.srt` | A timestamped transcript. It finds 20 to 55 second moments that survive without the long video. |
| 11 | `yt-seo` | `python3 engine.py seo "Your title here" --topic "Automation basics" --link "wa.me/27624127688"` | A title and a topic. Optional link and chapter lines (separated by semicolons). |
| 12 | `yt-audit` | `python3 engine.py audit engine/examples/titles.txt` | A text file with your last ten titles, or the titles as arguments. |

Skills 2 and 3 both use the MIT `yt-package` tool. `title` lints titles. `package` adds the pairing checklist.

## What each command checks

- **hooks**: scores five things (specificity, address, stakes, curiosity, brevity) and names the formula. A low score is a reason to look again. A high score is not a promise.
- **title / package**: length against the 60 and 40 character cuts, all-caps words, vague words, numbers, and whether the thumbnail repeats the title.
- **edit**: DEAD gaps, FILLER cues and REPEAT retakes with timecodes. It prints cuts. It never changes your file.
- **chapters**: boundaries from pauses and topic shifts. It checks the YouTube rules: first entry at 00:00, at least three chapters, ten seconds each. Retitle every line before you paste it.
- **retention**: hook leak, cliffs (with the words spoken if you add a transcript) and slide.
- **viral**: videos ranked by how far each beat its own channel median, then the title formula.
- **plan**: one anchor, one cheap follow-up and three Shorts, sized to your hours. If you have under 3 hours it plans the anchor and one Short only.
- **shorts**: complete openings, a turn and a clean ending between 20 and 55 seconds. Write a new first line for the short and score it with `hooks`.
- **comment**: four piles (questions, corrections, praise, bait), short reply drafts in the Heldstead voice, and which comment to pin.
- **seo**: the first two description lines, an honest tag list from your own title and topic (15 maximum), and the three queries the video should win.
- **audit**: ONE fix plus three things working. The audit never ends in a list of twenty problems.

## Tools used directly (optional)

The six MIT tools also run on their own:

```bash
python3 vendor/youtube-agent-skill/skills/yt-script/hookscore.py --hook "one line"
python3 vendor/youtube-agent-skill/skills/yt-package/title.py --title "..." --thumb "..."
python3 vendor/youtube-agent-skill/skills/yt-edit/deadair.py transcript.srt
python3 vendor/youtube-agent-skill/skills/yt-chapters/chapters.py transcript.srt
python3 vendor/youtube-agent-skill/skills/yt-retention/retention.py retention.csv
python3 vendor/youtube-agent-skill/skills/yt-viral/swipe.py collected.json --min 2.0
```

`engine.py` is the easier way. Use these only if you want the raw tool output.

## Try this first

```bash
python3 engine.py hooks --formulas
python3 engine.py hooks "An automation system answers the message you missed at 21:40."
python3 engine.py package "An automation system answers the message you missed at 21:40" --thumb "21:40 REPLY"
python3 engine.py comment engine/examples/comments.txt
python3 engine.py plan --hours 6
```

## Where the files are

- `engine.py`: the one command line tool.
- `engine/voice.md`: the Heldstead voice profile. Written from the MIT `templates/voice.md`.
- `engine/examples/`: sample inputs so every command can be tried at once.
- `hooks.json`: the 21 MIT hook formulas with 2 to 3 Heldstead examples under each formula.
- `vendor/youtube-agent-skill/`: the untouched MIT repo, with its `LICENSE` and `README.md`.
- `CREDITS.md`: credit to Eric Socal's reel and Jakeschincariol/youtube-agent-skill, MIT licence.
- `tests/test_youtube_skills.py`: tests for the 6 tools, `engine.py`, the hooks and the voice file.
