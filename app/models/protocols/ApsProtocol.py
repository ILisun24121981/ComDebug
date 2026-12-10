# === ФАЙЛ: app/models/protocols/ApsProtocol.py (ЦЕЛИКОМ) ===
import struct
from typing import Optional
from app.models.protocols.IProtocol import IProtocol
from app.models.protocols.StreamFrameAssembler import StreamFrameAssembler


class ApsExecutionStatus:
    @classmethod
    def get_name(cls, val: int) -> str:
        mapping = {
            0x00: "ExecutionSuccess", 0x01: "ExecutionFailure",
            0x02: "ChecksumError", 0x04: "UndefinedCommand"
        }
        return mapping.get(val, f"UnknownStatus_0x{val:02X}")


class ApsProtocol(IProtocol):
    """Реализация промышленного протокола Aps (Big-Endian) с устойчивым потоковым сборщиком."""
    HEAD_FORMAT = ">BBHB"
    HEAD_SIZE = 5
    TAIL_FORMAT = ">H"
    TAIL_SIZE = 2

    def __init__(self):
        self._expected_addrs: Optional[tuple[int, int]] = None
        self._assembler = StreamFrameAssembler(
            min_header_len=self.HEAD_SIZE,
            check_header_fn=self._check_header,
            validate_frame_fn=self._validate_frame,
            baud_rate=9600,
            max_packet_size=2048
        )

    @property
    def byte_order(self) -> str:
        return ">"

    def configure_stream(
        self,
        baud_rate: int = 9600,
        max_packet_size: int = 2048,
        expected_addrs: Optional[tuple[int, int]] = None
    ) -> None:
        self._expected_addrs = expected_addrs
        self._assembler.configure(baud_rate=baud_rate, max_packet_size=max_packet_size)

    def set_expected_addrs(self, expected_addrs: Optional[tuple[int, int]]) -> None:
        self._expected_addrs = expected_addrs

    def pack_message(self, dst_addr: int, src_addr: int, cmd: int, payload: bytes = b"") -> bytes:
        total_size = self.HEAD_SIZE + len(payload) + self.TAIL_SIZE
        head_bytes = struct.pack(self.HEAD_FORMAT, dst_addr, src_addr, total_size, cmd)
        crc = sum(head_bytes + payload) & 0xFFFF
        return head_bytes + payload + struct.pack(self.TAIL_FORMAT, crc)

    def _check_header(self, head_view: bytes) -> Optional[int]:
        if len(head_view) < self.HEAD_SIZE:
            return None
        dst_addr, src_addr, total_size, _ = struct.unpack(self.HEAD_FORMAT, head_view[:self.HEAD_SIZE])
        if self._expected_addrs is not None and (dst_addr, src_addr) != self._expected_addrs:
            return None
        if total_size < (self.HEAD_SIZE + self.TAIL_SIZE):
            return None
        return total_size

    def _validate_frame(self, candidate: bytes) -> bool:
        if len(candidate) < (self.HEAD_SIZE + self.TAIL_SIZE):
            return False
        received_crc = struct.unpack(self.TAIL_FORMAT, candidate[-self.TAIL_SIZE:])[0]
        calculated_crc = sum(candidate[:-self.TAIL_SIZE]) & 0xFFFF
        return calculated_crc == received_crc

    def parse_stream(self, rx_buffer: bytearray) -> Optional[dict]:
        if rx_buffer:
            incoming = bytes(rx_buffer)
            rx_buffer.clear()
            self._assembler.feed(incoming)

        complete_packet = self._assembler.pop_frame()
        if complete_packet is None:
            return None

        unpacked_head = struct.unpack(self.HEAD_FORMAT, complete_packet[:self.HEAD_SIZE])
        status_code = unpacked_head[3]
        return {
            "is_valid": True,
            "raw_packet": complete_packet,
            "destinationAddress": unpacked_head[0],
            "sourceAddress": unpacked_head[1],
            "status_code": status_code,
            "status_text": ApsExecutionStatus.get_name(status_code),
            "payload": complete_packet[self.HEAD_SIZE:-self.TAIL_SIZE]
        }
