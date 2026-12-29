#!/usr/bin/env python3
"""Render a 1080x1920 (9:16) InstaDoodle-style whiteboard animation with dynamic 1-3 word captions."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps


W, H = 1080, 1920
HAND_TIP = (133, 194)

BLACK = (15, 15, 15)
PURPLE = (122, 66, 244)
NEON_GREEN = (43, 255, 43)
WARM_YELLOW = (255, 212, 38)
WHITE = (255, 255, 255)


def load_font(size: int, style: str = "caption") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a heavy display font for captions or marker font for whiteboard labels."""
    if style == "hand":
        candidates = [
            "/System/Library/Fonts/Supplemental/ChalkboardSE.ttc",
            "/System/Library/Fonts/Supplemental/Comic Sans MS Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/Supplemental/Arial Black.ttf",
            "/System/Library/Fonts/Supplemental/Impact.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def pick_doodle_kind(text: str, explicit: str | None = None) -> str:
    """Choose a doodle illustration matching the scene narration."""
    if explicit:
        return explicit
    t = text.lower()
    if any(k in t for k in ("confus", "complicat", "hard", "jargon", "translate", "simple", "easy")):
        return "complicated_to_easy"
    if any(k in t for k in ("imagine", "think", "wonder", "why", "question", "beginner")):
        return "thinking_person"
    if any(k in t for k in ("code", "python", "script", "laptop", "terminal", "colab", "build")):
        return "laptop_code"
    if any(k in t for k in ("opportunity", "job", "scholarship", "fellowship", "apply", "grow", "follow", "launch")):
        return "rocket_launch"
    if any(k in t for k in ("step", "list", "check", "practice", "habit", "rule", "done")):
        return "checklist_steps"
    if any(k in t for k in ("ai", "brain", "model", "agent", "neural", "smart")):
        return "brain_nodes"
    if any(k in t for k in ("tip", "secret", "idea", "analogy", "trick", "example")):
        return "idea_lightbulb"
    return "smiling_presenter"


def extract_keyword(text: str) -> str:
    """Pick 1 short punchy keyword from narration to hand-write on the board."""
    stop = {"about", "there", "their", "these", "those", "which", "where", "would", "could", "should", "actually", "really", "every", "thing", "people"}
    words = [w.strip(".,!?;:'\"()") for w in text.split()]
    candidates = [w for w in words if len(w) >= 4 and w.lower() not in stop and w.isalpha()]
    return (candidates[0] if candidates else "AI").lower()


def _arc_pts(cx: int, cy: int, rx: int, ry: int, start_deg: float, end_deg: float, steps: int = 12) -> list[dict]:
    """Approximate an arc with smooth polyline strokes for progressive drawing."""
    out = []
    pts = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * (i / steps))
        pts.append((int(cx + rx * math.cos(a)), int(cy + ry * math.sin(a))))
    for i in range(steps):
        out.append({"type": "line", "pts": (*pts[i], *pts[i + 1]), "color": BLACK, "width": 8})
    return out


def _arrow(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int] = BLACK, width: int = 8) -> list[dict]:
    ang = math.atan2(y1 - y0, x1 - x0)
    h = 26
    return [
        {"type": "line", "pts": (x0, y0, x1, y1), "color": color, "width": width},
        {"type": "line", "pts": (x1, y1, int(x1 + h * math.cos(ang + 2.5)), int(y1 + h * math.sin(ang + 2.5))), "color": color, "width": width},
        {"type": "line", "pts": (x1, y1, int(x1 + h * math.cos(ang - 2.5)), int(y1 + h * math.sin(ang - 2.5))), "color": color, "width": width},
    ]


