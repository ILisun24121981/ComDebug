# === ФАЙЛ: app/models/protocols/GelsProtocol.py (ЦЕЛИКОМ) ===
import struct
from typing import Optional
from app.models.protocols.IProtocol import IProtocol
from app.models.protocols.StreamFrameAssembler import StreamFrameAssembler


class GelsExecutionStatus:
    @classmethod
    def get_name(cls, val: int) -> str:
        mapping = {
            0x00: "ExecutionSuccess", 0x01: "ExecutionFailure",
            0x02: "ChecksumError", 0x04: "UndefinedCommand",
            0x20: "BsiNoResponse"
        }
        return mapping.get(val, f"UnknownStatus_0x{val:02X}")


class GelsProtocol(IProtocol):
    """Реализация забойного протокола ГЭЛС (Little-Endian) с устойчивым потоковым сборщиком."""
    HEAD_FORMAT = "<BBBH"
    HEAD_SIZE = 5
    TAIL_FORMAT = "<BB"
    TAIL_SIZE = 2
    END_MARKER = 0xFF

    def __init__(self):
        self._expected_addrs: Optional[tuple[int, int]] = None
        self._assembler = StreamFrameAssembler(
            min_header_len=self.HEAD_SIZE,
            check_header_fn=self._check_header,
            validate_frame_fn=self._validate_frame,
            baud_rate=1500000,
            max_packet_size=2048
        )

    @property
    def byte_order(self) -> str:
        return "<"

    def configure_stream(
        self,
        baud_rate: int = 1500000,
        max_packet_size: int = 2048,
        expected_addrs: Optional[tuple[int, int]] = None
    ) -> None:
        self._expected_addrs = expected_addrs
        self._assembler.configure(baud_rate=baud_rate, max_packet_size=max_packet_size)

    def set_expected_addrs(self, expected_addrs: Optional[tuple[int, int]]) -> None:
        self._expected_addrs = expected_addrs

    @staticmethod
    def calc_gels_checksum(data: bytes | bytearray, check_sum: int = 0) -> int:
        for byte in data:
            check_sum ^= byte
            left_shift = (check_sum << 7) & 0xFF
            right_shift = check_sum >> 1
            check_sum = left_shift | right_shift
            if check_sum > 127:
                check_sum ^= 0x3C
        return check_sum

    def pack_message(self, dev_addr: int, mod_addr: int, cmd: int, payload: bytes = b"") -> bytes:
        head_bytes = struct.pack(self.HEAD_FORMAT, dev_addr, mod_addr, cmd, len(payload))
        calculated_crc = self.calc_gels_checksum(head_bytes + payload)
        return head_bytes + payload + struct.pack(self.TAIL_FORMAT, calculated_crc, self.END_MARKER)

    def _check_header(self, head_view: bytes) -> Optional[int]:
        if len(head_view) < self.HEAD_SIZE:
            return None
        dev_addr, mod_addr, _, body_size = struct.unpack(self.HEAD_FORMAT, head_view[:self.HEAD_SIZE])
        if self._expected_addrs is not None and (dev_addr, mod_addr) != self._expected_addrs:
            return None
        return self.HEAD_SIZE + body_size + self.TAIL_SIZE

    def _validate_frame(self, candidate: bytes) -> bool:
        if len(candidate) < (self.HEAD_SIZE + self.TAIL_SIZE):
            return False
        received_crc, end_marker = struct.unpack(self.TAIL_FORMAT, candidate[-self.TAIL_SIZE:])
        if end_marker != self.END_MARKER:
            return False
        calculated_crc = self.calc_gels_checksum(candidate[:-self.TAIL_SIZE])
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
        tail = struct.unpack(self.TAIL_FORMAT, complete_packet[-self.TAIL_SIZE:])
        status_code = unpacked_head[2]
        return {
            "is_valid": True,
            "raw_packet": complete_packet,
            "deviceAddress": unpacked_head[0],
            "moduleAddress": unpacked_head[1],
            "status_code": status_code,
            "status_text": GelsExecutionStatus.get_name(status_code),
            "payload": complete_packet[self.HEAD_SIZE:-self.TAIL_SIZE],
            "endMarker": tail[1]
        }
