"""Main window: choose a recording, tune parameters, convert in the background, preview, and save."""

from dataclasses import dataclass
from functools import partial
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from voice2midi.core import CoreError, MidiOptions, NoteConfig, PitchConfig
from voice2midi.decode import load_mono
from voice2midi.pipeline import ConversionResult, OutputWriteError, convert, output_paths, write_outputs

from .preview import PitchPreview

DECODE_ERRORS = (RuntimeError, OSError, ValueError)
AUDIO_FILTER = "音檔 (*.wav *.flac *.mp3)"
PARAMS_CHANGED_HINT = "參數已變更，尚未重新轉換"


@dataclass(frozen=True)
class Settings:
    pitch: PitchConfig
    note: NoteConfig
    midi: MidiOptions


class ConvertWorker(QObject):
    """Runs decoding and conversion off the UI thread."""

    succeeded = Signal(object, object, object)  # ConversionResult, input Path, Settings used
    failed = Signal(str)

    def __init__(self, path: Path, settings: Settings):
        super().__init__()
        self._path = path
        self._settings = settings

    def run(self) -> None:
        try:
            mono, sample_rate = load_mono(str(self._path))
        except DECODE_ERRORS as exc:
            self.failed.emit(f"無法解碼音檔：{self._path.name}（{exc}）")
            return
        try:
            s = self._settings
            result = convert(mono, sample_rate, s.pitch, s.note, s.midi)
        except CoreError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # keep the window alive on unexpected failures
            self.failed.emit(f"轉換失敗：{exc}")
            return
        self.succeeded.emit(result, self._path, self._settings)


