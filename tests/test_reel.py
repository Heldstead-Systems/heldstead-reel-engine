#!/usr/bin/env python3
"""Tests for the Heldstead Reel Engine.

Run all tests with one command from the repo root:

    python -m unittest discover -s tests -v

or

    python render.py test
"""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from reel_engine.bank import SAMPLE_SLUGS, load_bank  # noqa: E402
from reel_engine.renderer import ReelRenderer, render_video  # noqa: E402
from reel_engine.spec import MAX_TOTAL, MIN_TOTAL, ReelError, build_timeline, frame_count, validate_reel  # noqa: E402

EM_DASHES = ("\u2014", "\u2013")
HYPE_WORDS = (
    "game changer", "game-changer", "revolutionary", "unlock", "skyrocket", "10x",
    "crush it", "guaranteed", "get rich", "insane", "secret hack", "explode your",
)
LOCAL_LINE = "Hi [business], I live here locally. I saw your work online. Could you handle 3 to 5 more jobs a month?"


def walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from walk_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk_strings(v)


def headings(reel: dict) -> list[str]:
    hook = reel["hook"] if isinstance(reel["hook"], dict) else {"text": reel["hook"]}
    out = [hook["text"]]
    for scene in reel["scenes"]:
        for key in ("title",):
            if key in scene:
                out.append(scene[key])
    out.append((reel.get("end") or {}).get("headline", ""))
    return out


def probe(path: Path) -> dict:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height:format=duration", "-of", "json", str(path)]
    )
    return json.loads(out)


class TestScriptBank(unittest.TestCase):
    def setUp(self):
        self.bank = load_bank()

    def test_bank_has_at_least_30_scripts(self):
        self.assertGreaterEqual(len(self.bank), 30)

    def test_slugs_are_unique_and_valid(self):
        slugs = [s["slug"] for s in self.bank]
        self.assertEqual(len(slugs), len(set(slugs)), "Duplicate slugs in script bank")

    def test_every_script_is_valid_and_20_to_35_seconds(self):
        for script in self.bank:
            with self.subTest(slug=script["slug"]):
                self.assertEqual(validate_reel(script), [])
                _, total = build_timeline(script)
                self.assertGreaterEqual(total, MIN_TOTAL)
                self.assertLessEqual(total, MAX_TOTAL)
                self.assertTrue(3 <= len(script["scenes"]) <= 6)

    def test_style_rules(self):
        for script in self.bank:
            slug = script["slug"]
            for text in walk_strings(script):
                for dash in EM_DASHES:
                    self.assertNotIn(dash, text, f"{slug}: em or en dash found")
                low = text.lower()
                for word in HYPE_WORDS:
                    self.assertNotIn(word, low, f"{slug}: hype word '{word}' found")
            for heading in headings(script):
                self.assertNotIn("!", heading, f"{slug}: exclamation mark in heading: {heading}")

    def test_required_angles_are_covered(self):
        topics = {s.get("topic", "") for s in self.bank}
        for needed in ("Automation basics", "Local service businesses", "Demo first", "Price objections", "Offers and prices"):
            self.assertIn(needed, topics)

    def test_local_outreach_line_is_exact(self):
        found = [s for s in self.bank if any(LOCAL_LINE in t for t in walk_strings(s))]
        self.assertTrue(found, "The local outreach line must appear word for word")

    def test_prices_are_present(self):
        blob = " ".join(t for s in self.bank for t in walk_strings(s))
        for price in ("R4,500", "R7,500", "R2,500", "R2,500 a month", "Free"):
            self.assertIn(price, blob, f"Missing price: {price}")

    def test_required_contact_and_value_line(self):
        from reel_engine.spec import CTA, EMAIL, SHOP, TAGLINE, WHATSAPP, WORDMARK

        self.assertEqual(EMAIL, "heldstead08@gmail.com")
        self.assertEqual(WHATSAPP, "wa.me/27624127688")
        self.assertEqual(SHOP, "heldsteadsystems.gumroad.com")
        self.assertEqual(CTA, "Comment SYSTEM")
        self.assertEqual(WORDMARK, "Heldstead Systems")
        self.assertEqual(TAGLINE, "More enquiries answered. More jobs booked.")

    def test_no_old_phone_number_in_the_bank(self):
        for script in self.bank:
            blob = " ".join(walk_strings(script))
            self.assertNotIn("+27", blob, f"{script['slug']}: old phone number found")
            self.assertNotIn("3234", blob, f"{script['slug']}: old phone number found")

    def test_script_bank_markdown_is_in_sync(self):
        from reel_engine.bank import BANK_MD_PATH, bank_markdown

        self.assertTrue(BANK_MD_PATH.exists(), "scripts/script_bank.md is missing. Run: python render.py bank-md")
        self.assertEqual(BANK_MD_PATH.read_text(encoding="utf-8"), bank_markdown(self.bank))


