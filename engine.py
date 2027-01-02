#!/usr/bin/env python3
"""Heldstead YouTube skills: one free command line tool for planning and checking videos.

Runs offline with plain Python 3. No installs, no API keys, no network.
It wraps the free MIT tools in vendor/youtube-agent-skill/ and follows the
Heldstead voice in engine/voice.md.

Commands:
  python3 engine.py hooks "hook one" "hook two"
  python3 engine.py hooks --file hooks.txt
  python3 engine.py hooks --formulas
  python3 engine.py title "Your title here" --thumb "THUMB WORDS"
  python3 engine.py package "Your title here" --thumb "THUMB WORDS"
  python3 engine.py edit transcript.srt
  python3 engine.py chapters transcript.srt --target 5
  python3 engine.py retention retention.csv --duration 60
  python3 engine.py viral collected.json --min 2.0
  python3 engine.py shorts transcript.srt
  python3 engine.py plan --hours 6
  python3 engine.py comment comments.txt
  python3 engine.py seo "Your title here" --topic "Automation basics"
  python3 engine.py audit titles.txt

Every command prints plain text you can read and copy. Add --json where the
underlying MIT tool supports it. Nothing here uploads or posts anything.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENDOR = BASE_DIR / "vendor" / "youtube-agent-skill" / "skills"
HOOKS_PATH = BASE_DIR / "hooks.json"
VOICE_PATH = BASE_DIR / "engine" / "voice.md"

TOOL_HOOKSCORE = "yt-script/hookscore.py"
TOOL_TITLE = "yt-package/title.py"
TOOL_DEADAIR = "yt-edit/deadair.py"
TOOL_CHAPTERS = "yt-chapters/chapters.py"
TOOL_RETENTION = "yt-retention/retention.py"
TOOL_SWIPE = "yt-viral/swipe.py"


# --------------------------------------------------------------------------
# helpers


def _tool_path(rel: str) -> Path:
    return VENDOR / rel


def _run_tool(rel: str, args: list[str]) -> int:
    """Run one of the vendored MIT tools with the same Python. Prints its output."""
    return subprocess.call([sys.executable, str(_tool_path(rel)), *args])


def _load_tool(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, _tool_path(rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read_text_file(path: str) -> list[str]:
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"File not found: {path}")
    return [line.strip() for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _fail(message: str) -> int:
    print(f"Error: {message}", file=sys.stderr)
    return 2


def _mmss(seconds: float) -> str:
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


def _headline(text: str) -> None:
    print()
    print(f"  {text}")
    print(f"  {'-' * min(72, len(text))}")


def _voice_line() -> None:
    print("\n  Voice: engine/voice.md. Plain words, short sentences, no income promises.")


# --------------------------------------------------------------------------
# hooks


def cmd_hooks(args: argparse.Namespace) -> int:
    if args.formulas:
        data = json.loads(HOOKS_PATH.read_text(encoding="utf-8"))
        print(f"\n  {len(data['hooks'])} hook formulas in hooks.json. Heldstead examples under each.\n")
        for n, f in enumerate(data["hooks"], start=1):
            print(f"  {n:>2}. {f['name']}")
            print(f"      Shape: {f['shape']}")
            print(f"      Fails when: {f['fails_when']}")
            for ex in f.get("heldstead_examples", []):
                print(f"      Heldstead: {ex}")
            print()
        return 0

    if args.file:
        if not Path(args.file).exists():
            return _fail(f"File not found: {args.file}")
        return _run_tool(TOOL_HOOKSCORE, [args.file])

    texts = list(args.texts or [])
    if not texts:
        return _fail('Give at least one hook, or use --file, or --formulas. Example: python3 engine.py hooks "Your first line here."')
    if len(texts) == 1:
        return _run_tool(TOOL_HOOKSCORE, ["--hook", texts[0]])
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        fh.write("\n".join(texts) + "\n")
        tmp = fh.name
    try:
        return _run_tool(TOOL_HOOKSCORE, [tmp])
    finally:
        Path(tmp).unlink(missing_ok=True)


# --------------------------------------------------------------------------
# title and package


def _lint_titles(texts: list[str], thumb: str | None) -> int:
    if len(texts) == 1 and Path(texts[0]).exists():
        args = [texts[0]]
    elif len(texts) == 1:
        args = ["--title", texts[0]]
    else:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
            fh.write("\n".join(texts) + "\n")
            tmp = fh.name
        try:
            args = [tmp]
            if thumb:
                args += ["--thumb", thumb]
            return _run_tool(TOOL_TITLE, args)
        finally:
            Path(tmp).unlink(missing_ok=True)
    if thumb:
        args += ["--thumb", thumb]
    return _run_tool(TOOL_TITLE, args)


def cmd_title(args: argparse.Namespace) -> int:
    texts = list(args.texts or [])
    if not texts:
        return _fail('Give a title or a titles file. Example: python3 engine.py title "How a booking system answers at night"')
    return _lint_titles(texts, args.thumb)


def cmd_package(args: argparse.Namespace) -> int:
    code = _lint_titles([args.title], args.thumb)
    print("  Pairing check")
    print("  - Title and thumbnail are one unit. They must promise the same thing with different words.")
    print("  - Three words maximum on the thumbnail. A fourth word is a grey smear at feed size.")
    print("  - Write ten titles, keep two. Run the loser through this tool before you record.")
    print("  - Put the thumbnail words on screen in the first second of the reel.")
    print(f"\n  Next: python3 engine.py hooks \"Your first spoken line\"")
    _voice_line()
    return code


# --------------------------------------------------------------------------
# edit, chapters, retention, viral (thin wrappers)


def cmd_edit(args: argparse.Namespace) -> int:
    if not Path(args.transcript).exists():
        return _fail(f"File not found: {args.transcript}")
    tool_args = [args.transcript]
    if args.floor is not None:
        tool_args += ["--floor", str(args.floor)]
    if args.json:
        tool_args.append("--json")
    code = _run_tool(TOOL_DEADAIR, tool_args)
    if code == 0:
        print("  This is an edit decision list. Apply the cuts in your editor. Nothing was changed on disk.")
    return code


def cmd_chapters(args: argparse.Namespace) -> int:
    if not Path(args.transcript).exists():
        return _fail(f"File not found: {args.transcript}")
    tool_args = [args.transcript]
    if args.target is not None:
        tool_args += ["--target", str(args.target)]
    if args.json:
        tool_args.append("--json")
    code = _run_tool(TOOL_CHAPTERS, tool_args)
    if code == 0:
        print("  Retitle every line in your own voice before you paste it under a video.")
    return code


def cmd_retention(args: argparse.Namespace) -> int:
    if not Path(args.csv).exists():
        return _fail(f"File not found: {args.csv}")
    tool_args = [args.csv]
    if args.duration is not None:
        tool_args += ["--duration", str(args.duration)]
    if args.transcript:
        if not Path(args.transcript).exists():
            return _fail(f"File not found: {args.transcript}")
        tool_args += ["--transcript", args.transcript]
    if args.json:
        tool_args.append("--json")
    code = _run_tool(TOOL_RETENTION, tool_args)
    if code == 0:
        print("  Fix the hook leak first. If the hook is healthy and the slide is flat, the problem is the title and thumbnail.")
    return code


def cmd_viral(args: argparse.Namespace) -> int:
    if not Path(args.json_file).exists():
        return _fail(f"File not found: {args.json_file}")
    tool_args = [args.json_file]
    if args.min is not None:
        tool_args += ["--min", str(args.min)]
    if args.json:
        tool_args.append("--json")
    code = _run_tool(TOOL_SWIPE, tool_args)
    if code == 0:
        print("  The multiple is the signal. The formula is a judgement about the title, not a reason the video worked.")
    return code


# --------------------------------------------------------------------------
# shorts


def find_shorts(cues: list[tuple[float, float, str]], top: int = 5) -> list[dict]:
    """Find self-contained 20 to 55 second moments in timestamped cues."""
    out: list[dict] = []
    open_bad = re.compile(r"^(and|but|so|because|which|that|then|also|or|it|this|they|he|she)\b", re.I)
    turn_words = re.compile(r"\b(but|however|actually|instead|the problem|the fix|here is|one|only|except|because|so)\b", re.I)
    for i in range(len(cues)):
        for j in range(i, len(cues)):
            start, end = cues[i][0], cues[j][1]
            dur = end - start
            if dur > 55:
                break
            if dur < 20:
                continue
            text = " ".join(c[2] for c in cues[i:j + 1])
            first, last = cues[i][2].strip(), cues[j][2].strip()
            opens = not open_bad.match(first)
            ends = last.endswith((".", "?", "!")) or (cues[j][1] - cues[j][0]) > 0.6
            turn = bool(turn_words.search(text))
            score = (2 if opens else 0) + (2 if ends else 0) + (1.5 if turn else 0) + (1 if dur <= 40 else 0)
            out.append({"i": i, "j": j, "start": start, "end": end, "dur": dur, "text": text,
                        "first": first, "last": last, "score": score, "opens": opens, "ends": ends, "turn": turn})
    out.sort(key=lambda c: (-c["score"], abs(c["dur"] - 35)))
    picked: list[dict] = []
    for c in out:
        if len(picked) >= top:
            break
        overlap = False
        for p in picked:
            shared = min(c["end"], p["end"]) - max(c["start"], p["start"])
            if shared > 0.5 * min(c["dur"], p["dur"]):
                overlap = True
                break
        if not overlap:
            picked.append(c)
    picked.sort(key=lambda c: c["start"])
    return picked


def cmd_shorts(args: argparse.Namespace) -> int:
    if not Path(args.transcript).exists():
        return _fail(f"File not found: {args.transcript}")
    deadair = _load_tool(TOOL_DEADAIR, "heldstead_deadair")
    cues = deadair.load(args.transcript)
    if not cues:
        return _fail("No cues found. Give an .srt, .vtt or whisper .json transcript.")
    picks = find_shorts(cues, top=args.top)
    _headline(f"Shorts hiding in {args.transcript}: {len(picks)} candidates")
    if not picks:
        print("  No 20 to 55 second moment found. The transcript may be too short or too broken up.")
        return 0
    for n, c in enumerate(picks, start=1):
        reasons = []
        reasons.append("opens on a full thought" if c["opens"] else "opens mid-thought, rewrite the first line")
        reasons.append("ends on a line" if c["ends"] else "ends loose, cut one cue earlier")
        if c["turn"]:
            reasons.append("has a turn")
        print(f"\n  {n}. {_mmss(c['start'])} to {_mmss(c['end'])}  ({c['dur']:.1f}s)  score {c['score']:.1f}/6.5")
        print(f"     First line: {c['first']}")
        print(f"     Last line:  {c['last']}")
        print(f"     Why: {', '.join(reasons)}")
        print("     Write a NEW first line for the short. Run it through: python3 engine.py hooks \"...\"")
        print("     On-screen text for the first two seconds: three words, different from the spoken line.")
    print("\n  A Short must survive without the long video around it. Pick one, rewrite the first line, check the score.")
    _voice_line()
    return 0


# --------------------------------------------------------------------------
# plan


def build_plan(hours: float, ideas: list[str], best_day: str) -> dict:
    ideas = [i.strip() for i in ideas if i.strip()]
    anchor_idea = ideas[0] if ideas else "One idea you already have"
    cheap_idea = ideas[1] if len(ideas) > 1 else "A follow-up to last week's best comment"
    day = best_day or "Day 1"
    if hours < 3:
        anchor_h = round(max(1.0, hours * 0.65), 1)
        short_h = round(max(0.5, hours - anchor_h), 1)
        return {
            "rows": [
                (day, "Anchor video", anchor_idea, "One sentence the video proves.", "From scratch"),
                (f"{day} + 2 days", "Short from the anchor", "Cut from the anchor, not written separately", "Clip from the anchor", "The anchor recording"),
            ],
            "cost": round(anchor_h + short_h, 1), "short_week": True, "drop": "Drop the Short first. Keep the anchor.",
        }
    anchor_h = round(hours * 0.5, 1)
    cheap_h = round(hours * 0.2, 1)
    short_h = round((hours - anchor_h - cheap_h) / 3, 1)
    rows = [
        (day, "Anchor video", anchor_idea, "One sentence the anchor proves.", "From scratch. This gets the most time."),
        (f"{day} + 2 days", "Cheap follow-up", cheap_idea, "The short reply to last week's best comment.", "A clip, a reaction or a comment reply already exists"),
        (f"{day} + 1 day", "Short 1 from the anchor", "Cut from the anchor", "One self-contained moment.", "The anchor recording"),
        (f"{day} + 3 days", "Short 2 from the anchor", "Cut from the anchor", "A second self-contained moment.", "The anchor recording"),
        (f"{day} + 5 days", "Short 3 from the anchor", "Cut from the anchor", "A third self-contained moment.", "The anchor recording"),
    ]
    return {"rows": rows, "cost": round(anchor_h + cheap_h + short_h * 3, 1), "anchor_h": anchor_h,
            "cheap_h": cheap_h, "short_h": short_h, "short_week": False,
            "drop": "If the week goes wrong, drop the cheap follow-up first. Never drop the anchor."}


def cmd_plan(args: argparse.Namespace) -> int:
    if args.hours <= 0:
        return _fail("--hours must be a number above zero. Example: python3 engine.py plan --hours 6")
    ideas = [i.strip() for i in (args.ideas or "").split(";") if i.strip()]
    plan = build_plan(args.hours, ideas, args.best_day)
    _headline(f"A week sized to {args.hours:g} real hours")
    print(f"  {'Day':<16} {'Format':<26} {'Working title':<34} {'One sentence it promises':<38} What exists")
    print("  " + "-" * 136)
    for day, fmt, title, promise, exists in plan["rows"]:
        print(f"  {day:<16} {fmt:<26} {title[:33]:<34} {promise[:37]:<38} {exists}")
    print(f"\n  Cost: about {plan['cost']:g} hours of work. Three uploads on a seven day week, not seven.")
    if plan["short_week"]:
        print("  Under 3 hours: make the anchor and one Short only. Do not promise a full week.")
    else:
        print(f"  Time split: anchor {plan['anchor_h']:g}h, cheap follow-up {plan['cheap_h']:g}h, three Shorts {plan['short_h']:g}h each.")
    print(f"  If the week goes wrong: {plan['drop']}")
    print("  Best day: ask your own analytics for the day your viewers are on. Do not assume Tuesday.")
    print("\n  Then: python3 engine.py comment, shorts or hooks on the same files.")
    _voice_line()
    return 0


# --------------------------------------------------------------------------
# comment


QUESTION_WORDS = re.compile(r"^(why|how|what|when|where|which|who|should|can|could|do|does|did|is|are|will|would)\b", re.I)
CORRECTION = re.compile(r"\b(actually|wrong|not true|incorrect|correction|it's not|it is not|should be|mistake|you missed)\b", re.I)
BAIT = re.compile(r"\b(scam|idiot|stupid|shut up|loser|dumb|trash|garbage|bots?|nobody cares)\b", re.I)
PRAISE = re.compile(r"\b(love|great|thanks|thank you|awesome|nice|helpful|good|brilliant|useful|well done|solid)\b", re.I)

REPLY_RULES = [
    (r"\b(price|cost|charge|rand|r\d|how much|fee)\b", "Automation starts at R4,500 once off. Websites start at R2,500, or from R7,500 with automation. Comment SYSTEM and I will send the details."),
    (r"\b(website|site|web page|webpage)\b", "Websites start at R2,500. With automation, from R7,500 for bigger brands. A basic site with automation is free for a business with no site. Comment SYSTEM."),
    (r"\b(phone|call|whatsapp|email|contact)\b", "I work on WhatsApp and email only. No phone calls. Send a WhatsApp to wa.me/27624127688 and I will help."),
    (r"\b(seo|google|search|rank)\b", "SEO starts at R2,500 a month. Comment SYSTEM and I will send the details for your business."),
    (r"\b(reel|video|edit|faceless|film|record)\b", "I draw reels in code with free tools. Silent video, then you add music when you post. Comment SYSTEM for the details."),
    (r"\b(ai|automation|system|bot|booking|invoice)\b", "An automation system answers the first message, takes the booking details and sends one clear alert to you. Comment SYSTEM and I will send the details."),
]
REPLY_DEFAULT = "Good question. The answer depends on how your business gets enquiries now. Comment SYSTEM and I will send the details."


def classify_comment(text: str) -> str:
    t = text.strip()
    if "?" in t or QUESTION_WORDS.match(t):
        return "question"
    if CORRECTION.search(t):
        return "correction"
    if BAIT.search(t):
        return "bait"
    if PRAISE.search(t):
        return "praise"
    return "unclear"


def reply_for(kind: str, text: str) -> str:
    if kind == "question":
        low = text.lower()
        for pattern, reply in REPLY_RULES:
            if re.search(pattern, low):
                return reply
        return REPLY_DEFAULT
    if kind == "correction":
        return "You are right. Thank you for pointing that out. I will correct it."
    if kind == "praise":
        return "Thank you. That is the part I hoped would help. Tell me what business you run."
    if kind == "bait":
        return "(No reply. Skip it and move on.)"
    return "Thank you for watching. Tell me what business you run and I will point you to the right reel."


def triage_comments(comments: list[str]) -> dict:
    piles: dict[str, list[int]] = {"question": [], "correction": [], "praise": [], "bait": [], "unclear": []}
    for i, c in enumerate(comments):
        piles[classify_comment(c)].append(i)
    questions = piles["question"]
    pin = None
    if questions:
        # pin the question whose words repeat most across other comments
        best, best_score = questions[0], -1
        for qi in questions:
            words = {w for w in re.findall(r"[a-z]{4,}", comments[qi].lower())}
            score = 0
            for i, c in enumerate(comments):
                if i == qi:
                    continue
                other = {w for w in re.findall(r"[a-z]{4,}", c.lower())}
                score += len(words & other)
            if score > best_score:
                best, best_score = qi, score
        pin = best
    return {"piles": piles, "pin": pin}


def cmd_comment(args: argparse.Namespace) -> int:
    if not Path(args.comments).exists():
        return _fail(f"File not found: {args.comments}")
    raw = Path(args.comments).read_text(encoding="utf-8")
    blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
    comments = [re.sub(r"\s+", " ", b.replace("\n", " ")).strip() for b in blocks]
    if not comments:
        return _fail("No comments found in that file. One comment per line or block.")
    result = triage_comments(comments)
    piles = result["piles"]
    _headline(f"Comment triage: {len(comments)} comments")
    print(f"  Questions: {len(piles['question'])}   Corrections: {len(piles['correction'])}   "
          f"Praise: {len(piles['praise'])}   Bait: {len(piles['bait'])}   Unclear: {len(piles['unclear'])}")
    names = [("question", "QUESTIONS. Answer these. Note the repeats."),
             ("correction", "CORRECTIONS. If they are right, say so plainly."),
             ("praise", "PRAISE. Reply to a few, briefly, with one specific detail."),
             ("bait", "BAIT. Do not reply. No comeback."),
             ("unclear", "UNCLEAR. Read by hand.")]
    for key, label in names:
        idxs = piles[key]
        if not idxs:
            continue
        print(f"\n  {label}")
        for i in idxs:
            print(f"    [{i + 1}] {comments[i]}")
            print(f"         Draft reply ({len(reply_for(key, comments[i]).split())} words): {reply_for(key, comments[i])}")
    print("\n  PIN")
    if result["pin"] is not None:
        print(f"    Pin comment [{result['pin'] + 1}]: {comments[result['pin']]}")
        print("    Why: pin the question the most people also have, not the nicest one.")
    elif piles["correction"]:
        print(f"    No question to pin. Pin the correction at [{piles['correction'][0] + 1}] so others can see it.")
    elif piles["praise"]:
        print(f"    No question to pin. Heart the praise and skip the pin.")
    else:
        print("    No question to pin. Heart the useful replies and skip the pin.")
    print("\n  Replies must stay under 30 words. Check every draft against engine/voice.md.")
    _voice_line()
    return 0


# --------------------------------------------------------------------------
# seo


STOP = {"the", "a", "an", "of", "for", "to", "in", "on", "and", "or", "is", "are", "with", "your",
        "you", "my", "i", "this", "that", "it", "how", "what", "why", "at", "by", "from", "be"}


def seo_pack(title: str, topic: str, link: str | None, chapters: str | None) -> dict:
    clean = title.strip().rstrip(".")
    first_line = clean + "."
    second_line = f"{topic} for a small business in South Africa, in plain words."
    words = []
    for w in re.findall(r"[a-z0-9]+", f"{title} {topic}".lower()):
        if len(w) >= 3 and w not in STOP and w not in words:
            words.append(w)
    base = ["automation", "whatsapp automation", "website", "small business south africa", "heldstead systems"]
    tags = []
    for t in words + base:
        if t not in tags:
            tags.append(t)
    tags = tags[:15]
    topic_l = topic.lower()
    queries = [
        f"{topic_l} for small business south africa",
        clean.lower(),
        f"{topic_l} price south africa",
    ]
    return {"first_line": first_line, "second_line": second_line, "tags": tags,
            "queries": queries, "link": link, "chapters": chapters}


def cmd_seo(args: argparse.Namespace) -> int:
    topic = args.topic or "Automation"
    pack = seo_pack(args.title, topic, args.link, args.chapters)
    _headline("Description block (copy from here)")
    print(f"  {pack['first_line']}")
    print(f"  {pack['second_line']}")
    print()
    if pack["link"]:
        print(f"  {pack['link']}")
    else:
        print("  [add your link here: WhatsApp link or page]")
    print()
    if pack["chapters"]:
        print("  " + pack["chapters"].replace(";", "\n  "))
    else:
        print("  Chapters: not needed for a reel under one minute. Use engine.py chapters for a long video.")
    print()
    print("  What is covered, who it is for, what it assumes: one line each, in your own words.")
    print("\n  TAGS (honest: words from your title, topic and brand only, 15 maximum)")
    print("  " + ", ".join(pack["tags"]))
    print("\n  THE QUERY TEST: three searches this video should win")
    blob = (pack["first_line"] + " " + pack["second_line"]).lower()
    for q in pack["queries"]:
        key = [w for w in re.findall(r"[a-z0-9]+", q) if len(w) >= 3 and w not in STOP]
        missing = [w for w in key if w not in blob]
        mark = "ok" if not missing else "missing: " + ", ".join(missing[:3])
        print(f"    - {q}   [{mark}]")
    print("\n  If a query is missing, fix the title first, not the description. Tags barely matter.")
    _voice_line()
    return 0


# --------------------------------------------------------------------------
# audit


def cmd_audit(args: argparse.Namespace) -> int:
    texts = list(args.texts or [])
    if not texts:
        return _fail('Give a titles file or titles. Example: python3 engine.py audit titles.txt')
    if len(texts) == 1 and Path(texts[0]).exists():
        titles = _read_text_file(texts[0])
    else:
        titles = [t for t in texts if t.strip()]
    if not titles:
        return _fail("No titles found.")
    title_tool = _load_tool(TOOL_TITLE, "heldstead_title")
    swipe = _load_tool(TOOL_SWIPE, "heldstead_swipe")
    rows = [title_tool.check(t) for t in titles]
    formulas = [swipe.classify(t) for t in titles]

    _headline(f"Channel audit on {len(titles)} titles")
    for r, f in zip(rows, formulas):
        issue = "; ".join(m for _, m in r["issues"]) or "no title issue"
        print(f"  {r['score']:>3}/100  {f:<24} {r['title']}")
        print(f"           {issue}")

    # One fix: the most common issue across the set, or same-shape titles.
    issue_counts: dict[str, int] = {}
    for r in rows:
        for k, _ in r["issues"]:
            issue_counts[k] = issue_counts.get(k, 0) + 1
    shape_counts: dict[str, int] = {}
    for f in formulas:
        shape_counts[f] = shape_counts.get(f, 0) + 1
    top_shape, top_shape_n = max(shape_counts.items(), key=lambda x: x[1])
    top_issue, top_issue_n = (max(issue_counts.items(), key=lambda x: x[1]) if issue_counts else (None, 0))

    fix = None
    if top_shape_n >= 3 and top_shape_n > len(titles) / 2:
        fix = (f"{top_shape_n} of {len(titles)} titles use the same shape ({top_shape}). That is a format problem, not a title problem. "
               "Change the shape of the next three titles before you change any single title.")
    elif top_issue_n >= 2:
        hints = {
            "length": "Long titles: cut the tail so each title fits inside 60 characters. Put the subject in the first three words.",
            "mobile": "Titles cut off on a phone feed near 40 characters. Move the subject to the front.",
            "no-number": "Titles with no number, name or date: add one concrete detail to the titles that lack it.",
            "vague": "Titles with vague words: swap the adjective for a number, a name or a date.",
            "duplicate": "Thumbnail words repeat the title. Give the thumbnail different words, same promise.",
            "thumb-length": "Thumbnail text is over three words. Cut it to three words.",
            "shouting": "Too many all-caps words. Two is the ceiling.",
            "front-load": "The first three words are filler. Move the subject forward.",
        }
        fix = f"{top_issue_n} of {len(titles)} titles share one issue ({top_issue}). " + hints.get(top_issue, "Fix that issue on those titles first.")
    else:
        fix = ("No title problem stands out. The next fix is the first 15 seconds. "
               'Score your opening lines with: python3 engine.py hooks "your first line"')

    print("\n  ONE FIX")
    print(f"    {fix}")

    working: list[str] = []
    inside = sum(1 for r in rows if r["chars"] <= 60)
    if inside:
        working.append(f"{inside} of {len(titles)} titles fit inside the 60 character desktop cut.")
    numbers = [r["title"] for r in rows if any(k == "no-number" for k, _ in r["issues"]) is False]
    if numbers:
        working.append(f"{len(numbers)} title(s) already carry a number, date or name: \"{numbers[0]}\".")
    questions = [t for t in titles if t.strip().endswith("?")]
    if questions:
        working.append(f"{len(questions)} title asks an open question: \"{questions[0]}\".")
    if len(shape_counts) > 1:
        working.append(f"The titles use {len(shape_counts)} different formulas, so the set is not one note.")
    if len(working) < 3:
        working.append(f"You have {len(titles)} titles to compare as a set. That is enough to see a pattern.")
    if len(working) < 3:
        working.append("The titles are short enough to read in one go on a channel page.")
    print("\n  THREE THINGS WORKING")
    for w in working[:3]:
        print(f"    - {w}")

    print("\n  WHAT NOT TO DO YET")
    print("    - Do not rewrite every title at once. Fix the one above this week and check the next upload.")
    print("    - Do not buy tags or a redesign as the fix. Packaging and the first 15 seconds come first.")
    print("\n  Nothing here publishes. You upload.")
    _voice_line()
    return 0


# --------------------------------------------------------------------------
# parser


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="engine.py",
        description="Heldstead YouTube skills. Free, offline, plain Python 3. Wraps the MIT tools in vendor/youtube-agent-skill/.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("hooks", help="score hooks against the 21 formulas (yt-script)")
    sp.add_argument("texts", nargs="*", help="one or more hook lines")
    sp.add_argument("--file", help="a text file with one hook per line")
    sp.add_argument("--formulas", action="store_true", help="list the 21 formulas with Heldstead examples")
    sp.add_argument("--json", action="store_true", help="pass --json to hookscore.py")
    sp.set_defaults(func=cmd_hooks)

    sp = sub.add_parser("title", help="lint a title, or a file of titles (yt-package)")
    sp.add_argument("texts", nargs="*", help="a title, or a file with one title per line")
    sp.add_argument("--thumb", help="thumbnail text, to check the pairing")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_title)

    sp = sub.add_parser("package", help="lint a title and thumbnail as one pairing (yt-package)")
    sp.add_argument("title")
    sp.add_argument("--thumb", required=True, help="the words on the thumbnail (three maximum)")
    sp.set_defaults(func=cmd_package)

    sp = sub.add_parser("edit", help="edit decision list from a transcript (yt-edit)")
    sp.add_argument("transcript", help=".srt, .vtt or whisper .json")
    sp.add_argument("--floor", type=float, help="dead air floor in seconds (default 0.45)")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_edit)

    sp = sub.add_parser("chapters", help="validated chapters from a transcript (yt-chapters)")
    sp.add_argument("transcript", help=".srt, .vtt or whisper .json")
    sp.add_argument("--target", type=int, help="how many chapters to aim for (default 7)")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_chapters)

    sp = sub.add_parser("retention", help="read a YouTube retention CSV (yt-retention)")
    sp.add_argument("csv", help="retention CSV exported from YouTube Studio")
    sp.add_argument("--duration", type=float, help="video length in seconds, if the CSV axis is percent")
    sp.add_argument("--transcript", help="transcript to name what was said at each cliff")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_retention)

    sp = sub.add_parser("viral", help="rank collected videos by own-channel multiple (yt-viral)")
    sp.add_argument("json_file", help="collected.json, at least 4 videos per channel")
    sp.add_argument("--min", type=float, help="minimum multiple to show (default 1.5)")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_viral)

    sp = sub.add_parser("shorts", help="find 20 to 55 second moments in a transcript (yt-shorts)")
    sp.add_argument("transcript", help=".srt, .vtt or whisper .json")
    sp.add_argument("--top", type=int, default=5, help="how many candidates to show (default 5)")
    sp.set_defaults(func=cmd_shorts)

    sp = sub.add_parser("plan", help="a week sized to real hours (yt-plan)")
    sp.add_argument("--hours", type=float, required=True, help="hours you really have this week")
    sp.add_argument("--ideas", default="", help='ideas separated by semicolons: "anchor idea;cheap idea"')
    sp.add_argument("--best-day", default="", help="your best upload day from your own analytics")
    sp.set_defaults(func=cmd_plan)

    sp = sub.add_parser("comment", help="triage comments into 4 piles and draft short replies (yt-comment)")
    sp.add_argument("comments", help="a text file, one comment per line or block")
    sp.set_defaults(func=cmd_comment)

    sp = sub.add_parser("seo", help="description, honest tags and 3 queries (yt-seo)")
    sp.add_argument("title")
    sp.add_argument("--topic", default="", help="the reel topic, for example Automation basics")
    sp.add_argument("--link", default=None, help="the link to put above the fold")
    sp.add_argument("--chapters", default=None, help="chapter lines, separated by semicolons")
    sp.set_defaults(func=cmd_seo)

    sp = sub.add_parser("audit", help="audit a channel's titles and end with ONE fix (yt-audit)")
    sp.add_argument("texts", nargs="*", help="a titles file or several titles")
    sp.set_defaults(func=cmd_audit)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
