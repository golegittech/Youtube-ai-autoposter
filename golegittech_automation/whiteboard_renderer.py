#!/usr/bin/env python3
"""Render a 1080x1920 (9:16) whiteboard animation with real-time hand-drawn diagrams + text."""

from __future__ import annotations

import math
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


W, H = 1080, 1920
HAND_TIP = (133, 194)

INK_DARK = (30, 41, 59)
INK_BLUE = (2, 132, 199)
INK_GREEN = (22, 163, 74)
INK_AMBER = (217, 119, 6)
INK_PURPLE = (124, 58, 237)


def load_handwriting_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a clean, legible marker/handwriting-friendly font on macOS or Linux."""
    candidates = [
        "/System/Library/Fonts/Supplemental/ChalkboardSE.ttc",
        "/System/Library/Fonts/Supplemental/Comic Sans MS Bold.ttf",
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


def create_whiteboard_bg(brand: str) -> Image.Image:
    """Create a warm studio whiteboard background with subtle dot grid and show header."""
    bg = Image.new("RGB", (W, H), (250, 248, 242))
    draw = ImageDraw.Draw(bg)

    for y in range(210, H - 100, 48):
        for x in range(60, W - 40, 48):
            draw.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(224, 220, 210))

    draw.rectangle([0, 0, W, 16], fill=INK_BLUE)
    if brand:
        h_font = load_handwriting_font(36)
        draw.text((72, 76), brand, font=h_font, fill=INK_BLUE)
        draw.line([(72, 144), (W - 72, 144)], fill=(203, 213, 225), width=4)

    return bg


def pick_diagram_type(text: str, explicit: str | None = None) -> str:
    """Pick the best visual diagram type for a scene based on explicit tag or keywords."""
    if explicit:
        return explicit
    t = text.lower()
    if any(k in t for k in ("if ", "else", "decision", "choose", "guardrail", "check", "rule")):
        return "decision_tree"
    if any(k in t for k in ("loop", "repeat", "cycle", "retry", "every day", "streak")):
        return "loop_cycle"
    if any(k in t for k in ("box", "variable", "memory", "store", "label", "age =")):
        return "boxes_variables"
    if any(k in t for k in ("table", "data", "spreadsheet", "rows", "numbers", "compare", "sales")):
        return "table_data"
    if any(k in t for k in ("opportunity", "job", "scholarship", "fellowship", "apply", "grow", "follow", "save")):
        return "rocket_growth"
    if any(k in t for k in ("recipe", "step", "workflow", "pipeline", "function", "tool", "connect")):
        return "flowchart"
    if any(k in t for k in ("think", "imagine", "analogy", "tip", "secret", "example", "like a")):
        return "lightbulb_idea"
    return "brain_network"


def rect_strokes(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int], width: int = 7) -> list[dict]:
    """Return 4 line strokes forming a rectangle."""
    return [
        {"type": "line", "pts": (x0, y0, x1, y0), "color": color, "width": width},
        {"type": "line", "pts": (x1, y0, x1, y1), "color": color, "width": width},
        {"type": "line", "pts": (x1, y1, x0, y1), "color": color, "width": width},
        {"type": "line", "pts": (x0, y1, x0, y0), "color": color, "width": width},
    ]


def arrow_strokes(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int], width: int = 7) -> list[dict]:
    """Return shaft + arrowhead strokes."""
    ang = math.atan2(y1 - y0, x1 - x0)
    head = 24
    a1 = ang + math.pi * 0.8
    a2 = ang - math.pi * 0.8
    return [
        {"type": "line", "pts": (x0, y0, x1, y1), "color": color, "width": width},
        {"type": "line", "pts": (x1, y1, int(x1 + head * math.cos(a1)), int(y1 + head * math.sin(a1))), "color": color, "width": width},
        {"type": "line", "pts": (x1, y1, int(x1 + head * math.cos(a2)), int(y1 + head * math.sin(a2))), "color": color, "width": width},
    ]


def build_diagram_strokes(kind: str) -> list[dict]:
    """Generate ordered hand-drawn diagram strokes inside the top zone (y: 210..800)."""
    strokes: list[dict] = []

    if kind == "brain_network":
        # 3-layer neural network nodes + connections
        layers = [
            [(220, 340), (220, 500), (220, 660)],
            [(540, 290), (540, 440), (540, 590), (540, 720)],
            [(860, 410), (860, 590)],
        ]
        for l_idx in range(len(layers) - 1):
            for (x0, y0) in layers[l_idx]:
                for (x1, y1) in layers[l_idx + 1]:
                    strokes.append({"type": "line", "pts": (x0 + 42, y0, x1 - 42, y1), "color": (148, 163, 184), "width": 4})
        colors = [INK_BLUE, INK_PURPLE, INK_GREEN]
        for l_idx, pts in enumerate(layers):
            for (cx, cy) in pts:
                strokes.append({"type": "arc", "box": (cx - 42, cy - 42, cx + 42, cy + 42), "color": colors[l_idx], "width": 8})
        strokes.append({"type": "label", "pos": (220, 740), "text": "Input", "color": INK_BLUE})
        strokes.append({"type": "label", "pos": (540, 775), "text": "Thinking", "color": INK_PURPLE})
        strokes.append({"type": "label", "pos": (860, 670), "text": "Output", "color": INK_GREEN})

    elif kind == "flowchart":
        boxes = [(110, 410, 330, 560, "1. Input", INK_BLUE), (430, 410, 650, 560, "2. Process", INK_PURPLE), (750, 410, 970, 560, "3. Result", INK_GREEN)]
        for idx, (x0, y0, x1, y1, lbl, col) in enumerate(boxes):
            strokes.extend(rect_strokes(x0, y0, x1, y1, col, 8))
            strokes.append({"type": "label", "pos": ((x0 + x1) // 2, (y0 + y1) // 2), "text": lbl, "color": col})
            if idx < len(boxes) - 1:
                strokes.extend(arrow_strokes(x1 + 12, 485, boxes[idx + 1][0] - 12, 485, INK_DARK, 7))

    elif kind == "boxes_variables":
        # Two labeled storage boxes
        strokes.extend(rect_strokes(130, 360, 450, 580, INK_BLUE, 8))
        strokes.append({"type": "label", "pos": (290, 320), "text": "Box: age", "color": INK_BLUE})
        strokes.append({"type": "label", "pos": (290, 470), "text": "22", "color": INK_DARK})
        strokes.extend(rect_strokes(610, 360, 950, 580, INK_PURPLE, 8))
        strokes.append({"type": "label", "pos": (780, 320), "text": "Box: goal", "color": INK_PURPLE})
        strokes.append({"type": "label", "pos": (780, 470), "text": "'AI Builder'", "color": INK_DARK})
        strokes.extend(arrow_strokes(460, 470, 600, 470, INK_GREEN, 7))

    elif kind == "decision_tree":
        # Diamond check -> Yes / No branches
        cx, cy = 540, 330
        pts = [(cx, cy - 90), (cx + 130, cy), (cx, cy + 90), (cx - 130, cy)]
        for i in range(4):
            p0, p1 = pts[i], pts[(i + 1) % 4]
            strokes.append({"type": "line", "pts": (p0[0], p0[1], p1[0], p1[1]), "color": INK_AMBER, "width": 8})
        strokes.append({"type": "label", "pos": (cx, cy), "text": "If True?", "color": INK_AMBER})
        strokes.extend(arrow_strokes(cx - 110, cy + 60, 270, 540, INK_GREEN, 7))
        strokes.extend(rect_strokes(130, 550, 410, 680, INK_GREEN, 8))
        strokes.append({"type": "label", "pos": (270, 615), "text": "Do Path A", "color": INK_GREEN})
        strokes.extend(arrow_strokes(cx + 110, cy + 60, 810, 540, INK_BLUE, 7))
        strokes.extend(rect_strokes(670, 550, 950, 680, INK_BLUE, 8))
        strokes.append({"type": "label", "pos": (810, 615), "text": "Else Path B", "color": INK_BLUE})

    elif kind == "loop_cycle":
        strokes.append({"type": "arc", "box": (360, 290, 720, 650), "color": INK_BLUE, "width": 9})
        strokes.extend(arrow_strokes(690, 420, 720, 470, INK_BLUE, 8))
        strokes.extend(arrow_strokes(390, 520, 360, 470, INK_GREEN, 8))
        strokes.append({"type": "label", "pos": (540, 470), "text": "Repeat & Check", "color": INK_DARK})
        strokes.append({"type": "label", "pos": (540, 710), "text": "Fast • Zero Typos", "color": INK_PURPLE})

    elif kind == "table_data":
        # 3x3 hand-drawn data table + magnifying circle
        strokes.extend(rect_strokes(160, 280, 900, 680, INK_DARK, 8))
        strokes.append({"type": "line", "pts": (160, 390, 900, 390), "color": INK_BLUE, "width": 7})
        strokes.append({"type": "line", "pts": (160, 535, 900, 535), "color": (148, 163, 184), "width": 5})
        strokes.append({"type": "line", "pts": (410, 280, 410, 680), "color": (148, 163, 184), "width": 5})
        strokes.append({"type": "line", "pts": (660, 280, 660, 680), "color": (148, 163, 184), "width": 5})
        strokes.append({"type": "label", "pos": (285, 335), "text": "Item", "color": INK_BLUE})
        strokes.append({"type": "label", "pos": (535, 335), "text": "Value", "color": INK_BLUE})
        strokes.append({"type": "label", "pos": (780, 335), "text": "Trend", "color": INK_BLUE})
        strokes.append({"type": "arc", "box": (720, 520, 880, 680), "color": INK_AMBER, "width": 9})
        strokes.append({"type": "line", "pts": (860, 660, 950, 750), "color": INK_AMBER, "width": 11})

    elif kind == "rocket_growth":
        # Rising bars + upward growth arrow
        bars = [(180, 600, 290, 710), (350, 510, 460, 710), (520, 410, 630, 710), (690, 290, 800, 710)]
        cols = [INK_BLUE, INK_BLUE, INK_PURPLE, INK_GREEN]
        for (x0, y0, x1, y1), col in zip(bars, cols):
            strokes.extend(rect_strokes(x0, y0, x1, y1, col, 7))
        strokes.extend(arrow_strokes(190, 560, 850, 240, INK_AMBER, 9))
        strokes.append({"type": "label", "pos": (540, 760), "text": "Level Up Daily", "color": INK_GREEN})

    else:  # lightbulb_idea
        strokes.append({"type": "arc", "box": (410, 270, 670, 530), "color": INK_AMBER, "width": 9})
        strokes.extend(rect_strokes(475, 530, 605, 620, INK_DARK, 7))
        strokes.append({"type": "line", "pts": (485, 650, 595, 650), "color": INK_DARK, "width": 8})
        rays = [(540, 235, 540, 190), (365, 320, 315, 285), (715, 320, 765, 285), (355, 450, 295, 450), (725, 450, 785, 450)]
        for r in rays:
            strokes.append({"type": "line", "pts": r, "color": INK_AMBER, "width": 7})
        strokes.append({"type": "label", "pos": (540, 400), "text": "Key Idea!", "color": INK_BLUE})

    return strokes


def draw_partial_stroke(
    draw: ImageDraw.ImageDraw,
    stroke: dict,
    frac: float,
    label_font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> tuple[int, int]:
    """Draw a fraction (0..1) of one stroke and return the current pen-tip (x, y)."""
    stype = stroke["type"]
    color = stroke["color"]
    width = stroke.get("width", 7)

    if stype == "line":
        x0, y0, x1, y1 = stroke["pts"]
        cx = int(round(x0 + (x1 - x0) * frac))
        cy = int(round(y0 + (y1 - y0) * frac))
        draw.line([(x0, y0), (cx, cy)], fill=color, width=width)
        return cx, cy

    if stype == "arc":
        x0, y0, x1, y1 = stroke["box"]
        end_deg = -90 + 360 * frac
        draw.arc([x0, y0, x1, y1], start=-90, end=end_deg, fill=color, width=width)
        rad = math.radians(end_deg)
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        cx = int(round((x0 + x1) / 2 + rx * math.cos(rad)))
        cy = int(round((y0 + y1) / 2 + ry * math.sin(rad)))
        return cx, cy

    # label
    px, py = stroke["pos"]
    txt = stroke["text"]
    chars = max(1, int(round(len(txt) * frac)))
    sub = txt[:chars]
    draw.text((px, py), sub, font=label_font, fill=color, anchor="mm")
    bbox = draw.textbbox((px, py), sub, font=label_font, anchor="mm")
    return bbox[2] + 4, py + 12


def render_whiteboard_scene(
    text: str,
    brand: str,
    duration: float,
    wav_path: Path,
    out_mp4: Path,
    hand_path: Path,
    diagram_kind: str | None = None,
    fps: int = 24,
) -> None:
    """Pipe progressive hand-drawn diagram + hand-written text frames into ffmpeg."""
    bg = create_whiteboard_bg(brand)
    hand = Image.open(hand_path).convert("RGBA") if hand_path.exists() else None

    kind = pick_diagram_type(text, diagram_kind)
    strokes = build_diagram_strokes(kind)
    label_font = load_handwriting_font(38)

    font = load_handwriting_font(50)
    lines = textwrap.wrap(text.strip(), width=26) or [" "]
    line_height = 74
    start_x = 84
    start_y = 870

    # Precompute cumulative character positions in the bottom half
    char_positions: list[tuple[int, int, int, int]] = []
    probe_draw = ImageDraw.Draw(bg)
    for li, line in enumerate(lines):
        y_pos = start_y + li * line_height
        for ci in range(1, len(line) + 1):
            bbox = probe_draw.textbbox((start_x, y_pos), line[:ci], font=font)
            char_positions.append((li, ci, bbox[2] + 4, y_pos + 40))

    total_chars = max(1, len(char_positions))
    total_strokes = max(1, len(strokes))
    total_frames = max(1, int(round(duration * fps)))
    diagram_end = max(1, int(total_frames * 0.42))
    text_end = max(diagram_end + 1, int(total_frames * 0.90))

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
            draw = ImageDraw.Draw(frame)
            tip_x, tip_y = W + 200, H + 200
            show_hand = f < text_end

            if f < diagram_end:
                d_prog = min(1.0, f / max(1, diagram_end - 1))
                exact_s = d_prog * total_strokes
                full_s = int(exact_s)
                for s in strokes[:full_s]:
                    draw_partial_stroke(draw, s, 1.0, label_font)
                if full_s < total_strokes:
                    part_frac = max(0.08, exact_s - full_s)
                    tip_x, tip_y = draw_partial_stroke(draw, strokes[full_s], part_frac, label_font)
                else:
                    tip_x, tip_y = draw_partial_stroke(draw, strokes[-1], 1.0, label_font)
            else:
                # Draw complete diagram
                for s in strokes:
                    draw_partial_stroke(draw, s, 1.0, label_font)

                # Progressively write bottom text
                t_prog = min(1.0, (f - diagram_end) / max(1, text_end - diagram_end - 1))
                chars_shown = max(1, int(round(t_prog * total_chars)))
                li_cur, ci_cur, tip_x, tip_y = char_positions[min(chars_shown - 1, total_chars - 1)]

                for li in range(li_cur):
                    color = INK_BLUE if li == 0 else INK_DARK
                    draw.text((start_x, start_y + li * line_height), lines[li], font=font, fill=color)
                cur_color = INK_BLUE if li_cur == 0 else INK_DARK
                draw.text((start_x, start_y + li_cur * line_height), lines[li_cur][:ci_cur], font=font, fill=cur_color)

            if hand is not None and show_hand:
                bob_y = int(round(4 * math.sin(f * 0.9)))
                bob_x = int(round(3 * math.cos(f * 0.7)))
                frame_rgba = frame.convert("RGBA")
                frame_rgba.paste(hand, (tip_x - HAND_TIP[0] + bob_x, tip_y - HAND_TIP[1] + bob_y), hand)
                frame = frame_rgba.convert("RGB")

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