class TestValidation(unittest.TestCase):
    def base(self):
        return {
            "slug": "test-reel",
            "hook": {"text": "A short hook for the test."},
            "scenes": [
                {"type": "text", "title": "One", "body": "First body."},
                {"type": "text", "title": "Two", "body": "Second body."},
                {"type": "text", "title": "Three", "body": "Third body."},
            ],
        }

    def test_valid_minimal_reel(self):
        self.assertEqual(validate_reel(self.base()), [])

    def test_rejects_too_few_scenes(self):
        reel = self.base()
        reel["scenes"] = reel["scenes"][:2]
        self.assertTrue(validate_reel(reel))

    def test_rejects_too_many_scenes(self):
        reel = self.base()
        extra = [{"type": "text", "title": f"Extra {i}", "body": "More body."} for i in range(4)]
        reel["scenes"] = reel["scenes"] + extra  # 7 scenes, the limit is 6
        self.assertTrue(validate_reel(reel))

    def test_rejects_bad_slug(self):
        reel = self.base()
        reel["slug"] = "Bad Slug"
        self.assertTrue(validate_reel(reel))

    def test_rejects_manual_short_length(self):
        reel = self.base()
        reel["hook"]["duration"] = 2.0
        for scene in reel["scenes"]:
            scene["duration"] = 2.0
        reel["end"] = {"duration": 2.0, "headline": "Bye"}
        with self.assertRaises(ReelError):
            build_timeline(reel)

    def test_auto_length_fits_range(self):
        reel = self.base()
        reel["scenes"] = reel["scenes"] + [
            {"type": "bullets", "title": "More", "items": ["One item", "Two items"]},
            {"type": "flow", "title": "Flow", "steps": ["First", "Second", "Third"]},
            {"type": "counter", "title": "Count", "to": 10, "label": "Things"},
        ]
        _, total = build_timeline(reel)
        self.assertGreaterEqual(total, MIN_TOTAL)
        self.assertLessEqual(total, MAX_TOTAL)


class TestRender(unittest.TestCase):
    def test_render_test_reel_in_one_pass(self):
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe not installed")
        reel = {
            "slug": "render-test",
            "hook": {"text": "This reel is drawn in code."},
            "scenes": [
                {"type": "text", "title": "No camera", "body": "Every pixel comes from a script."},
                {"type": "flow", "title": "How it runs", "steps": [
                    {"icon": "doc", "label": "Write the script"},
                    {"icon": "check", "label": "Draw the frames"},
                    {"icon": "bell", "label": "Encode with ffmpeg"},
                ]},
                {"type": "counter", "title": "Frames per second", "from": 0, "to": 30, "label": "Smooth enough for a silent reel."},
            ],
        }
        expected = build_timeline(reel)[1]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "render-test.mp4"
            # Low fps keeps the test fast. It still runs the full 1080x1920 H.264 pipeline.
            render_video(reel, out, fps=10, preset="ultrafast", crf=28)
            self.assertTrue(out.exists())
            self.assertGreater(out.stat().st_size, 10_000)
            info = probe(out)
        streams = info["streams"]
        video = [s for s in streams if s["codec_type"] == "video"]
        audio = [s for s in streams if s["codec_type"] == "audio"]
        self.assertEqual(len(video), 1)
        self.assertEqual(audio, [], "Reel must be silent (no audio stream)")
        self.assertEqual(video[0]["codec_name"], "h264")
        self.assertEqual((video[0]["width"], video[0]["height"]), (1080, 1920))
        duration = float(info["format"]["duration"])
        self.assertGreaterEqual(duration, MIN_TOTAL - 0.3)
        self.assertLessEqual(duration, MAX_TOTAL + 0.3)
        self.assertAlmostEqual(duration, expected, delta=0.4)
        self.assertEqual(frame_count(expected, 30), int(round(expected * 30)))


