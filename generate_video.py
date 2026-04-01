#!/usr/bin/env python3
"""
Fully automated quick-start video generator for Microchip AN6141
HDMI-to-SDI Converter App Note.

Pipeline: PDF → extract figures → generate clean slides → TTS → FFmpeg video
Run: python3 generate_video.py
"""

import asyncio
import json
import os
import subprocess
from pathlib import Path

import edge_tts
import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

# ── Config ──────────────────────────────────────────────────────────────────
PDF_PATH = "HDMI_to_SDI_Converter_Design_With_Dynamic_Rate_Support_AN6141.pdf"
OUTPUT_DIR = Path("build")
FINAL_VIDEO = "AN6141_QuickStart.mp4"
VOICE = "en-US-AndrewMultilingualNeural"
VIDEO_W, VIDEO_H = 1920, 1080
FPS = 30
BG = (20, 24, 36)
ACCENT = (0, 150, 214)

# ── Fonts ───────────────────────────────────────────────────────────────────

def load_fonts():
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    regular = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return {
        "title": ImageFont.truetype(bold, 58),
        "subtitle": ImageFont.truetype(regular, 34),
        "heading": ImageFont.truetype(bold, 46),
        "body": ImageFont.truetype(regular, 32),
        "small": ImageFont.truetype(regular, 26),
        "bullet": ImageFont.truetype(bold, 32),
        "step_num": ImageFont.truetype(bold, 26),
    }

FONTS = load_fonts()

# ── Slide Definitions ───────────────────────────────────────────────────────
# Each slide has a type, visual source, and narration.

SLIDES = [
    {
        "type": "title",
        "narration": (
            "Quick-start guide for the HDMI to SDI Converter on PolarFire FPGA."
        ),
    },
    {
        "type": "bullets",
        "title": "Key Features",
        "items": [
            "HDMI to SDI protocol conversion",
            "Dynamic rate: 1.5G, 3G, 6G, and 12G SDI",
            "Auto-detects 720p, 1080p, and 4K input",
            "Plug-and-play — no manual reconfiguration",
            "Real-time UART diagnostics",
            "Low power MPF300T PolarFire FPGA",
        ],
        "narration": (
            "This design converts HDMI to SDI with dynamic rate support. "
            "It handles 720p, 1080p, and 4K automatically, with SDI rates "
            "from 1.5G to 12G."
        ),
    },
    {
        "type": "pdf_image",
        "pdf_page": 6,     # Page 7 has the block diagram
        "xref": 16,        # Embedded image xref
        "narration": (
            "Here's the data path. HDMI input feeds the receiver IP, "
            "video is converted from RGB to YCbCr, then the SDI TX IP "
            "outputs it. A RISC-V processor detects resolution changes and "
            "reconfigures the transceivers on the fly."
        ),
    },
    {
        "type": "pdf_image",
        "pdf_page": 13,    # Page 14 has the hardware photo
        "xref": 57,        # Embedded image xref
        "narration": (
            "For hardware: connect the SDI Daughter Card via FMC. "
            "Run a BNC cable to your SDI monitor. Plug HDMI source into "
            "the receiver port. Set jumper J25 to pins 3 and 4."
        ),
    },
    {
        "type": "steps",
        "title": "Program the Device",
        "steps": [
            "Launch FlashPro Express",
            "Create New Job Project",
            "Browse to mpf_an6141 job file",
            "Click Run — wait for PASSED",
        ],
        "narration": (
            "Program the device with FlashPro Express. Create a new job, "
            "browse to the job file, and click Run. Wait for Run Passed."
        ),
    },
    {
        "type": "steps",
        "title": "Run the Demo",
        "steps": [
            "Set HDMI source to 1080p60",
            "Verify video on SDI monitor",
            "Switch resolutions — auto adapts",
            "UART at 115200 baud for status",
        ],
        "narration": (
            "Set your HDMI source to a supported resolution like 1080p60. "
            "The SDI output appears automatically. Switch resolutions and "
            "the system adapts in real time. Use UART at 115200 baud to "
            "monitor status."
        ),
    },
    {
        "type": "endcard",
        "narration": (
            "Download design files at microchip.com. Search for AN6141."
        ),
    },
]


