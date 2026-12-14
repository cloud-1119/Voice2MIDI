"""Entry point for the desktop GUI: `voice2midi-gui` or `python -m voice2midi.gui`."""

import sys

MISSING_PYSIDE6 = "error: PySide6 is not installed; run: pip install -e .[gui]"


def main(argv: list[str] | None = None) -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(MISSING_PYSIDE6, file=sys.stderr)
        return 1

    from .theme import stylesheet
    from .window import MainWindow

    app = QApplication.instance() or QApplication(["voice2midi-gui", *(argv or [])])
    app.setStyleSheet(stylesheet())
    window = MainWindow()
    window.show()
    return app.exec()
