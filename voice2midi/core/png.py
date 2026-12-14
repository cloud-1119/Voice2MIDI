"""Pitch curve + note blocks -> PNG chart."""

import io

from PIL import Image, ImageDraw, ImageFont

from .chart import chart_duration, note_name, pitch_range, time_step
from .types import Note, PitchCurve

WIDTH, HEIGHT = 1600, 600
MARGIN_LEFT, MARGIN_RIGHT, MARGIN_TOP, MARGIN_BOTTOM = 70, 20, 30, 50
MIN_LABEL_SPACING_PX = 14

BACKGROUND = (255, 255, 255, 255)
GRID = (232, 232, 232, 255)
GRID_C = (190, 190, 190, 255)
AXIS = (60, 60, 60, 255)
NOTE_FILL = (90, 140, 220, 110)
NOTE_EDGE = (50, 100, 190, 255)
CURVE = (215, 60, 40, 255)

def render_png(curve: PitchCurve, notes: list[Note]) -> bytes:
    lo, hi = pitch_range(curve, notes)
    duration = chart_duration(curve, notes)
    plot_w = WIDTH - MARGIN_LEFT - MARGIN_RIGHT
    plot_h = HEIGHT - MARGIN_TOP - MARGIN_BOTTOM

    def x(t: float) -> float:
        return MARGIN_LEFT + t / duration * plot_w

    def y(pitch: float) -> float:
        return MARGIN_TOP + (hi - pitch) / (hi - lo) * plot_h

    image = Image.new("RGBA", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=12)

    px_per_semitone = plot_h / (hi - lo)
    for pitch in range(lo, hi + 1):
        is_c = pitch % 12 == 0
        draw.line([(MARGIN_LEFT, y(pitch)), (WIDTH - MARGIN_RIGHT, y(pitch))], fill=GRID_C if is_c else GRID)
        if is_c or px_per_semitone >= MIN_LABEL_SPACING_PX:
            draw.text((MARGIN_LEFT - 8, y(pitch)), note_name(pitch), fill=AXIS, font=font, anchor="rm")

    step = time_step(duration)
    for i in range(int(duration / step + 1e-9) + 1):
        t = i * step
        draw.line([(x(t), MARGIN_TOP), (x(t), HEIGHT - MARGIN_BOTTOM)], fill=GRID)
        draw.text((x(t), HEIGHT - MARGIN_BOTTOM + 6), f"{t:g}", fill=AXIS, font=font, anchor="mt")
    draw.text((MARGIN_LEFT + plot_w / 2, HEIGHT - 14), "time (s)", fill=AXIS, font=font, anchor="mm")

    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    for note in notes:
        box = [x(note.start_s), y(note.pitch + 0.5), x(note.end_s), y(note.pitch - 0.5)]
        overlay_draw.rectangle(box, fill=NOTE_FILL, outline=NOTE_EDGE)
    image = Image.alpha_composite(image, overlay)
    draw = ImageDraw.Draw(image)

    segment: list[tuple[float, float]] = []
    for frame in curve.frames + [None]:
        if frame is not None and frame.voiced and frame.midi_cents is not None:
            segment.append((x(frame.time_s), y(frame.midi_cents / 100.0)))
            continue
        if len(segment) > 1:
            draw.line(segment, fill=CURVE, width=2, joint="curve")
        elif segment:
            draw.point(segment, fill=CURVE)
        segment = []

    draw.rectangle(
        [MARGIN_LEFT, MARGIN_TOP, WIDTH - MARGIN_RIGHT, HEIGHT - MARGIN_BOTTOM], outline=AXIS
    )
    legend_x = WIDTH - MARGIN_RIGHT - 230
    draw.line([(legend_x, 15), (legend_x + 24, 15)], fill=CURVE, width=2)
    draw.text((legend_x + 30, 15), "pitch curve", fill=AXIS, font=font, anchor="lm")
    draw.rectangle([legend_x + 120, 9, legend_x + 144, 21], fill=NOTE_FILL[:3] + (255,), outline=NOTE_EDGE)
    draw.text((legend_x + 150, 15), "MIDI notes", fill=AXIS, font=font, anchor="lm")

    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()
