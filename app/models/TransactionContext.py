from dataclasses import dataclass


@dataclass(frozen=True)
class TransactionContext:
    """Неизменяемые параметры отправленного запроса."""

    transaction_id: int
    protocol_name: str
    command_code: int
    pattern_name: str
    source: str
    packet: bytes
    sent_at: float
    timeout_ms: int

    @staticmethod
    def command_from_packet(protocol_name: str, packet: bytes) -> int:
        # Смещения соответствуют CmdPatternsManager.extract_pattern_data.
        offsets = {"IDS": (4, 6), "Aps": (4, 7), "Gels": (2, 7), "Uni": (2, 7)}
        offset, minimum = offsets.get(protocol_name, (0, 0))
        return packet[offset] if minimum and len(packet) >= minimum else 0
