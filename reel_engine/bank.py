"""Script bank loading and markdown export."""

from __future__ import annotations

import json
from pathlib import Path

from .spec import build_timeline

BASE_DIR = Path(__file__).resolve().parent.parent
BANK_PATH = BASE_DIR / "scripts" / "script_bank.json"
BANK_MD_PATH = BASE_DIR / "scripts" / "script_bank.md"

# The three finished sample reels that ship with the repo.
SAMPLE_SLUGS = [
    "what-an-automation-system-does",
    "local-service-three-jobs-line",
    "four-offers-and-prices",
]


def load_bank(path: str | Path = BANK_PATH) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("script_bank.json must hold a list of reel scripts")
    return data


def get_script(slug: str, bank: list[dict] | None = None) -> dict:
    bank = bank if bank is not None else load_bank()
    for script in bank:
        if script.get("slug") == slug:
            return script
    known = ", ".join(s.get("slug", "?") for s in bank)
    raise KeyError(f"No script named '{slug}'. Available: {known}")


def _scene_md(i: int, scene: dict) -> list[str]:
    stype = scene.get("type", "text")
    if stype == "text":
        return [f"{i}. **Text: {scene['title']}**", f"   {scene.get('body', '')}"]
    if stype == "bullets":
        out = [f"{i}. **Bullets: {scene['title']}**"]
        out += [f"   - {item}" for item in scene["items"]]
        return out
    if stype == "counter":
        pre, suf = scene.get("prefix", ""), scene.get("suffix", "")
        return [
            f"{i}. **Counter: {scene['title']}**",
            f"   Number: {pre}{scene.get('from', 0)} to {pre}{scene['to']}{suf}. Label: {scene['label']}",
        ]
    if stype == "bars":
        out = [f"{i}. **Bars: {scene['title']}**"]
        pre, suf = scene.get("value_prefix", ""), scene.get("value_suffix", "")
        out += [f"   - {bar['label']}: {pre}{bar['value']}{suf}" for bar in scene["bars"]]
        if scene.get("caption"):
            out.append(f"   Caption: {scene['caption']}")
        return out
    if stype == "flow":
        out = [f"{i}. **Flow: {scene.get('title', '')}**"]
        for step in scene["steps"]:
            if isinstance(step, str):
                out.append(f"   - {step}")
            else:
                icon = f" [{step['icon']}]" if step.get("icon") else ""
                out.append(f"   - {step['label']}{icon}")
        return out
    if stype == "prices":
        out = [f"{i}. **Prices: {scene['title']}**"]
        for item in scene["items"]:
            note = f" ({item['note']})" if item.get("note") else ""
            tag = f" [{item['tag']}]" if item.get("tag") else ""
            out.append(f"   - {item['name']}: {item['price']}{note}{tag}")
        if scene.get("caption"):
            out.append(f"   Caption: {scene['caption']}")
        return out
    return [f"{i}. {stype}"]


def bank_markdown(bank: list[dict]) -> str:
    lines: list[str] = [
        "# Heldstead Systems reel script bank",
        "",
        "Ready to render scripts for the Heldstead Reel Engine. Every script here is also in",
        "`scripts/script_bank.json`, so you can render any of them by slug.",
        "",
        "Rules for every script in this bank:",
        "",
        "- No hype words, no em dashes, no exclamation marks in headings.",
        "- No invented client results, no fake reviews, no income promises.",
        "- Prices: automation from R4,500 once off. Websites with automation from R7,500 for bigger brands.",
        "  Free basic site with automation for a business with no site. Standalone websites from R2,500.",
        "  SEO from R2,500 a month. Digital marketing and small digital products are extra offers.",
        "",
        f"Total scripts: {len(bank)}",
        "",
        "---",
        "",
    ]
    for n, script in enumerate(bank, start=1):
        try:
            _, total = build_timeline(script)
            length = f"{total:.1f} seconds"
        except Exception:  # pragma: no cover - validated in tests
            length = "check the JSON"
        hook = script["hook"] if isinstance(script["hook"], dict) else {"text": script["hook"]}
        end = dict({"headline": "", "sub": "", "cta": "", "tagline": ""})
        end.update(script.get("end") or {})
        lines += [
            f"## {n}. {script.get('title', script['slug'])}",
            "",
            f"- Slug: `{script['slug']}`",
            f"- Topic: {script.get('topic', 'General')}",
            f"- Length: about {length} ({len(script['scenes'])} scenes plus hook and end card)",
            f"- Render: `python render.py bank {script['slug']}`",
            "",
            f"**Hook:** {hook['text']}",
            "",
        ]
        for i, scene in enumerate(script["scenes"], start=1):
            lines += _scene_md(i, scene)
            lines.append("")
        lines += [
            f"**End card:** {end.get('headline', '')}" + (f" {end['sub']}" if end.get("sub") else ""),
            "",
            "---",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"


def write_bank_markdown(path: str | Path = BANK_MD_PATH, bank: list[dict] | None = None) -> Path:
    path = Path(path)
    bank = bank if bank is not None else load_bank()
    path.write_text(bank_markdown(bank), encoding="utf-8")
    return path
