"""Interactive pitch preview: notes, pitch curve, and time/pitch axes drawn with QPainter."""

from bisect import bisect_left, bisect_right
from math import ceil

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QToolTip, QWidget

from voice2midi.core import (
    Note,
    PitchCurve,
    chart_duration,
    note_name,
    pitch_range,
    time_step,
)

from .theme import PALETTE
from .viewport import Viewport

MARGIN_LEFT, MARGIN_RIGHT, MARGIN_TOP, MARGIN_BOTTOM = 64, 16, 12, 28
ZOOM_IN, ZOOM_OUT = 2.0, 0.5


def _color(name: str) -> QColor:
    return QColor(PALETTE[name])


class PitchPreview(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(420, 260)
        self._curve: PitchCurve | None = None
        self._notes: list[Note] = []
        self._times: list[float] = []
        self._viewport: Viewport | None = None
        self._drag_x: float | None = None

    # ----- data -------------------------------------------------------------

    def set_result(self, curve: PitchCurve, notes: list[Note]) -> None:
        """Show a new result with the full time range visible."""
        lo, hi = pitch_range(curve, notes)
        self._curve = curve
        self._notes = notes
        self._times = [f.time_s for f in curve.frames]
        self._viewport = Viewport(chart_duration(curve, notes), lo, hi, self._plot_w(), self._plot_h())
        self.update()

    def has_result(self) -> bool:
        return self._viewport is not None

    def visible_range(self) -> tuple[float, float] | None:
        return self._viewport.visible if self._viewport else None

    # ----- view operations (also used by the mouse and wheel handlers) ------

    def zoom_at_pixel(self, x: float, factor: float) -> None:
        if self._viewport is None:
            return
        self._viewport.zoom(factor, self._viewport.x_to_time(x - MARGIN_LEFT))
        self.update()

    def pan_pixels(self, dx: float) -> None:
        if self._viewport is None:
            return
        t0, t1 = self._viewport.visible
        self._viewport.pan(-dx / self._plot_w() * (t1 - t0))
        self.update()

    def reset_view(self) -> None:
        if self._viewport is not None:
            self._viewport.reset()
            self.update()

    # ----- geometry ----------------------------------------------------------

    def _plot_w(self) -> int:
        return max(1, self.width() - MARGIN_LEFT - MARGIN_RIGHT)

    def _plot_h(self) -> int:
        return max(1, self.height() - MARGIN_TOP - MARGIN_BOTTOM)

    def _in_plot(self, x: float, y: float) -> bool:
        return MARGIN_LEFT <= x <= MARGIN_LEFT + self._plot_w() and MARGIN_TOP <= y <= MARGIN_TOP + self._plot_h()

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if self._viewport is not None:
            self._viewport.resize(self._plot_w(), self._plot_h())
        super().resizeEvent(event)

    # ----- mouse and wheel ---------------------------------------------------

    def wheelEvent(self, event) -> None:  # noqa: N802
        delta = event.angleDelta().y()
        if delta:
            self.zoom_at_pixel(event.position().x(), ZOOM_IN if delta > 0 else ZOOM_OUT)
        event.accept()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_x = event.position().x()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        x, y = event.position().x(), event.position().y()
        if self._drag_x is not None:
            self.pan_pixels(x - self._drag_x)
            self._drag_x = x
            return
        if self._viewport is None or not self._in_plot(x, y):
            QToolTip.hideText()
            return
        text = self._viewport.hover_info(self._curve, self._viewport.x_to_time(x - MARGIN_LEFT))
        QToolTip.showText(event.globalPosition().toPoint(), text, self)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_x = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.reset_view()

    # ----- painting ----------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), _color("slate_gray"))
        if self._viewport is None:
            painter.setPen(_color("cool_gray"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "尚未轉換")
            painter.end()
            return

        vp = self._viewport
        plot_w, plot_h = self._plot_w(), self._plot_h()

        def x_of(t: float) -> float:
            return MARGIN_LEFT + vp.time_to_x(t)

        def y_of(pitch: float) -> float:
            return MARGIN_TOP + vp.pitch_to_y(pitch)

        grid = QPen(_color("mossy_sage"))
        label_pen = QPen(_color("cool_gray"))
        px_per_semitone = plot_h / (vp.pitch_hi - vp.pitch_lo)
        for pitch in range(vp.pitch_lo, vp.pitch_hi + 1):
            y = y_of(pitch)
            painter.setPen(grid)
            painter.drawLine(QLineF(MARGIN_LEFT, y, MARGIN_LEFT + plot_w, y))
            if pitch % 12 == 0 or px_per_semitone >= 12:
                painter.setPen(label_pen)
                painter.drawText(
                    QRectF(0, y - 8, MARGIN_LEFT - 6, 16),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    note_name(pitch),
                )

        step = time_step(vp.duration_s)
        k = ceil(vp.t0 / step - 1e-9)
        while k * step <= vp.t1 + 1e-9:
            t = k * step
            x = x_of(t)
            painter.setPen(grid)
            painter.drawLine(QLineF(x, MARGIN_TOP, x, MARGIN_TOP + plot_h))
            painter.setPen(label_pen)
            painter.drawText(QRectF(x - 30, MARGIN_TOP + plot_h + 4, 60, 16), Qt.AlignmentFlag.AlignCenter, f"{t:g}")
            k += 1

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_color("tundra_green"))
        for note in self._notes:
            if note.end_s < vp.t0 or note.start_s > vp.t1:
                continue
            painter.drawRect(QRectF(x_of(note.start_s), y_of(note.pitch + 0.5),
                                    x_of(note.end_s) - x_of(note.start_s), y_of(note.pitch - 0.5) - y_of(note.pitch + 0.5)))

        if self._curve is not None:
            hop = self._curve.hop_s
            first = bisect_left(self._times, vp.t0 - hop)
            last = bisect_right(self._times, vp.t1 + hop)
            painter.setPen(QPen(_color("dusty_turquoise"), 2))
            previous: QPointF | None = None
            for frame in self._curve.frames[first:last]:
                if frame.voiced and frame.midi_cents is not None:
                    point = QPointF(x_of(frame.time_s), y_of(frame.midi_cents / 100.0))
                    if previous is not None:
                        painter.drawLine(QLineF(previous, point))
                    previous = point
                else:
                    previous = None

        painter.setPen(QPen(_color("mossy_sage")))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(MARGIN_LEFT, MARGIN_TOP, plot_w, plot_h))
        painter.end()
