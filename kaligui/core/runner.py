"""Process execution and output plumbing for Kali Forge.

Contains:
  * ``AnsiParser``   – turns ANSI/VT100 coloured output into styled runs
  * ``ProcessRunner`` – thin Qt wrapper around ``QProcess`` with signals
  * ``BuiltinRunner`` – executes Python-native analyzers on a worker thread
"""

from __future__ import annotations

import re
import shlex
import time
from typing import Callable, Iterable, List, Optional, Tuple

from PyQt5.QtCore import QObject, QProcess, QProcessEnvironment, QThread, pyqtSignal


# ---------------------------------------------------------------------------
# ANSI handling
# ---------------------------------------------------------------------------

#: Standard 16-colour palette tuned for the dark console background.
ANSI_COLORS = {
    30: "#5f7396",  # black
    31: "#ff5d73",  # red
    32: "#39d98a",  # green
    33: "#ffb454",  # yellow
    34: "#4da3ff",  # blue
    35: "#d18aff",  # magenta
    36: "#00f0c8",  # cyan
    37: "#e6edf7",  # white
    90: "#7f93b6",  # bright black
    91: "#ff8093",
    92: "#65e8a8",
    93: "#ffc97a",
    94: "#78b9ff",
    95: "#e0aaff",
    96: "#5cf7e0",
    97: "#ffffff",
}

_SGR_RE = re.compile(r"\x1b\[([0-9;?]*)([A-Za-z])")
_OSC_RE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


def xterm_256_to_hex(n: int) -> str:
    """Convert an xterm 256-colour index to a hex colour."""
    if n < 16:
        base = [
            "#1c2333", "#ff5d73", "#39d98a", "#ffb454",
            "#4da3ff", "#d18aff", "#00f0c8", "#e6edf7",
            "#5f7396", "#ff8093", "#65e8a8", "#ffc97a",
            "#78b9ff", "#e0aaff", "#5cf7e0", "#ffffff",
        ]
        return base[n]
    if 16 <= n <= 231:
        n -= 16
        r, g, b = n // 36, (n // 6) % 6, n % 6
        levels = (0, 95, 135, 175, 215, 255)
        return "#{:02x}{:02x}{:02x}".format(levels[r], levels[g], levels[b])
    grey = 8 + (n - 232) * 10
    return "#{:02x}{:02x}{:02x}".format(grey, grey, grey)


