#!/usr/bin/env python3
"""Render a 1080x1920 (9:16) whiteboard hand-writing animation synced to narration audio."""

from __future__ import annotations

import math
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


W, H = 1080, 1920
HAND_TIP = (133, 194)  # Exact marker tip pixel in assets/whiteboard_hand.png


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

    # Subtle dot grid
    for y in range(220, H - 120, 48):
        for x in range(60, W - 40, 48):
            draw.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(224, 220, 210))

    # Top accent bar & brand header
    draw.rectangle([0, 0, W, 16], fill=(2, 132, 199))
    if brand:
        h_font = load_handwriting_font(36)
        draw.text((72, 82), brand, font=h_font, fill=(2, 132, 199))
        draw.line([(72, 150), (W - 72, 150)], fill=(203, 213, 225), width=4)

    return bg


def render_whiteboard_scene(
    text: str,
    brand: str,
    duration: float,
    wav_path: Path,
    out_mp4: Path,
    hand_path: Path,
    fps: int = 24,
) -> None:
    """Pipe progressive hand-writing frames directly into ffmpeg + mux with wav_path."""
    bg = create_whiteboard_bg(brand)
    hand = Image.open(hand_path).convert("RGBA") if hand_path.exists() else None

    font = load_handwriting_font(56)
    lines = textwrap.wrap(text.strip(), width=24)
    if not lines:
        lines = [" "]

    line_height = 84
    total_text_h = len(lines) * line_height
    start_y = max(230, (H - total_text_h) // 2 - 40)
    start_x = 84

    # Precompute cumulative character positions for smooth tip tracking
    char_positions: list[tuple[int, int, int, str]] = []  # (line_idx, char_idx, tip_x, tip_y_base)
    probe_draw = ImageDraw.Draw(bg)
    for li, line in enumerate(lines):
        y_pos = start_y + li * line_height
        for ci in range(1, len(line) + 1):
            prefix = line[:ci]
            bbox = probe_draw.textbbox((start_x, y_pos), prefix, font=font)
            tip_x = bbox[2] + 4
            tip_y = y_pos + 46
            char_positions.append((li, ci, tip_x, tip_y))

    total_chars = max(1, len(char_positions))
    total_frames = max(1, int(round(duration * fps)))
    write_frames = max(1, int(total_frames * 0.88))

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
            progress = min(1.0, f / max(1, write_frames - 1))
            chars_shown = max(1, int(round(progress * total_chars)))
            li_cur, ci_cur, tip_x, tip_y = char_positions[min(chars_shown - 1, total_chars - 1)]

            frame = bg.copy()
            draw = ImageDraw.Draw(frame)

            # Draw completed lines and partial current line
            for li in range(li_cur):
                color = (2, 132, 199) if li == 0 else (30, 41, 59)
                draw.text((start_x, start_y + li * line_height), lines[li], font=font, fill=color)

            cur_color = (2, 132, 199) if li_cur == 0 else (30, 41, 59)
            draw.text((start_x, start_y + li_cur * line_height), lines[li_cur][:ci_cur], font=font, fill=cur_color)

            # Overlay marker hand while writing
            if hand is not None and f < write_frames:
                bob_y = int(round(5 * math.sin(f * 0.9)))
                bob_x = int(round(3 * math.cos(f * 0.7)))
                paste_x = tip_x - HAND_TIP[0] + bob_x
                paste_y = tip_y - HAND_TIP[1] + bob_y
                frame_rgba = frame.convert("RGBA")
                frame_rgba.paste(hand, (paste_x, paste_y), hand)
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
