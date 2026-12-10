# === ФАЙЛ: app/models/protocols/UniProtocol.py (ЦЕЛИКОМ) ===
import struct
from typing import Optional
from app.models.protocols.IProtocol import IProtocol
from app.models.protocols.GelsProtocol import GelsProtocol
from app.models.protocols.StreamFrameAssembler import StreamFrameAssembler


class UniExecutionStatus:
    @classmethod
    def get_name(cls, val: int) -> str:
        mapping = {
            0x00: "ExecutionSuccess"
        }
        return mapping.get(val, f"UnknownStatus_0x{val:02X}")


class UniProtocol(IProtocol):
    """Реализация протокола обмена НПП 'Энергия-универсальный' (Uni, Little-Endian)."""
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
            baud_rate=9600,
            max_packet_size=2048
        )

    @property
    def byte_order(self) -> str:
        return "<"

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
        head_bytes = struct.pack(self.HEAD_FORMAT, dst_addr, src_addr, cmd, len(payload))
        calculated_crc = GelsProtocol.calc_gels_checksum(head_bytes + payload)
        return head_bytes + payload + struct.pack(self.TAIL_FORMAT, calculated_crc, self.END_MARKER)

    def _check_header(self, head_view: bytes) -> Optional[int]:
        if len(head_view) < self.HEAD_SIZE:
            return None
        dst_addr, src_addr, _, body_size = struct.unpack(self.HEAD_FORMAT, head_view[:self.HEAD_SIZE])
        if self._expected_addrs is not None and (dst_addr, src_addr) != self._expected_addrs:
            return None
        return self.HEAD_SIZE + body_size + self.TAIL_SIZE

    def _validate_frame(self, candidate: bytes) -> bool:
        if len(candidate) < (self.HEAD_SIZE + self.TAIL_SIZE):
            return False
        received_crc, end_marker = struct.unpack(self.TAIL_FORMAT, candidate[-self.TAIL_SIZE:])
        if end_marker != self.END_MARKER:
            return False
        calculated_crc = GelsProtocol.calc_gels_checksum(candidate[:-self.TAIL_SIZE])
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
            "destinationAddress": unpacked_head[0],
            "sourceAddress": unpacked_head[1],
            "status_code": status_code,
            "status_text": UniExecutionStatus.get_name(status_code),
            "payload": complete_packet[self.HEAD_SIZE:-self.TAIL_SIZE],
            "endMarker": tail[1]
        }
