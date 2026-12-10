# === ФАЙЛ: app/models/protocols/IdsProtocol.py (ЦЕЛИКОМ) ===
import struct
from typing import Optional
from app.models.protocols.IProtocol import IProtocol
from app.models.protocols.StreamFrameAssembler import StreamFrameAssembler


class IdsExecutionStatus:
    @classmethod
    def get_name(cls, val: int) -> str:
        mapping = {
            0x00: "ExecutionSuccess", 0x01: "ExecutionFailure",
            0x02: "ChecksumError", 0x04: "UndefinedCommand",
            0x08: "AccessDenied"
        }
        return mapping.get(val, f"UnknownStatus_0x{val:02X}")


class IdsProtocol(IProtocol):
    """Реализация промышленного протокола IDS SBus (Little-Endian) с устойчивым потоковым сборщиком."""
    HEAD_FORMAT = "<BBHB"
    HEAD_SIZE = 5
    TAIL_FORMAT = "<B"
    TAIL_SIZE = 1

    def __init__(self, identifiers_map: Optional[dict] = None):
        super().__init__()
        self.identifiers_map = identifiers_map if identifiers_map else {}
        self._expected_addrs: Optional[tuple[int, int]] = None
        self._assembler = StreamFrameAssembler(
            min_header_len=self.HEAD_SIZE,
            check_header_fn=self._check_header,
            validate_frame_fn=self._validate_frame,
            baud_rate=115200,
            max_packet_size=2048
        )

    @property
    def byte_order(self) -> str:
        return "<"

    def configure_stream(
        self,
        baud_rate: int = 115200,
        max_packet_size: int = 2048,
        expected_addrs: Optional[tuple[int, int]] = None
    ) -> None:
        self._expected_addrs = expected_addrs
        self._assembler.configure(baud_rate=baud_rate, max_packet_size=max_packet_size)

    def set_expected_addrs(self, expected_addrs: Optional[tuple[int, int]]) -> None:
        self._expected_addrs = expected_addrs

    @staticmethod
    def calc_checksum(data: bytes | bytearray) -> int:
        return sum(data) & 0xFF

    def pack_message(self, dst_addr: int, src_addr: int, cmd: int, payload: bytes = b"") -> bytes:
        total_size = self.HEAD_SIZE + len(payload) + self.TAIL_SIZE
        head_bytes = struct.pack(self.HEAD_FORMAT, dst_addr, src_addr, total_size, cmd)
        packet_without_crc = head_bytes + payload
        crc = self.calc_checksum(packet_without_crc)
        return packet_without_crc + struct.pack(self.TAIL_FORMAT, crc)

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
        calculated_crc = self.calc_checksum(candidate[:-self.TAIL_SIZE])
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
            "status_text": IdsExecutionStatus.get_name(status_code),
            "payload": complete_packet[self.HEAD_SIZE:-self.TAIL_SIZE]
        }

    def parse_dynamic_payload(self, payload_bytes: bytes) -> dict:
        result = {}
        if len(payload_bytes) < 2:
            return result

        items_count = int(payload_bytes[0])
        param_ids = []
        for i in range(items_count):
            if 1 + i < len(payload_bytes):
                param_ids.append(int(payload_bytes[1 + i]))

        data_start_offset = 1 + items_count
        for idx, param_id in enumerate(param_ids):
            current_offset = data_start_offset + (idx * 4)
            if current_offset + 4 > len(payload_bytes):
                break

            raw_32bit_value = struct.unpack("<I", payload_bytes[current_offset: current_offset + 4])[0]
            if param_id in self.identifiers_map:
                meta = self.identifiers_map[param_id]
                param_name = meta["name"]
                type_str = meta["type"].lower().strip()

                if type_str == "uint16":
                    interpreted_value = raw_32bit_value & 0xFFFF
                elif type_str == "uint8":
                    interpreted_value = raw_32bit_value & 0xFF
                elif type_str == "uint32":
                    interpreted_value = raw_32bit_value
                elif "bits" in type_str:
                    try:
                        bit_count = int(type_str.replace("bits", "").strip())
                        mask = (1 << bit_count) - 1
                        interpreted_value = raw_32bit_value & mask
                    except ValueError:
                        interpreted_value = raw_32bit_value
                else:
                    interpreted_value = raw_32bit_value

                result[param_name] = interpreted_value
            else:
                result[f"Param_0x{param_id:02X}"] = raw_32bit_value

        return result
