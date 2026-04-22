# Prompt: Generate a Video Tutorial from Scratch (No Existing App Note)

## Context

You are building a fully automated pipeline that generates a 1–3 minute technical video tutorial from scratch. There is no existing PDF or app note — the LLM generates all content: the narration script, the visual layout descriptions, and the automation code to produce the final video.

The target audience is hardware/FPGA/embedded engineers. The video explains a design concept, a reference design, or a how-to procedure using a specific vendor's development kit.

## Input

A short description from the user, such as:
- "Make a quick-start video for using the PolarFire FPGA Video Kit to do HDMI-to-SDI conversion"
- "Explain how to set up MIPI CSI-2 camera input on the Zynq UltraScale+ ZCU106"
- "Show how to program a PIC32 via MPLAB IPE and blink an LED on the Curiosity board"

## Output

- A single MP4 video (1080p, 1–3 minutes)
- All visuals are generated programmatically (diagrams, text slides, annotated layouts)
- Narrated with TTS
- No stock footage, no screenshots, no external assets required

## Pipeline Steps

### Step 1: Research and Outline

Given the user's topic, generate a structured outline. For hardware/FPGA topics, this almost always follows:

```
1. Title — What is this? (5s)
2. What it does — The value prop in 2 sentences (10–15s)
3. Architecture — Data flow or system block diagram (15–25s)
4. What you need — Hardware + software list (10–15s)
5. Setup — Physical connections, step by step (15–20s)
6. Program — Flash/download the design (10–15s)
7. Run — What to expect, how to verify (15–20s)
8. Closing — Where to learn more (5s)
```

Total: ~90–130 seconds of narration.

### Step 2: Generate the Narration Script

Write the full narration. Rules:

- **180–350 words** depending on target length
- **Tone**: Confident, concise, technical. Like an FAE at a trade show booth, not a professor.
- **Every sentence must earn its place.** If removing a sentence doesn't lose information, remove it.
- **Use specific values**: part numbers (MPF300T-1FCG1152E, not "the FPGA"), connector labels (J25, J35), baud rates (115200), resolutions (1920x1080p60), data rates (11.88 Gbps for 12G-SDI).
- **No filler**: No "Let's get started", "In this video", "As you can see", "Go ahead and". Just state facts.
- **Action verbs**: "Connect", "Set", "Program", "Verify" — not "You will need to connect".

Structure narration inline with slide definitions (not as a separate list):

```python
SLIDES = [
    {
        "type": "title",
        "narration": "Quick-start guide for HDMI to SDI conversion on PolarFire FPGA."
    },
    {
        "type": "bullets",
        "title": "Key Features",
        "items": ["Dynamic rate: 1.5G to 12G SDI", ...],
        "narration": "This design converts HDMI to SDI with dynamic rate support..."
    },
    ...
]
```

### Step 3: Generate Visuals Programmatically

Since there's no PDF to extract from, generate all visuals with Pillow. There are four slide types:

#### A. Title / End Cards

Centered text on dark background. Accent-colored top bar.

```python
def render_title(slide):
    img = Image.new("RGB", (1920, 1080), (20, 24, 36))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 1920, 6], fill=(0, 150, 214))  # accent bar
    # Center title text, subtitle below in smaller/dimmer font
    ...
    return img
```

#### B. Bullet List Slides

For features, requirements, supported configurations:

```
┌──────────────────────────────────────────┐
│ ▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔ (accent bar)     │
│  Key Features                            │
│  ──────────── (accent underline)         │
│                                          │
│  ● HDMI to SDI protocol conversion       │
│  ● Dynamic rate: 1.5G, 3G, 6G, 12G SDI  │
│  ● Auto-detects 720p, 1080p, and 4K      │
│  ● Plug-and-play operation               │
│  ● Real-time UART diagnostics            │
│  ● Low power MPF300T PolarFire FPGA      │
│                                          │
└──────────────────────────────────────────┘
```