def build_doodle_strokes(kind: str, keyword: str) -> list[dict]:
    """Build clean 2D black-on-white vector doodle strokes + purple accent word."""
    s: list[dict] = []

    if kind == "complicated_to_easy":
        # Visual-only: tangled squiggle -> curved loop arrow -> lightbulb
        s.extend([
            {"type": "line", "pts": (130, 520, 210, 460), "color": BLACK, "width": 8},
            {"type": "line", "pts": (210, 460, 270, 560), "color": BLACK, "width": 8},
            {"type": "line", "pts": (270, 560, 340, 450), "color": BLACK, "width": 8},
            {"type": "line", "pts": (340, 450, 410, 550), "color": BLACK, "width": 8},
        ])
        s.extend(_arc_pts(530, 420, 230, 150, 195, 345, steps=10))
        s.extend(_arrow(735, 345, 760, 385, BLACK, 8))
        s.extend(_arc_pts(790, 510, 95, 95, 130, 410, steps=12))
        s.extend([
            {"type": "line", "pts": (750, 600, 830, 600), "color": BLACK, "width": 8},
            {"type": "line", "pts": (755, 628, 825, 628), "color": BLACK, "width": 8},
            {"type": "line", "pts": (790, 385, 790, 335), "color": PURPLE, "width": 8},
            {"type": "line", "pts": (900, 450, 950, 425), "color": PURPLE, "width": 8},
            {"type": "line", "pts": (680, 450, 630, 425), "color": PURPLE, "width": 8},
        ])

    elif kind == "thinking_person":
        s.extend(_arc_pts(470, 480, 115, 125, 0, 360, steps=14))
        s.extend(_arc_pts(430, 460, 12, 12, 0, 360, steps=6))
        s.extend(_arc_pts(510, 460, 12, 12, 0, 360, steps=6))
        s.append({"type": "line", "pts": (445, 535, 505, 530), "color": BLACK, "width": 7})
        s.extend(_arc_pts(470, 820, 210, 190, 195, 345, steps=10))
        s.extend([
            {"type": "line", "pts": (320, 740, 380, 595), "color": BLACK, "width": 9},
            {"type": "line", "pts": (380, 595, 435, 595), "color": BLACK, "width": 9},
        ])
        s.extend(_arc_pts(740, 350, 55, 55, 180, 430, steps=8))
        s.append({"type": "line", "pts": (740, 405, 740, 455), "color": PURPLE, "width": 10})
        s.extend(_arc_pts(740, 485, 8, 8, 0, 360, steps=6))

    elif kind == "laptop_code":
        s.extend([
            {"type": "line", "pts": (240, 380, 840, 380), "color": BLACK, "width": 9},
            {"type": "line", "pts": (840, 380, 840, 720), "color": BLACK, "width": 9},
            {"type": "line", "pts": (840, 720, 240, 720), "color": BLACK, "width": 9},
            {"type": "line", "pts": (240, 720, 240, 380), "color": BLACK, "width": 9},
            {"type": "line", "pts": (240, 720, 150, 830), "color": BLACK, "width": 9},
            {"type": "line", "pts": (150, 830, 930, 830), "color": BLACK, "width": 9},
            {"type": "line", "pts": (930, 830, 840, 720), "color": BLACK, "width": 9},
            {"type": "line", "pts": (440, 500, 380, 550), "color": PURPLE, "width": 9},
            {"type": "line", "pts": (380, 550, 440, 600), "color": PURPLE, "width": 9},
            {"type": "line", "pts": (570, 485, 510, 615), "color": PURPLE, "width": 9},
            {"type": "line", "pts": (640, 500, 700, 550), "color": PURPLE, "width": 9},
            {"type": "line", "pts": (700, 550, 640, 600), "color": PURPLE, "width": 9},
        ])

    elif kind == "rocket_launch":
        s.extend([
            {"type": "line", "pts": (540, 260, 440, 450), "color": BLACK, "width": 9},
            {"type": "line", "pts": (540, 260, 640, 450), "color": BLACK, "width": 9},
            {"type": "line", "pts": (440, 450, 440, 680), "color": BLACK, "width": 9},
            {"type": "line", "pts": (640, 450, 640, 680), "color": BLACK, "width": 9},
            {"type": "line", "pts": (440, 680, 640, 680), "color": BLACK, "width": 9},
            {"type": "line", "pts": (440, 580, 360, 690), "color": BLACK, "width": 8},
            {"type": "line", "pts": (360, 690, 440, 680), "color": BLACK, "width": 8},
            {"type": "line", "pts": (640, 580, 720, 690), "color": BLACK, "width": 8},
            {"type": "line", "pts": (720, 690, 640, 680), "color": BLACK, "width": 8},
        ])
        s.extend(_arc_pts(540, 490, 48, 48, 0, 360, steps=10))
        s.extend([
            {"type": "line", "pts": (490, 690, 540, 810), "color": PURPLE, "width": 9},
            {"type": "line", "pts": (590, 690, 540, 810), "color": PURPLE, "width": 9},
        ])

    elif kind == "checklist_steps":
        s.extend([
            {"type": "line", "pts": (270, 310, 810, 310), "color": BLACK, "width": 9},
            {"type": "line", "pts": (810, 310, 810, 820), "color": BLACK, "width": 9},
            {"type": "line", "pts": (810, 820, 270, 820), "color": BLACK, "width": 9},
            {"type": "line", "pts": (270, 820, 270, 310), "color": BLACK, "width": 9},
        ])
        for row_y in (430, 565, 700):
            s.extend([
                {"type": "line", "pts": (330, row_y, 360, row_y + 30), "color": PURPLE, "width": 9},
                {"type": "line", "pts": (360, row_y + 30, 415, row_y - 25), "color": PURPLE, "width": 9},
                {"type": "line", "pts": (455, row_y + 5, 740, row_y + 5), "color": BLACK, "width": 8},
            ])

    elif kind == "brain_nodes":
        s.extend(_arc_pts(420, 470, 140, 140, 90, 290, steps=10))
        s.extend(_arc_pts(660, 470, 140, 140, -110, 90, steps=10))
        s.extend(_arc_pts(540, 380, 120, 95, 190, 350, steps=8))
        s.append({"type": "line", "pts": (420, 610, 660, 610), "color": BLACK, "width": 8})
        nodes = [(430, 470), (540, 410), (650, 470), (540, 530)]
        for i in range(len(nodes)):
            n0, n1 = nodes[i], nodes[(i + 1) % len(nodes)]
            s.append({"type": "line", "pts": (*n0, *n1), "color": PURPLE, "width": 6})
        for nx, ny in nodes:
            s.extend(_arc_pts(nx, ny, 22, 22, 0, 360, steps=6))

    elif kind == "idea_lightbulb":
        s.extend(_arc_pts(540, 480, 130, 130, 130, 410, steps=14))
        s.extend([
            {"type": "line", "pts": (480, 595, 600, 595), "color": BLACK, "width": 9},
            {"type": "line", "pts": (485, 630, 595, 630), "color": BLACK, "width": 9},
            {"type": "line", "pts": (495, 665, 585, 665), "color": BLACK, "width": 9},
            {"type": "line", "pts": (540, 300, 540, 235), "color": PURPLE, "width": 8},
            {"type": "line", "pts": (375, 365, 320, 320), "color": PURPLE, "width": 8},
            {"type": "line", "pts": (705, 365, 760, 320), "color": PURPLE, "width": 8},
            {"type": "line", "pts": (350, 480, 280, 480), "color": PURPLE, "width": 8},
            {"type": "line", "pts": (730, 480, 800, 480), "color": PURPLE, "width": 8},
        ])

    else:  # smiling_presenter
        s.extend(_arc_pts(540, 420, 110, 120, 0, 360, steps=14))
        s.extend(_arc_pts(500, 405, 11, 11, 0, 360, steps=6))
        s.extend(_arc_pts(580, 405, 11, 11, 0, 360, steps=6))
        s.extend(_arc_pts(540, 455, 45, 28, 15, 165, steps=6))
        s.extend(_arc_pts(540, 730, 210, 175, 195, 345, steps=10))
        s.extend([
            {"type": "line", "pts": (220, 770, 860, 770), "color": BLACK, "width": 8},
            {"type": "line", "pts": (240, 805, 840, 805), "color": BLACK, "width": 7},
            {"type": "line", "pts": (260, 840, 820, 840), "color": BLACK, "width": 7},
        ])

    return s