class TestSamples(unittest.TestCase):
    def test_three_sample_reels_are_present_and_valid(self):
        if not shutil.which("ffprobe"):
            self.skipTest("ffprobe not installed")
        self.assertGreaterEqual(len(SAMPLE_SLUGS), 3)
        for slug in SAMPLE_SLUGS[:3]:
            path = BASE_DIR / "samples" / f"{slug}.mp4"
            with self.subTest(slug=slug):
                self.assertTrue(path.exists(), f"Missing sample reel: {path}. Run: python render.py samples")
                info = probe(path)
                video = [s for s in info["streams"] if s["codec_type"] == "video"]
                audio = [s for s in info["streams"] if s["codec_type"] == "audio"]
                self.assertEqual(len(video), 1)
                self.assertEqual(audio, [])
                self.assertEqual(video[0]["codec_name"], "h264")
                self.assertEqual((video[0]["width"], video[0]["height"]), (1080, 1920))
                duration = float(info["format"]["duration"])
                self.assertGreaterEqual(duration, MIN_TOTAL - 0.1)
                self.assertLessEqual(duration, MAX_TOTAL + 0.1)


class TestBranding(unittest.TestCase):
    def test_brand_palette_is_the_default(self):
        from reel_engine.draw import DEFAULT_THEME

        self.assertEqual(DEFAULT_THEME["bg_top"], "#0E1F33")
        self.assertEqual(DEFAULT_THEME["text"], "#F5F1E8")
        self.assertEqual(DEFAULT_THEME["body"], "#F5F1E8")
        self.assertEqual(DEFAULT_THEME["accent"], "#F0A500")
        self.assertEqual(DEFAULT_THEME["secondary"], "#B57A00")
        self.assertEqual(DEFAULT_THEME["muted"], "#5C6F84")

    def test_mark_files_exist(self):
        self.assertTrue((BASE_DIR / "brand" / "heldstead-mark.png").exists())
        svg = (BASE_DIR / "brand" / "heldstead-mark.svg").read_text(encoding="utf-8")
        for colour in ("#0E1F33", "#F5F1E8", "#F0A500"):
            self.assertIn(colour, svg)

    def test_end_card_defaults_carry_email_whatsapp_shop_and_cta(self):
        from reel_engine.spec import CTA, EMAIL, SHOP, WHATSAPP

        reel = {
            "slug": "end-card-test",
            "hook": {"text": "A short hook."},
            "scenes": [
                {"type": "text", "title": "One", "body": "First body."},
                {"type": "text", "title": "Two", "body": "Second body."},
                {"type": "text", "title": "Three", "body": "Third body."},
            ],
        }
        items, _ = build_timeline(reel)
        end = [i for i in items if i["type"] == "end"][0]["spec"]
        self.assertEqual(end["cta"], CTA)
        renderer = ReelRenderer(reel)
        self.assertEqual(renderer.email, EMAIL)
        self.assertEqual(renderer.whatsapp, WHATSAPP)
        self.assertEqual(renderer.shop, SHOP)
        self.assertIn(EMAIL, renderer.contact_line)
        self.assertIn(WHATSAPP, renderer.contact_line)
        self.assertNotIn("+27", renderer.contact_line)
        self.assertEqual(end["headline"], "Your next customer should not wait.")

    def test_mark_is_drawn_in_the_top_left_corner_of_a_scene(self):
        reel = {
            "slug": "mark-test",
            "hook": {"text": "A short hook."},
            "scenes": [
                {"type": "text", "title": "One", "body": "First body."},
                {"type": "text", "title": "Two", "body": "Second body."},
                {"type": "text", "title": "Three", "body": "Third body."},
            ],
        }
        img = ReelRenderer(reel).frame(1.5)
        # The off-white left bar of the mark sits at about x=100 to 105, y=133 to 163.
        crop = img.crop((98, 132, 107, 164))
        bright = [p for p in crop.getdata() if p[0] > 235 and p[1] > 230 and p[2] > 220]
        self.assertTrue(bright, "The Heldstead mark is not drawn in the top left corner")

    def test_renderer_uses_brand_colours_in_a_frame(self):
        from reel_engine.draw import hex_to_rgb

        reel = {
            "slug": "palette-test",
            "hook": {"text": "A short hook."},
            "scenes": [
                {"type": "text", "title": "One", "body": "First body."},
                {"type": "text", "title": "Two", "body": "Second body."},
                {"type": "text", "title": "Three", "body": "Third body."},
            ],
        }
        img = ReelRenderer(reel).frame(1.5)
        colours = set(img.getdata())
        # Amber #F0A500 is used for highlights; the old accent #FFB021 is gone.
        self.assertIn(hex_to_rgb("#F0A500"), colours)
        self.assertNotIn(hex_to_rgb("#FFB021"), colours)
        # Dark Amber #B57A00 is used for secondary lines (the rule above the kicker).
        # The rule fades in on the scene layer, so check for a close blend.
        self.assertTrue(
            any(abs(r - 181) < 22 and abs(g - 122) < 22 and b < 30 for r, g, b in colours),
            "Dark Amber secondary line not found in the frame",
        )
        # Off-white #F5F1E8 is the text colour.
        self.assertIn(hex_to_rgb("#F5F1E8"), colours)
        # The background near the top is Ink Navy #0E1F33 (with the soft glow on top).
        r, g, b = img.getpixel((20, 20))[:3]
        navy = hex_to_rgb("#0E1F33")
        self.assertLess(abs(r - navy[0]), 16)
        self.assertLess(abs(g - navy[1]), 16)
        self.assertLess(abs(b - navy[2]), 16)