Style:
- Dark background `#141824`, accent-colored top bar and bullet dots `#0096D6`
- Title: bold, 44–48pt, white. Accent underline below title.
- Items: regular, 30–32pt, light gray `#C8D2E1`
- Max 6 items per slide — if more, split into two slides
- Left-aligned, generous padding (100px left, 70px top)

#### C. Numbered Steps Slides

For setup procedures, programming steps, demo instructions:

```
┌──────────────────────────────────────────┐
│ ▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔ (accent bar)     │
│  Program the Device                      │
│  ──────────────────                      │
│                                          │
│  ① Launch FlashPro Express               │
│  ② Create New Job Project                │
│  ③ Browse to mpf_an6141 job file         │
│  ④ Click Run — wait for PASSED           │
│                                          │
└──────────────────────────────────────────┘
```

Number circles: accent-filled ellipse with white number centered inside.

#### D. Block Diagrams

For data flow / system architecture. Generate with Pillow as colored rounded rectangles + arrows:

```python
def render_block_diagram(slide):
    img = Image.new("RGB", (1920, 1080), (20, 24, 36))
    draw = ImageDraw.Draw(img)
    y_center = 540
    bw, bh = 200, 90

    for i, block in enumerate(slide["blocks"]):
        x = block["x"]
        draw.rounded_rectangle(
            [x, y_center - bh//2, x + bw, y_center + bh//2],
            radius=12, fill=block["color"]
        )
        # Center label text inside block
        ...
        # Arrow to next block
        if i < len(slide["blocks"]) - 1:
            next_x = slide["blocks"][i+1]["x"]
            draw.line([(x + bw + 5, y_center), (next_x - 5, y_center)],
                      fill="#90A4AE", width=3)
            # Triangle arrowhead
            draw.polygon([
                (next_x - 5, y_center),
                (next_x - 18, y_center - 8),
                (next_x - 18, y_center + 8),
            ], fill="#90A4AE")
    return img
```

Style rules:
- Dark background, left-to-right data flow
- Block colors from material palette: `#2196F3` (blue), `#4CAF50` (green), `#FF9800` (orange), `#F44336` (red)
- White text labels, 22–26pt bold
- Arrows: `#90A4AE`, 3px, triangle arrowhead
- Optional: dashed border grouping for "FPGA" vs "External" blocks

Alternative tools for more complex diagrams:
- **Graphviz** (dot) for auto-layout
- **Mermaid** with mermaid-cli for rendering

### Step 4: Generate TTS Audio

- **edge-tts** with `en-US-AndrewMultilingualNeural` or `en-US-GuyNeural`
- Rate: `+5%` to `+10%` — slightly faster than neutral. Technical viewers are watching to learn, not to be lulled; default-rate narration feels sluggish on dense content.
- One file per **clip** (narration chunk), not per slide. Slides with sub-segment highlights produce multiple clips.
- Output: `build/audio/audio_{slide_idx}_{sub_idx}.mp3` — stable keys so the skip-if-exists cache survives config edits.
- TTS files are cached — delete `build/audio/` to force regenerate.

### Step 5: Assemble Video

**Keep it simple — static slides, no effects.** Technical content looks best with clean, sharp stills.

For each slide, create a segment:

```bash
ffmpeg -y \
  -loop 1 -i slide.png \
  -i audio.mp3 \
  -filter_complex "[0:v]scale=1920:1080,format=yuv420p[v];[1:a]apad=pad_dur=0.8[a]" \
  -map "[v]" -map "[a]" \
  -t PADDED_DURATION \
  -c:v libx264 -preset medium -crf 23 \
  -c:a aac -b:a 192k \
  segment.mp4
```

Then concatenate:
```bash
ffmpeg -f concat -safe 0 -i concat.txt -c:v libx264 -crf 22 -c:a aac output.mp4
```

**Do NOT use Ken Burns / zoompan effects.** They make text blurry and look cheap on diagrams and bullet slides. Static, sharp slides are the professional choice for technical video.

**Segment padding**: 0.7s of silence after each top-level slide, 0.25s between sub-segments of the same slide (when a block diagram walks through regions with individual highlights). Shorter pads between sub-segments keep the narration feeling continuous while the highlight moves.