def draw_stroke(draw: ImageDraw.ImageDraw, stroke: dict, frac: float, hand_font_cache: dict) -> tuple[int, int]:
    """Draw fraction (0..1) of a stroke and return pen-tip (x, y)."""
    if stroke["type"] == "line":
        x0, y0, x1, y1 = stroke["pts"]
        cx = int(round(x0 + (x1 - x0) * frac))
        cy = int(round(y0 + (y1 - y0) * frac))
        draw.line([(x0, y0), (cx, cy)], fill=stroke["color"], width=stroke.get("width", 8))
        return cx, cy

    sz = stroke.get("size", 76)
    if sz not in hand_font_cache:
        hand_font_cache[sz] = load_font(sz, style="hand")
    fnt = hand_font_cache[sz]
    px, py = stroke["pos"]
    txt = stroke["text"]
    sub = txt[: max(1, int(round(len(txt) * frac)))]
    draw.text((px, py), sub, font=fnt, fill=stroke["color"], anchor="mm")
    bbox = draw.textbbox((px, py), sub, font=fnt, anchor="mm")
    return bbox[2] + 4, py + 14


def split_caption_chunks(narration: str) -> list[tuple[str, int]]:
    """Split narration into punchy 1-3 word ALL-CAPS chunks with the index of the highlighted word."""
    words = [w.upper() for w in narration.strip().split()]
    chunks: list[tuple[str, int]] = []
    i = 0
    while i < len(words):
        step = 2 if (i % 4 == 0 and i + 2 <= len(words)) else min(3, len(words) - i)
        grp = words[i : i + step]
        # Highlight the longest meaningful word in the chunk
        hl_idx = max(range(len(grp)), key=lambda idx: len(grp[idx].strip(".,!?")))
        chunks.append((" ".join(grp), hl_idx))
        i += step
    return chunks or [("GO LEGIT TECH", 0)]


