#!/usr/bin/env python3
"""Tests for the free YouTube skills, engine.py, hooks.json and voice.md.

Run all tests from the repo root:

    python -m unittest discover -s tests -v

No API keys and no network are used anywhere in these tests.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VENDOR_DIR = BASE_DIR / "vendor" / "youtube-agent-skill"
VENDOR_SKILLS = VENDOR_DIR / "skills"
EXAMPLES = BASE_DIR / "engine" / "examples"
ENGINE = BASE_DIR / "engine.py"

DASHES = ("\u2014", "\u2013")
SKILLS = ("yt-script", "yt-package", "yt-edit", "yt-chapters", "yt-comment", "yt-plan",
          "yt-viral", "yt-retention", "yt-shorts", "yt-seo", "yt-audit")
TOOLS = {
    "yt-script": "hookscore.py",
    "yt-package": "title.py",
    "yt-edit": "deadair.py",
    "yt-chapters": "chapters.py",
    "yt-retention": "retention.py",
    "yt-viral": "swipe.py",
}
COMMANDS = ("hooks", "title", "package", "edit", "chapters", "retention", "viral", "plan",
            "shorts", "comment", "seo", "audit")


def run(args: list[str], cwd: Path = BASE_DIR) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=str(cwd), capture_output=True, text=True)


class TestVendor(unittest.TestCase):
    def test_vendor_keeps_mit_licence_and_readme(self):
        licence = (VENDOR_DIR / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", licence)
        self.assertIn("Copyright (c) 2026 Jake Schincariol", licence)
        readme = (VENDOR_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("youtube-agent-skill", readme)

    def test_all_eleven_skills_are_vendored(self):
        for skill in SKILLS:
            path = VENDOR_SKILLS / skill / "SKILL.md"
            self.assertTrue(path.exists(), f"Missing skill: {skill}")

    def test_all_six_tools_are_vendored_and_offline(self):
        for skill, tool in TOOLS.items():
            path = VENDOR_SKILLS / skill / tool
            self.assertTrue(path.exists(), f"Missing tool: {skill}/{tool}")
            src = path.read_text(encoding="utf-8")
            for net in ("urllib", "requests", "socket", "http.client"):
                self.assertNotIn(net, src, f"{tool} mentions {net}")

    def test_engine_uses_no_network_or_keys(self):
        src = ENGINE.read_text(encoding="utf-8")
        for net in ("urllib", "requests", "socket", "api_key", "API_KEY"):
            self.assertNotIn(net, src, f"engine.py mentions {net}")


class TestHooks(unittest.TestCase):
    def setUp(self):
        self.hooks = json.loads((BASE_DIR / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.vendor_hooks = json.loads(
            (VENDOR_SKILLS / "yt-script" / "hooks.json").read_text(encoding="utf-8")
        )["hooks"]

    def test_21_formulas_kept_in_order(self):
        self.assertEqual(len(self.hooks), 21)
        self.assertEqual([h["id"] for h in self.hooks], [h["id"] for h in self.vendor_hooks])

    def test_each_formula_has_two_or_three_heldstead_examples(self):
        for f in self.hooks:
            examples = f.get("heldstead_examples", [])
            self.assertGreaterEqual(len(examples), 2, f"{f['id']} has too few examples")
            self.assertLessEqual(len(examples), 3, f"{f['id']} has too many examples")
            for ex in examples:
                self.assertTrue(ex.strip())
                for dash in DASHES:
                    self.assertNotIn(dash, ex, f"{f['id']}: dash in example")
                self.assertNotIn("!", ex, f"{f['id']}: exclamation mark in example")

    def test_heldstead_angles_are_covered(self):
        blob = " ".join(
            ex for f in self.hooks for ex in f.get("heldstead_examples", [])
        ).lower()
        for word in ("automation", "website", "reel", "guide"):
            self.assertIn(word, blob, f"Examples do not cover '{word}'")


class TestVoiceAndDocs(unittest.TestCase):
    def test_voice_file_has_heldstead_rules(self):
        voice = (BASE_DIR / "engine" / "voice.md").read_text(encoding="utf-8")
        for needed in ("#0E1F33", "#F5F1E8", "#F0A500", "Barlow",
                       "Comment SYSTEM", "R4,500", "R7,500", "R2,500",
                       "wa.me/27624127688", "heldsteadsystems.gumroad.com", "No phone number on screen",
                       "WhatsApp and email", "No phone calls", "South African English",
                       "income promises", "fake reviews"):
            self.assertIn(needed, voice, f"voice.md is missing: {needed}")

    def test_credits_name_both_sources(self):
        credits = (BASE_DIR / "CREDITS.md").read_text(encoding="utf-8")
        self.assertIn("Eric Socal", credits)
        self.assertIn("@ericsocal", credits)
        self.assertIn("Jakeschincariol/youtube-agent-skill", credits)
        self.assertIn("MIT", credits)
        self.assertIn("Copyright (c) 2026 Jake Schincariol", credits)

    def test_youtube_skills_doc_lists_every_command_and_input(self):
        doc = (BASE_DIR / "docs" / "YOUTUBE-SKILLS.md").read_text(encoding="utf-8")
        for command in COMMANDS:
            self.assertIn(f"engine.py {command}", doc, f"docs has no command for {command}")
        for skill in SKILLS:
            self.assertIn(skill, doc, f"docs has no line for {skill}")
        self.assertIn("Input it needs", doc)


class TestSixTools(unittest.TestCase):
    def _run(self, skill: str, tool: str, args: list[str]) -> subprocess.CompletedProcess:
        return run([str(VENDOR_SKILLS / skill / tool), *args])

    def test_hookscore(self):
        r = self._run("yt-script", "hookscore.py", ["--hook", "Why does your phone go quiet after 17:00?"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("VERDICT", r.stdout)
        self.assertIn("SPECIFICITY", r.stdout)

    def test_title(self):
        r = self._run("yt-package", "title.py", ["--title", "7 features you are paying monthly for", "--thumb", "MONTHLY BILL"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("score", r.stdout)

    def test_deadair(self):
        r = self._run("yt-edit", "deadair.py", [str(EXAMPLES / "transcript.srt")])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("DEAD", r.stdout)
        self.assertIn("FILLER", r.stdout)
        self.assertIn("REPEAT", r.stdout)

    def test_chapters(self):
        r = self._run("yt-chapters", "chapters.py", [str(EXAMPLES / "transcript.srt"), "--target", "5"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("chapters", r.stdout)
        self.assertNotIn("INVALID", r.stdout)
        self.assertIn("0:00", r.stdout)

    def test_retention(self):
        r = self._run("yt-retention", "retention.py", [str(EXAMPLES / "retention.csv"), "--duration", "60"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("HOOK LEAK", r.stdout)
        self.assertIn("CLIFFS", r.stdout)
        self.assertIn("SLIDE", r.stdout)

    def test_swipe(self):
        r = self._run("yt-viral", "swipe.py", [str(EXAMPLES / "collected.json"), "--min", "2.0"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("outliers", r.stdout)
        self.assertIn("8.40x", r.stdout)
        self.assertIn("skipped 1 channel", r.stdout)


class TestEngineCli(unittest.TestCase):
    def _engine(self, *args: str) -> subprocess.CompletedProcess:
        r = run([str(ENGINE), *args])
        self.assertEqual(r.returncode, 0, f"engine.py {' '.join(args)} failed:\n{r.stderr}\n{r.stdout}")
        self.assertTrue(r.stdout.strip(), f"engine.py {' '.join(args)} printed nothing")
        return r

    def test_hooks(self):
        out = self._engine("hooks", "Why does your phone go quiet after 17:00?").stdout
        self.assertIn("VERDICT", out)
        self.assertIn("The Question", out)

    def test_hooks_file_and_formulas(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "hooks.txt"
            path.write_text("Stop typing the same quote ten times a day.\nWhy does your phone go quiet?\n", encoding="utf-8")
            out = self._engine("hooks", "--file", str(path)).stdout
        self.assertIn("winner:", out)
        formulas = self._engine("hooks", "--formulas").stdout
        self.assertIn("21 hook formulas", formulas)
        self.assertIn("Heldstead: R4,500 once off", formulas)

    def test_title_and_package(self):
        out = self._engine("title", "7 features you are paying monthly for").stdout
        self.assertIn("score", out)
        out = self._engine("package", "7 features you are paying monthly for", "--thumb", "MONTHLY BILL").stdout
        self.assertIn("Pairing check", out)
        self.assertIn("score", out)

    def test_edit(self):
        out = self._engine("edit", str(EXAMPLES / "transcript.srt")).stdout
        self.assertIn("edit decision list", out)
        self.assertIn("FILLER", out)

    def test_chapters(self):
        out = self._engine("chapters", str(EXAMPLES / "transcript.srt"), "--target", "5").stdout
        self.assertIn("Retitle every line", out)
        self.assertNotIn("INVALID", out)

    def test_retention(self):
        out = self._engine("retention", str(EXAMPLES / "retention.csv"), "--duration", "60",
                           "--transcript", str(EXAMPLES / "transcript.srt")).stdout
        self.assertIn("HOOK LEAK", out)
        self.assertIn("SLIDE", out)

    def test_viral(self):
        out = self._engine("viral", str(EXAMPLES / "collected.json"), "--min", "2.0").stdout
        self.assertIn("8.40x", out)
        self.assertIn("The multiple is the signal", out)

    def test_shorts(self):
        out = self._engine("shorts", str(EXAMPLES / "transcript.srt")).stdout
        self.assertIn("candidates", out)
        self.assertIn("Write a NEW first line", out)
        for line in out.splitlines():
            m = re.search(r"\((\d+\.\d)s\)", line)
            if m:
                dur = float(m.group(1))
                self.assertGreaterEqual(dur, 20.0)
                self.assertLessEqual(dur, 55.0)

    def test_plan(self):
        out = self._engine("plan", "--hours", "6", "--ideas", "Anchor idea;Cheap idea").stdout
        self.assertIn("Anchor idea", out)
        self.assertIn("Cheap idea", out)
        self.assertIn("Three uploads", out)
        short = self._engine("plan", "--hours", "2").stdout
        self.assertIn("Under 3 hours", short)

    def test_comment(self):
        out = self._engine("comment", str(EXAMPLES / "comments.txt")).stdout
        self.assertIn("Questions: 2", out)
        self.assertIn("Corrections: 1", out)
        self.assertIn("Praise: 1", out)
        self.assertIn("Bait: 1", out)
        self.assertIn("R4,500", out)
        self.assertIn("PIN", out)
        for draft in re.findall(r"Draft reply \((\d+) words\)", out):
            self.assertLessEqual(int(draft), 30, "A reply draft is over 30 words")

    def test_seo(self):
        out = self._engine("seo", "7 features you are paying monthly for", "--topic", "Offers and prices",
                           "--link", "wa.me/27659223234").stdout
        self.assertIn("Description block", out)
        self.assertIn("wa.me/27659223234", out)
        self.assertIn("TAGS", out)
        self.assertIn("QUERY TEST", out)
        tags = out.split("TAGS")[1].split("THE QUERY TEST")[0].split("\n")[1]
        self.assertLessEqual(len([t for t in tags.split(",") if t.strip()]), 15)

    def test_audit(self):
        out = self._engine("audit", str(EXAMPLES / "titles.txt")).stdout
        self.assertIn("ONE FIX", out)
        self.assertIn("THREE THINGS WORKING", out)
        self.assertIn("WHAT NOT TO DO YET", out)
        self.assertIn("Nothing here publishes", out)


class TestNewReelScripts(unittest.TestCase):
    ORIGINAL = [
        "what-an-automation-system-does", "missed-messages-cost-jobs", "booking-system-what-it-does",
        "whatsapp-ordering-system", "invoice-and-alert-systems", "signs-you-need-automation",
        "local-service-three-jobs-line", "movers-missed-calls", "cleaners-quote-enquiries",
        "roofers-and-tree-removal", "local-outreach-explained", "boring-business-steady-work",
        "demo-before-pitch", "what-the-demo-shows", "why-demos-close-deals", "demo-for-your-trade",
        "price-too-high", "what-you-buy-with-r4500", "cheaper-than-a-missed-job", "why-not-cheaper",
        "payment-and-start", "four-offers-and-prices", "free-basic-site-offer", "website-with-automation",
        "standalone-website-r2500", "seo-r2500-a-month", "automation-or-website",
        "what-a-small-business-site-needs", "digital-marketing-extra", "small-digital-products",
        "how-i-build-without-filming", "one-flow-first",
    ]

    def setUp(self):
        self.bank = json.loads((BASE_DIR / "scripts" / "script_bank.json").read_text(encoding="utf-8"))

    BRAND_BATCH = [
        "missed-message-at-2140", "quote-that-takes-three-days", "same-question-ten-times",
        "booking-that-double-books", "invoice-that-goes-out-late", "follow-up-nobody-sends",
        "review-nobody-asks-for", "old-lead-from-90-days-ago", "support-email-in-the-inbox",
        "pop-up-that-asks-two-questions", "website-that-loads-slowly", "whatsapp-order-lost-in-chat",
        "report-the-client-never-gets", "testimonial-no-one-records", "five-software-bills",
        "automation-system-in-one-day",
    ]

    def test_bank_has_50_scripts_in_order(self):
        self.assertEqual(len(self.bank), 50)
        slugs = [s["slug"] for s in self.bank]
        self.assertEqual(slugs[:32], self.ORIGINAL)
        self.assertEqual(slugs[32:34], ["seven-features-you-are-paying-monthly-for",
                                       "where-agency-money-really-comes-from"])
        self.assertEqual(slugs[34:], self.BRAND_BATCH)

    def test_brand_batch_covers_the_16_angles_and_uses_comment_system(self):
        by_slug = {s["slug"]: s for s in self.bank}
        for slug in self.BRAND_BATCH:
            self.assertEqual(by_slug[slug]["end"]["cta"], "Comment SYSTEM", slug)
        blob = " ".join(json.dumps(by_slug[s]).lower() for s in self.BRAND_BATCH)
        for phrase in ("21:40", "three days", "ten times", "double", "invoice", "follow-up",
                       "review", "90 days", "support email", "pop-up", "loads", "whatsapp order",
                       "report", "testimonial", "software bills", "one day"):
            self.assertIn(phrase, blob, f"The 16 new reels do not cover: {phrase}")

    def test_new_scripts_follow_the_brief(self):
        by_slug = {s["slug"]: s for s in self.bank}
        seven = json.dumps(by_slug["seven-features-you-are-paying-monthly-for"]).lower()
        for item in ("referral", "old lead", "client report", "testimonial", "call notes",
                     "support ticket", "tools the business owns"):
            self.assertIn(item, seven)
        agency = json.dumps(by_slug["where-agency-money-really-comes-from"]).lower()
        for item in ("website", "first sale", "small on purpose", "chatbot", "review management",
                     "missed call", "seo", "monthly"):
            self.assertIn(item, agency)
        for slug in ("seven-features-you-are-paying-monthly-for", "where-agency-money-really-comes-from"):
            self.assertEqual(by_slug[slug]["end"]["cta"], "Comment SYSTEM")

    def test_script_bank_markdown_has_all_50_scripts(self):
        # The full JSON-to-markdown sync check lives in test_reel.py (it needs Pillow).
        md = (BASE_DIR / "scripts" / "script_bank.md").read_text(encoding="utf-8")
        self.assertIn("Total scripts: 50", md)
        for slug in ["seven-features-you-are-paying-monthly-for", "where-agency-money-really-comes-from", *self.BRAND_BATCH]:
            self.assertIn(f"bank {slug}", md)


if __name__ == "__main__":
    unittest.main(verbosity=2)