class MainWindow(QMainWindow):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Voice2MIDI")
        self.resize(1100, 680)

        self._input_path: Path | None = None
        self._result: ConversionResult | None = None
        self._result_path: Path | None = None
        self._converted_settings: Settings | None = None
        self._status_base = "請選擇音檔"
        self._busy = False
        # Each running conversion keeps its thread and worker alive here until that
        # thread finishes. Removing only its own entry keeps a newer job safe.
        self._jobs: dict[QThread, ConvertWorker] = {}

        self._build_controls()
        self._build_layout()
        self._refresh_buttons()
        self._refresh_status()

    # ----- construction ------------------------------------------------------

    def _build_controls(self) -> None:
        self.input_edit = QLineEdit(readOnly=True, placeholderText="尚未選擇音檔")
        self.input_button = QPushButton("選擇…")
        self.output_edit = QLineEdit(readOnly=True, placeholderText="與音檔相同")
        self.output_button = QPushButton("選擇…")

        self.fmin_spin = self._double(0.001, 20000.0, 3, 65.0)
        self.fmax_spin = self._double(0.001, 20000.0, 3, 1000.0)
        self.threshold_spin = self._double(0.0, 1.0, 2, 0.5, step=0.05)
        self.split_spin = self._double(0.001, 10000.0, 1, 50.0)
        self.min_note_spin = self._double(0.001, 60000.0, 1, 60.0)

        self.bend_check = QCheckBox("Pitch bend（保留滑音與顫音）")
        self.bend_spin = QSpinBox()
        self.bend_spin.setRange(1, 24)
        self.bend_spin.setValue(2)
        self.bend_spin.setSuffix(" 半音")
        self.bend_spin.setEnabled(False)

        self.convert_button = QPushButton("轉換", objectName="primary")
        self.save_button = QPushButton("儲存")

        self.preview = PitchPreview()

        self.input_button.clicked.connect(self._choose_input)
        self.output_button.clicked.connect(self._choose_output)
        self.convert_button.clicked.connect(self.start_conversion)
        self.save_button.clicked.connect(self.save)
        self.bend_check.toggled.connect(self.bend_spin.setEnabled)
        for widget in (self.fmin_spin, self.fmax_spin, self.threshold_spin, self.split_spin,
                       self.min_note_spin, self.bend_spin):
            widget.valueChanged.connect(self._on_params_changed)
        self.bend_check.toggled.connect(self._on_params_changed)

    def _double(self, low: float, high: float, decimals: int, value: float, step: float = 1.0) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(low, high)
        spin.setDecimals(decimals)
        spin.setSingleStep(step)
        spin.setValue(value)
        return spin

    def _build_layout(self) -> None:
        panel = QFrame(objectName="panel")
        grid = QGridLayout(panel)
        title = QLabel("Voice2MIDI", objectName="title")
        grid.addWidget(title, 0, 0, 1, 3)

        grid.addWidget(QLabel("音檔"), 1, 0, 1, 3)
        grid.addWidget(self.input_edit, 2, 0, 1, 2)
        grid.addWidget(self.input_button, 2, 2)
        grid.addWidget(QLabel("輸出資料夾"), 3, 0, 1, 3)
        grid.addWidget(self.output_edit, 4, 0, 1, 2)
        grid.addWidget(self.output_button, 4, 2)

        rows = [
            ("最低音 (Hz)", self.fmin_spin),
            ("最高音 (Hz)", self.fmax_spin),
            ("有聲門檻", self.threshold_spin),
            ("切音音分 (cents)", self.split_spin),
            ("最短音符 (ms)", self.min_note_spin),
        ]
        row = 5
        for label, widget in rows:
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(widget, row, 1, 1, 2)
            row += 1
        grid.addWidget(self.bend_check, row, 0, 1, 3)
        grid.addWidget(self.bend_spin, row + 1, 1, 1, 2)
        grid.addWidget(self.convert_button, row + 2, 0, 1, 3)
        grid.addWidget(self.save_button, row + 3, 0, 1, 3)
        grid.setRowStretch(row + 4, 1)

        root = QWidget(objectName="root")
        layout = QHBoxLayout(root)
        layout.addWidget(panel, 0)
        layout.addWidget(self.preview, 1)
        self.setCentralWidget(root)

    # ----- state -------------------------------------------------------------

    def settings(self) -> Settings:
        """Parameter values as the core expects them, read right now."""
        return Settings(
            pitch=PitchConfig(fmin_hz=self.fmin_spin.value(), fmax_hz=self.fmax_spin.value()),
            note=NoteConfig(
                voicing_threshold=self.threshold_spin.value(),
                split_cents=self.split_spin.value(),
                min_note_ms=self.min_note_spin.value(),
            ),
            midi=MidiOptions(pitch_bend=self.bend_check.isChecked(), bend_range=self.bend_spin.value()),
        )

    def is_busy(self) -> bool:
        return self._busy

    def status_text(self) -> str:
        return self.statusBar().currentMessage()

    def _refresh_buttons(self) -> None:
        busy = self.is_busy()
        self.convert_button.setEnabled(self._input_path is not None and not busy)
        self.save_button.setEnabled(self._result is not None and not busy)

    def _refresh_status(self) -> None:
        text = self._status_base
        if self._result is not None and self._converted_settings != self.settings():
            text = f"{text}；{PARAMS_CHANGED_HINT}" if text else PARAMS_CHANGED_HINT
        self.statusBar().showMessage(text)

    def _set_status(self, text: str) -> None:
        self._status_base = text
        self._refresh_status()

    def _on_params_changed(self, *_args) -> None:
        self._refresh_status()

    # ----- input and output --------------------------------------------------

    def set_input_path(self, path: str | Path) -> None:
        self._input_path = Path(path)
        self.input_edit.setText(str(self._input_path))
        self._refresh_buttons()
        self._set_status(f"已選擇：{self._input_path.name}")

    def set_output_dir(self, path: str | Path | None) -> None:
        self.output_edit.setText("" if path is None else str(path))

    def _choose_input(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "選擇音檔", "", AUDIO_FILTER)
        if path:
            self.set_input_path(path)

    def _choose_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "選擇輸出資料夾")
        if path:
            self.set_output_dir(path)

    # ----- conversion ----------------------------------------------------------

    def start_conversion(self) -> None:
        if self._input_path is None or self.is_busy():
            return
        # Parameters are read now, at the press, and travel with the worker.
        self._busy = True
        thread = QThread(self)
        worker = ConvertWorker(self._input_path, self.settings())
        worker.moveToThread(thread)
        self._jobs[thread] = worker
        thread.started.connect(worker.run)
        worker.succeeded.connect(self._on_converted)
        worker.failed.connect(self._on_failed)
        worker.succeeded.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(partial(self._jobs.pop, thread, None))
        thread.start()
        self._refresh_buttons()
        self._set_status("轉換中…")

    def _on_converted(self, result: ConversionResult, path: Path, settings: Settings) -> None:
        self._busy = False
        self._converted_settings = settings
        self._result = result
        self._result_path = path
        self.preview.set_result(result.curve, result.notes)
        self._refresh_buttons()
        self._set_status(self._success_message(result, settings))

    def _on_failed(self, message: str) -> None:
        self._busy = False
        self._refresh_buttons()
        self._set_status(message)

    def _success_message(self, result: ConversionResult, settings: Settings) -> str:
        parts = [f"音符數：{len(result.notes)}"]
        if not result.notes:
            parts.append("警告：未轉出任何音符")
        if settings.midi.pitch_bend and result.report.clamped_frames:
            parts.append(
                f"警告：{result.report.clamped_frames} 個音高彎曲點超出 ±{settings.midi.bend_range} 半音而被截斷"
                "（可調大彎曲範圍）"
            )
        return "；".join(parts)

    # ----- saving --------------------------------------------------------------

    def save(self) -> None:
        if self._result is None or self._result_path is None or self.is_busy():
            return
        out_dir = Path(self.output_edit.text()) if self.output_edit.text() else self._result_path.parent
        if not out_dir.is_dir():
            self._set_status(f"輸出資料夾不存在：{out_dir}")
            return
        stem = self._result_path.stem
        existing = [p for p in output_paths(out_dir, stem) if p.exists()]
        if existing:
            names = "\n".join(p.name for p in existing)
            answer = QMessageBox.question(
                self,
                "覆蓋既有檔案",
                f"以下檔案將被覆蓋：\n{names}\n\n是否繼續？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self._set_status("已取消，未寫入任何檔案")
                return
        try:
            write_outputs(out_dir, stem, self._result)
        except OutputWriteError as exc:
            self._set_status(f"無法寫入：{exc.path.name}（{exc.reason}）")
            return
        self._set_status(f"已儲存至：{out_dir}")

    # ----- lifecycle -----------------------------------------------------------

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        # Wait for any in-flight conversion so Qt does not tear down a running thread.
        for thread in list(self._jobs):
            thread.quit()
            thread.wait()
        super().closeEvent(event)