def draw_dynamic_caption(frame: Image.Image, chunk_text: str, hl_idx: int, cap_font: ImageFont.FreeTypeFont) -> None:
    """Draw bold ALL-CAPS bottom-center caption with thick black outline + neon green/yellow highlight."""
    draw = ImageDraw.Draw(frame)
    words = chunk_text.split()
    space_w = draw.textbbox((0, 0), " ", font=cap_font)[2]
    word_widths = [draw.textbbox((0, 0), w, font=cap_font)[2] for w in words]
    total_w = sum(word_widths) + space_w * max(0, len(words) - 1)

    # Wrap to 2 lines if wider than safe width
    y_base = int(H * 0.77)
    if total_w > W - 120 and len(words) > 1:
        mid = len(words) // 2
        lines = [(words[:mid], 0), (words[mid:], mid)]
    else:
        lines = [(words, 0)]

    for line_idx, (line_words, offset) in enumerate(lines):
        lw = sum(draw.textbbox((0, 0), w, font=cap_font)[2] for w in line_words) + space_w * max(0, len(line_words) - 1)
        x = (W - lw) // 2
        y = y_base + line_idx * 86
        for wi, w in enumerate(line_words):
            is_hl = (offset + wi) == hl_idx
            fill = NEON_GREEN if (is_hl and line_idx == 0) else (WARM_YELLOW if is_hl else WHITE)
            # Tight drop shadow + thick black stroke
            draw.text((x + 5, y + 6), w, font=cap_font, fill=BLACK)
            draw.text((x, y), w, font=cap_font, fill=fill, stroke_width=8, stroke_fill=BLACK)
            x += draw.textbbox((0, 0), w, font=cap_font)[2] + space_w


