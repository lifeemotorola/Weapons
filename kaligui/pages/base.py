"""Base classes for Kali Forge pages.

``ToolPage`` lays out the shared chrome (page header, resizable splitter,
form column, output console, action buttons) and manages the two runners:

* ``self.runner``  – external binaries via QProcess
* ``self.builtin`` – Python-native analyzers on a worker thread

``ExternalToolPage`` adds dependency checking, command previews, automatic
logging and exit-code reporting for pages that shell out to Kali tools.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Sequence

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget,
)

from ..core.runner import BuiltinContext, BuiltinRunner, ProcessRunner, format_command
from ..theme import Palette
from ..ui.widgets import (
    Badge, Card, CommandPreview, Console, PageHeader, SectionLabel,
    make_button, repolish,
)

LOGS_DIR = Path.home() / ".kali-forge" / "logs"


class ToolPage(QWidget):
    """Common chrome and run management for every tool page."""

    #: emitted when a page wants the window to switch pages (e.g. dashboard)
    navigate = pyqtSignal(str)
    #: emitted when the user wants the Academy lesson for this page
    learn_requested = pyqtSignal(str)

    #: vector icon shown in the page header (override per page)
    page_icon = "terminal"
    page_accent = Palette.ACCENT

    def __init__(self, key: str, title: str, subtitle: str, parent=None) -> None:
        super().__init__(parent)
        self.key = key
        self.page_title = title
        self._running = False
        self._auto_log = True
        self._last_started: Optional[datetime] = None
        self._last_exit: Optional[int] = None
        self._last_duration: float = 0.0
        self._last_command: str = ""

        self.runner = ProcessRunner(self)
        self.runner.output.connect(self._on_output)
        self.runner.finished.connect(self._on_external_finished)
        self.runner.failed.connect(self._on_runner_failed)

        self.builtin = BuiltinRunner(self)
        self.builtin.output.connect(self._on_output)
        self.builtin.finished.connect(self._on_builtin_finished)
        self.builtin.failed.connect(self._on_runner_failed)

        self._build_chrome(title, subtitle)

    # ------------------------------------------------------------------
    # Chrome
    # ------------------------------------------------------------------

    def _build_chrome(self, title: str, subtitle: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(14)

        self.header = PageHeader(title, subtitle, icon_name=self.page_icon, accent=self.page_accent)
        root.addWidget(self.header)

        # "Learn" button — opens the matching Kali Academy lesson.
        self.learn_button = make_button("LEARN", "smallButton", "academy", Palette.TEXT_DIM, 13)
        self.learn_button.setFixedHeight(28)
        self.learn_button.setToolTip("Open the guided guide for this tool in Kali Academy")
        self.learn_button.clicked.connect(self._request_learn)
        self.header.layout().insertWidget(1, self.learn_button, 0, Qt.AlignTop)

        self.splitter = QSplitter(Qt.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(2)

        # -- form column (scrollable) --
        self._form_host = QWidget()
        self.form_layout = QVBoxLayout(self._form_host)
        self.form_layout.setContentsMargins(0, 0, 6, 0)
        self.form_layout.setSpacing(14)

        self.form_scroll = QScrollArea()
        self.form_scroll.setWidgetResizable(True)
        self.form_scroll.setFrameShape(QFrame.NoFrame)
        self.form_scroll.setWidget(self._form_host)
        self.form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.splitter.addWidget(self.form_scroll)

        # -- console --
        self.console = Console()
        self.splitter.addWidget(self._build_console_card())
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.setSizes([420, 280])

        root.addWidget(self.splitter, 1)

    def _build_console_card(self) -> QFrame:
        card = Card()
        card._outer.setContentsMargins(14, 10, 14, 12)
        card._outer.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(SectionLabel("OUTPUT"))
        self.status_label = QLabel("idle")
        self.status_label.setObjectName("consoleHeader")
        row.addWidget(self.status_label)
        row.addStretch(1)

        self.btn_copy = make_button("COPY", "smallButton", "copy", Palette.TEXT_DIM, 13)
        self.btn_copy.clicked.connect(self.copy_output)
        self.btn_save = make_button("SAVE LOG", "smallButton", "save", Palette.TEXT_DIM, 13)
        self.btn_save.clicked.connect(self.save_output_dialog)
        self.btn_clear = make_button("CLEAR", "smallButton", "trash", Palette.TEXT_DIM, 13)
        self.btn_clear.clicked.connect(self.clear_output)
        for button in (self.btn_copy, self.btn_save, self.btn_clear):
            button.setFixedHeight(28)
            button.setIconSize(QSize(13, 13))
            row.addWidget(button)

        card.body.addLayout(row)
        card.body.addWidget(self.console, 1)
        return card

    def _request_learn(self) -> None:
        self.learn_requested.emit(self.key)

    # ------------------------------------------------------------------
    # Form building helpers
    # ------------------------------------------------------------------

    def add_form_card(self, card: QWidget) -> QWidget:
        self.form_layout.addWidget(card)
        return card

    def finish_form(self) -> None:
        """Add stretch so cards stay top-aligned when the form is short."""
        self.form_layout.addStretch(1)

    def add_command_preview(self, card: Card, label: str = "COMMAND") -> CommandPreview:
        card.body.addWidget(SectionLabel(label))
        preview = CommandPreview()
        card.body.addWidget(preview)
        self.preview = preview
        return preview

    def add_action_row(self, card: Card, run_text: str = "▶  RUN") -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        self.run_button = make_button(re.sub(r"^[^A-Za-z0-9]+", "", run_text), "primaryButton", "play", "#03131a", 14)
        self.run_button.setMinimumWidth(150)
        self.run_button.setIconSize(QSize(14, 14))
        self.run_button.clicked.connect(self.start_run)
        row.addWidget(self.run_button)

        self.stop_button = make_button("STOP", "dangerButton", "stop", Palette.RED, 13)
        self.stop_button.setIconSize(QSize(13, 13))
        self.stop_button.clicked.connect(self.stop_run)
        self.stop_button.setEnabled(False)
        row.addWidget(self.stop_button)

        card.body.addLayout(row)
        return row

    def register_preview_fields(self, *widgets) -> None:
        """Recompute the command preview whenever any widget changes."""
        for widget in widgets:
            if isinstance(widget, QLineEdit):
                widget.textChanged.connect(self.refresh_preview)
            elif hasattr(widget, "currentIndexChanged"):
                widget.currentIndexChanged.connect(self.refresh_preview)
            elif hasattr(widget, "valueChanged"):
                widget.valueChanged.connect(self.refresh_preview)
            elif hasattr(widget, "stateChanged"):
                widget.stateChanged.connect(self.refresh_preview)
            elif hasattr(widget, "currentTextChanged"):
                widget.currentTextChanged.connect(self.refresh_preview)

    def preview_prefix(self) -> str:
        return "$"

    def refresh_preview(self, *_args) -> None:
        if not hasattr(self, "preview"):
            return
        try:
            argv = self.build_argv()
        except Exception:  # noqa: BLE001 - preview must never crash the UI
            argv = None
        if argv:
            self.preview.set_command(f"{self.preview_prefix()} {format_command(argv)}")
        else:
            self.preview.set_command("")

    def build_argv(self) -> Optional[List[str]]:
        """Pages override this to return the command line for the preview."""
        return None

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------

    def clear_invalidations(self) -> None:
        for field in self.findChildren(QLineEdit):
            if field.property("invalid") == "true":
                field.setProperty("invalid", "false")
                repolish(field)

    def mark_invalid(self, field: QLineEdit, message: str) -> None:
        field.setProperty("invalid", "true")
        repolish(field)
        field.setFocus()
        field.selectAll()
        self.console.error(message)
        self.header.set_badge("CHECK INPUT", "missing")

    # ------------------------------------------------------------------
    # Run management
    # ------------------------------------------------------------------

    def is_running(self) -> bool:
        return self._running

    def start_run(self) -> None:  # pragma: no cover - overridden by pages
        raise NotImplementedError

    def stop_run(self) -> None:
        if self.runner.is_running():
            self.console.warn("Stopping process…")
            self.runner.stop()
        if self.builtin.is_running():
            self.console.warn("Cancelling…")
            self.builtin.stop()

    def _set_running(self, running: bool) -> None:
        self._running = running
        if hasattr(self, "run_button"):
            self.run_button.setEnabled(not running)
        if hasattr(self, "stop_button"):
            self.stop_button.setEnabled(running)
        if running:
            self.header.set_badge("RUNNING", "running")
            self.status_label.setText("running…")
        else:
            self.status_label.setText(
                f"exit {self._last_exit} · {self._last_duration:.2f}s · {datetime.now():%H:%M:%S}"
                if self._last_exit is not None else "idle"
            )

    def _begin_run(self, argv: Sequence[str], clear: bool = True) -> None:
        self._last_started = datetime.now()
        self._last_command = format_command(argv)
        if clear:
            self.console.clear_output()
        self.console.rule(f"{self.page_title.upper()} · {self._last_started:%Y-%m-%d %H:%M:%S}")
        self.console.write_output(
            f"\x1b[90m$\x1b[0m \x1b[1;37m{self._last_command}\x1b[0m\n\n"
        )
        self._set_running(True)

    def _on_output(self, text: str) -> None:
        self.console.write_output(text)

    def _on_runner_failed(self, message: str) -> None:
        self._set_running(False)
        self.console.error(message)
        self.header.set_badge("ERROR", "missing")

    def _on_external_finished(self, exit_code: int, duration: float, stopped: bool) -> None:
        self._last_exit = exit_code
        self._last_duration = duration
        self._set_running(False)

        if stopped:
            self.header.set_badge("STOPPED", "stopped")
            self.console.warn(f"Stopped by user after {duration:.2f}s.")
        elif exit_code == 0:
            self.header.set_badge("DONE", "installed")
            self.console.success(f"Completed in {duration:.2f}s · exit code 0")
        else:
            self.header.set_badge(f"EXIT {exit_code}", "missing")
            self.console.warn(f"Process exited with code {exit_code} after {duration:.2f}s")

        self._auto_save_log()

    def _on_builtin_finished(self, exit_code: int, duration: float, stopped: bool) -> None:
        self._last_exit = exit_code
        self._last_duration = duration
        self._set_running(False)

        if stopped:
            self.header.set_badge("STOPPED", "stopped")
        elif exit_code == 0:
            self.header.set_badge("DONE", "installed")
            self.console.success(f"Completed in {duration:.2f}s")
        else:
            self.header.set_badge(f"EXIT {exit_code}", "missing")
        self._auto_save_log()

    # ------------------------------------------------------------------
    # Built-in runner helper
    # ------------------------------------------------------------------

    def run_builtin(self, func, *, clear: bool = True, **kwargs) -> None:
        if self._running:
            self.console.warn("A task is already running on this page.")
            return
        self._last_started = datetime.now()
        self._last_command = f"builtin:{func.__name__}"
        if clear:
            self.console.clear_output()
        self.console.rule(f"{self.page_title.upper()} · {self._last_started:%Y-%m-%d %H:%M:%S}")
        self._set_running(True)
        self.builtin.start(func, kwargs)

    # ------------------------------------------------------------------
    # Output actions
    # ------------------------------------------------------------------

    def copy_output(self) -> None:
        QApplication.clipboard().setText(self.console.plain_text())
        self.btn_copy.setText("COPIED")
        from PyQt5.QtCore import QTimer

        QTimer.singleShot(1100, lambda: self.btn_copy.setText("COPY"))

    def clear_output(self) -> None:
        self.console.clear_output()
        self.status_label.setText("idle")

    def _log_path(self) -> Path:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = (self._last_started or datetime.now()).strftime("%Y%m%d-%H%M%S")
        return LOGS_DIR / f"{stamp}-{self.key}.log"

    def _write_log(self, path: Path) -> bool:
        try:
            header = [
                f"# Kali Forge log — {self.page_title}",
                f"# Generated: {datetime.now().isoformat(timespec='seconds')}",
                f"# Command:   {self._last_command}",
                f"# Exit:      {self._last_exit}   Duration: {self._last_duration:.2f}s",
                "",
            ]
            path.write_text("\n".join(header) + self.console.plain_text() + "\n", encoding="utf-8")
            return True
        except OSError as exc:
            self.console.warn(f"Could not write log: {exc}")
            return False

    def _auto_save_log(self) -> None:
        if not self._auto_log or not self.console.plain_text().strip():
            return
        path = self._log_path()
        if self._write_log(path):
            self.console.info(f"Log saved → {path}")

    def save_output_dialog(self) -> None:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        default = str(self._log_path())
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save output", default, "Log files (*.log *.txt);;All files (*)"
        )
        if not filename:
            return
        if self._write_log(Path(filename)):
            self.console.info(f"Log saved → {filename}")


# ---------------------------------------------------------------------------
# External tool page
# ---------------------------------------------------------------------------

class ExternalToolPage(ToolPage):
    """A page that invokes an external Kali binary."""

    #: binary name looked up on PATH (str or tuple of candidates)
    binary: Sequence[str] = ()
    #: shown when the binary is missing
    install_hint: str = ""
    #: whether the tool needs root for some/all of its options
    needs_root: bool = False

    def __init__(self, key: str, title: str, subtitle: str, parent=None) -> None:
        super().__init__(key, title, subtitle, parent)
        self.refresh_availability()

    # -- dependency handling -------------------------------------------

    def executable(self) -> str:
        binaries = (self.binary,) if isinstance(self.binary, str) else tuple(self.binary)
        for name in binaries:
            if shutil.which(name):
                return name
        return binaries[0] if binaries else ""

    def is_available(self) -> bool:
        return bool(shutil.which(self.executable()))

    def refresh_availability(self) -> None:
        if self._running:
            return
        if self.is_available():
            self.header.set_badge("READY", "installed")
        else:
            self.header.set_badge("NOT INSTALLED", "missing")

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.refresh_availability()
        self.refresh_preview()

    # -- execution -------------------------------------------------------

    def build_argv(self) -> Optional[List[str]]:
        raise NotImplementedError

    def validate(self) -> bool:
        """Hook for page-specific validation; return False to abort a run."""
        return True

    def start_run(self) -> None:
        if self._running:
            return
        self.clear_invalidations()
        if not self.validate():
            return
        argv = self.build_argv()
        if not argv:
            return

        exe = argv[0]
        if shutil.which(exe) is None:
            self.console.clear_output()
            self.console.rule(f"{self.page_title.upper()} · missing dependency")
            self.console.error(f"\x1b[1;37m{exe}\x1b[0m was not found on PATH.")
            if self.install_hint:
                self.console.info(f"Install it on Kali with:  {self.install_hint}")
            self.console.info("You can also run the built-in pages, which need no extra tools.")
            self.header.set_badge("NOT INSTALLED", "missing")
            self._last_exit = None
            self._last_started = datetime.now()
            self.status_label.setText("not installed")
            return

        self._last_exit = None
        self._begin_run(argv)
        if self.needs_root and hasattr(os, "geteuid") and os.geteuid() != 0:
            self.console.info("Running as a normal user — options requiring root will fail or fall back.")
        self.runner.start(argv)

    def extra_args(self, text: str) -> List[str]:
        """Split an extra-arguments field safely."""
        text = (text or "").strip()
        if not text:
            return []
        try:
            return shlex.split(text)
        except ValueError:
            return text.split()
