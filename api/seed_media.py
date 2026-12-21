"""Generate crisp, small slide-presentation MP4/WebM videos for production seeding.

Uses Pillow for slide rendering and FFmpeg (libx264 / libvpx) without shell invocation.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH = 720
HEIGHT = 406
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


@dataclass(frozen=True)
class Slide:
    heading: str
    bullets: tuple[str, ...]
    duration: int
    transcript: str | None = None


def _font(path: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _fmt_clock(seconds: int) -> str:
    minutes, secs = divmod(max(0, seconds), 60)
    return f"{minutes:02d}:{secs:02d}"


def _fmt_vtt(seconds: int) -> str:
    hours, rem = divmod(max(0, seconds), 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.000"


def build_vtt(slides: list[Slide]) -> str:
    """Create a WebVTT transcript synchronized with the slide chapter timestamps."""
    lines = ["WEBVTT", ""]
    cursor = 0
    for slide in slides:
        end = cursor + slide.duration
        text = slide.transcript or f"{slide.heading}. {' '.join(slide.bullets)}"
        lines.append(f"{_fmt_vtt(cursor)} --> {_fmt_vtt(end)}")
        lines.append(text.strip())
        lines.append("")
        cursor = end
    return "\n".join(lines).strip() + "\n"


def _draw_slide(
    course_title: str,
    lesson_position: int,
    lesson_title: str,
    slide: Slide,
    index: int,
    total: int,
    start_sec: int,
) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), "#0b1120")
    draw = ImageDraw.Draw(img)

    f_badge = _font(FONT_BOLD, 11)
    f_course = _font(FONT_BOLD, 15)
    f_lesson = _font(FONT_REG, 14)
    f_meta = _font(FONT_MONO, 13)
    f_heading = _font(FONT_BOLD, 24)
    f_bullet = _font(FONT_REG, 16)
    f_footer = _font(FONT_MONO, 12)

    # Top brand accent strip
    draw.rectangle((0, 0, WIDTH, 5), fill="#0056d2")

    # Header: brand badge + course title + lesson pill
    draw.rounded_rectangle((32, 20, 154, 42), radius=5, fill="#1a3258")
    draw.text((43, 25), "COURSE CATALOG", font=f_badge, fill="#93c5fd")

    course_short = textwrap.shorten(course_title, width=42, placeholder="…")
    draw.text((168, 22), course_short, font=f_course, fill="#f1f5f9")

    lesson_tag = f"LESSON {lesson_position}"
    draw.rounded_rectangle((WIDTH - 116, 20, WIDTH - 32, 42), radius=5, fill="#162033", outline="#26334d")
    draw.text((WIDTH - 104, 25), lesson_tag, font=f_badge, fill="#cbd5e1")

    lesson_short = textwrap.shorten(lesson_title, width=70, placeholder="…")
    draw.text((32, 52), lesson_short, font=f_lesson, fill="#94a3b8")

    # Main content card
    card_top, card_bottom = 84, 344
    draw.rounded_rectangle((32, card_top, WIDTH - 32, card_bottom), radius=12, fill="#111a2e", outline="#26334d", width=2)
    draw.rounded_rectangle((32, card_top, 38, card_bottom), radius=2, fill="#2563eb")

    chapter_label = (
        f"CHAPTER {index + 1} OF {total}   •   "
        f"{_fmt_clock(start_sec)} – {_fmt_clock(start_sec + slide.duration)}"
    )
    draw.text((58, card_top + 20), chapter_label, font=f_meta, fill="#60a5fa")

    y = card_top + 46
    for line in textwrap.wrap(slide.heading, width=38)[:2]:
        draw.text((58, y), line, font=f_heading, fill="#f8fafc")
        y += 30

    draw.line((58, y + 6, WIDTH - 58, y + 6), fill="#26334d", width=1)
    y += 22

    for bullet in slide.bullets[:3]:
        wrapped = textwrap.wrap(bullet, width=58)[:2]
        draw.ellipse((60, y + 6, 68, y + 14), fill="#3b82f6")
        for line in wrapped:
            draw.text((80, y), line, font=f_bullet, fill="#cbd5e1")
            y += 22
        y += 8

    # Footer: segmented slide progress bar
    bar_y = 368
    bar_left = 32
    bar_right = WIDTH - 120
    gap = 8
    seg_w = (bar_right - bar_left - gap * (total - 1)) / max(total, 1)
    for seg in range(total):
        x0 = int(bar_left + seg * (seg_w + gap))
        x1 = int(x0 + seg_w)
        color = "#60a5fa" if seg == index else ("#2563eb" if seg < index else "#1e293b")
        draw.rounded_rectangle((x0, bar_y, x1, bar_y + 8), radius=4, fill=color)

    draw.text((WIDTH - 104, bar_y - 3), f"Slide {index + 1}/{total}", font=f_footer, fill="#94a3b8")
    return img


def render_slide_video(
    target: Path,
    kind: str,
    course_title: str,
    lesson_position: int,
    lesson_title: str,
    slides: list[Slide],
) -> None:
    """Render slides as PNGs and encode them into an MP4 or WebM video at `target`."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = target.parent / f".seed-{target.name}"

    try:
        with tempfile.TemporaryDirectory(prefix="seed-slides-") as tmp_dir:
            tmp = Path(tmp_dir)
            inputs: list[str] = []
            cursor = 0
            for idx, slide in enumerate(slides):
                png = tmp / f"slide_{idx:02d}.png"
                image = _draw_slide(course_title, lesson_position, lesson_title, slide, idx, len(slides), cursor)
                image.save(png, format="PNG")
                inputs.extend(["-loop", "1", "-framerate", "1", "-t", str(slide.duration), "-i", str(png)])
                cursor += slide.duration

            concat_in = "".join(f"[{idx}:v]" for idx in range(len(slides)))
            filter_complex = f"{concat_in}concat=n={len(slides)}:v=1:a=0[v]"

            if kind == "webm":
                codec_args = [
                    "-c:v", "libvpx",
                    "-deadline", "realtime",
                    "-cpu-used", "8",
                    "-crf", "32",
                    "-b:v", "220k",
                ]
            else:
                codec_args = [
                    "-c:v", "libx264",
                    "-preset", "ultrafast",
                    "-tune", "stillimage",
                    "-crf", "28",
                    "-movflags", "+faststart",
                ]

            cmd = [
                "ffmpeg", "-y", "-v", "error",
                *inputs,
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-r", "1", "-g", "5", "-pix_fmt", "yuv420p",
                *codec_args,
                str(tmp_out),
            ]
            subprocess.run(cmd, check=True, timeout=60)
        os.replace(tmp_out, target)
    except Exception:
        tmp_out.unlink(missing_ok=True)
        raise