def make_whiteboard_sketch(image_path: Path, size: int = 820) -> Image.Image:
    """Convert any image into a clean black-ink whiteboard sketch on pure #FFFFFF."""
    im = Image.open(image_path).convert("L")
    w, h = im.size
    im = im.crop((0, 0, w, int(h * 0.90)))  # Trim bottom corner watermark if any
    im = ImageOps.fit(im, (size, size), method=Image.Resampling.LANCZOS)
    inv = ImageOps.invert(im)
    blur = inv.filter(ImageFilter.GaussianBlur(12))
    im_px = im.load()
    bl_px = blur.load()
    out = Image.new("L", (size, size), 255)
    out_px = out.load()
    for y in range(size):
        for x in range(size):
            b = bl_px[x, y]
            v = 255 if b >= 255 else min(255, (im_px[x, y] * 255) // (255 - b))
            out_px[x, y] = 255 if v > 235 else max(20, int(v * 0.72))
    return out.convert("RGB")


def render_whiteboard_scene(
    text: str,
    brand: str,
    duration: float,
    wav_path: Path,
    out_mp4: Path,
    hand_path: Path,
    diagram_kind: str | None = None,
    sketch_image: Path | None = None,
    fps: int = 24,
) -> None:
    """Render InstaDoodle-style pure-white doodle animation (custom sketch or vector) + dynamic captions."""
    bg = Image.new("RGB", (W, H), WHITE)
    hand = Image.open(hand_path).convert("RGBA") if hand_path.exists() else None

    use_sketch = sketch_image is not None and sketch_image.exists()
    sketch_img = make_whiteboard_sketch(sketch_image, size=820) if use_sketch else None
    sketch_ox, sketch_oy = (W - 820) // 2, 240

    if not use_sketch:
        kind = pick_doodle_kind(text, diagram_kind)
        strokes = build_doodle_strokes(kind, "")
        hand_font_cache: dict = {}
        total_strokes = max(1, len(strokes))

    cap_font = load_font(64, style="caption")
    chunks = split_caption_chunks(text)

    total_frames = max(1, int(round(duration * fps)))
    draw_end = max(1, int(total_frames * 0.72))

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(fps),
        "-i", "-",
        "-i", str(wav_path),
        "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "pcm_s16le",
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for f in range(total_frames):
            frame = bg.copy()
            d_prog = min(1.0, f / max(1, draw_end - 1))
            tip_x, tip_y = W + 300, H + 300

            if use_sketch and sketch_img is not None:
                # Progressive top-to-bottom sketch reveal with zig-zag hand motion
                reveal_h = max(1, int(round(820 * d_prog)))
                crop_part = sketch_img.crop((0, 0, 820, reveal_h))
                frame.paste(crop_part, (sketch_ox, sketch_oy))
                if f < draw_end:
                    sweep_x = int(410 + 260 * math.sin(f * 0.85))
                    tip_x = sketch_ox + sweep_x
                    tip_y = sketch_oy + reveal_h
            else:
                draw = ImageDraw.Draw(frame)
                exact_s = d_prog * total_strokes
                full_s = int(exact_s)
                for st in strokes[:full_s]:
                    draw_stroke(draw, st, 1.0, hand_font_cache)
                if f < draw_end and full_s < total_strokes:
                    part_frac = max(0.08, exact_s - full_s)
                    tip_x, tip_y = draw_stroke(draw, strokes[full_s], part_frac, hand_font_cache)

            if hand is not None and f < draw_end:
                bob_y = int(round(4 * math.sin(f * 0.9)))
                bob_x = int(round(3 * math.cos(f * 0.7)))
                frame_rgba = frame.convert("RGBA")
                frame_rgba.paste(hand, (tip_x - HAND_TIP[0] + bob_x, tip_y - HAND_TIP[1] + bob_y), hand)
                frame = frame_rgba.convert("RGB")

            chunk_idx = min(len(chunks) - 1, int((f / total_frames) * len(chunks)))
            chunk_text, hl_idx = chunks[chunk_idx]
            draw_dynamic_caption(frame, chunk_text, hl_idx, cap_font)

            if total_frames - f <= 3:
                tint = Image.new("RGB", (W, H), PURPLE)
                alpha = 0.15 * (4 - (total_frames - f))
                frame = Image.blend(frame, tint, alpha)

            proc.stdin.write(frame.tobytes())

        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg whiteboard encode failed ({ret}): {stderr}")
    except Exception:
        proc.kill()
        proc.wait()
        raise
