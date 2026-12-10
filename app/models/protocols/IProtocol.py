# === ФАЙЛ: app/models/protocols/IProtocol.py (ЦЕЛИКОМ) ===
from typing import Optional


class IProtocol:
    """Абстрактный интерфейс для полиморфных забойных протоколов связи КНБК."""

    @property
    def byte_order(self) -> str:
        raise NotImplementedError

    def configure_stream(
        self,
        baud_rate: int = 9600,
        max_packet_size: int = 2048,
        expected_addrs: Optional[tuple[int, int]] = None
    ) -> None:
        """Настраивает скорость линии, лимит длины пакета и ожидаемые адреса для потокового сборщика."""
        pass

    def set_expected_addrs(self, expected_addrs: Optional[tuple[int, int]]) -> None:
        """Обновляет ожидаемую пару адресов в заголовке ответа без сброса буфера."""
        pass

    def pack_message(self, dst_addr: int, src_addr: int, cmd: int, payload: bytes = b"") -> bytes:
        raise NotImplementedError

    def parse_stream(self, rx_buffer: bytearray) -> Optional[dict]:
        raise NotImplementedError
