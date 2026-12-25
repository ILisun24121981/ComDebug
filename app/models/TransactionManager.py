"""Управление одной активной транзакцией в потоке Qt."""
from time import monotonic
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from app.models.TransactionContext import TransactionContext


class TransactionManager(QObject):
    timed_out = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._context = None
        self._sequence = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_timeout)

    @property
    def active(self):
        return self._context is not None

    def begin(self, protocol_name, command_code, pattern_name, source, packet, timeout_ms=1500):
        if self.active:
            raise RuntimeError("Активная транзакция уже существует")
        self._sequence += 1
        self._context = TransactionContext(self._sequence, protocol_name, command_code,
                                           pattern_name, source, bytes(packet), monotonic(), timeout_ms)
        self._timer.start(timeout_ms)
        return self._context

    def cancel(self):
        self._timer.stop()
        context, self._context = self._context, None
        return context

    def accept_frame(self, protocol_name, frame):
        context = self._context
        if context is None or not frame.get("is_valid") or protocol_name != context.protocol_name:
            return None
        if len(context.packet) < 2:
            return None
        a, b = context.packet[:2]
        if protocol_name == "Gels":
            actual = (frame.get("deviceAddress"), frame.get("moduleAddress"))
            expected = (a, b)
        else:
            actual = (frame.get("destinationAddress"), frame.get("sourceAddress"))
            expected = (b, a)
        if actual != expected:
            return None
        return self.cancel()

    def _on_timeout(self):
        context = self.cancel()
        if context is not None:
            self.timed_out.emit(context)
