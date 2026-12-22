from copy import deepcopy


class AutoPollingModel:
    def __init__(self):
        self.current_pattern_name = ''
        self.update_configuration('fixed', 2000, 5000, {})

    def update_configuration(self, mode, global_int, chain_del, config):
        self.current_mode = mode
        self.global_interval_ms = global_int
        self.chain_delay_ms = chain_del
        self.patterns_config = deepcopy(config)

    def get_steps(self):
        if isinstance(self.patterns_config, list):
            return deepcopy(self.patterns_config)
        return [dict(name=name, enabled=meta.get('enabled', True),
                     interval_ms=(self.global_interval_ms if self.current_mode == 'fixed' else
                                  100 if self.current_mode == 'chain' else meta.get('interval_ms', 2000)),
                     timeout_ms=1500) for name, meta in self.patterns_config.items() if isinstance(meta, dict)]

    def get_active_polling_queue(self):
        return [s for s in self.get_steps() if s.get('enabled', True)]
