"""Scene drawing and video encoding."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from .draw import (
    CONTENT_BOTTOM,
    CONTENT_TOP,
    CONTENT_W,
    FPS,
    FOOTER_Y,
    H,
    MARGIN,
    W,
    clamp,
    draw_icon,
    draw_lines,
    draw_mark,
    draw_tracked,
    ease_in_out,
    ease_out,
    fade_paste,
    fit_text,
    font,
    line_height,
    make_background,
    mix,
    paste_mark,
    progress,
    resolve_theme,
    rgba,
    wrap_text,
)
from .spec import EMAIL, SHOP, WHATSAPP, WORDMARK, build_timeline, frame_count

LABEL_Y = 300
TITLE_Y = 368
CARD_X = MARGIN
CARD_W = CONTENT_W


class ReelRenderer:
    def __init__(self, reel: dict, fps: int = FPS, theme: dict | None = None):
        self.reel = reel
        self.items, self.total = build_timeline(reel)
        merged_theme = dict(reel.get("theme") or {})
        if theme:
            merged_theme.update(theme)
        self.theme = resolve_theme(merged_theme)
        self.bg = make_background(tuple(sorted(self.theme.items())))
        self.fps = int(fps)
        contact = reel.get("contact") or {}
        self.email = contact.get("email") or EMAIL
        self.whatsapp = contact.get("whatsapp") or contact.get("phone") or WHATSAPP
        self.shop = contact.get("shop") or SHOP
        self.contact_line = f"{self.email}  \u00b7  {self.whatsapp}"

    # ------------------------------------------------------------------ frames
    def frame_count(self) -> int:
        return frame_count(self.total, self.fps)

    def frame(self, t: float) -> Image.Image:
        """Return one full RGB frame at time t (seconds)."""
        base = self.bg.copy()
        draw = ImageDraw.Draw(base)
        self._draw_chrome(base, draw, t)

        item, idx = self._item_at(t)
        local = t - item["start"]
        dur = item["duration"]

        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        getattr(self, f"_scene_{item['type']}")(layer, d, item["spec"], local, dur, idx)

        # Soft fade and lift at the start and end of each item.
        a_in = ease_out(progress(local, 0.0, 0.30))
        a_out = 1.0 - ease_in_out(progress(local, dur - 0.18, 0.18))
        alpha = a_in * a_out
        if alpha > 0.002:
            dy = int(round((1.0 - ease_out(progress(local, 0.0, 0.38))) * 28))
            mask = layer.getchannel("A")
            if alpha < 0.999:
                mask = mask.point(lambda v: int(v * alpha))
            base.paste(layer, (0, dy), mask)
        return base

    def still(self, t: float) -> Image.Image:
        return self.frame(clamp(t, 0.0, self.total - 1e-3))

    def _item_at(self, t: float) -> tuple[dict, int]:
        for i, item in enumerate(self.items):
            if item["start"] <= t < item["start"] + item["duration"]:
                return item, i
        return self.items[-1], len(self.items) - 1

    # ------------------------------------------------------------------ chrome
    def _draw_chrome(self, base: Image.Image, draw: ImageDraw.ImageDraw, t: float) -> None:
        th = self.theme
        item, idx = self._item_at(t)

        # Heldstead mark and wordmark, top left. The end card shows its own larger pair.
        if item["type"] != "end":
            draw.rounded_rectangle([MARGIN - 3, 113, MARGIN + 66, 182], radius=17, outline=th["border"], width=2)
            paste_mark(base, (MARGIN, 116), 64)
            draw.text((MARGIN + 84, 130), WORDMARK, font=font("bold", 34), fill=th["text"], anchor="la")
        local = t - item["start"]
        counter = f"{idx + 1:02d}/{len(self.items):02d}"
        draw.text((W - MARGIN, 133), counter, font=font("monobold", 28), fill=th["muted"], anchor="ra")

        # Segmented progress bar.
        n = len(self.items)
        gap = 8
        seg_w = (CONTENT_W - gap * (n - 1)) / n
        track = mix(th["bg_bottom"], (255, 255, 255), 0.14)
        for i, it in enumerate(self.items):
            x0 = MARGIN + i * (seg_w + gap)
            draw.rounded_rectangle([x0, 204, x0 + seg_w, 210], radius=3, fill=track)
            if i < idx:
                fill_w = seg_w
            elif i == idx:
                fill_w = max(6.0, seg_w * clamp(local / it["duration"]))
            else:
                fill_w = 0.0
            if fill_w > 0:
                color = th["secondary"] if i < idx else th["accent"]
                draw.rounded_rectangle([x0, 204, x0 + fill_w, 210], radius=3, fill=color)

        # Footnote contact line, shown on every scene except the end card (which has it big).
        if item["type"] != "end":
            draw.text((W / 2, FOOTER_Y), self.contact_line, font=font("mono", 25), fill=th["muted"], anchor="ma")

    # ------------------------------------------------------------------ helpers
    def _block(self, layer: Image.Image, x: float, y: float, w: float, h: float, alpha: float, dy: float, fn) -> None:
        """Draw onto a temp RGBA layer and composite it with fade and lift."""
        if alpha <= 0.001:
            return
        tmp = Image.new("RGBA", (max(1, int(round(w))), max(1, int(round(h)))), (0, 0, 0, 0))
        fn(ImageDraw.Draw(tmp))
        fade_paste(layer, tmp, (x, y + dy), alpha)

    def _scene_label(self, draw: ImageDraw.ImageDraw, idx: int, y: float = LABEL_Y) -> float:
        th = self.theme
        draw.text((MARGIN, y), f"{idx:02d}", font=font("monobold", 30), fill=th["accent"], anchor="la")
        draw.rounded_rectangle([MARGIN + 58, y + 18, MARGIN + 112, y + 24], radius=3, fill=th["accent"])
        return y + 58

    def _title_height(self, lines: list[str], size: int, spacing: float = 1.08) -> int:
        return len(lines) * line_height(size, spacing)

    def _draw_title(self, draw, lines, fnt, y, fill, spacing=1.08, x=MARGIN, anchor="l") -> float:
        return draw_lines(draw, lines, fnt, x, y, fill, spacing, anchor_x=anchor)

    # ------------------------------------------------------------------ scenes
    def _scene_hook(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        kicker = (spec.get("kicker") or self.reel.get("topic") or WORDMARK).upper()
        text = str(spec["text"])
        fnt, lines, size = fit_text(text, "extrabold", CONTENT_W, 116, 78, 5, step=2)
        lh = line_height(size, 1.06)
        headline_h = len(lines) * lh

        sub = spec.get("sub")
        sub_fnt = sub_lines = None
        sub_h = 0
        if sub:
            sub_fnt, sub_lines, sub_size = fit_text(sub, "medium", CONTENT_W, 48, 38, 3)
            sub_h = 56 + len(sub_lines) * line_height(sub_size, 1.3)

        kicker_h = 74
        gap_after = 40
        total_h = kicker_h + headline_h + sub_h + (gap_after if sub else 0)
        y0 = CONTENT_TOP + max(0, (CONTENT_BOTTOM - CONTENT_TOP - total_h) / 2 - 20)
        y0 = min(y0, 980)

        # Kicker with accent bar.
        draw.rounded_rectangle([MARGIN, y0, MARGIN + 54, y0 + 7], radius=3, fill=th["accent"])
        kf = font("monobold", 32)
        while kf.getlength(kicker) + 4 * (len(kicker) - 1) > CONTENT_W and kf.size > 22:
            kf = font("monobold", kf.size - 2)
        draw_tracked(draw, kicker, (MARGIN, y0 + 28), kf, th["accent"], tracking=4.0)

        # Typed headline.
        head_y = y0 + kicker_h
        flat = "\n".join(lines)
        type_start = 0.30
        type_len = max(0.9, dur * 0.48)
        chars = int(round(len(flat) * progress(t, type_start, type_len)))
        draw_lines(draw, lines, fnt, MARGIN, head_y, th["text"], 1.06, max_chars=chars)

        # Cursor while typing, then it blinks out.
        if chars < len(flat) or t < type_start + type_len + 0.45:
            cum = 0
            line_i, col = len(lines) - 1, len(lines[-1])
            for i, line in enumerate(lines):
                if chars <= cum + len(line):
                    line_i, col = i, max(0, chars - cum)
                    break
                cum += len(line) + 1
            cx = MARGIN + fnt.getlength(lines[line_i][:col]) + 8
            cy = head_y + line_i * lh
            blink = (t * 2.2) % 1.0 < 0.62
            if blink and chars > 0:
                draw.rounded_rectangle([cx, cy + size * 0.10, cx + size * 0.085, cy + size * 0.94], radius=6, fill=th["accent"])

        # Optional sub line after the headline finishes.
        if sub and sub_lines:
            a = ease_out(progress(t, type_start + type_len * 0.85, 0.45))
            sub_y = head_y + headline_h + gap_after
            draw.rounded_rectangle([MARGIN, sub_y - 26, MARGIN + 72, sub_y - 20], radius=3, fill=th["secondary"])
            tmp_h = sub_h
            self._block(
                layer, MARGIN, sub_y, CONTENT_W, tmp_h, a, (1 - a) * 26,
                lambda d: draw_lines(d, sub_lines, sub_fnt, 0, 0, rgba(th["body"]), 1.3),
            )

    def _scene_text(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        title = str(spec["title"])
        body = str(spec.get("body", ""))
        tf, tlines, tsize = fit_text(title, "extrabold", CONTENT_W, 94, 58, 4)
        bf, blines, bsize = (None, [], 0)
        if body:
            bf, blines, bsize = fit_text(body, "medium", CONTENT_W, 50, 38, 5)
        label_h = 62
        title_h = self._title_height(tlines, tsize)
        body_h = (44 + len(blines) * line_height(bsize, 1.34)) if body else 0
        total_h = label_h + title_h + body_h
        y0 = CONTENT_TOP + (CONTENT_BOTTOM - CONTENT_TOP - total_h) / 2
        y0 = max(CONTENT_TOP, y0)

        self._scene_label(draw, idx, y0)
        ty = y0 + label_h
        self._draw_title(draw, tlines, tf, ty, th["text"])
        if body:
            ry = ty + title_h + 24
            draw.rounded_rectangle([MARGIN, ry, MARGIN + 76, ry + 8], radius=4, fill=th["secondary"])
            by = ry + 44
            a = ease_out(progress(t, 0.35, 0.5))
            self._block(
                layer, MARGIN, by, CONTENT_W, len(blines) * line_height(bsize, 1.34), a, (1 - a) * 24,
                lambda d: draw_lines(d, blines, bf, 0, 0, rgba(th["body"]), 1.34),
            )

    def _scene_bullets(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        tf, tlines, tsize = fit_text(str(spec["title"]), "extrabold", CONTENT_W, 78, 52, 3)
        label_h = 62
        title_h = self._title_height(tlines, tsize)
        items = [str(x) for x in spec["items"]]
        badge = 58
        text_x = badge + 30
        text_w = CONTENT_W - text_x
        ifnt, rows, row_gap = None, [], 42
        isize = 48
        # Shrink item text until the whole stack fits the content area.
        while True:
            ifnt = font("semibold", isize)
            rows = [wrap_text(it, ifnt, text_w) for it in items]
            row_gap = 42 if isize >= 44 else 32
            heights = [max(badge, len(r) * line_height(isize, 1.24)) for r in rows]
            items_h = sum(heights) + row_gap * (len(items) - 1)
            if label_h + title_h + 52 + items_h <= CONTENT_BOTTOM - CONTENT_TOP or isize <= 34:
                break
            isize -= 2
        total_h = label_h + title_h + 52 + items_h
        y0 = CONTENT_TOP + max(0, (CONTENT_BOTTOM - CONTENT_TOP - total_h) / 2)

        self._scene_label(draw, idx, y0)
        ty = y0 + label_h
        self._draw_title(draw, tlines, tf, ty, th["text"])

        y = ty + title_h + 52
        t0 = 0.30
        slot = max(0.22, (dur * 0.5) / len(items))
        for i, (lines, h) in enumerate(zip(rows, heights)):
            a = ease_out(progress(t, t0 + i * slot, 0.34))
            dx = (1 - a) * 46

            def paint(d, lines=lines, h=h, i=i):
                d.rounded_rectangle([0, 2, badge, 2 + badge], radius=badge // 2, fill=rgba(th["accent"]))
                nf = font("monobold", 26)
                d.text((badge / 2, 2 + badge / 2), str(i + 1), font=nf, fill=rgba(th["accent_ink"]), anchor="mm")
                draw_lines(d, lines, ifnt, text_x, 2 + (badge - line_height(isize, 1.24)) / 2 + 1, rgba(th["text"]), 1.24)

            self._block(layer, MARGIN + dx, y, CONTENT_W, h + 4, a, 0, paint)
            y += h + row_gap

    def _scene_counter(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        title = str(spec["title"])
        label = str(spec["label"])
        tf, tlines, tsize = fit_text(title, "semibold", CONTENT_W, 58, 44, 3)
        lf, llines, lsize = fit_text(label, "medium", CONTENT_W, 48, 38, 3)

        start, end = float(spec.get("from", 0)), float(spec["to"])
        p = ease_out(progress(t, 0.25, dur * 0.58))
        value = start + (end - start) * p
        num = self._fmt(value, spec)
        prefix, suffix = str(spec.get("prefix", "")), str(spec.get("suffix", ""))
        size = 280
        while size > 120:
            nf = font("extrabold", size)
            pf = font("extrabold", int(size * 0.42))
            total_w = nf.getlength(num) + pf.getlength(prefix) + pf.getlength(suffix) + (28 if prefix else 0) + (20 if suffix else 0)
            if total_w <= CONTENT_W:
                break
            size -= 10
        nf = font("extrabold", size)
        pf = font("extrabold", int(size * 0.42))
        num_w, pre_w, suf_w = nf.getlength(num), pf.getlength(prefix), pf.getlength(suffix)
        gap1 = 28 if prefix else 0
        gap2 = 20 if suffix else 0
        total_w = pre_w + gap1 + num_w + gap2 + suf_w

        title_h = len(tlines) * line_height(tsize, 1.16)
        label_h = len(llines) * line_height(lsize, 1.3)
        number_h = int(size * 0.82)
        total_h = title_h + 64 + number_h + 36 + label_h
        y0 = CONTENT_TOP + (CONTENT_BOTTOM - CONTENT_TOP - total_h) / 2

        draw_lines(draw, tlines, tf, W / 2, y0, th["body"], 1.16, anchor_x="m")
        base_y = y0 + title_h + 64 + int(size * 0.74)
        x = (W - total_w) / 2
        if prefix:
            draw.text((x, base_y), prefix, font=pf, fill=th["accent"], anchor="ls")
            x += pre_w + gap1
        draw.text((x, base_y), num, font=nf, fill=th["accent"], anchor="ls")
        x += num_w + gap2
        if suffix:
            draw.text((x, base_y), suffix, font=pf, fill=th["accent"], anchor="ls")

        # Thin rule that grows under the number.
        ly = y0 + title_h + 64 + number_h + 6
        rw = 120 * ease_out(progress(t, 0.25, 0.5))
        draw.rounded_rectangle([W / 2 - rw, ly, W / 2 + rw, ly + 6], radius=3, fill=th["secondary"])
        ly += 30
        draw_lines(draw, llines, lf, W / 2, ly, th["body"], 1.3, anchor_x="m")

    @staticmethod
    def _fmt(value: float, spec: dict) -> str:
        n = int(round(value))
        fmt = spec.get("format")
        if fmt == "comma" or (fmt is None and abs(n) >= 10000):
            return f"{n:,}"
        return str(n)

    def _scene_bars(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        tf, tlines, tsize = fit_text(str(spec["title"]), "extrabold", CONTENT_W, 76, 50, 3)
        label_h = 62
        title_h = self._title_height(tlines, tsize)
        bars = spec["bars"]
        n = len(bars)
        caption = spec.get("caption")
        top_gap = 56
        avail = (CONTENT_BOTTOM - CONTENT_TOP) - label_h - title_h - top_gap - (70 if caption else 0)
        row_pitch = min(190, avail / n)
        bar_h = 28
        vmax = max(abs(float(b["value"])) for b in bars) or 1.0
        total_h = label_h + title_h + top_gap + row_pitch * n + (70 if caption else 0)
        y0 = CONTENT_TOP + max(0, (CONTENT_BOTTOM - CONTENT_TOP - total_h) / 2)

        self._scene_label(draw, idx, y0)
        ty = y0 + label_h
        self._draw_title(draw, tlines, tf, ty, th["text"])

        lf = font("semibold", 40)
        vf = font("bold", 36)
        vprefix, vsuffix = str(spec.get("value_prefix", "")), str(spec.get("value_suffix", ""))
        y = ty + title_h + top_gap
        t0 = 0.30
        slot = max(0.22, (dur * 0.42) / n)
        for i, bar in enumerate(bars):
            p = ease_out(progress(t, t0 + i * slot, 0.5))
            label = str(bar["label"])
            lw = wrap_text(label, lf, CONTENT_W - 190)
            label = lw[0] if len(lw) == 1 else lw[0][: max(1, len(lw[0]) - 1)].rstrip() + "..."
            draw.text((MARGIN, y), label, font=lf, fill=th["text"], anchor="la")
            val = float(bar["value"]) * p
            vtext = self._fmt(val, {"format": bar.get("format", spec.get("value_format"))})
            draw.text((W - MARGIN, y + 2), vprefix + vtext + vsuffix, font=vf, fill=th["accent"], anchor="ra")
            bar_y = y + 58
            draw.rounded_rectangle([MARGIN, bar_y, W - MARGIN, bar_y + bar_h], radius=bar_h // 2, fill=th["track"])
            fill_w = (CONTENT_W - 4) * (abs(float(bar["value"])) / vmax) * p
            if fill_w > 12:
                draw.rounded_rectangle([MARGIN + 2, bar_y + 2, MARGIN + 2 + fill_w, bar_y + bar_h - 2], radius=(bar_h - 4) // 2, fill=th["accent"])
            y += row_pitch
        if caption:
            cf, clines, csize = fit_text(caption, "medium", CONTENT_W, 40, 32, 2)
            draw_lines(draw, clines, cf, MARGIN, y + 8, th["muted"], 1.28)

    def _scene_flow(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        title = spec.get("title")
        label_h = 62
        ty = None
        y0 = CONTENT_TOP
        title_h = 0
        tf = tlines = None
        if title:
            tf, tlines, tsize = fit_text(str(title), "extrabold", CONTENT_W, 76, 50, 3)
            title_h = self._title_height(tlines, tsize) + 54
        steps = spec["steps"]
        n = len(steps)
        box_h, arrow_gap = 144, 64
        total_h = label_h + title_h + n * box_h + (n - 1) * arrow_gap
        y0 = CONTENT_TOP + max(0, (CONTENT_BOTTOM - CONTENT_TOP - total_h) / 2)

        self._scene_label(draw, idx, y0)
        if title:
            ty = y0 + label_h
            self._draw_title(draw, tlines, tf, ty, th["text"])
        y = y0 + label_h + title_h

        intro_end = max(1.2, dur * 0.62)
        slot = (intro_end - 0.20) / max(n, 1)
        circle = 86
        for i, step in enumerate(steps):
            data = {"label": step} if isinstance(step, str) else step
            label = str(data["label"])
            icon = data.get("icon")
            t_box = 0.20 + i * slot
            p = progress(t, t_box, 0.36)
            a = ease_out(p)
            dy = (1 - a) * 34

            def paint(d, label=label, icon=icon, i=i):
                d.rounded_rectangle([0, 0, CARD_W - 1, box_h - 1], radius=30, fill=rgba(th["card"]), outline=rgba(th["secondary"]), width=2)
                cx, cy = 34 + circle / 2, box_h / 2
                d.ellipse([cx - circle / 2, cy - circle / 2, cx + circle / 2, cy + circle / 2], fill=rgba(mix(th["card"], th["accent"], 0.16)), outline=rgba(th["accent"], 150), width=2)
                if icon:
                    draw_icon(d, icon, cx, cy, 46, rgba(th["accent"]), width=6)
                else:
                    d.text((cx, cy - 1), str(i + 1), font=font("monobold", 34), fill=rgba(th["accent"]), anchor="mm")
                max_w = CARD_W - (34 + circle + 28) - 30
                size = 48
                while size > 32:
                    lf = font("semibold", size)
                    lines = wrap_text(label, lf, max_w)
                    if len(lines) <= 2 and all(lf.getlength(l) <= max_w for l in lines):
                        break
                    size -= 2
                block_h = len(lines) * line_height(size, 1.2)
                draw_lines(d, lines, lf, 34 + circle + 28, (box_h - block_h) / 2, rgba(th["text"]), 1.2)

            self._block(layer, CARD_X, y + dy, CARD_W, box_h, a, 0, paint)

            if i < n - 1:
                # Arrow grows from the bottom of this box to the top of the next.
                q = ease_out(progress(t, t_box + slot * 0.55, slot * 0.5))
                if q > 0.01:
                    ax = W / 2
                    top_y = y + box_h + 10
                    bot_y = y + box_h + arrow_gap - 10
                    tip_y = top_y + (bot_y - top_y) * q
                    lw = 7
                    draw.line([(ax, top_y), (ax, tip_y)], fill=rgba(th["accent"]), width=lw)
                    if q > 0.6:
                        ca = clamp((q - 0.6) / 0.4)
                        head = 16
                        draw.line([(ax - head, tip_y - head), (ax, tip_y), (ax + head, tip_y - head)], fill=rgba(th["accent"], int(255 * ca)), width=lw, joint="curve")
            y += box_h + arrow_gap

    def _scene_prices(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        tf, tlines, tsize = fit_text(str(spec["title"]), "extrabold", CONTENT_W, 76, 48, 3)
        label_h = 62
        title_h = self._title_height(tlines, tsize) + 46
        items = spec["items"]
        n = len(items)
        caption = spec.get("caption")
        cap_h = 76 if caption else 0
        avail = (CONTENT_BOTTOM - CONTENT_TOP) - label_h - title_h - cap_h
        gap = 22
        card_h = min(200, (avail - gap * (n - 1)) / n)
        total_h = label_h + title_h + card_h * n + gap * (n - 1) + cap_h
        y0 = CONTENT_TOP + max(0, (CONTENT_BOTTOM - CONTENT_TOP - total_h) / 2)

        self._scene_label(draw, idx, y0)
        ty = y0 + label_h
        self._draw_title(draw, tlines, tf, ty, th["text"])
        y = ty + title_h

        t0 = 0.30
        slot = max(0.22, (dur * 0.42) / n)
        for i, item in enumerate(items):
            a = ease_out(progress(t, t0 + i * slot, 0.36))
            dx = (1 - a) * 46
            featured = bool(item.get("featured"))
            name, price, note, tag = str(item["name"]), str(item["price"]), str(item.get("note", "")), str(item.get("tag", ""))

            def paint(d, name=name, price=price, note=note, tag=tag, featured=featured):
                fill = th["card_featured"] if featured else th["card"]
                d.rounded_rectangle([0, 0, CARD_W - 1, card_h - 1], radius=26, fill=rgba(fill), outline=rgba(th["accent"] if featured else th["border"]), width=4 if featured else 2)
                pf = font("extrabold", 58)
                while pf.getlength(price) > CARD_W * 0.42 and pf.size > 36:
                    pf = font("extrabold", pf.size - 2)
                price_w = pf.getlength(price)
                d.text((CARD_W - 36, 22), price, font=pf, fill=rgba(th["accent"]), anchor="ra")
                name_max = CARD_W - 36 - 36 - price_w - 28
                nf, nlines, _ = fit_text(name, "semibold", name_max, 42, 30, 1)
                d.text((36, 32), nlines[0], font=nf, fill=rgba(th["text"]), anchor="la")
                if note:
                    note_max = CARD_W - 36 - 36 - (nf.getlength(tag) + 34 if tag else 0)
                    note_size = 34
                    note_f = font("medium", note_size)
                    nl = wrap_text(note, note_f, note_max)
                    while len(nl) > 1 and note_size > 26:
                        note_size -= 2
                        note_f = font("medium", note_size)
                        nl = wrap_text(note, note_f, note_max)
                    d.text((36, card_h - 26), nl[0], font=note_f, fill=rgba(th["muted"]), anchor="ld")
                if tag:
                    tf2 = font("monobold", 22)
                    tw = tf2.getlength(tag) + 28
                    d.rounded_rectangle([CARD_W - 36 - tw, card_h - 54, CARD_W - 36, card_h - 16], radius=19, fill=rgba(th["accent"]))
                    d.text((CARD_W - 36 - tw / 2, card_h - 36), tag, font=tf2, fill=rgba(th["accent_ink"]), anchor="mm")

            self._block(layer, CARD_X + dx, y, CARD_W, card_h, a, 0, paint)
            y += card_h + gap
        if caption:
            cf, clines, csize = fit_text(caption, "medium", CONTENT_W, 40, 32, 2)
            a = ease_out(progress(t, t0 + slot * n + 0.1, 0.4))
            self._block(layer, MARGIN, y + 12, CONTENT_W, cap_h, a, 0, lambda d: draw_lines(d, clines, cf, 0, 0, rgba(th["muted"]), 1.28))

    def _scene_end(self, layer, draw, spec, t, dur, idx):
        th = self.theme
        headline = str(spec["headline"])
        sub = str(spec.get("sub", ""))
        cta = str(spec.get("cta", ""))
        tagline = str(spec.get("tagline", ""))
        center = spec.get("align", "center") != "left"
        if tagline.strip().lower() in (headline.strip().lower(), sub.strip().lower()):
            tagline = ""

        hf, hlines, hsize = fit_text(headline, "extrabold", CONTENT_W, 100, 62, 4)
        sf, slines, ssize = (fit_text(sub, "medium", CONTENT_W, 46, 36, 3) if sub else (None, [], 0))
        tf, tlines, tsize = (fit_text(tagline, "semibold", CONTENT_W, 38, 30, 2) if tagline else (None, [], 0))

        mark = 68
        word_h = 78
        head_h = len(hlines) * line_height(hsize, 1.08)
        sub_h = len(slines) * line_height(ssize, 1.3)
        panel_h = 300
        pill_h = 108
        cta_f = font("bold", 44)
        while cta_f.getlength(cta) + 104 > CONTENT_W and cta_f.size > 30:
            cta_f = font("bold", cta_f.size - 2)
        pill_w = max(360, cta_f.getlength(cta) + 104)
        tag_h = len(tlines) * line_height(tsize, 1.25)

        fixed = word_h + head_h + (sub_h if sub else 0) + panel_h + (pill_h if cta else 0) + (tag_h if tagline else 0)
        gaps = [58, 30, 44, 34, 24]  # word-head, head-sub, sub-panel, panel-cta, cta-tag
        avail = (CONTENT_BOTTOM - CONTENT_TOP) - fixed
        gsum = sum(gaps)
        f = 1.0 if avail >= gsum else max(0.35, avail / gsum)
        g = [x * f for x in gaps]
        total_h = fixed + sum(g)
        y = CONTENT_TOP + max(0, ((CONTENT_BOTTOM - CONTENT_TOP) - total_h) / 2)

        ax = W / 2 if center else 0
        bx = 0 if center else MARGIN
        bw = W if center else CONTENT_W

        # Heldstead mark and wordmark block.
        wf = font("bold", 46)
        text_w = wf.getlength(WORDMARK)
        gap_mark = 20
        block_w = mark + gap_mark + text_w
        x0 = (CARD_W - block_w) / 2 if center else 0
        mark_y = (word_h - mark) / 2

        def paint_word(d):
            d.rounded_rectangle([x0 - 3, mark_y - 3, x0 + mark + 2, mark_y + mark + 2],
                                radius=int(round(mark * 224 / 1024)) + 3, outline=rgba(th["border"]), width=2)
            draw_mark(d, x0, mark_y, mark)
            d.text((x0 + mark + gap_mark, word_h / 2 - 2), WORDMARK, font=wf, fill=rgba(th["text"]), anchor="lm")

        a = ease_out(progress(t, 0.18, 0.4))
        self._block(layer, CARD_X, y, CARD_W, word_h, a, (1 - a) * 24, paint_word)
        y += word_h + g[0]

        # Headline.
        a = ease_out(progress(t, 0.34, 0.45))
        self._block(layer, bx, y, bw, head_h, a, (1 - a) * 28, lambda d: draw_lines(d, hlines, hf, ax, 0, rgba(th["text"]), 1.08, anchor_x="m" if center else "l"))
        y += head_h
        if sub:
            y += g[1]
            a = ease_out(progress(t, 0.52, 0.45))
            self._block(layer, bx, y, bw, sub_h, a, (1 - a) * 24, lambda d: draw_lines(d, slines, sf, ax, 0, rgba(th["body"]), 1.3, anchor_x="m" if center else "l"))
            y += sub_h
        y += g[2]

        # Contact panel: email, WhatsApp link, shop link. No phone number.
        rows = [
            ("mail", self.email),
            ("chat", f"WhatsApp {self.whatsapp}"),
            ("globe", f"Shop {self.shop}"),
        ]

        def paint_panel(d):
            d.rounded_rectangle([0, 0, CARD_W - 1, panel_h - 1], radius=34, fill=rgba(th["card"]), outline=rgba(th["accent"]), width=3)
            fnt = font("semibold", 38)
            longest = max(fnt.getlength(text) for _, text in rows)
            while longest > CARD_W - 164 and fnt.size > 26:
                fnt = font("semibold", fnt.size - 2)
                longest = max(fnt.getlength(text) for _, text in rows)
            icx = 68
            c = rgba(th["accent"])
            for i, (icon, text) in enumerate(rows):
                ry = panel_h * (0.2 + i * 0.3)
                if i:
                    ly = panel_h * (0.05 + i * 0.3)
                    d.line([(36, ly), (CARD_W - 36, ly)], fill=rgba(th["secondary"]), width=2)
                draw_icon(d, icon, icx, ry, 42, c, width=6)
                d.text((122, ry), text, font=fnt, fill=rgba(th["text"]), anchor="lm")

        a = ease_out(progress(t, 0.70, 0.45))
        self._block(layer, CARD_X, y, CARD_W, panel_h, a, (1 - a) * 26, paint_panel)
        y += panel_h

        # CTA pill.
        if cta:
            y += g[3]
            a = ease_out(progress(t, 0.90, 0.42))

            def paint_pill(d, w=pill_w):
                d.rounded_rectangle([0, 0, w - 1, pill_h - 1], radius=pill_h // 2, fill=rgba(th["accent"]))
                d.text((w / 2, pill_h / 2 - 2), cta, font=cta_f, fill=rgba(th["accent_ink"]), anchor="mm")

            px = (W - pill_w) / 2 if center else MARGIN
            self._block(layer, px, y, pill_w, pill_h, a, (1 - a) * 26, paint_pill)
            y += pill_h
        if tagline:
            y += g[4]
            a = ease_out(progress(t, 1.06, 0.42))
            self._block(layer, bx, y, bw, tag_h, a, 0, lambda d: draw_lines(d, tlines, tf, ax, 0, rgba(th["muted"]), 1.25, anchor_x="m" if center else "l"))


# ---------------------------------------------------------------------- encoding
def ffmpeg_bin() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError(
            "ffmpeg was not found. Install it first (see README) and run the command again. "
            "Windows: winget install Gyan.FFmpeg. macOS: brew install ffmpeg. Linux: sudo apt install ffmpeg."
        )
    return path


def render_video(
    reel: dict,
    out_path: str | Path,
    fps: int = FPS,
    crf: int = 20,
    preset: str = "medium",
    theme: dict | None = None,
    progress_cb=None,
) -> Path:
    """Render a reel dict to a silent H.264 MP4. Returns the output path."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    renderer = ReelRenderer(reel, fps=fps, theme=theme)
    total_frames = renderer.frame_count()

    cmd = [
        ffmpeg_bin(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        "-an",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
        "-movflags", "+faststart",
        "-metadata", "title=Heldstead Reel",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for n in range(total_frames):
            t = n / fps
            frame = renderer.frame(t)
            proc.stdin.write(frame.tobytes())
            if progress_cb and (n % 15 == 0 or n == total_frames - 1):
                progress_cb(n + 1, total_frames)
    finally:
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
        stderr = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        code = proc.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed (exit {code}):\n{stderr.strip()}")
    return out_path


def render_still(reel: dict, at: float, out_png: str | Path, theme: dict | None = None) -> Path:
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    renderer = ReelRenderer(reel, theme=theme)
    renderer.still(at).save(out_png)
    return out_png