### Step 6: Vendor Branding

Even when you're generating everything from scratch, the video should carry consistent branding so it doesn't feel like a hobbyist deck:

- **Logo**: top-right of every slide (48px tall, 40px margin). On title/endcard, scale larger (~90–110px) and center. Keep one transparent PNG in `assets/` and reuse.
- **Footer**: e.g. "Application Note AN6141" or "Reference Design: <name>" in a muted gray (`#6E7890`), bottom-right, 40px margin.
- **Accent color**: use the vendor's brand color everywhere accents appear — top bar, bullet markers, step-number circles, highlight strokes, block-diagram outlines. Microchip `#E6002E`; AMD/Xilinx `#E00000`; TI `#CC092F`; Intel `#0071C5`; NXP `#0066B3`.

If a block-diagram block is being "discussed" in a sub-segment, draw a 6–12px accent-color rectangle outline around it on the source image before scaling. Same pattern as Path 1's sub-segment highlights.

## Visual Style Guide

All generated visuals should follow a consistent dark technical theme:

| Element | Value |
|---------|-------|
| Background | `#141824` (dark navy) |
| Primary text | `#FFFFFF` (white) |
| Secondary text | `#C8D2E1` (light gray-blue) |
| Accent color | `#0096D6` (Microchip blue) — adapt to vendor |
| Block fills | Material palette: `#2196F3`, `#4CAF50`, `#FF9800`, `#F44336` |
| Font | DejaVu Sans (available on all Linux), or Liberation Sans |
| Title size | 56–58pt bold |
| Heading size | 44–46pt bold |
| Body size | 30–32pt regular |
| Block label | 24–26pt bold |
| Step number | 26pt bold (inside accent circle) |
| Accent bar | 6px tall, full width, at top of every slide |
| Title underline | 2px, accent color, below heading text |
| Bullet markers | Filled ellipse, accent color, 16px diameter |
| Padding | 100px left/right, 70px top |

## Adapting to Different Topics

The slide types cover 90% of hardware tutorial content:

| Slide type | When to use |
|------------|------------|
| `title` | Always — first slide |
| `bullets` | Features, requirements, supported configs |
| `steps` | Setup procedures, programming steps, demo instructions |
| `block_diagram` | Any design with a data flow (FPGA, SoC, mixed-signal) |
| `endcard` | Always — last slide |

## Key Differences from Path 1 (Existing App Note)

| Aspect | Path 1 (from PDF) | Path 2 (from scratch) |
|--------|-------------------|----------------------|
| Visuals source | Embedded images extracted from PDF + generated slides | All generated with Pillow |
| Accuracy | Content is vendor-verified | Must verify technical accuracy |
| Visual quality | Depends on embedded image resolution | Consistent, crisp, branded |
| Block diagram | Extracted from PDF (original resolution) | Generated with Pillow/Graphviz |
| Text slides | Generated (bullets, steps) | Generated (bullets, steps) |
| Effort | Lower (parse + extract + generate) | Higher (must generate all correct content) |
| Flexibility | Locked to PDF content | Any topic, any structure |
| Risk | Low | Must verify technical accuracy |

## Dependencies

```
pip install edge-tts Pillow PyMuPDF  # PyMuPDF only needed if mixing with Path 1
```

System: `ffmpeg` (with libx264 and aac support)

## File Structure

```
project/
├── generate_video.py             # Topic-agnostic pipeline
├── configs/
│   └── <topic>.py                # SLIDES, TITLE, ENDCARD, FINAL_VIDEO
├── assets/
│   └── vendor_logo_dark_bg.png   # Reused across topics
├── build/
│   └── <config_name>/
│       ├── slides/               # slide_{slide_idx}_{sub_idx}.png
│       ├── audio/                # audio_{slide_idx}_{sub_idx}.mp3 (cached)
│       └── seg_*.mp4             # Temporary segments
└── <Topic>_QuickStart.mp4        # Final video (filename from config)
```
