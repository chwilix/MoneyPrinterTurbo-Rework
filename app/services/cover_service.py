import os
import subprocess
import textwrap
from typing import Optional, Tuple
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from loguru import logger

from app.utils import utils


def get_available_font(size: int = 80) -> ImageFont.FreeTypeFont:
    """Finds the best available bold font for cover creation."""
    candidates = [
        os.path.join(utils.resource_dir(), "fonts", "BeVietnamPro-Bold.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "C:\\Windows\\Fonts\\impact.ttf",
        "C:\\Windows\\Fonts\\seguiemj.ttf",
    ]
    for c in candidates:
        if os.path.isfile(c):
            try:
                return ImageFont.truetype(c, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def extract_frame(video_path: str, timestamp_sec: float, output_path: str) -> bool:
    """Extracts a high quality frame from a video at timestamp_sec."""
    try:
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            str(max(0.0, timestamp_sec)),
            "-i",
            video_path,
            "-vframes",
            "1",
            "-q:v",
            "2",
            output_path,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        return res.returncode == 0 and os.path.isfile(output_path) and os.path.getsize(output_path) > 0
    except Exception as e:
        logger.warning(f"failed to extract frame at {timestamp_sec}s: {e}")
        return False


def generate_shorts_cover(
    source_image_or_video: str = "",
    output_cover_path: str = "",
    text: str = "",
    color_theme: str = "yellow",
    position: str = "center",
    timestamp_sec: float = 1.0,
    subtitle: str = "",
    video_path: str = "",
    title: str = "",
    theme: str = "",
    timestamp: float = 0.0,
    output_path: str = "",
) -> bool:
    """
    Generates a viral YouTube Shorts / TikTok cover image with high-CTR bold typography.
    Supports title, subtitle badge, color themes and flexible positions.
    """
    # Parameter aliases
    source = (source_image_or_video or video_path).strip()
    dest_path = (output_cover_path or output_path).strip()
    clean_title = (text or title).strip()
    active_theme = (theme or color_theme or "yellow").lower()
    ts = timestamp if timestamp > 0 else timestamp_sec

    if not source or not os.path.exists(source):
        logger.error(f"source image or video not found: {source}")
        return False

    temp_frame_path = dest_path + ".temp_frame.jpg"
    base_img = None
    try:
        if source.lower().endswith(".mp4"):
            if not extract_frame(source, ts, temp_frame_path):
                return False
            base_img = Image.open(temp_frame_path).convert("RGBA")
        else:
            base_img = Image.open(source).convert("RGBA")

        target_w, target_h = 1080, 1920
        # Resize/crop to 1080x1920 (9:16)
        base_w, base_h = base_img.size
        scale = max(target_w / base_w, target_h / base_h)
        new_w, new_h = int(base_w * scale), int(base_h * scale)
        base_img = base_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        # Center crop
        crop_x = (new_w - target_w) // 2
        crop_y = (new_h - target_h) // 2
        base_img = base_img.crop((crop_x, crop_y, crop_x + target_w, crop_y + target_h))

        # Color themes
        themes = {
            "yellow": {"text": "#ffd32a", "bg": (15, 17, 23, 230), "stroke": "#000000"},
            "white": {"text": "#ffffff", "bg": (194, 24, 91, 235), "stroke": "#000000"},
            "red": {"text": "#ff4757", "bg": (0, 0, 0, 235), "stroke": "#ffffff"},
            "cyan": {"text": "#00d2d3", "bg": (15, 17, 23, 235), "stroke": "#000000"},
        }
        theme = themes.get(active_theme, themes["yellow"])

        # Word wrap text into lines of max ~18 characters
        clean_text = clean_title.upper()
        if not clean_text:
            clean_text = "İZLEMEYİ UNUTMAYIN!"

        # Calculate optimal font size
        max_chars = max(len(line) for line in clean_text.splitlines()) if "\n" in clean_text else len(clean_text)
        if max_chars <= 14:
            font_size = 92
            wrap_width = 16
        elif max_chars <= 25:
            font_size = 80
            wrap_width = 18
        else:
            font_size = 68
            wrap_width = 20

        lines = textwrap.wrap(clean_text, width=wrap_width)
        font = get_available_font(size=font_size)

        # Create overlay layer for badges and text
        overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Measure lines
        line_heights = []
        line_widths = []
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=6)
            w = bbox[2] - bbox[0]
            h = bbox[3] - bbox[1]
            line_widths.append(w)
            line_heights.append(h)

        total_text_h = sum(line_heights) + (len(lines) - 1) * 24

        # Vertical positioning
        if position == "top":
            start_y = int(target_h * 0.22)
        elif position == "bottom":
            start_y = int(target_h * 0.65)
        else:  # center
            start_y = int((target_h - total_text_h) / 2)

        # Draw each line with an attractive YouTube-style dark badge pill behind it
        current_y = start_y
        padding_x = 28
        padding_y = 14

        for i, line in enumerate(lines):
            lw = line_widths[i]
            lh = line_heights[i]
            lx = (target_w - lw) // 2

            # Badge pill coordinates
            pill_x0 = lx - padding_x
            pill_y0 = current_y - padding_y
            pill_x1 = lx + lw + padding_x
            pill_y1 = current_y + lh + padding_y

            # Draw rounded badge background
            draw.rounded_rectangle(
                [pill_x0, pill_y0, pill_x1, pill_y1],
                radius=18,
                fill=theme["bg"],
                outline=(255, 255, 255, 40),
                width=2,
            )

            # Draw bold text with thick stroke
            draw.text(
                (lx, current_y),
                line,
                font=font,
                fill=theme["text"],
                stroke_width=6,
                stroke_fill=theme["stroke"],
            )

            current_y += lh + 24 + (padding_y * 2)

        # Composite overlay onto base image
        final_img = Image.alpha_composite(base_img, overlay).convert("RGB")

        # Save as high quality JPG
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        final_img.save(dest_path, "JPEG", quality=95, optimize=True)
        logger.success(f"generated Shorts cover image: {dest_path}")
        return True
    except Exception as e:
        logger.error(f"failed to generate shorts cover: {e}")
        return False
    finally:
        if os.path.exists(temp_frame_path):
            try:
                os.remove(temp_frame_path)
            except OSError:
                pass
