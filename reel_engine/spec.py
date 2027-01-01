"""Reel spec: loading, validation and timing."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .draw import FPS

MIN_TOTAL = 20.0
MAX_TOTAL = 35.0
TARGET_LOW = 20.6
TARGET_HIGH = 34.4

EMAIL = "heldstead08@gmail.com"
WHATSAPP = "wa.me/27624127688"
SHOP = "heldsteadsystems.gumroad.com"
CTA = "Comment SYSTEM"
TAGLINE = "More enquiries answered. More jobs booked."
WORDMARK = "Heldstead Systems"

DEFAULT_END = {
    "headline": "Your next customer should not wait.",
    "sub": "Automation systems and websites for businesses.",
    "cta": CTA,
    "tagline": TAGLINE,
}

# Default seconds per scene type. Explicit "duration" in the reel file wins.
DEFAULT_DURATIONS = {
    "hook": 3.6,
    "text": 4.4,
    "bullets": 5.0,
    "counter": 3.8,
    "bars": 4.8,
    "flow": 5.0,
    "prices": 5.0,
    "end": 4.6,
}

SCENE_TYPES = ("text", "bullets", "counter", "bars", "flow", "prices")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ICONS = ("chat", "calendar", "doc", "invoice", "bell", "globe", "search", "check", "clock", "mail", "rand", "person")


class ReelError(ValueError):
    """Raised when a reel file is not valid."""


def load_reel(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        raise ReelError(f"Reel file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReelError(f"{path}: not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ReelError(f"{path}: the top level must be a JSON object")
    return data


def _require(cond: bool, errors: list[str], message: str) -> None:
    if not cond:
        errors.append(message)


def _non_empty_str(value, errors: list[str], where: str) -> None:
    _require(isinstance(value, str) and value.strip() != "", errors, f"{where} must be a non-empty string")


def validate_reel(reel: dict) -> list[str]:
    """Return a list of problems. An empty list means the reel is valid."""
    errors: list[str] = []
    if not isinstance(reel, dict):
        return ["Reel must be a JSON object"]

    slug = reel.get("slug", "")
    _require(isinstance(slug, str) and bool(SLUG_RE.match(slug)), errors, "slug must use lowercase letters, numbers and single hyphens")

    hook = reel.get("hook")
    if isinstance(hook, str):
        hook = {"text": hook}
    _require(isinstance(hook, dict), errors, "hook is required and must be an object with a text field")
    if isinstance(hook, dict):
        _non_empty_str(hook.get("text"), errors, "hook.text")
        if "kicker" in hook:
            _non_empty_str(hook["kicker"], errors, "hook.kicker")
        _require(not (isinstance(hook.get("duration"), (int, float)) and hook.get("duration", 1) < 1.2), errors, "hook.duration must be at least 1.2 seconds")

    scenes = reel.get("scenes")
    if not isinstance(scenes, list):
        errors.append("scenes is required and must be a list")
        scenes = []
    _require(3 <= len(scenes) <= 6, errors, f"scenes must hold 3 to 6 items (found {len(scenes)})")

    for i, scene in enumerate(scenes, start=1):
        where = f"scene {i}"
        if not isinstance(scene, dict):
            errors.append(f"{where} must be an object")
            continue
        stype = scene.get("type", "text")
        _require(stype in SCENE_TYPES, errors, f"{where}: type must be one of {', '.join(SCENE_TYPES)}")
        dur = scene.get("duration")
        _require(dur is None or (isinstance(dur, (int, float)) and dur >= 1.5), errors, f"{where}: duration must be at least 1.5 seconds")
        if stype == "text":
            _non_empty_str(scene.get("title"), errors, f"{where}.title")
            _require("body" in scene, errors, f"{where}.body is required for a text scene")
        elif stype == "bullets":
            _non_empty_str(scene.get("title"), errors, f"{where}.title")
            items = scene.get("items")
            _require(isinstance(items, list) and 2 <= len(items) <= 5, errors, f"{where}.items must hold 2 to 5 strings")
            if isinstance(items, list):
                for j, item in enumerate(items, start=1):
                    _non_empty_str(item, errors, f"{where}.items[{j}]")
        elif stype == "counter":
            _non_empty_str(scene.get("title"), errors, f"{where}.title")
            _non_empty_str(scene.get("label"), errors, f"{where}.label")
            _require(isinstance(scene.get("to"), (int, float)), errors, f"{where}.to must be a number")
            _require(isinstance(scene.get("from", 0), (int, float)), errors, f"{where}.from must be a number")
        elif stype == "bars":
            _non_empty_str(scene.get("title"), errors, f"{where}.title")
            bars = scene.get("bars")
            _require(isinstance(bars, list) and 2 <= len(bars) <= 5, errors, f"{where}.bars must hold 2 to 5 items")
            if isinstance(bars, list):
                for j, bar in enumerate(bars, start=1):
                    ok = isinstance(bar, dict) and isinstance(bar.get("label"), str) and isinstance(bar.get("value"), (int, float))
                    _require(ok, errors, f"{where}.bars[{j}] needs a label and a number value")
        elif stype == "flow":
            steps = scene.get("steps")
            _require(isinstance(steps, list) and 2 <= len(steps) <= 4, errors, f"{where}.steps must hold 2 to 4 items")
            if isinstance(steps, list):
                for j, step in enumerate(steps, start=1):
                    if isinstance(step, str):
                        continue
                    ok = isinstance(step, dict) and isinstance(step.get("label"), str) and step.get("label", "").strip() != ""
                    _require(ok, errors, f"{where}.steps[{j}] must be a string or an object with a label")
                    if isinstance(step, dict) and "icon" in step:
                        _require(step["icon"] in ICONS, errors, f"{where}.steps[{j}].icon must be one of {', '.join(ICONS)}")
        elif stype == "prices":
            items = scene.get("items")
            _require(isinstance(items, list) and 1 <= len(items) <= 4, errors, f"{where}.items must hold 1 to 4 price cards")
            if isinstance(items, list):
                for j, item in enumerate(items, start=1):
                    ok = isinstance(item, dict) and isinstance(item.get("name"), str) and isinstance(item.get("price"), str)
                    _require(ok, errors, f"{where}.items[{j}] needs name and price strings")

    end = reel.get("end", {})
    if end is not None:
        _require(isinstance(end, dict), errors, "end must be an object")
        if isinstance(end, dict):
            for key in ("headline", "sub", "cta", "tagline"):
                if key in end:
                    _non_empty_str(end[key], errors, f"end.{key}")

    theme = reel.get("theme")
    if theme is not None:
        _require(isinstance(theme, dict), errors, "theme must be an object of colour hex strings")
        if isinstance(theme, dict):
            for key, value in theme.items():
                try:
                    if not isinstance(value, str):
                        raise ValueError
                    from .draw import hex_to_rgb

                    hex_to_rgb(value)
                except Exception:
                    errors.append(f"theme.{key} must be a hex colour like #F0A500")
    return errors


def _explicit_duration(item: dict, kind: str) -> float:
    d = item.get("duration")
    if isinstance(d, (int, float)):
        return float(d)
    stype = "text" if kind == "scene" and "type" not in item else (item.get("type", "text") if kind == "scene" else kind)
    return float(DEFAULT_DURATIONS[stype])


def build_timeline(reel: dict) -> tuple[list[dict], float]:
    """Turn a validated reel into timed items.

    Each item: {kind, type, spec, start, duration}.
    If the total falls outside 20 to 35 seconds, all durations are scaled
    so the reel fits, unless every scene duration was set by hand.
    """
    errors = validate_reel(reel)
    if errors:
        raise ReelError("Invalid reel:\n  - " + "\n  - ".join(errors))

    hook = reel["hook"]
    if isinstance(hook, str):
        hook = {"text": hook}
    end = dict(DEFAULT_END)
    end.update(reel.get("end") or {})

    raw: list[dict] = []
    raw.append({"kind": "hook", "type": "hook", "spec": hook, "duration": _explicit_duration(hook, "hook")})
    for scene in reel["scenes"]:
        stype = scene.get("type", "text")
        raw.append({"kind": "scene", "type": stype, "spec": scene, "duration": _explicit_duration(scene, "scene")})
    raw.append({"kind": "end", "type": "end", "spec": end, "duration": _explicit_duration(end, "end")})

    total = sum(item["duration"] for item in raw)
    manual = all("duration" in item["spec"] for item in raw)
    if not manual:
        if total < MIN_TOTAL:
            factor = TARGET_LOW / total
            for item in raw:
                item["duration"] *= factor
        elif total > MAX_TOTAL:
            factor = TARGET_HIGH / total
            for item in raw:
                item["duration"] *= factor
        total = sum(item["duration"] for item in raw)

    if total < MIN_TOTAL - 0.01 or total > MAX_TOTAL + 0.01:
        raise ReelError(
            f"Total length is {total:.1f}s. Reels must be {MIN_TOTAL:.0f} to {MAX_TOTAL:.0f} seconds. "
            "Remove a manual duration or add or remove a scene."
        )

    cursor = 0.0
    items: list[dict] = []
    for item in raw:
        items.append({**item, "start": cursor})
        cursor += item["duration"]
    return items, cursor


def frame_count(total: float, fps: int = FPS) -> int:
    return max(1, int(round(total * fps)))


def reel_title(reel: dict) -> str:
    return reel.get("title") or reel.get("hook", {}).get("text", reel.get("slug", "reel"))


def reel_topic(reel: dict) -> str:
    return reel.get("topic", "General")
