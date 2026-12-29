#!/usr/bin/env python3
"""Build a 1080x1920 (9:16) educational video from .mp4 clips or images with clean subtitles & studio audio."""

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

from whiteboard_renderer import render_whiteboard_scene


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
    """Load a clean bold sans-serif font on macOS or Linux, falling back to default."""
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


def render_subtitle_overlay(caption: str, out_png: Path) -> None:
    """Render clean, minimal cinematic subtitles (white text + dark outline, no bulky box) on transparent PNG."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not caption.strip():
        overlay.save(out_png)
        return

    draw = ImageDraw.Draw(overlay)
    wrapped = "\n".join(textwrap.wrap(caption.strip(), width=30))
    cap_font = load_font(50)

    # Subtle bottom gradient strip for readability without a boxy card
    for row in range(int(H * 0.72), H):
        alpha = int(130 * ((row - H * 0.72) / (H * 0.28)))
        draw.line([(0, row), (W, row)], fill=(0, 0, 0, alpha))

    draw.multiline_text(
        (W // 2, int(H * 0.80)),
        wrapped,
        font=cap_font,
        fill=(255, 255, 255, 255),
        stroke_width=4,
        stroke_fill=(0, 0, 0, 235),
        spacing=14,
        align="center",
        anchor="ma",
    )
    overlay.save(out_png)


def render_captioned_frame(image_path: Path, caption: str, out_path: Path) -> None:
    """Resize/crop image to 1080x1920 and composite clean minimal subtitles."""
    base = Image.open(image_path).convert("RGBA")
    canvas = ImageOps.fit(base, (W, H), method=Image.Resampling.LANCZOS)
    sub_png = out_path.with_suffix(".sub.png")
    render_subtitle_overlay(caption, sub_png)
    overlay = Image.open(sub_png).convert("RGBA")
    final = Image.alpha_composite(canvas, overlay).convert("RGB")
    final.save(out_path, quality=95)
    sub_png.unlink(missing_ok=True)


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
    style: str,
    hand_path: Path,
    tts_engine: str,
    voice: str | None,
    rate: int,
    edge_rate: str,
    fps: int = 30,
) -> Path:
    """Render one scene (whiteboard hand-writing, video clip, or image) to .mp4."""
    narration = scene["narration"].strip()
    caption = (scene.get("caption") or "").strip()

    wav_path = tmp_dir / f"scene_{idx:02d}.wav"
    clip_path = tmp_dir / f"scene_{idx:02d}.mp4"

    if scene.get("audio"):
        src_audio = Path(scene["audio"]).expanduser().resolve()
        if not src_audio.exists():
            raise FileNotFoundError(f"Scene {idx} audio not found: {src_audio}")
    elif tts_engine == "edge":
        src_audio = tmp_dir / f"scene_{idx:02d}.mp3"
        asyncio.run(generate_edge_tts(narration, voice or "en-US-AndrewMultilingualNeural", edge_rate, src_audio))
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

    if style == "whiteboard":
        board_text = (scene.get("board_text") or narration).strip()
        sketch_p = Path(scene["sketch_image"]).expanduser().resolve() if scene.get("sketch_image") else None
        render_whiteboard_scene(
            board_text,
            brand,
            duration,
            wav_path,
            clip_path,
            hand_path,
            diagram_kind=scene.get("diagram"),
            sketch_image=sketch_p,
            fps=24,
        )
    elif scene.get("video"):
        video_path = Path(scene["video"]).expanduser().resolve()
        if not video_path.exists():
            raise FileNotFoundError(f"Scene {idx} video not found: {video_path}")
        sub_png = tmp_dir / f"sub_{idx:02d}.png"
        render_subtitle_overlay(caption, sub_png)
        run([
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-t", f"{duration:.3f}", "-i", str(video_path),
            "-i", str(sub_png),
            "-i", str(wav_path),
            "-filter_complex",
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}[bg];"
            f"[bg][1:v]overlay=0:0[vout]",
            "-map", "[vout]", "-map", "2:a",
            "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "pcm_s16le",
            "-shortest",
            str(clip_path),
        ])
    else:
        image_path = Path(scene["image"]).expanduser().resolve()
        if not image_path.exists():
            raise FileNotFoundError(f"Scene {idx} image not found: {image_path}")
        frame_path = tmp_dir / f"frame_{idx:02d}.jpg"
        render_captioned_frame(image_path, caption, frame_path)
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
    style = cfg.get("style", "standard")
    hand_path = script_dir / "assets" / "whiteboard_hand.png"
    tts_engine = cfg.get("tts_engine", "edge")
    voice = cfg.get("voice", "en-US-AndrewMultilingualNeural")
    rate = int(cfg.get("rate", 185))
    edge_rate = cfg.get("edge_rate", "+0%")
    add_ambient_bed = bool(cfg.get("ambient_bed", True))

    def resolve_asset(rel_or_abs: str) -> str:
        p = Path(rel_or_abs)
        if p.is_absolute():
            return str(p)
        cand = (base_dir / p).resolve()
        return str(cand if cand.exists() else (script_dir / p).resolve())

    host_pip_path: Path | None = None
    if cfg.get("host_pip") and style != "whiteboard":
        cand_pip = Path(resolve_asset(cfg["host_pip"]))
        if cand_pip.exists():
            host_pip_path = cand_pip

    with tempfile.TemporaryDirectory(prefix="reel_build_") as tmp:
        tmp_dir = Path(tmp)
        clips = []
        for idx, scene in enumerate(cfg["scenes"], start=1):
            sc = dict(scene)
            for key in ("image", "video", "audio", "sketch_image"):
                if sc.get(key):
                    sc[key] = resolve_asset(sc[key])
            clips.append(build_scene_clip(sc, idx, tmp_dir, brand, style, hand_path, tts_engine, voice, rate, edge_rate))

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
        bed_wav = tmp_dir / "ambient_bed.wav"
        if add_ambient_bed:
            generate_ambient_bed(total_dur, bed_wav)

        # Build final filter_complex for optional PiP host + audio mastering
        inputs = ["-i", str(raw_merged)]
        filter_parts = []
        v_label = "0:v"
        a_label = "[0:a]"
        next_idx = 1

        if host_pip_path:
            inputs.extend(["-stream_loop", "-1", "-t", f"{total_dur:.3f}", "-i", str(host_pip_path)])
            pip_idx = next_idx
            next_idx += 1
            filter_parts.append(
                f"[{pip_idx}:v]scale=280:210:force_original_aspect_ratio=increase,crop=280:210,fps=30[pip];"
                f"[{v_label}][pip]overlay=W-310:90[vout]"
            )
            v_label = "[vout]"

        if add_ambient_bed:
            inputs.extend(["-i", str(bed_wav)])
            bed_idx = next_idx
            filter_parts.append(
                f"{a_label}[{bed_idx}:a]amix=inputs=2:duration=first:dropout_transition=2,"
                f"loudnorm=I=-14:TP=-1.5:LRA=7[aout]"
            )
            a_label = "[aout]"
        else:
            filter_parts.append(f"{a_label}loudnorm=I=-14:TP=-1.5:LRA=7[aout]")
            a_label = "[aout]"

        cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filter_parts), "-map", v_label, "-map", a_label]
        if host_pip_path:
            cmd.extend(["-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p"])
        else:
            cmd.extend(["-c:v", "copy"])
        cmd.extend(["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)])
        run(cmd)

    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a 9:16 educational video .mp4.")
    parser.add_argument("config", type=Path, help="Path to reel JSON config")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output .mp4 path")
    args = parser.parse_args()
    out = build_reel(args.config.resolve(), args.output.resolve() if args.output else None)
    print(f"Built Reel: {out}")


if __name__ == "__main__":
    main()
