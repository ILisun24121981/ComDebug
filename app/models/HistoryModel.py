# === ФАЙЛ: app/models/HistoryModel.py (ЧАСТЬ 1 ИЗ 1 — ЦЕЛИКОМ) ===
from collections import deque


class HistoryModel:
    """
    Модель хранения истории параметров телеметрии (MVC Model).
    1. Для обычных карточек (без persistent / all_data / keep_rows):
       хранит покадровую историю в рамках ветки блока (для switch-блоков ветки разделены,
       для bitfields_of/field внутри одного пакета неактивные ветки дискриминатора получают None -> '—').
    2. Для накопительных карточек (persistent=True / all_data=True / keep_rows=True):
       хранит единый поток шагов карточки с None для непришедших параметров:
       - sync_history=False: отбрасывает None, показывая последние реальные замеры каждого поля подряд.
       - sync_history=True: в 'Тек.' ставит актуальное последнее значение параметра,
         а в '-1', '-2'... выводит синхронную ленту пакетов с прочерками '—' (где '-1' — самый свежий пакет).
    """

    def __init__(self, max_depth: int = 20):
        self.max_depth = max(1, int(max_depth))
        self._buffer_limit = self.max_depth * 5
        self._persistent_buffers: dict[tuple[str, int], dict[str, deque]] = {}
        self._card_seq: dict[tuple[str, int, tuple], int] = {}
        self._card_frame_history: dict[tuple[str, int, tuple], dict[str, deque]] = {}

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

    def record_persistent_step(
        self,
        view_name: str,
        card_idx: int,
        all_card_params: list[str],
        present_values: dict
    ):
        """Записывает один общий шаг для накопительной карточки (пришедшим -> val, остальным -> None)."""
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
        """
        Возвращает историю для накопительной карточки:
        - sync_history=False: отбрасывает None, показывая последние depth реальных замеров подряд.
        - sync_history=True: в 'Тек.' ставит актуальное последнее значение параметра,
          а в '-1', '-2'... выводит синхронную ленту пакетов с прочерками '—'.
        """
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
        """Записывает кадр для обычной карточки (с сохранением прочерков для неактивных веток битового дискриминатора)."""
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
        """Возвращает покадровую историю обычной карточки (None для кадров, где поле отсутствовало)."""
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

    def clear_all(self):
        self._persistent_buffers.clear()
        self._card_seq.clear()
        self._card_frame_history.clear()