class TestTracker(unittest.TestCase):
    def test_rank_ignores_examples_and_orders_by_metric(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "winners.csv"
            rows = [
                ["date", "slug", "hook", "topic", "views", "saves", "enquiries", "example", "notes"],
                ["2026-12-01", "example-one", "Example hook", "Topic A", "99999", "999", "99", "yes", "example"],
                ["2026-12-02", "real-a", "Hook A", "Topic A", "500", "20", "1", "no", ""],
                ["2026-12-03", "real-b", "Hook B", "Topic B", "900", "5", "4", "no", ""],
                ["2026-12-04", "real-c", "Hook A", "Topic B", "300", "40", "0", "no", ""],
            ]
            with csv_path.open("w", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerows(rows)
            out = subprocess.check_output([sys.executable, str(BASE_DIR / "tracker.py"), "rank", "--file", str(csv_path)], text=True)
        self.assertIn("Real reels: 3. Example rows skipped: 1.", out)
        self.assertNotIn("example-one", out)
        by_views = out.split("BY VIEWS")[1].split("BY SAVES")[0]
        self.assertLess(by_views.index("real-b"), by_views.index("real-a"))
        self.assertLess(by_views.index("real-a"), by_views.index("real-c"))
        top_topics = out.split("TOP TOPICS")[1]
        self.assertLess(top_topics.index("Topic B"), top_topics.index("Topic A"))

    def test_shipped_tracker_has_only_example_rows(self):
        path = BASE_DIR / "tracker" / "winners.csv"
        with path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(rows), 3)
        self.assertTrue(all(r["example"].strip().lower() == "yes" for r in rows))
        self.assertTrue(all(r["slug"].startswith("example-") for r in rows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
