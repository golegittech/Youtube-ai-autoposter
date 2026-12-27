#!/usr/bin/env python3
"""Build a 1080x1920 (9:16) educational Reel/Short .mp4 with studio-mastered audio."""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

_PYLIBS = Path(__file__).resolve().parent / ".pylibs"
if _PYLIBS.exists():
    sys.path.insert(0, str(_PYLIBS))

from PIL import Image, ImageDraw, ImageFont, ImageOps


W, H = 1080, 1920


def run(cmd: list[str]) -> str:
    """Run a subprocess command and return stdout, raising on failure."""
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def get_duration(media_path: Path) -> float:
    """Return media duration in seconds using ffprobe."""
    out = run([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ])
    return float(out)


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a clean bold sans-serif font on macOS, falling back to default."""
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/SFNS.ttf",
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


def render_captioned_frame(
    image_path: Path,
    caption: str,
    brand: str,
    out_path: Path,
) -> None:
    """Resize/crop image to 1080x1920 and burn in a crisp mobile-friendly caption card."""
    base = Image.open(image_path).convert("RGBA")
    canvas = ImageOps.fit(base, (W, H), method=Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if brand:
        brand_font = load_font(34)
        bbox = draw.textbbox((0, 0), brand, font=brand_font)
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        px, py = 32, 16
        rx0 = (W - bw) // 2 - px
        ry0 = 90
        draw.rounded_rectangle(
            [rx0, ry0, rx0 + bw + 2 * px, ry0 + bh + 2 * py],
            radius=28,
            fill=(10, 18, 36, 185),
            outline=(56, 189, 248, 180),
            width=2,
        )
        draw.text((rx0 + px, ry0 + py - 4), brand, font=brand_font, fill=(224, 242, 254, 255))

    wrapped = "\n".join(textwrap.wrap(caption.strip(), width=26))
    cap_font = load_font(54)
    tbbox = draw.multiline_textbbox((0, 0), wrapped, font=cap_font, spacing=16, align="center")
    tw, th = tbbox[2] - tbbox[0], tbbox[3] - tbbox[1]
    pad_x, pad_y = 44, 34
    box_w = min(W - 96, tw + 2 * pad_x)
    x0 = (W - box_w) // 2
    y0 = int(H * 0.68)
    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + th + 2 * pad_y],
        radius=30,
        fill=(8, 12, 24, 200),
        outline=(56, 189, 248, 140),
        width=2,
    )
    draw.multiline_text(
        (W // 2, y0 + pad_y),
        wrapped,
        font=cap_font,
        fill=(255, 255, 255, 255),
        spacing=16,
        align="center",
        anchor="ma",
    )

    final = Image.alpha_composite(canvas, overlay).convert("RGB")
    final.save(out_path, quality=95)


async def generate_edge_tts(text: str, voice: str, rate_str: str, out_mp3: Path) -> None:
    """Generate natural neural TTS audio using edge-tts with automatic voice fallback."""
    import edge_tts

    candidates = [voice, "en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural", "en-US-GuyNeural"]
    seen: list[str] = []
    for v in candidates:
        if v and v not in seen:
            seen.append(v)

    last_err: Exception | None = None
    for v in seen:
        try:
            communicate = edge_tts.Communicate(text, voice=v, rate=rate_str)
            await communicate.save(str(out_mp3))
            return
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"All edge-tts voices failed: {last_err}")


def master_voice_audio(src_audio: Path, wav_path: Path) -> None:
    """Apply warm podcast/broadcast EQ, compression, and 48kHz stereo padding."""
    af = (
        "highpass=f=80,"
        "equalizer=f=200:t=q:w=1.2:g=2.2,"
        "equalizer=f=3500:t=q:w=1.5:g=1.5,"
        "acompressor=threshold=-18dB:ratio=3:attack=10:release=120,"
        "apad=pad_dur=0.35"
    )
    run([
        "ffmpeg", "-y", "-i", str(src_audio),
        "-af", af,
        "-ar", "48000", "-ac", "2",
        str(wav_path),
    ])


def generate_ambient_bed(duration: float, out_wav: Path) -> None:
    """Synthesize a warm, copyright-free low-volume ambient tech synth pad."""
    fade_out_start = max(0.0, duration - 2.0)
    # Soft warm A-minor9 chord (A2=110, E3=164.81, B3=246.94, C4=261.63) low-passed
    expr = (
        "0.28*sin(2*PI*110*t) + "
        "0.22*sin(2*PI*164.81*t) + "
        "0.18*sin(2*PI*246.94*t) + "
        "0.16*sin(2*PI*261.63*t)"
    )
    af = (
        f"lowpass=f=400,"
        f"volume=0.04,"
        f"afade=t=in:st=0:d=1.5,"
        f"afade=t=out:st={fade_out_start:.2f}:d=2.0"
    )
    run([
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"aevalsrc='{expr}':s=48000:d={duration:.3f}",
        "-af", af,
        "-ar", "48000", "-ac", "2",
        str(out_wav),
    ])


def build_scene_clip(
    scene: dict,
    idx: int,
    tmp_dir: Path,
    brand: str,
    tts_engine: str,
    voice: str | None,
    rate: int,
    edge_rate: str,
    fps: int = 30,
) -> Path:
    """Render one scene (captioned image + mastered narration audio) to an .mp4 clip."""
    image_path = Path(scene["image"]).expanduser().resolve()
    if not image_path.exists():
        raise FileNotFoundError(f"Scene {idx} image not found: {image_path}")

    narration = scene["narration"].strip()
    caption = (scene.get("caption") or narration).strip()

    frame_path = tmp_dir / f"frame_{idx:02d}.jpg"
    render_captioned_frame(image_path, caption, brand, frame_path)

    wav_path = tmp_dir / f"scene_{idx:02d}.wav"
    clip_path = tmp_dir / f"scene_{idx:02d}.mp4"

    if scene.get("audio"):
        src_audio = Path(scene["audio"]).expanduser().resolve()
        if not src_audio.exists():
            raise FileNotFoundError(f"Scene {idx} audio not found: {src_audio}")
    elif tts_engine == "edge":
        src_audio = tmp_dir / f"scene_{idx:02d}.mp3"
        asyncio.run(generate_edge_tts(narration, voice or "en-US-BrianNeural", edge_rate, src_audio))
    else:
        src_audio = tmp_dir / f"scene_{idx:02d}.aiff"
        say_cmd = ["say", "-r", str(rate), "-o", str(src_audio)]
        if voice:
            say_cmd.extend(["-v", voice])
        say_cmd.append(narration)
        run(say_cmd)

    master_voice_audio(src_audio, wav_path)

    duration = get_duration(wav_path)
    if duration <= 0.3:
        raise RuntimeError(f"Scene {idx} audio duration too short ({duration}s).")

    frames = max(1, int(duration * fps))
    vf = f"zoompan=z='min(zoom+0.0005,1.06)':d={frames}:s={W}x{H}:fps={fps}"

    run([
        "ffmpeg", "-y",
        "-loop", "1", "-t", f"{duration:.3f}", "-i", str(frame_path),
        "-i", str(wav_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "pcm_s16le",
        "-shortest",
        str(clip_path),
    ])
    return clip_path


def build_reel(config_path: Path, output_path: Path | None = None) -> Path:
    """Assemble all scenes from config_path into a single 1080x1920 .mp4 with mastered audio."""
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError(f"Required tool '{tool}' not found in PATH.")

    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    base_dir = config_path.parent
    script_dir = Path(__file__).resolve().parent
    out = output_path or (script_dir / "reels_queue" / f"{cfg['output_name']}.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)

    brand = cfg.get("brand", "GolegitTech  •  AI & Tech")
    tts_engine = cfg.get("tts_engine", "edge")
    voice = cfg.get("voice", "en-US-AndrewMultilingualNeural")
    rate = int(cfg.get("rate", 185))
    edge_rate = cfg.get("edge_rate", "+0%")
    add_ambient_bed = bool(cfg.get("ambient_bed", True))

    with tempfile.TemporaryDirectory(prefix="reel_build_") as tmp:
        tmp_dir = Path(tmp)
        clips = []
        for idx, scene in enumerate(cfg["scenes"], start=1):
            sc = dict(scene)
            for key in ("image", "audio"):
                if sc.get(key) and not Path(sc[key]).is_absolute():
                    cand = (base_dir / sc[key]).resolve()
                    if not cand.exists():
                        cand = (script_dir / sc[key]).resolve()
                    sc[key] = str(cand)
            clips.append(build_scene_clip(sc, idx, tmp_dir, brand, tts_engine, voice, rate, edge_rate))

        concat_file = tmp_dir / "concat.txt"
        concat_file.write_text(
            "\n".join(f"file '{c}'" for c in clips),
            encoding="utf-8",
        )
        raw_merged = tmp_dir / "merged_raw.mp4"
        run([
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c:v", "copy",
            "-c:a", "pcm_s16le",
            str(raw_merged),
        ])

        total_dur = get_duration(raw_merged)
        if add_ambient_bed:
            bed_wav = tmp_dir / "ambient_bed.wav"
            generate_ambient_bed(total_dur, bed_wav)
            run([
                "ffmpeg", "-y",
                "-i", str(raw_merged),
                "-i", str(bed_wav),
                "-filter_complex",
                "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:TP=-1.5:LRA=7[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                "-shortest",
                "-movflags", "+faststart",
                str(out),
            ])
        else:
            run([
                "ffmpeg", "-y",
                "-i", str(raw_merged),
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=7",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                "-movflags", "+faststart",
                str(out),
            ])

    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a 9:16 educational Reel/Short .mp4.")
    parser.add_argument("config", type=Path, help="Path to reel JSON config")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output .mp4 path")
    args = parser.parse_args()
    out = build_reel(args.config.resolve(), args.output.resolve() if args.output else None)
    print(f"Built Reel: {out}")


if __name__ == "__main__":
    main()
