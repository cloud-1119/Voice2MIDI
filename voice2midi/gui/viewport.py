"""Time-axis viewport and coordinate mapping for the pitch preview.

Pure Python with no Qt import, so zoom, pan, and tooltip rules can be tested
without PySide6 installed.
"""

from bisect import bisect_left

from voice2midi.core import PitchCurve, note_name

MIN_VISIBLE_S = 0.1


class Viewport:
    """Which slice of the recording is visible, and how time and pitch map to pixels."""

    def __init__(self, duration_s: float, pitch_lo: int, pitch_hi: int, width_px: int, height_px: int):
        if duration_s <= 0:
            raise ValueError("duration must be positive")
        self.duration_s = float(duration_s)
        self.pitch_lo = pitch_lo
        self.pitch_hi = pitch_hi
        self.width_px = width_px
        self.height_px = height_px
        self.t0 = 0.0
        self.t1 = self.duration_s

    @property
    def visible(self) -> tuple[float, float]:
        return self.t0, self.t1

    def resize(self, width_px: int, height_px: int) -> None:
        self.width_px = width_px
        self.height_px = height_px

    def zoom(self, factor: float, anchor_time: float) -> None:
        """Zoom by `factor` (2 = twice as close) keeping `anchor_time` at the same screen position."""
        if factor <= 0:
            raise ValueError("zoom factor must be positive")
        span = self.t1 - self.t0
        new_span = self._clamp_span(span / factor)
        relative = (anchor_time - self.t0) / span
        self._set(anchor_time - relative * new_span, new_span)

    def pan(self, delta_s: float) -> None:
        self._set(self.t0 + delta_s, self.t1 - self.t0)

    def reset(self) -> None:
        self._set(0.0, self.duration_s)

    def _clamp_span(self, span: float) -> float:
        """Limit a visible width to [min visible, full duration]."""
        return min(max(span, min(MIN_VISIBLE_S, self.duration_s)), self.duration_s)

    def _set(self, t0: float, span: float) -> None:
        """Clamp the span and keep the window inside [0, duration]."""
        span = self._clamp_span(span)
        t0 = min(max(t0, 0.0), self.duration_s - span)
        self.t0, self.t1 = t0, t0 + span

    def time_to_x(self, time_s: float) -> float:
        return (time_s - self.t0) / (self.t1 - self.t0) * self.width_px

    def x_to_time(self, x: float) -> float:
        return self.t0 + x / self.width_px * (self.t1 - self.t0)

    def pitch_to_y(self, pitch: float) -> float:
        return (self.pitch_hi - pitch) / (self.pitch_hi - self.pitch_lo) * self.height_px

    def y_to_pitch(self, y: float) -> float:
        return self.pitch_hi - y / self.height_px * (self.pitch_hi - self.pitch_lo)

    def hover_info(self, curve: PitchCurve, time_s: float) -> str:
        """Tooltip text for the frame nearest `time_s`, e.g. `1.234 s　A4 +12¢　443.1 Hz`."""
        frames = curve.frames
        if not frames:
            return ""
        times = [f.time_s for f in frames]
        i = bisect_left(times, time_s)
        candidates = [frames[j] for j in (i - 1, i) if 0 <= j < len(frames)]
        frame = min(candidates, key=lambda f: abs(f.time_s - time_s))
        if not frame.voiced or frame.midi_cents is None or frame.f0_hz is None:
            return f"{frame.time_s:.3f} s　無聲"
        nearest = round(frame.midi_cents / 100.0)
        cents = frame.midi_cents - nearest * 100
        return f"{frame.time_s:.3f} s　{note_name(nearest)} {cents:+.0f}¢　{frame.f0_hz:.1f} Hz"
