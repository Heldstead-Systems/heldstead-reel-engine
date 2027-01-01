#!/usr/bin/env python3
"""Heldstead Reel Engine command line tool.

Examples:
  python render.py list
  python render.py bank what-an-automation-system-does
  python render.py render reels/sample-reel.json
  python render.py still what-an-automation-system-does --at 4.5 -o out/still.png
  python render.py samples
  python render.py batch --workers 2
  python render.py index
  python render.py validate scripts/script_bank.json
  python render.py bank-md
  python render.py test
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from reel_engine.bank import SAMPLE_SLUGS, get_script, load_bank, write_bank_markdown  # noqa: E402
from reel_engine.renderer import ReelRenderer, ffmpeg_bin, render_still, render_video  # noqa: E402
from reel_engine.spec import ReelError, build_timeline, load_reel, validate_reel  # noqa: E402

DEFAULT_OUT_DIR = BASE_DIR / "out" / "reels"


def _resolve_reel(source: str) -> tuple[dict, str]:
    """Accept a JSON file path or a script bank slug."""
    path = Path(source)
    if path.exists():
        return load_reel(path), path.name
    try:
        script = get_script(source)
        return script, f"script bank:{source}"
    except KeyError:
        raise ReelError(f"'{source}' is not a file and not a slug in the script bank. Run 'python render.py list'.")


def _progress(done: int, total: int) -> None:
    pct = int(done * 100 / total)
    end = "\n" if done >= total else ""
    sys.stderr.write(f"\r  drawing frame {done}/{total} ({pct}%){end}")
    sys.stderr.flush()


def cmd_list(args) -> int:
    bank = load_bank()
    print(f"{'#':>3}  {'slug':<36} {'scenes':>6} {'secs':>6}  {'topic':<24} hook")
    print("-" * 120)
    for i, script in enumerate(bank, start=1):
        try:
            _, total = build_timeline(script)
        except ReelError:
            total = 0.0
        hook = script["hook"]["text"] if isinstance(script["hook"], dict) else str(script["hook"])
        print(f"{i:>3}  {script['slug']:<36} {len(script['scenes']):>6} {total:>6.1f}  {script.get('topic', ''):<24} {hook[:52]}")
    print(f"\n{len(bank)} scripts. Render one with: python render.py bank <slug>")
    return 0


def cmd_bank(args) -> int:
    script = get_script(args.slug)
    out = Path(args.out) if args.out else DEFAULT_OUT_DIR / f"{script['slug']}.mp4"
    return _do_render(script, f"script bank:{args.slug}", out, args)


def cmd_render(args) -> int:
    reel, label = _resolve_reel(args.source)
    out = Path(args.out) if args.out else DEFAULT_OUT_DIR / f"{reel.get('slug', 'reel')}.mp4"
    return _do_render(reel, label, out, args)


def _do_render(reel: dict, label: str, out: Path, args) -> int:
    errors = validate_reel(reel)
    if errors:
        print(f"Reel is not valid ({label}):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    _, total = build_timeline(reel)
    print(f"Rendering '{reel.get('slug')}' from {label}")
    print(f"  length {total:.1f}s, {args.fps} fps, 1080x1920, silent H.264")
    print(f"  output {out}")
    start = time.time()
    try:
        render_video(reel, out, fps=args.fps, crf=args.crf, preset=args.preset, progress_cb=None if args.quiet else _progress)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    size_mb = out.stat().st_size / (1024 * 1024)
    print(f"Done in {time.time() - start:.1f}s. File: {out} ({size_mb:.2f} MB)")
    return 0


def cmd_still(args) -> int:
    reel, label = _resolve_reel(args.source)
    out = Path(args.out) if args.out else BASE_DIR / "out" / "still.png"
    try:
        render_still(reel, args.at, out)
    except (ReelError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Still from {label} at {args.at:.1f}s: {out}")
    return 0


def cmd_samples(args) -> int:
    bank = load_bank()
    samples_dir = BASE_DIR / "samples"
    samples_dir.mkdir(exist_ok=True)
    for slug in SAMPLE_SLUGS:
        script = get_script(slug, bank)
        out = DEFAULT_OUT_DIR / f"{slug}.mp4"
        print(f"\n=== Sample: {slug} ===")
        code = _do_render(script, f"script bank:{slug}", out, args)
        if code != 0:
            return code
        shutil.copyfile(out, samples_dir / out.name)
        print(f"  copied to {samples_dir / out.name}")
    print("\nAll sample reels are ready.")
    return 0


def write_index(bank: list[dict] | None = None, out_dir: Path | None = None, path: Path | None = None) -> Path:
    """Write out/reels/index.md: slug, topic, hook, length and file name for every bank script."""
    bank = bank if bank is not None else load_bank()
    out_dir = Path(out_dir) if out_dir else DEFAULT_OUT_DIR
    path = Path(path) if path else out_dir / "index.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Heldstead reel batch index",
        "",
        f"{len(bank)} reels from the script bank. Each file sits next to this page as `<slug>.mp4`.",
        "",
        "- Format: 1080 x 1920, H.264 MP4, silent. Add music in Instagram or Facebook when you post.",
        "- Post 1 or 2 reels a day, by hand. Never bulk post.",
        "- After you post one, add its numbers with `python tracker.py add ...` and rank with `python tracker.py rank`.",
        "",
        "| # | Slug | Topic | Hook | Length | File |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for i, script in enumerate(bank, start=1):
        _, total = build_timeline(script)
        hook = script["hook"]["text"] if isinstance(script["hook"], dict) else str(script["hook"])
        hook = hook.replace("|", "\\|")
        lines.append(
            f"| {i} | `{script['slug']}` | {script.get('topic', '')} | {hook} | {total:.1f}s | `{script['slug']}.mp4` |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def cmd_index(args) -> int:
    out_dir = Path(args.out) if args.out else DEFAULT_OUT_DIR
    path = write_index(out_dir=out_dir)
    bank = load_bank()
    present = sum(1 for s in bank if (out_dir / f"{s['slug']}.mp4").exists())
    print(f"Wrote {path}")
    print(f"{present}/{len(bank)} reels are rendered in {out_dir}")
    return 0


def _render_job(job: tuple[str, int, int, str, bool]) -> tuple[str, str, float, str]:
    slug, fps, crf, preset, force = job
    out = DEFAULT_OUT_DIR / f"{slug}.mp4"
    if out.exists() and not force:
        return slug, "skip", 0.0, ""
    started = time.time()
    script = get_script(slug)
    last_error = ""
    for attempt in range(2):
        try:
            render_video(script, out, fps=fps, crf=crf, preset=preset, progress_cb=None)
            return slug, "ok", time.time() - started, ""
        except Exception as exc:  # remove the partial file, try once more, keep the batch going
            last_error = str(exc)
            out.unlink(missing_ok=True)
    return slug, "fail", 0.0, last_error


def cmd_batch(args) -> int:
    bank = load_bank()
    DEFAULT_OUT_DIR.mkdir(parents=True, exist_ok=True)
    jobs = [(s["slug"], args.fps, args.crf, args.preset, args.force) for s in bank]
    workers = max(1, args.workers)
    started = time.time()
    print(f"Rendering {len(jobs)} reels to {DEFAULT_OUT_DIR} with {workers} worker(s)", flush=True)
    if workers == 1:
        results = (_render_job(job) for job in jobs)
        for slug, status, secs, err in results:
            _report_job(slug, status, secs, err)
    else:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max_workers=workers) as pool:
            for slug, status, secs, err in pool.map(_render_job, jobs):
                _report_job(slug, status, secs, err)
    idx = write_index(bank)
    present = sum(1 for s in bank if (DEFAULT_OUT_DIR / f"{s['slug']}.mp4").exists())
    print(f"\nBatch finished in {(time.time() - started) / 60:.1f} min. {present}/{len(bank)} reels in {DEFAULT_OUT_DIR}.", flush=True)
    print(f"Index: {idx}", flush=True)
    return 0 if present == len(bank) else 1


def _report_job(slug: str, status: str, secs: float, err: str) -> None:
    if status == "ok":
        print(f"OK   {slug}  {secs:.1f}s", flush=True)
    elif status == "skip":
        print(f"SKIP {slug} (already rendered)", flush=True)
    else:
        print(f"FAIL {slug}: {err}", flush=True)


def cmd_validate(args) -> int:
    target = Path(args.file)
    if not target.exists():
        print(f"File not found: {target}", file=sys.stderr)
        return 1
    data = json.loads(target.read_text(encoding="utf-8"))
    reels = data if isinstance(data, list) else [data]
    bad = 0
    for i, reel in enumerate(reels, start=1):
        errors = validate_reel(reel)
        name = reel.get("slug", f"#{i}") if isinstance(reel, dict) else f"#{i}"
        if errors:
            bad += 1
            print(f"FAIL {name}")
            for e in errors:
                print(f"     - {e}")
        else:
            _, total = build_timeline(reel)
            print(f"OK   {name}  {total:.1f}s  {len(reel['scenes'])} scenes")
    print(f"\n{len(reels) - bad}/{len(reels)} valid.")
    return 1 if bad else 0


def cmd_bank_md(args) -> int:
    path = write_bank_markdown(args.out) if args.out else write_bank_markdown()
    print(f"Wrote {path}")
    return 0


def cmd_test(args) -> int:
    return subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"], cwd=str(BASE_DIR))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="render.py", description="Heldstead Reel Engine: draw silent vertical reels in code.")
    sub = p.add_subparsers(dest="command", required=True)

    def add_render_opts(sp):
        sp.add_argument("-o", "--out", help="output file (default: out/reels/<slug>.mp4)")
        sp.add_argument("--fps", type=int, default=30, help="frames per second (default 30)")
        sp.add_argument("--crf", type=int, default=20, help="H.264 quality, lower is better (default 20)")
        sp.add_argument("--preset", default="medium", help="ffmpeg x264 preset (default medium)")
        sp.add_argument("--quiet", action="store_true", help="hide the frame progress line")

    sp = sub.add_parser("list", help="list every script in the script bank")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("bank", help="render a script from the script bank by slug")
    sp.add_argument("slug")
    add_render_opts(sp)
    sp.set_defaults(func=cmd_bank)

    sp = sub.add_parser("render", help="render a reel JSON file (or a bank slug)")
    sp.add_argument("source")
    add_render_opts(sp)
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("still", help="save one PNG frame for a quick check")
    sp.add_argument("source", help="reel JSON file or bank slug")
    sp.add_argument("--at", type=float, default=1.0, help="time in seconds")
    sp.add_argument("-o", "--out", default=None)
    sp.set_defaults(func=cmd_still)

    sp = sub.add_parser("samples", help="render the three sample reels into out/reels and samples/")
    add_render_opts(sp)
    sp.set_defaults(func=cmd_samples)

    sp = sub.add_parser("batch", help="render every script in the bank to out/reels and write out/reels/index.md")
    add_render_opts(sp)
    sp.add_argument("--workers", type=int, default=2, help="parallel renders (default 2)")
    sp.add_argument("--force", action="store_true", help="re-render files that already exist")
    sp.set_defaults(func=cmd_batch)

    sp = sub.add_parser("index", help="write out/reels/index.md for the batch")
    sp.add_argument("--out", default=None, help="folder that holds the rendered reels")
    sp.set_defaults(func=cmd_index)

    sp = sub.add_parser("validate", help="check a reel JSON file, or the script bank list")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("bank-md", help="rebuild scripts/script_bank.md from the JSON bank")
    sp.add_argument("--out", default=None)
    sp.set_defaults(func=cmd_bank_md)

    sp = sub.add_parser("test", help="run the render test")
    sp.set_defaults(func=cmd_test)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command in ("bank", "render", "samples") and not shutil.which("ffmpeg"):
            ffmpeg_bin()  # raises with install help
        return args.func(args)
    except ReelError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
