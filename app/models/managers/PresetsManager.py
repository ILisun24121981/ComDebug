import json
from app.models.AtomicJson import atomic_write_json
from app.models.managers.base import BaseJsonPatternsManager

class PresetsManager(BaseJsonPatternsManager):
    def _get_file_path(self, protocol):
        if protocol not in ('Gels', 'Aps', 'IDS', 'Uni'):
            raise ValueError('Неизвестный протокол')
        return self.base_dir / 'Config' / f'{protocol}Presets.json'

    def load(self, protocol):
        path = self._get_file_path(protocol)
        if not path.exists():
            return {'schema_version': 1, 'last_started_preset': '', 'presets': {}}
        with path.open(encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict) or data.get('schema_version') != 1 or not isinstance(data.get('presets'), dict):
            raise ValueError('Некорректный формат предустановок')
        for name, pair in data['presets'].items():
            if not name.strip() or not isinstance(pair, dict) or any(not isinstance(pair.get(k), str) or not pair[k] for k in ('auto_polling','display')):
                raise ValueError('Некорректная предустановка: ' + name)
        return data

    def save(self, protocol, data):
        path = self._get_file_path(protocol)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, data, ensure_ascii=False, indent=2)