class AnsiParser:
    """Incremental ANSI parser.

    ``feed(text)`` returns a list of ``(chunk, style)`` runs where ``style``
    is a dict with optional keys ``fg`` (hex string) and ``bold`` (bool).
    State is retained between calls so streamed chunks are coloured correctly.
    """

    def __init__(self) -> None:
        self.fg: Optional[str] = None
        self.bold: bool = False
        self._buffer: str = ""

    def reset(self) -> None:
        self.fg = None
        self.bold = False
        self._buffer = ""

    def _apply_sgr(self, params: str) -> None:
        if not params:
            params = "0"
        parts = [p for p in params.split(";")]
        i = 0
        while i < len(parts):
            raw = parts[i]
            try:
                code = int(raw) if raw else 0
            except ValueError:
                i += 1
                continue
            if code == 0:
                self.fg = None
                self.bold = False
            elif code == 1:
                self.bold = True
            elif code in (2, 21, 22):
                self.bold = False
            elif 30 <= code <= 37 or 90 <= code <= 97:
                self.fg = ANSI_COLORS[code]
            elif code == 39:
                self.fg = None
            elif code == 38:
                # extended foreground: 38;5;n  or  38;2;r;g;b
                if i + 1 < len(parts):
                    mode = parts[i + 1]
                    if mode == "5" and i + 2 < len(parts):
                        try:
                            self.fg = xterm_256_to_hex(int(parts[i + 2]))
                        except ValueError:
                            pass
                        i += 2
                    elif mode == "2" and i + 4 < len(parts):
                        try:
                            r, g, b = (int(parts[i + 2]), int(parts[i + 3]), int(parts[i + 4]))
                            self.fg = "#{:02x}{:02x}{:02x}".format(
                                max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))
                            )
                        except ValueError:
                            pass
                        i += 4
            # bold colours (1;31) are handled by code 1 then 31
            i += 1

    def feed(self, text: str) -> List[Tuple[str, dict]]:
        """Parse *text* and return styled runs."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = self._buffer + text
        self._buffer = ""
        # Hold back a trailing partial escape sequence until the next chunk.
        if "\x1b" in text:
            last_esc = text.rfind("\x1b")
            tail = text[last_esc:]
            if not (_SGR_RE.fullmatch(tail) or _OSC_RE.fullmatch(tail)):
                # Could still be a prefix of an escape sequence.
                if len(tail) < 32 and re.fullmatch(r"\x1b(\[[0-9;?]*[A-Za-z]?|\][^\x07\x1b]*\x07?)?", tail):
                    if not tail.endswith(("m", "K", "H", "J", "A", "B", "C", "D", "G", "f", "\x07")):
                        self._buffer = tail
                        text = text[:last_esc]

        runs: List[Tuple[str, dict]] = []
        pos = 0
        for match in _SGR_RE.finditer(text):
            start, end = match.span()
            if start > pos:
                runs.append((text[pos:start], self._style()))
            params, final = match.group(1), match.group(2)
            if final == "m":
                self._apply_sgr(params)
            # Non-SGR CSI (cursor moves, erase line, etc.) are dropped.
            pos = end
        if pos < len(text):
            cleaned = _OSC_RE.sub("", text[pos:])
            if cleaned:
                runs.append((cleaned, self._style()))
        return [(chunk, style) for chunk, style in runs if chunk]

    def _style(self) -> dict:
        style: dict = {}
        if self.fg:
            style["fg"] = self.fg
        if self.bold:
            style["bold"] = True
        return style


# ---------------------------------------------------------------------------
# Process runner
# ---------------------------------------------------------------------------

class ProcessRunner(QObject):
    """Runs an external command via ``QProcess`` and streams merged output."""

    output = pyqtSignal(str)
    finished = pyqtSignal(int, float, bool)  # exit_code, duration_s, was_stopped
    failed = pyqtSignal(str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._proc: Optional[QProcess] = None
        self._started_at: float = 0.0
        self._stopped_by_user = False

    # -- state ---------------------------------------------------------

    def is_running(self) -> bool:
        return self._proc is not None and self._proc.state() != QProcess.NotRunning

    # -- control -------------------------------------------------------

    def start(self, argv: Iterable[str]) -> bool:
        argv = list(argv)
        if not argv:
            self.failed.emit("Empty command")
            return False
        if self.is_running():
            self.failed.emit("A command is already running")
            return False

        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("TERM", "xterm-256color")
        # Encourage tools that honour it to keep their colour output.
        env.insert("CLICOLOR_FORCE", "1")
        proc.setProcessEnvironment(env)

        proc.readyReadStandardOutput.connect(self._on_stdout)
        proc.errorOccurred.connect(self._on_error)
        proc.finished.connect(self._on_finished)

        self._proc = proc
        self._stopped_by_user = False
        self._started_at = time.monotonic()
        proc.setProgram(argv[0])
        proc.setArguments(argv[1:])
        proc.start()
        return True

    def stop(self) -> None:
        if self._proc is not None and self._proc.state() != QProcess.NotRunning:
            self._stopped_by_user = True
            self._proc.terminate()
            if not self._proc.waitForFinished(1500):
                self._proc.kill()
                self._proc.waitForFinished(500)

    # -- QProcess slots ------------------------------------------------

    def _on_stdout(self) -> None:
        if self._proc is None:
            return
        data = bytes(self._proc.readAllStandardOutput())
        if data:
            self.output.emit(data.decode("utf-8", errors="replace"))

    def _on_error(self, error) -> None:
        if error == QProcess.FailedToStart and self._proc is not None:
            self.failed.emit(self._proc.errorString() or "Failed to start process")
            self._proc = None

    def _on_finished(self, exit_code: int, exit_status) -> None:
        # Flush any remaining bytes.
        if self._proc is not None:
            rest = bytes(self._proc.readAllStandardOutput())
            if rest:
                self.output.emit(rest.decode("utf-8", errors="replace"))
        duration = time.monotonic() - self._started_at
        stopped = self._stopped_by_user
        if exit_status == QProcess.CrashExit and not stopped:
            exit_code = -1
        self._proc = None
        self.finished.emit(int(exit_code), duration, stopped)


# ---------------------------------------------------------------------------
# Built-in analyzer runner
# ---------------------------------------------------------------------------

class BuiltinContext:
    """Interface handed to built-in analyzers."""

    def __init__(self, emit: Callable[[str], None], cancelled: Callable[[], bool]) -> None:
        self._emit = emit
        self._cancelled = cancelled

    def emit(self, text: str = "") -> None:
        """Emit a line (or chunk) of output to the console."""
        self._emit(text if text.endswith("\n") else text + "\n")

    def is_cancelled(self) -> bool:
        return self._cancelled()

    def check_cancel(self) -> None:
        if self._cancelled():
            raise InterruptedError("Cancelled by user")


class _BuiltinWorker(QThread):
    output = pyqtSignal(str)
    finishedOk = pyqtSignal(int, float, bool)
    failed = pyqtSignal(str)

    def __init__(self, func: Callable[[BuiltinContext], None], kwargs: dict, parent=None) -> None:
        super().__init__(parent)
        self._func = func
        self._kwargs = kwargs
        self._cancelled = False
        self._started_at = 0.0

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:  # noqa: D401 - QThread API
        import time as _time

        ctx = BuiltinContext(self.output.emit, lambda: self._cancelled)
        self._started_at = _time.monotonic()
        code = 0
        try:
            self._func(ctx, **self._kwargs)
        except InterruptedError as exc:
            ctx.emit("")
            ctx.emit(f"\x1b[33m[!] {exc}\x1b[0m")
            code = 130
        except Exception as exc:  # noqa: BLE001 - surface any analyzer failure
            ctx.emit(f"\x1b[31m[!] {type(exc).__name__}: {exc}\x1b[0m")
            code = 1
        duration = _time.monotonic() - self._started_at
        self.finishedOk.emit(code, duration, self._cancelled)


class BuiltinRunner(QObject):
    """Runs a Python-native analyzer on a background thread."""

    output = pyqtSignal(str)
    finished = pyqtSignal(int, float, bool)
    failed = pyqtSignal(str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._thread: Optional[_BuiltinWorker] = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    def start(self, func: Callable[[BuiltinContext], None], kwargs: dict) -> bool:
        if self.is_running():
            self.failed.emit("A command is already running")
            return False
        thread = _BuiltinWorker(func, kwargs, self)
        thread.output.connect(self.output)
        thread.finishedOk.connect(self._on_done)
        thread.finished.connect(thread.deleteLater)
        self._thread = thread
        thread.start()
        return True

    def stop(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._thread.cancel()
            self._thread.wait(3000)

    def _on_done(self, code: int, duration: float, cancelled: bool) -> None:
        self._thread = None
        self.finished.emit(code, duration, cancelled)


def format_command(argv: Iterable[str]) -> str:
    """Return a copy-pasteable shell representation of *argv*."""
    return " ".join(shlex.quote(str(a)) for a in argv)