# ── Slide Renderers ─────────────────────────────────────────────────────────

def draw_accent_bar(draw):
    draw.rectangle([0, 0, VIDEO_W, 6], fill=ACCENT)


def render_title(slide):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), BG)
    draw = ImageDraw.Draw(img)
    draw_accent_bar(draw)

    lines = [
        ("HDMI to SDI Converter", FONTS["title"], (255, 255, 255)),
        ("Quick Start Guide", FONTS["title"], (255, 255, 255)),
        ("", None, None),
        ("Microchip AN6141  |  PolarFire FPGA", FONTS["subtitle"], (160, 170, 190)),
    ]
    y = VIDEO_H // 2 - len(lines) * 42
    for text, font, color in lines:
        if font is None:
            y += 30
            continue
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((VIDEO_W - tw) // 2, y), text, fill=color, font=font)
        y += 80
    return img


def render_endcard(slide):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), BG)
    draw = ImageDraw.Draw(img)
    draw_accent_bar(draw)

    lines = [
        ("Get Started", FONTS["title"], (255, 255, 255)),
        ("", None, None),
        ("microchip.com/en-us/application-notes/an6141", FONTS["subtitle"], (160, 170, 190)),
        ("Application Note AN6141", FONTS["small"], (120, 130, 150)),
    ]
    y = VIDEO_H // 2 - len(lines) * 38
    for text, font, color in lines:
        if font is None:
            y += 25
            continue
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((VIDEO_W - tw) // 2, y), text, fill=color, font=font)
        y += 75
    return img


def render_bullets(slide):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), BG)
    draw = ImageDraw.Draw(img)
    draw_accent_bar(draw)

    # Title
    draw.text((100, 70), slide["title"], fill=(255, 255, 255), font=FONTS["heading"])

    # Divider line under title
    draw.rectangle([100, 135, 500, 137], fill=ACCENT)

    # Bullet items
    y = 180
    for item in slide["items"]:
        # Bullet dot
        draw.ellipse([110, y + 12, 126, y + 28], fill=ACCENT)
        # Text
        draw.text((145, y + 3), item, fill=(200, 210, 225), font=FONTS["body"])
        y += 62

    return img


def render_steps(slide):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), BG)
    draw = ImageDraw.Draw(img)
    draw_accent_bar(draw)

    # Title
    draw.text((100, 70), slide["title"], fill=(255, 255, 255), font=FONTS["heading"])
    draw.rectangle([100, 135, 500, 137], fill=ACCENT)

    # Numbered steps
    y = 190
    for idx, step in enumerate(slide["steps"], 1):
        # Number circle
        cx, cy = 132, y + 20
        draw.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=ACCENT)
        num_str = str(idx)
        bbox = draw.textbbox((0, 0), num_str, font=FONTS["step_num"])
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text((cx - tw // 2, cy - th // 2 - 2), num_str,
                  fill=(255, 255, 255), font=FONTS["step_num"])
        # Step text
        draw.text((175, y + 4), step, fill=(200, 210, 225), font=FONTS["body"])
        y += 75

    return img


def render_pdf_image(slide, doc):
    """Extract an embedded image from the PDF and place it on a dark slide."""
    img_data = doc.extract_image(slide["xref"])
    from io import BytesIO
    src = Image.open(BytesIO(img_data["image"]))

    # Fit the image into the slide with padding
    # Leave some margin for a clean look
    max_w = VIDEO_W - 120   # 60px padding each side
    max_h = VIDEO_H - 80    # 40px padding each side

    # Scale to fit
    scale = min(max_w / src.width, max_h / src.height)
    new_w = int(src.width * scale)
    new_h = int(src.height * scale)
    src = src.resize((new_w, new_h), Image.LANCZOS)

    # Center on dark background
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), BG)
    x = (VIDEO_W - new_w) // 2
    y = (VIDEO_H - new_h) // 2
    img.paste(src, (x, y))

    return img


