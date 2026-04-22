# Prompt: Automated Video Tutorial from an Existing Application Note PDF

## Context

You are building a fully automated pipeline that takes a semiconductor/FPGA vendor's application note (PDF) and produces a 1–2 minute quick-start video tutorial. No manual work — everything is scripted: PDF parsing, image extraction, narration generation, TTS, and video assembly.

## Input

- A single PDF application note (e.g., Microchip AN6141, TI SLAA/SPRA docs, Xilinx XAPP notes, Intel AN docs)
- The PDF contains: text, block diagrams, configuration screenshots, hardware setup photos, tables, and step-by-step instructions

## Output

- A single MP4 video (1080p, 1–2 minutes)
- Narrated with TTS (no human voiceover)
- Mix of extracted PDF figures (block diagrams, board photos) and generated slides (bullet points, numbered steps)

## Pipeline Steps

### Step 1: Analyze the PDF Structure

Parse the PDF and identify these content categories. Every app note follows roughly the same skeleton:

| Category | What to look for | How it maps to the video |
|----------|-----------------|------------------------|
| **Title / metadata** | Document title, part numbers, vendor logo | Title card (generated with Pillow) |
| **Feature summary** | Bullet list of what the design does | **Generate a clean bullet slide** — do NOT show the PDF page, it's too text-heavy |
| **Block diagram** | High-level architecture figure — usually in "Design Overview" section | **Extract the embedded image only** — not the full page |
| **Hardware setup photo** | Annotated board photo showing connectors, jumpers, cable routing | **Extract the embedded image only** — the photo with callout labels |
| **Programming steps** | "Programming the Device" section — tool names, job files, click sequences | **Generate a numbered-steps slide** — do NOT show the PDF page |
| **Running the demo** | "Running the Demo" section — what to set, what to verify | **Generate a numbered-steps slide** — do NOT show the PDF page |
| **IP/peripheral config** | Screenshots of configurator GUIs, register tables | Skip for quick-start — too detailed |
| **Supported configs table** | Resolution/frequency/protocol table | Skip for quick-start |

### Step 2: Extract Visuals from the PDF

**The key lesson**: never screenshot full PDF pages. They have headers, footers, page numbers, and surrounding text that look terrible in a video. Instead:

#### For block diagrams and board photos — extract embedded images directly:

```python
import fitz
doc = fitz.open("appnote.pdf")
page = doc[page_number]

# Find embedded images and their xref IDs
images = page.get_images(full=True)
for img in images:
    xref = img[0]
    img_data = doc.extract_image(xref)
    # img_data["image"] = raw bytes, img_data["width"], img_data["height"]
```

This gives you the original high-res image (often 2000–5000px wide) without any page chrome.

#### For vector block diagrams that are NOT embedded images:

Some vendors (including Microchip) draw block diagrams as native PDF vector graphics rather than embedding a bitmap. `page.get_images(full=True)` returns nothing for these, and `extract_image` won't help. Render the page at high DPI, then crop to just the figure:

```python
page = doc[page_number]
pix = page.get_pixmap(dpi=300)
img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
crop = img.crop((x0, y0, x1, y1))   # bbox in rendered-page pixels
```

Measure the crop bbox once by saving a preview of the rendered page and eyeballing block coordinates. Keep the crop tight — exclude the figure caption ("Figure 5-1. Block Diagram"), any paragraph text above, and any heading immediately below.

Your pipeline should accept both source kinds on the same slide type — e.g. `{"kind": "xref", "xref": N}` vs. `{"kind": "page_crop", "page": N, "bbox": (...), "dpi": 300}`. Downstream rendering (scaling, centering, highlight overlays) is identical once you have the base PIL image.

#### Sub-segment highlights on extracted figures:

One static image per narration paragraph is often too coarse. If the narration walks through a block diagram or kit photo ("HDMI feeds the RX IP… then RGB-to-YCbCr… then SDI TX out… PROC_SS manages this"), split the slide into sub-segments — each with its own short narration phrase and a rectangular highlight in source-image pixel coordinates:

```python
{
    "type": "pdf_image",
    "source": {"kind": "xref", "xref": 16},
    "segments": [
        {"narration": "HDMI source feeds the transceiver and RX IP.",
         "bbox": (0, 200, 2225, 850)},
        {"narration": "Video is converted from RGB to YCbCr.",
         "bbox": (2300, 300, 2750, 610)},
        ...
    ],
}
```

Each sub-segment becomes its own video clip (same base image, different highlighted region). Draw the highlight as a rectangle stroke **on the source image before scaling** so edges stay crisp on the final 1080p frame. Use the vendor accent color, stroke width ~0.7% of the longer side (min 6px). Use a slightly shorter audio pad between sub-segments (0.25s) than between distinct slides (0.7s) so sub-segments feel continuous.

#### For text-heavy content (features, steps, procedures) — generate clean slides:

