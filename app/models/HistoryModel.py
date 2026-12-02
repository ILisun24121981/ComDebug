# === ФАЙЛ: app/models/HistoryModel.py (ЦЕЛИКОМ) ===
from collections import deque


class HistoryModel:
    """
    Модель хранения истории параметров телеметрии (MVC Model).
    - persistent=True (накопительные карточки): возвращает последние реальные замеры параметра.
    - persistent=False (обычные карточки): синхронизирует столбцы по кадрам конкретной карточки
      и ветки блока (branch_key); если в рамках ветки сработал внутренний дискриминатор,
      для отсутствующего поля возвращает None ('—').
    """

    def __init__(self, max_depth: int = 20):
        self.max_depth = max(1, int(max_depth))
        self._param_history: dict[str, dict[str, deque]] = {}
        self._card_seq: dict[tuple[str, int, tuple], int] = {}
        self._card_frame_history: dict[tuple[str, int, tuple], dict[str, deque]] = {}

    def set_max_depth(self, new_max_depth: int):
        new_max = max(1, int(new_max_depth))
        if new_max == self.max_depth:
            return
        self.max_depth = new_max
        for view_bucket in self._param_history.values():
            for param_name, old_buf in view_bucket.items():
                view_bucket[param_name] = deque(old_buf, maxlen=self.max_depth)
        for card_bucket in self._card_frame_history.values():
            for param_name, old_buf in card_bucket.items():
                card_bucket[param_name] = deque(old_buf, maxlen=self.max_depth)

    def record_unpacked_data(self, view_name: str, unpacked_data: dict):
        """Записывает реальные значения всех пришедших полей в попараметровую историю."""
        if not view_name or not unpacked_data:
            return

        p_bucket = self._param_history.setdefault(view_name, {})
        recorded = set()

        items_dict = unpacked_data.get("items", {})
        for param_name, info in items_dict.items():
            if isinstance(info, dict) and "value" in info and info["value"] is not None:
                p_bucket.setdefault(param_name, deque(maxlen=self.max_depth)).appendleft(info["value"])
                recorded.add(param_name)

        bitfields_dict = unpacked_data.get("bitfields", {})
        for bf_list in bitfields_dict.values():
            if not isinstance(bf_list, list):
                continue
            for bf_info in bf_list:
                bf_name = bf_info.get("name")
                val = bf_info.get("value")
                if bf_name and val is not None and bf_name not in recorded:
                    p_bucket.setdefault(bf_name, deque(maxlen=self.max_depth)).appendleft(val)
                    recorded.add(bf_name)

    def record_card_frame(
        self,
        view_name: str,
        card_idx: int,
        values_by_param: dict,
        branch_key: tuple = ("default",)
    ):
        """Фиксирует кадр карточки в рамках её текущей ветки (branch_key)."""
        key = (view_name, card_idx, branch_key)
        seq = self._card_seq.get(key, 0) + 1
        self._card_seq[key] = seq

        c_bucket = self._card_frame_history.setdefault(key, {})
        for param_name, val in values_by_param.items():
            if val is not None:
                c_bucket.setdefault(param_name, deque(maxlen=self.max_depth)).appendleft((seq, val))

    def get_history(
        self,
        view_name: str,
        param_name: str,
        depth: int,
        persistent: bool = False,
        card_idx: int = 0,
        branch_key: tuple = ("default",)
    ) -> list:
        if depth <= 0 or not view_name or not param_name:
            return []

        if persistent:
            buf = self._param_history.get(view_name, {}).get(param_name)
            return list(buf)[:depth] if buf else []

        key = (view_name, card_idx, branch_key)
        latest_seq = self._card_seq.get(key, 0)
        if latest_seq == 0:
            return []

        buf = self._card_frame_history.get(key, {}).get(param_name)
        seq_map = dict(buf) if buf else {}

        result = []
        for offset in range(depth):
            target_seq = latest_seq - offset
            if target_seq <= 0:
                break
            result.append(seq_map.get(target_seq, None))
        return result

    def clear_all(self):
        self._param_history.clear()
        self._card_seq.clear()
        self._card_frame_history.clear()
