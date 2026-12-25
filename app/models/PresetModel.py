from dataclasses import dataclass

@dataclass(frozen=True)
class PresetModel:
    auto_polling: str
    display: str
