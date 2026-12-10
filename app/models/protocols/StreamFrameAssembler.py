# === ФАЙЛ: app/models/protocols/StreamFrameAssembler.py (ЦЕЛИКОМ) ===
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class FrameHypothesis:
    """Гипотеза пакета, обнаруженная по совпадению заголовка в потоке."""
    start_offset: int
    expected_len: int
    created_at: float
    timeout_sec: float


class StreamFrameAssembler:
    """
    Потоковый сборщик кадров с параллельными гипотезами и защитой от мусора:
    - Проверяет каждый байт буфера на совпадение заголовка.
    - Отсекает гипотезы с длиной > max_packet_size.
    - Вычисляет индивидуальный таймаут жизни гипотезы на основе baud_rate и expected_len.
    - При подтверждении кадра (длина + CRC + маркер конца) отменяет все перекрывающиеся гипотезы.
    """

    def __init__(
        self,
        min_header_len: int,
        check_header_fn: Callable[[bytes], Optional[int]],
        validate_frame_fn: Callable[[bytes], bool],
        baud_rate: int = 9600,
        max_packet_size: int = 2048
    ):
        self.min_header_len = max(1, int(min_header_len))
        self.check_header_fn = check_header_fn
        self.validate_frame_fn = validate_frame_fn
        self.baud_rate = max(300, int(baud_rate))
        self.max_packet_size = max(16, int(max_packet_size))

        self._buffer = bytearray()
        self._hypotheses: list[FrameHypothesis] = []
        self._scanned_until: int = 0
        self._ready_frames: deque[bytes] = deque()

    def configure(self, baud_rate: int, max_packet_size: int):
        """Обновляет скорость порта и максимальный размер пакета при переключении протокола."""
        self.baud_rate = max(300, int(baud_rate))
        self.max_packet_size = max(16, int(max_packet_size))
        self.reset()

    def reset(self):
        """Полностью очищает буфер, активные гипотезы и очередь готовых кадров."""
        self._buffer.clear()
        self._hypotheses.clear()
        self._scanned_until = 0
        self._ready_frames.clear()

    def _compute_timeout_sec(self, expected_len: int) -> float:
        """Рассчитывает таймаут жизни гипотезы по скорости линии и длине пакета."""
        byte_time = 10.0 / float(self.baud_rate)
        return (expected_len * byte_time * 1.5) + 0.08

    def _drop_prefix(self, count: int):
        """Удаляет обработанные/мусорные байты из начала буфера и сдвигает смещения гипотез."""
        if count <= 0:
            return
        if count >= len(self._buffer):
            self._buffer.clear()
            self._hypotheses.clear()
            self._scanned_until = 0
            return

        del self._buffer[:count]
        self._scanned_until = max(0, self._scanned_until - count)

        updated = []
        for h in self._hypotheses:
            new_start = h.start_offset - count
            if new_start >= 0:
                h.start_offset = new_start
                updated.append(h)
        self._hypotheses = updated

    def feed(self, incoming_bytes: bytes) -> None:
        """Подает новую порцию байт в сборщик и пополняет очередь подтвержденных кадров."""
        if not incoming_bytes:
            return

        now = time.monotonic()
        self._buffer.extend(incoming_bytes)

        # 1. Удаляем протухшие гипотезы по таймауту скорости линии и длины
        self._hypotheses = [
            h for h in self._hypotheses
            if (now - h.created_at) <= h.timeout_sec
        ]

        # 2. Сканируем все новые позиции буфера в поисках заголовков (параллельные гипотезы)
        max_scan_pos = len(self._buffer) - self.min_header_len
        while self._scanned_until <= max_scan_pos:
            tail_view = bytes(self._buffer[self._scanned_until:])
            expected_len = self.check_header_fn(tail_view)

            if (
                expected_len is not None
                and self.min_header_len <= expected_len <= self.max_packet_size
            ):
                self._hypotheses.append(
                    FrameHypothesis(
                        start_offset=self._scanned_until,
                        expected_len=expected_len,
                        created_at=now,
                        timeout_sec=self._compute_timeout_sec(expected_len)
                    )
                )
            self._scanned_until += 1

        # 3. Проверяем гипотезы в порядке их обнаружения
        idx = 0
        while idx < len(self._hypotheses):
            h = self._hypotheses[idx]
            end_offset = h.start_offset + h.expected_len

            if end_offset > len(self._buffer):
                idx += 1
                continue

            candidate_frame = bytes(self._buffer[h.start_offset:end_offset])
            if self.validate_frame_fn(candidate_frame):
                self._ready_frames.append(candidate_frame)

                # Подтвержденный пакет отменяет сам себя и все перекрывающиеся гипотезы
                self._hypotheses = [
                    other for other in self._hypotheses
                    if other.start_offset >= end_offset
                ]
                self._drop_prefix(end_offset)
                idx = 0
            else:
                self._hypotheses.pop(idx)

        # 4. Очистка мусора перед самой ранней гипотезой (или хвоста буфера при отсутствии гипотез)
        if not self._hypotheses:
            keep_tail = self.min_header_len - 1
            if len(self._buffer) > keep_tail:
                self._drop_prefix(len(self._buffer) - keep_tail)
        else:
            earliest_start = min(h.start_offset for h in self._hypotheses)
            if earliest_start > 0:
                self._drop_prefix(earliest_start)

    def pop_frame(self) -> Optional[bytes]:
        """Извлекает следующий подтвержденный кадр из очереди или None."""
        if self._ready_frames:
            return self._ready_frames.popleft()
        return None