# ── Pipeline Steps ──────────────────────────────────────────────────────────

def ensure_dir():
    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "audio").mkdir(exist_ok=True)
    (OUTPUT_DIR / "slides").mkdir(exist_ok=True)


def generate_slides():
    """Render all slide images."""
    print("[1/4] Generating slides...")
    doc = fitz.open(PDF_PATH)

    renderers = {
        "title": render_title,
        "endcard": render_endcard,
        "bullets": render_bullets,
        "steps": render_steps,
    }

    for i, slide in enumerate(SLIDES):
        out_path = OUTPUT_DIR / "slides" / f"slide_{i:02d}.png"
        if slide["type"] == "pdf_image":
            img = render_pdf_image(slide, doc)
        else:
            img = renderers[slide["type"]](slide)
        img.save(str(out_path))
        print(f"  [{slide['type']}] → {out_path}")

    doc.close()


async def generate_tts():
    """Generate TTS audio for each narration segment."""
    print("[2/4] Generating TTS narration...")
    for i, slide in enumerate(SLIDES):
        out_path = OUTPUT_DIR / "audio" / f"audio_{i:02d}.mp3"
        if out_path.exists():
            print(f"  Skipping {out_path} (exists)")
            continue
        communicate = edge_tts.Communicate(slide["narration"], VOICE, rate="-5%")
        await communicate.save(str(out_path))
        print(f"  Generated {out_path}")


def get_duration(path):
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", str(path)],
        capture_output=True, text=True,
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def assemble_video():
    """Combine slides + audio into final video. Static slides, no zoompan."""
    print("[3/4] Assembling segments...")

    n = len(SLIDES)
    segment_paths = []

    for i in range(n):
        slide_path = OUTPUT_DIR / "slides" / f"slide_{i:02d}.png"
        audio_path = OUTPUT_DIR / "audio" / f"audio_{i:02d}.mp3"
        segment_path = OUTPUT_DIR / f"seg_{i:02d}.mp4"

        dur = get_duration(audio_path)
        padded = dur + 0.8

        # Simple: static image + audio, padded with silence
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(slide_path),
            "-i", str(audio_path),
            "-filter_complex",
            (
                f"[0:v]scale={VIDEO_W}:{VIDEO_H},"
                f"format=yuv420p[v];"
                f"[1:a]apad=pad_dur=0.8[a]"
            ),
            "-map", "[v]", "-map", "[a]",
            "-t", f"{padded:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "23",
            "-c:a", "aac", "-b:a", "192k",
            str(segment_path),
        ]
        print(f"  Segment {i + 1}/{n} ({dur:.1f}s)")
        result = subprocess.run(cmd, capture_output=True)
        if result.returncode != 0:
            print(f"  ERROR: {result.stderr.decode()[-300:]}")
            raise RuntimeError(f"FFmpeg failed on segment {i}")
        segment_paths.append(segment_path)

    # Concatenate
    print("[4/4] Concatenating...")
    concat_file = OUTPUT_DIR / "concat.txt"
    with open(concat_file, "w") as f:
        for seg in segment_paths:
            f.write(f"file '{seg.resolve()}'\n")

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_file),
        "-c:v", "libx264", "-preset", "medium", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k",
        str(FINAL_VIDEO),
    ]
    subprocess.run(cmd, capture_output=True, check=True)

    # Cleanup
    for seg in segment_paths:
        seg.unlink()
    concat_file.unlink()

    final_dur = get_duration(FINAL_VIDEO)
    print(f"\nDone! {FINAL_VIDEO} ({final_dur:.1f}s)")


async def main():
    ensure_dir()
    generate_slides()
    await generate_tts()
    assemble_video()


if __name__ == "__main__":
    asyncio.run(main())
