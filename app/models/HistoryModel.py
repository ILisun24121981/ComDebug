# === ФАЙЛ: app/models/HistoryModel.py (ЧАСТЬ 1 ИЗ 1 — ЦЕЛИКОМ) ===
from collections import deque


class HistoryModel:
    """
    Модель хранения истории параметров телеметрии (MVC Model).
    1. Обычные карточки: покадровая история в рамках ветки блока.
    2. Накопительные карточки (persistent=True / all_data=True / keep_rows=True):
       единый поток шагов карточки с None для непришедших параметров.
    3. Повторяющиеся блоки (repeat_block): хранит историю пакетов с массивами структур
       и числом необработанных байтов хвоста для отрисовки в текстовом логе.
    """

    def __init__(self, max_depth: int = 20):
        self.max_depth = max(1, int(max_depth))
        self._buffer_limit = self.max_depth * 5
        self._persistent_buffers: dict[tuple[str, int], dict[str, deque]] = {}
        self._card_seq: dict[tuple[str, int, tuple], int] = {}
        self._card_frame_history: dict[tuple[str, int, tuple], dict[str, deque]] = {}
        self._repeat_history: dict[tuple[str, int, str], deque] = {}

    def set_max_depth(self, new_max_depth: int):
        new_max = max(1, int(new_max_depth))
        if new_max == self.max_depth:
            return
        self.max_depth = new_max
        self._buffer_limit = self.max_depth * 5
        for card_bucket in self._persistent_buffers.values():
            for param_name, old_buf in card_bucket.items():
                card_bucket[param_name] = deque(old_buf, maxlen=self._buffer_limit)
        for card_bucket in self._card_frame_history.values():
            for param_name, old_buf in card_bucket.items():
                card_bucket[param_name] = deque(old_buf, maxlen=self.max_depth)
        for r_key, old_buf in self._repeat_history.items():
            self._repeat_history[r_key] = deque(old_buf, maxlen=self.max_depth)

    def record_persistent_step(
        self,
        view_name: str,
        card_idx: int,
        all_card_params: list[str],
        present_values: dict
    ):
        key = (view_name, card_idx)
        card_bucket = self._persistent_buffers.setdefault(key, {})

        all_keys = set(all_card_params) | set(present_values.keys())
        for p_name in all_keys:
            buf = card_bucket.get(p_name)
            if buf is None:
                existing_len = max((len(b) for b in card_bucket.values()), default=0)
                buf = deque([None] * min(existing_len, self._buffer_limit), maxlen=self._buffer_limit)
                card_bucket[p_name] = buf

            buf.appendleft(present_values.get(p_name, None))

    def get_persistent_history(
        self,
        view_name: str,
        card_idx: int,
        param_name: str,
        depth: int,
        sync_history: bool = False
    ) -> list:
        if depth <= 0 or not view_name or not param_name:
            return []
        buf = self._persistent_buffers.get((view_name, card_idx), {}).get(param_name)
        if not buf:
            return []

        if not sync_history:
            return [val for val in buf if val is not None][:depth]

        current_val = next((val for val in buf if val is not None), None)
        if depth == 1:
            return [current_val]
        return [current_val] + list(buf)[:depth - 1]

    def record_dynamic_frame(
        self,
        view_name: str,
        card_idx: int,
        values_by_param: dict,
        branch_key: tuple = ("default",)
    ):
        key = (view_name, card_idx, branch_key)
        seq = self._card_seq.get(key, 0) + 1
        self._card_seq[key] = seq

        c_bucket = self._card_frame_history.setdefault(key, {})
        for param_name, val in values_by_param.items():
            if val is not None:
                c_bucket.setdefault(param_name, deque(maxlen=self.max_depth)).appendleft((seq, val))

    def get_dynamic_history(
        self,
        view_name: str,
        card_idx: int,
        param_name: str,
        depth: int,
        branch_key: tuple = ("default",)
    ) -> list:
        if depth <= 0 or not view_name or not param_name:
            return []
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

    def record_repeat_frame(
        self,
        view_name: str,
        card_idx: int,
        block_id: str,
        frame_entry: dict
    ):
        """Сохраняет распакованный пакет повторяющегося блока в историю карточки."""
        key = (view_name, card_idx, block_id)
        buf = self._repeat_history.get(key)
        if buf is None:
            buf = deque(maxlen=self.max_depth)
            self._repeat_history[key] = buf
        buf.appendleft(frame_entry)

    def get_repeat_history(
        self,
        view_name: str,
        card_idx: int,
        block_id: str,
        depth: int
    ) -> list[dict]:
        """Возвращает последние depth пакетов повторяющегося блока (от свежего к старому)."""
        if depth <= 0 or not view_name or not block_id:
            return []
        buf = self._repeat_history.get((view_name, card_idx, block_id))
        if not buf:
            return []
        return list(buf)[:depth]

    def clear_card(self, view_name: str, card_idx: int):
        """Полностью очищает накопленную историю для конкретной карточки."""
        self._persistent_buffers.pop((view_name, card_idx), None)

        keys_to_remove = [
            key for key in self._card_seq.keys()
            if key[0] == view_name and key[1] == card_idx
        ]
        for key in keys_to_remove:
            self._card_seq.pop(key, None)
            self._card_frame_history.pop(key, None)

        repeat_keys = [
            key for key in self._repeat_history.keys()
            if key[0] == view_name and key[1] == card_idx
        ]
        for key in repeat_keys:
            self._repeat_history.pop(key, None)

    def clear_all(self):
        self._persistent_buffers.clear()
        self._card_seq.clear()
        self._card_frame_history.clear()
        self._repeat_history.clear()