Do NOT extract these pages. Instead, read the text content, distill it into bullet points or numbered steps, and render a clean Pillow slide with:
- Dark background (#141824)
- Accent-colored top bar and bullet markers
- Bold heading, regular body text
- Max 6 items per slide

#### Placing extracted images on slides:

Center the extracted image on a dark background with padding:

```python
from PIL import Image
from io import BytesIO

# Load extracted image
src = Image.open(BytesIO(img_data["image"]))

# Fit to 1920x1080 with margins (60px sides, 40px top/bottom)
max_w, max_h = 1920 - 120, 1080 - 80
scale = min(max_w / src.width, max_h / src.height)
src = src.resize((int(src.width * scale), int(src.height * scale)), Image.LANCZOS)

# Center on dark canvas
canvas = Image.new("RGB", (1920, 1080), (20, 24, 36))
x = (1920 - src.width) // 2
y = (1080 - src.height) // 2
canvas.paste(src, (x, y))
```

### Step 3: Generate Narration Script

Write narration for each slide. Rules:

- **Total word count**: 180–250 words for a 1.5 min video (~2.5 words/second at normal TTS pace)
- **Tone**: Technical but conversational. Like an FAE giving a bench demo, not a datasheet reading.
- **Structure per slide**:
  - Title card: 1 sentence. What this is.
  - Feature intro: 2 sentences. What it does, why you'd care.
  - Block diagram: 3–4 sentences. Follow the data flow left-to-right. Name the key IP blocks.
  - Hardware setup: 3–4 sentences. Physical connections in order. Mention specific connector names (J25, J12, FMC, BNC).
  - Programming: 2 sentences. Tool name, job file, done indicator.
  - Running demo: 3 sentences. What to set, what to verify, what to try.
  - End card: 1 sentence. Where to download.

- **Avoid**: "In this video we will...", "As you can see...", "Let's go ahead and...". Just say the thing.
- **Do**: Use specific part numbers, connector labels, baud rates, resolution values. Precision builds trust.

### Step 4: Generate TTS Audio

Use one of these (in order of quality for English technical content):

1. **edge-tts** (free, Microsoft Neural voices) — best free option
   - Recommended voice: `en-US-AndrewMultilingualNeural` or `en-US-GuyNeural`
   - Rate: `+5%` to `+10%` (slightly faster than default — technical content feels sluggish at the neutral rate, and viewers are watching to learn, not to be lulled)
2. **ElevenLabs** (paid, highest quality)
3. **Google Cloud TTS** (paid, WaveNet voices are good)
4. **gTTS** (free, lower quality — last resort)

Generate one audio file per **clip**, not per slide. A "clip" is one narration chunk + one still frame. Slides with sub-segment highlights produce multiple clips from a single slide definition — key them as `{slide_idx}_{sub_idx}` so filenames stay stable across re-runs and the TTS cache (skip-if-exists) keeps working.

### Step 5: Assemble Video with FFmpeg

For each slide, create a video segment:

```
[slide image (1920x1080 PNG)] + [audio] → segment_N.mp4
```

Then concatenate all segments.

**FFmpeg filter chain per segment — keep it simple, static slides work best:**

```
ffmpeg -y \
  -loop 1 -i slide.png \
  -i audio.mp3 \
  -filter_complex "[0:v]scale=1920:1080,format=yuv420p[v];[1:a]apad=pad_dur=0.8[a]" \
  -map "[v]" -map "[a]" \
  -t DURATION \
  -c:v libx264 -preset medium -crf 23 \
  -c:a aac -b:a 192k \
  segment.mp4
```

**Important: do NOT use Ken Burns (zoompan) effects.** They look bad on technical content — text becomes blurry during zoom and diagrams lose readability. Static slides with clean typography look far more professional.

**Segment padding**: Add 0.8s silence after each segment (`apad=pad_dur=0.8`) for breathing room.

**Concatenation**: Use FFmpeg concat demuxer:
```
ffmpeg -f concat -safe 0 -i segments.txt -c:v libx264 -crf 22 -c:a aac output.mp4
```

### Step 6: Generate Title and End Cards

Use Pillow to generate simple cards:

- **Title card**: Dark background (#141824), white text, vendor accent color as top bar, document title + part number
- **End card**: "Get Started" + download URL + app note number
- Keep it clean — no gradients, no clip art, no busy backgrounds

### Step 7: Vendor Branding

Every non-endcard frame should carry the vendor's branding — logo in the top-right, app note number in the bottom-right — so the video reads as an official-looking quick-start, not a random slideshow.

- **Logo**: Extract once from page 1 of the PDF at high DPI (~8× for crisp downscaling). Auto-detect the top-right region, then post-process: white background → transparent, black text → white, vendor hex color preserved. Auto-crop to content bbox with a small padding, save as PNG with alpha. Reuse this asset across slides.
- **Placement**: 48px tall, top-right, 40px margin. On title and end cards, scale larger (~90–110px tall) and center.
- **Footer**: App note number ("Application Note AN6141") in a muted gray (#6E7890), bottom-right, 40px margin.
- **Accent color**: Use the vendor's brand color everywhere accents appear — top bar, bullet markers, step number circles, highlight strokes. Microchip is `#E6002E`; AMD/Xilinx is `#E00000`; TI is `#CC092F`; Intel is `#0071C5`.

Don't invent a logo or put branding on the title/endcard footer if the logo is already centered — one logo per frame, no duplication.

## Slide Type Reference

| Slide type | Source | When to use |
|------------|--------|-------------|
| `title` | Generated (Pillow) | Always first |
| `bullets` | Generated (Pillow) — text distilled from PDF | Features, requirements, supported configs |
| `pdf_image` (xref) | Embedded image extracted from PDF via `extract_image(xref)` | Block diagrams and hardware photos stored as bitmaps |
| `pdf_image` (page_crop) | PDF page rendered at high DPI + cropped | Vector block diagrams drawn natively in the PDF (no xref exists) |
| `steps` | Generated (Pillow) — steps distilled from PDF | Programming procedures, setup steps, demo instructions |
| `endcard` | Generated (Pillow) | Always last |

**Rule of thumb**: If the PDF page is mostly a figure/photo, try `get_images()` first — if it returns an xref, extract. If it returns nothing (vector figure), fall back to `page_crop`. If the page is mostly text/instructions, generate a clean slide instead.

## Per-Config Project Structure

Design the generator to run any app note without code changes — put the per-app-note content (PDF path, SLIDES list, title text, endcard URL) in a config module and have the pipeline take a config name on the command line:

```
python3 generate_video.py configs.an6141
python3 generate_video.py configs.an4053
```

Build artifacts go to `build/<config_name>/` so configs don't stomp each other's cached slides and TTS audio. The generator itself has no AN-specific logic.

## File Structure

```
project/
├── input.pdf                     # The app note
├── generate_video.py             # App-note-agnostic pipeline
├── configs/
│   ├── an6141.py                 # SLIDES, PDF_PATH, TITLE, ENDCARD
│   └── an4053.py                 # same shape, different content
├── assets/
│   └── vendor_logo_dark_bg.png   # Extracted once, reused across all configs
├── scripts/
│   └── extract_logo.py           # One-shot helper, not part of the main run
├── build/
│   └── <config_name>/
│       ├── slides/               # slide_{slide_idx}_{sub_idx}.png
│       ├── audio/                # audio_{slide_idx}_{sub_idx}.mp3 (cached)
│       └── seg_*.mp4             # Temporary segments
└── AN6141_QuickStart.mp4         # Final video (filename from config)
```

## Key Technical Decisions

| Decision | Recommendation | Why |
|----------|---------------|-----|
| Image extraction | PyMuPDF `extract_image(xref)` | Gets original embedded image, not a page screenshot |
| Slide generation | Pillow with DejaVu Sans | Available everywhere, clean rendering |
| TTS engine | edge-tts | Free, natural, no API key |
| Video codec | libx264, CRF 22–23 | Good quality/size tradeoff |
| Resolution | 1920x1080 | YouTube standard |
| FPS | 30 | Sufficient for static slides |
| Slide transitions | Hard cut (no effects) | Clean, professional, simple to implement |
| Ken Burns / zoompan | **Do not use** | Makes text blurry, looks cheap on technical content |
| Background music | None | Distracting for technical content |

## Adapting to Different Vendors

The PDF structure varies slightly by vendor but the pipeline is the same:

- **Microchip (PolarFire, PIC, SAM)**: Block diagram is usually in Section 3 "Design Overview". Hardware photo in Section 4. Programming tool is FlashPro Express or MPLAB IPE.
- **Texas Instruments**: Look for "System Overview" figure. Hardware is in "Getting Started". Programming via CCS or UniFlash.
- **AMD/Xilinx**: "Design Summary" or "Top-Level Block Diagram". Hardware in "Board Setup". Programming via Vivado Hardware Manager.
- **Intel/Altera**: "System Architecture" figure. Programming via Quartus Programmer.
- **NXP**: "Block Diagram" section. Programming via MCUXpresso or blhost.

## Example Narration (for reference — adapt to your PDF)

> "Quick-start guide for the HDMI to SDI Converter on PolarFire FPGA."
>
> "This design converts HDMI to SDI with dynamic rate support. It handles 720p, 1080p, and 4K automatically, with SDI rates from 1.5G to 12G."
>
> "Here's the data path. HDMI input feeds the receiver IP, video is converted from RGB to YCbCr, then the SDI TX IP outputs it. A RISC-V processor detects resolution changes and reconfigures the transceivers on the fly."
>
> "For hardware: connect the SDI Daughter Card via FMC. Run a BNC cable to your SDI monitor. Plug HDMI source into the receiver port. Set jumper J25 to pins 3 and 4."
>
> "Program the device with FlashPro Express. Create a new job, browse to the job file, and click Run. Wait for Run Passed."
>
> "Set your HDMI source to a supported resolution like 1080p60. The SDI output appears automatically. Switch resolutions and the system adapts in real time. Use UART at 115200 baud to monitor status."
>
> "Download design files at microchip.com. Search for AN6141."
