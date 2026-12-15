# === ФАЙЛ: app/controllers/ApplicationController.py (ЧАСТЬ 1 ИЗ 6) ===
import struct
from typing import Optional
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QTimer, Qt
from app.models.managers.ConfigManager import ConfigManager
from app.models.managers.CmdPatternsManager import CmdPatternsManager
from app.models.managers.LogManager import LogManager
from app.models.protocols.IdsProtocol import IdsProtocol
from app.models.protocols.GelsProtocol import GelsProtocol
from app.models.protocols.ApsProtocol import ApsProtocol
from app.models.protocols.UniProtocol import UniProtocol
from app.models.AutoPollingModel import AutoPollingModel
from app.controllers.AutoPollingController import AutoPollingController
from app.views.MainWindow import MainWindow
from app.views.SaveCmdPatternView import SaveCmdPatternView
from app.controllers.ComPortController import ComPortController
from app.controllers.IdsPanelController import IdsPanelController
from app.controllers.PortLoggerController import PortLoggerController
from app.controllers.SendCmdController import SendCmdController
from app.controllers.SaveCmdPatternController import SaveCmdPatternController
from app.controllers.SetCmdDataViewController import SetCmdDataViewController


class ApplicationController(QObject):
    """Корневой оркестратор приложения (Root MVC Controller)."""
    data_parsed_signal = pyqtSignal(dict)

    def __init__(self, config_manager: ConfigManager, main_window: MainWindow):
        super().__init__()
        self.config_manager = config_manager
        self.main_window = main_window
        self.rx_buffer = bytearray()

        # Единые экземпляры менеджеров для всего приложения
        self.patterns_manager = CmdPatternsManager()
        self.log_manager = LogManager()
        self.main_window.port_logger_view.log_manager = self.log_manager

        self.is_transaction_active = False
        self.current_transaction_id = 0
        self._auto_polling_expected_addrs: Optional[tuple[int, int]] = None
        self._manual_override_active: bool = False

        self.global_timeout_timer = QTimer(self)
        self.global_timeout_timer.setSingleShot(True)
        self.global_timeout_timer.timeout.connect(
            self._handle_global_transaction_timeout_event
        )

        self.com_port_controller = ComPortController(
            config_manager=self.config_manager,
            view=self.main_window.com_port_view
        )
        self.port_logger_controller = PortLoggerController(
            view=self.main_window.port_logger_view
        )
        self.send_cmd_view = self.main_window.send_cmd_view
        self.send_cmd_controller = SendCmdController(
            view=self.send_cmd_view,
            patterns_manager=self.patterns_manager
        )
        self.send_cmd_controller.on_command_ready_to_dispatch = (
            self.handle_manual_command_dispatch
        )

        self.send_cmd_controller.save_pattern_requested.connect(
            self.process_pattern_save_request
        )

        self.ids_panel_controller: Optional[IdsPanelController] = None
        self.ids_protocol_instance: Optional[IdsProtocol] = None
        self.gels_protocol_instance: Optional[GelsProtocol] = None
        self.aps_protocol_instance: Optional[ApsProtocol] = None
        self.uni_protocol_instance: Optional[UniProtocol] = None

        self.auto_polling_model = AutoPollingModel()
        self.auto_polling_controller = AutoPollingController(
            view=self.main_window,
            model=self.auto_polling_model,
            main_controller=self
        )

        from app.controllers.SetAutoPatternsController import SetAutoPatternsController
        self.set_auto_patterns_controller = SetAutoPatternsController(
            view=self.main_window.auto_patterns_view,
            auto_polling_controller=self.auto_polling_controller
        )

        self.set_cmd_data_view_controller = SetCmdDataViewController(
            view=self.main_window.cmd_data_view_pannel,
            config_manager=self.config_manager,
            patterns_manager=self.patterns_manager,
            main_controller=self,
            log_manager=self.log_manager
        )

        self.auto_polling_controller.send_command_signal.connect(
            self.handle_auto_polling_dispatch,
            Qt.ConnectionType.QueuedConnection
        )

        self.com_port_controller.on_session_started = self.handle_session_start
        self.com_port_controller.on_session_stopped = self.handle_session_stop

        self.com_port_controller.model.data_received.connect(self.handle_incoming_bytes)
        self.com_port_controller.model.error_occurred.connect(self.handle_hardware_connection_error)

        self.main_window.root_controller = self

# === ФАЙЛ: app/controllers/ApplicationController.py (ЧАСТЬ 2 ИЗ 6) ===
    def handle_session_start(self, protocol_name: str):
        self.rx_buffer.clear()
        self.is_transaction_active = False
        self.current_transaction_id = 0
        self._auto_polling_expected_addrs = None
        self._manual_override_active = False
        self.patterns_manager.invalidate_cache(protocol_name)
        self.set_cmd_data_view_controller.cmd_view_manager.invalidate_cache()
        self.port_logger_controller.write_log(
            "sys", f"--- Канал связи открыт [{protocol_name}] ---"
        )
        self.send_cmd_controller.configure_for_protocol(protocol_name)
        self.set_auto_patterns_controller.configure_for_protocol(protocol_name)
        self.set_cmd_data_view_controller.configure_for_protocol(protocol_name)

        port_cfg = self.config_manager.get_port_settings(protocol_name)
        baud_rate = port_cfg.get("baud_rate", 9600)
        max_pkt_size = port_cfg.get("max_packet_size", 2048)

        if protocol_name == "IDS":
            ids_map = self.config_manager.load_ids_identifiers()
            self.main_window.show_ids_interface(ids_map)
            try:
                self.data_parsed_signal.disconnect()
            except TypeError:
                pass
            self.ids_protocol_instance = IdsProtocol(ids_map)
            self.ids_protocol_instance.configure_stream(
                baud_rate=baud_rate,
                max_packet_size=max_pkt_size
            )
            self.ids_panel_controller = IdsPanelController(view=self.main_window.ids_panel_view)
            self.data_parsed_signal.connect(self.ids_panel_controller.update_telemetry_data)
            self.ids_panel_controller.send_request_signal.connect(self.execute_ids_data_query)
            self.ids_panel_controller.save_pattern_requested_signal.connect(self.process_ids_panel_pattern_save)
        elif protocol_name == "Gels":
            self.gels_protocol_instance = GelsProtocol()
            self.gels_protocol_instance.configure_stream(
                baud_rate=baud_rate,
                max_packet_size=max_pkt_size
            )
        elif protocol_name == "Aps":
            self.aps_protocol_instance = ApsProtocol()
            self.aps_protocol_instance.configure_stream(
                baud_rate=baud_rate,
                max_packet_size=max_pkt_size
            )
        elif protocol_name == "Uni":
            self.uni_protocol_instance = UniProtocol()
            self.uni_protocol_instance.configure_stream(
                baud_rate=baud_rate,
                max_packet_size=max_pkt_size
            )

    def handle_session_stop(self):
        """Вызывается при штатном закрытии физического COM-порта пользователем."""
        self.auto_polling_controller.handle_stop_execution()
        self.global_timeout_timer.stop()

        self.main_window.send_cmd_view.set_addresses_container_visible(False)
        self.main_window.send_cmd_view.set_radio_layout_visible(False)

        try:
            self.data_parsed_signal.disconnect()
        except TypeError:
            pass

        if self.ids_panel_controller:
            try:
                self.ids_panel_controller.send_request_signal.disconnect(
                    self.execute_ids_data_query
                )
            except TypeError:
                pass
            try:
                self.ids_panel_controller.save_pattern_requested_signal.disconnect(
                    self.process_ids_panel_pattern_save
                )
            except TypeError:
                pass

            if self.ids_panel_controller.view:
                try:
                    self.ids_panel_controller.view.query_requested.disconnect()
                    self.ids_panel_controller.view.save_pattern_requested.disconnect()
                    self.ids_panel_controller.view.param_toggled.disconnect()
                except TypeError:
                    pass

        self.ids_panel_controller = None
        self.ids_protocol_instance = None
        self.gels_protocol_instance = None
        self.aps_protocol_instance = None
        self.uni_protocol_instance = None
        self.rx_buffer.clear()
        self.is_transaction_active = False
        self._auto_polling_expected_addrs = None
        self._manual_override_active = False

        self.main_window.show_default_left_interface()
        self.port_logger_controller.write_log(
            "sys", "--- Физический канал связи закрыт пользователем ---"
        )
# === ФАЙЛ: app/controllers/ApplicationController.py (ЧАСТЬ 3 ИЗ 6) ===
    @pyqtSlot(str)
    def handle_hardware_connection_error(self, reason_text: str):
        """Вызывается автоматически при критическом сбое порта (выдергивании USB)."""
        self.auto_polling_controller.handle_stop_execution()
        self.global_timeout_timer.stop()

        self.port_logger_controller.write_log(
            "err", f"КРИТИЧЕСКИЙ СБОЙ СВЯЗИ: {reason_text}".upper()
        )

        self.com_port_controller.view.set_connected_state(False)
        self.main_window.send_cmd_view.set_addresses_container_visible(False)
        self.main_window.send_cmd_view.set_radio_layout_visible(False)

        try:
            self.data_parsed_signal.disconnect()
        except TypeError:
            pass

        if self.ids_panel_controller:
            try:
                self.ids_panel_controller.send_request_signal.disconnect(
                    self.execute_ids_data_query
                )
            except TypeError:
                pass
            try:
                self.ids_panel_controller.save_pattern_requested_signal.disconnect(
                    self.process_ids_panel_pattern_save
                )
            except TypeError:
                pass

            if self.ids_panel_controller.view:
                try:
                    self.ids_panel_controller.view.query_requested.disconnect()
                    self.ids_panel_controller.view.save_pattern_requested.disconnect()
                    self.ids_panel_controller.view.param_toggled.disconnect()
                except TypeError:
                    pass

        self.ids_panel_controller = None
        self.ids_protocol_instance = None
        self.gels_protocol_instance = None
        self.aps_protocol_instance = None
        self.uni_protocol_instance = None
        self.rx_buffer.clear()
        self.is_transaction_active = False
        self._auto_polling_expected_addrs = None
        self._manual_override_active = False

        self.main_window.show_default_left_interface()
        self.com_port_controller.model.close_port()

    def _start_global_timeout_timer(self):
        self.global_timeout_timer.stop()
        self.is_transaction_active = True
        self.current_transaction_id += 1
        self.global_timeout_timer.start(1500)

    def _handle_global_transaction_timeout_event(self):
        if self.is_transaction_active:
            self.is_transaction_active = False
            if self.ids_panel_controller:
                self.ids_panel_controller.view.set_interactive_state(True)
                self.ids_panel_controller.view.set_session_status(
                    "Таймаут ответа шины", "#D9534F", font_bold=True
                )
            self.port_logger_controller.write_log("err", "Таймаут ответа (1500 мс)")

            if self._manual_override_active:
                self._finish_manual_command_override()
            elif self.auto_polling_controller.is_running:
                self.auto_polling_controller.schedule_next_step()
# === ФАЙЛ: app/controllers/ApplicationController.py (ЧАСТЬ 4 ИЗ 6) ===
    def _get_current_dispatched_command_meta(self, active_proto: str) -> tuple[str, int]:
        """Возвращает (имя_шаблона_команды, код_команды) последнего отправленного запроса."""
        if self.auto_polling_controller.is_running and not self._manual_override_active:
            cmd_name = self.auto_polling_controller.last_dispatched_command_name
            if cmd_name:
                frame_data = self.patterns_manager.extract_pattern_data(active_proto, cmd_name)
                return cmd_name, frame_data.get("cmd_code", 0x00)
            return "", 0x00

        if self.send_cmd_controller.is_saved_mode_active:
            cmd_name = self.send_cmd_view.pattern_combobox.currentText()
            return cmd_name, self.send_cmd_controller.current_cmd_code

        return "", self.send_cmd_controller.current_cmd_code

    @pyqtSlot(bytes)
    def handle_incoming_bytes(self, raw_bytes: bytes):
        if not raw_bytes:
            return
        active_proto = self.com_port_controller.active_protocol_name
        if active_proto not in ["IDS", "Gels", "Aps", "Uni"]:
            self.port_logger_controller.write_log("in", raw_bytes.hex(" ").upper())
            return
        self.rx_buffer.extend(raw_bytes)

        if active_proto == "IDS" and self.ids_protocol_instance:
            while True:
                frame = self.ids_protocol_instance.parse_stream(self.rx_buffer)
                if frame is None:
                    break
                raw_packet = frame.get("raw_packet", b"")
                if raw_packet:
                    direction = "in" if frame.get("is_valid", False) else "err"
                    self.port_logger_controller.write_log(direction, raw_packet.hex(" ").upper())
                if not frame.get("is_valid", False):
                    continue
                self.is_transaction_active = False
                self.global_timeout_timer.stop()
                payload_bytes = frame.get("payload", b"")
                parsed_data = self.ids_protocol_instance.parse_dynamic_payload(payload_bytes)
                if parsed_data:
                    self.data_parsed_signal.emit(parsed_data)
                if self._manual_override_active:
                    self._finish_manual_command_override()
                elif self.auto_polling_controller.is_running:
                    self.auto_polling_controller.schedule_next_step()

        elif active_proto == "Gels" and self.gels_protocol_instance:
            while True:
                frame = self.gels_protocol_instance.parse_stream(self.rx_buffer)
                if frame is None:
                    break
                raw_packet = frame.get("raw_packet", b"")
                if raw_packet:
                    direction = "in" if frame.get("is_valid", False) else "err"
                    self.port_logger_controller.write_log(direction, raw_packet.hex(" ").upper())
                if frame.get("is_valid", False):
                    self.is_transaction_active = False
                    self.global_timeout_timer.stop()
                    sent_cmd_name, sent_cmd = self._get_current_dispatched_command_meta(active_proto)
                    try:
                        self._dispatch_payload_to_structures_display(
                            active_proto=active_proto,
                            sent_cmd=sent_cmd,
                            payload_bytes=frame.get("payload", b""),
                            sent_cmd_name=sent_cmd_name
                        )
                    except Exception as e:
                        self.port_logger_controller.write_log("err", f"Ошибка отображения данных: {e}")

                    if self._manual_override_active:
                        self._finish_manual_command_override()
                    elif self.auto_polling_controller.is_running:
                        self.auto_polling_controller.schedule_next_step()

        elif active_proto == "Aps" and self.aps_protocol_instance:
            while True:
                frame = self.aps_protocol_instance.parse_stream(self.rx_buffer)
                if frame is None:
                    break
                raw_packet = frame.get("raw_packet", b"")
                if raw_packet:
                    direction = "in" if frame.get("is_valid", False) else "err"
                    self.port_logger_controller.write_log(direction, raw_packet.hex(" ").upper())
                if frame.get("is_valid", False):
                    self.is_transaction_active = False
                    self.global_timeout_timer.stop()
                    sent_cmd_name, sent_cmd = self._get_current_dispatched_command_meta(active_proto)
                    try:
                        self._dispatch_payload_to_structures_display(
                            active_proto=active_proto,
                            sent_cmd=sent_cmd,
                            payload_bytes=frame.get("payload", b""),
                            sent_cmd_name=sent_cmd_name
                        )
                    except Exception as e:
                        self.port_logger_controller.write_log("err", f"Ошибка отображения данных: {e}")

                    if self._manual_override_active:
                        self._finish_manual_command_override()
                    elif self.auto_polling_controller.is_running:
                        self.auto_polling_controller.schedule_next_step()

        elif active_proto == "Uni" and self.uni_protocol_instance:
            while True:
                frame = self.uni_protocol_instance.parse_stream(self.rx_buffer)
                if frame is None:
                    break
                raw_packet = frame.get("raw_packet", b"")
                if raw_packet:
                    direction = "in" if frame.get("is_valid", False) else "err"
                    self.port_logger_controller.write_log(direction, raw_packet.hex(" ").upper())
                if frame.get("is_valid", False):
                    self.is_transaction_active = False
                    self.global_timeout_timer.stop()
                    sent_cmd_name, sent_cmd = self._get_current_dispatched_command_meta(active_proto)
                    try:
                        self._dispatch_payload_to_structures_display(
                            active_proto=active_proto,
                            sent_cmd=sent_cmd,
                            payload_bytes=frame.get("payload", b""),
                            sent_cmd_name=sent_cmd_name
                        )
                    except Exception as e:
                        self.port_logger_controller.write_log("err", f"Ошибка отображения данных: {e}")

                    if self._manual_override_active:
                        self._finish_manual_command_override()
                    elif self.auto_polling_controller.is_running:
                        self.auto_polling_controller.schedule_next_step()
# === ФАЙЛ: app/controllers/ApplicationController.py (ЧАСТЬ 5 ИЗ 6) ===
    def _get_active_protocol_instance(self, proto_name: str):
        if proto_name == "Gels":
            return self.gels_protocol_instance
        if proto_name == "Aps":
            return self.aps_protocol_instance
        if proto_name == "Uni":
            return self.uni_protocol_instance
        if proto_name == "IDS":
            return self.ids_protocol_instance
        return None

    @staticmethod
    def _compute_expected_response_addrs(proto_name: str, sent_packet: bytes) -> Optional[tuple[int, int]]:
        if len(sent_packet) < 2:
            return None
        addr0, addr1 = sent_packet[0], sent_packet[1]
        if proto_name == "Gels":
            return (addr0, addr1)
        return (addr1, addr0)

    def _apply_expected_addrs_to_protocol(self, proto_name: str, expected_addrs: Optional[tuple[int, int]]):
        inst = self._get_active_protocol_instance(proto_name)
        if inst is not None:
            inst.set_expected_addrs(expected_addrs)

    def on_auto_polling_started(self, execution_queue: list[dict]):
        """Один раз при старте автоопроса фиксирует ожидаемые адреса ответа по шаблону."""
        proto_name = self.com_port_controller.active_protocol_name
        patterns = self.patterns_manager._read_file(proto_name)
        self._auto_polling_expected_addrs = None
        self._manual_override_active = False

        for item in execution_queue:
            raw_data = patterns.get(item.get("name", ""), "")
            if isinstance(raw_data, str) and raw_data.strip():
                try:
                    pkt = bytes.fromhex(raw_data.replace(" ", ""))
                    addrs = self._compute_expected_response_addrs(proto_name, pkt)
                    if addrs is not None:
                        self._auto_polling_expected_addrs = addrs
                        break
                except ValueError:
                    continue

        self._apply_expected_addrs_to_protocol(proto_name, self._auto_polling_expected_addrs)

    def on_auto_polling_stopped(self):
        """Сбрасывает зафиксированные адреса автоопроса при его остановке."""
        self._auto_polling_expected_addrs = None
        self._manual_override_active = False
        proto_name = self.com_port_controller.active_protocol_name
        self._apply_expected_addrs_to_protocol(proto_name, None)

    def _begin_manual_command_override(self, proto_name: str, sent_packet: bytes):
        """Ставит автоопрос на паузу и временно меняет ожидаемые адреса под ручную команду."""
        expected = self._compute_expected_response_addrs(proto_name, sent_packet)
        self._apply_expected_addrs_to_protocol(proto_name, expected)
        if self.auto_polling_controller.is_running:
            self._manual_override_active = True
            self.auto_polling_controller.set_paused_for_manual(True)
        else:
            self._manual_override_active = False

    def _finish_manual_command_override(self):
        """Восстанавливает адреса автоопроса и возобновляет цикл после ответа/таймаута ручной команды."""
        self._manual_override_active = False
        proto_name = self.com_port_controller.active_protocol_name
        if self.auto_polling_controller.is_running:
            self._apply_expected_addrs_to_protocol(proto_name, self._auto_polling_expected_addrs)
            self.auto_polling_controller.set_paused_for_manual(False)

    def handle_manual_command_dispatch(self, dst_addr: int, src_addr: int, command_code: int, payload: bytes):
        if not self.com_port_controller.model.is_connected():
            self.main_window.com_port_view.show_error("Ошибка", "Порт закрыт.")
            return
        if self.is_transaction_active:
            self.port_logger_controller.write_log("err", "ОТВЕТ НЕ ПОЛУЧЕН ДО ОТПРАВКИ СЛЕДУЮЩЕГО ЗАПРОСА")
            self.is_transaction_active = False
            self.global_timeout_timer.stop()

        proto = self.com_port_controller.active_protocol_name
        if proto == "IDS" and self.ids_protocol_instance:
            full_packet = self.ids_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
        elif proto == "Gels" and self.gels_protocol_instance:
            full_packet = self.gels_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
        elif proto == "Aps" and self.aps_protocol_instance:
            full_packet = self.aps_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
        elif proto == "Uni" and self.uni_protocol_instance:
            full_packet = self.uni_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
        else:
            full_packet = struct.pack("BB", dst_addr, src_addr) + payload

        self._begin_manual_command_override(proto, full_packet)

        try:
            self.com_port_controller.model.send_data(full_packet)
            self._start_global_timeout_timer()
            self.port_logger_controller.write_log("out", full_packet.hex(" ").upper())
        except Exception as e:
            self.is_transaction_active = False
            self.global_timeout_timer.stop()
            self.port_logger_controller.write_log("err", f"ОШИБКА ОТПРАВКИ В ПОРТ: {e}")
            if self._manual_override_active:
                self._finish_manual_command_override()

    def process_pattern_save_request(self, command_code: int, payload: bytes):
        addrs = self.main_window.send_cmd_view.get_addresses_values()
        try:
            dst_addr, src_addr = int(addrs["dst"], 16), int(addrs["src"], 16)
        except ValueError:
            dst_addr, src_addr = 0x29, 0x00
        proto = self.com_port_controller.active_protocol_name
        if proto == "IDS" and self.ids_protocol_instance:
            full_packet = self.ids_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
        elif proto == "Gels" and self.gels_protocol_instance:
            full_packet = self.gels_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
        elif proto == "Aps":
            if self.aps_protocol_instance:
                full_packet = self.aps_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
            else:
                tmp_aps = ApsProtocol()
                full_packet = tmp_aps.pack_message(dst_addr, src_addr, command_code, payload)
        elif proto == "Uni":
            if self.uni_protocol_instance:
                full_packet = self.uni_protocol_instance.pack_message(dst_addr, src_addr, command_code, payload)
            else:
                tmp_uni = UniProtocol()
                full_packet = tmp_uni.pack_message(dst_addr, src_addr, command_code, payload)
        else:
            full_packet = struct.pack("BB", dst_addr, src_addr) + payload

        packet_hex_string = full_packet.hex(" ").upper()
        save_view = SaveCmdPatternView(formatted_packet_hex=packet_hex_string, parent=self.main_window)

        default_cmd_name = self.patterns_manager.generate_next_default_cmd_name(proto)
        save_view.name_input.setText(default_cmd_name)
        save_view.name_input.selectAll()

        save_controller = SaveCmdPatternController(view=save_view, patterns_manager=self.patterns_manager)
        if save_controller.execute_save(proto, full_packet):
            saved_name = save_view.get_pattern_name()
            self.send_cmd_controller.sync_patterns_after_save(proto, saved_name)
# === ФАЙЛ: app/controllers/ApplicationController.py (ЧАСТЬ 6 ИЗ 6 — КОНЕЦ ФАЙЛА) ===
    def process_ids_panel_pattern_save(self, selected_ids: list):
        if not self.ids_protocol_instance:
            return
        addrs = self.main_window.send_cmd_view.get_addresses_values()
        try:
            dst_addr, src_addr = int(addrs["dst"], 16), int(addrs["src"], 16)
        except ValueError:
            dst_addr, src_addr = 0x29, 0x00
        payload = bytearray([len(selected_ids)])
        for param_id in selected_ids:
            payload.append(param_id)
        full_packet = self.ids_protocol_instance.pack_message(dst_addr, src_addr, 0x11, bytes(payload))
        save_view = SaveCmdPatternView(formatted_packet_hex=full_packet.hex(" ").upper(), parent=self.main_window)
        proto = self.com_port_controller.active_protocol_name

        default_cmd_name = self.patterns_manager.generate_next_default_cmd_name(proto)
        save_view.name_input.setText(default_cmd_name)
        save_view.name_input.selectAll()

        save_controller = SaveCmdPatternController(view=save_view, patterns_manager=self.patterns_manager)
        if save_controller.execute_save(proto, full_packet):
            saved_name = save_view.get_pattern_name()
            self.send_cmd_controller.sync_patterns_after_save(proto, saved_name)

    def execute_ids_data_query(self, selected_ids: list):
        if not self.com_port_controller.model.is_connected() or not self.ids_protocol_instance:
            self.main_window.com_port_view.show_error("Ошибка", "Порт закрыт.")
            return
        if not selected_ids:
            return
        addrs = self.main_window.send_cmd_view.get_addresses_values()
        try:
            dst_addr, src_addr = int(addrs["dst"], 16), int(addrs["src"], 16)
        except ValueError:
            dst_addr, src_addr = 0x29, 0x00
        payload = bytearray([len(selected_ids)])
        for param_id in selected_ids:
            payload.append(param_id)
        full_packet = self.ids_protocol_instance.pack_message(dst_addr, src_addr, 0x11, bytes(payload))

        self._begin_manual_command_override("IDS", full_packet)

        if self.is_transaction_active:
            self.port_logger_controller.write_log("err", "ОТВЕТ НЕ ПОЛУЧЕН ДО ОТПРАВКИ СЛЕДУЮЩЕГО ЗАПРОСА")
            self.is_transaction_active = False
            self.global_timeout_timer.stop()
        try:
            self.com_port_controller.model.send_data(full_packet)
            self._start_global_timeout_timer()
            self.port_logger_controller.write_log("out", full_packet.hex(" ").upper())
        except Exception as e:
            self.is_transaction_active = False
            self.global_timeout_timer.stop()
            self.port_logger_controller.write_log("err", f"ОШИБКА ОТПРАВКИ В ПОРТ: {e}")
            if self._manual_override_active:
                self._finish_manual_command_override()

    def send_saved_command_by_name(self, pattern_name: str):
        if (
            not self.auto_polling_controller
            or not self.auto_polling_controller.is_running
            or self.auto_polling_controller.is_paused_for_manual
        ):
            return

        if not self.com_port_controller.model.is_connected():
            self.auto_polling_controller.handle_stop_execution()
            return
        proto_name = self.com_port_controller.active_protocol_name
        patterns = self.patterns_manager._read_file(proto_name)
        raw_data = patterns.get(pattern_name, "")
        if not raw_data:
            return
        if isinstance(raw_data, str):
            try:
                full_packet = bytes.fromhex(raw_data.replace(" ", ""))
            except ValueError:
                return
        elif isinstance(raw_data, (bytes, bytearray)):
            full_packet = bytes(raw_data)
        else:
            return

        if self.is_transaction_active:
            self.port_logger_controller.write_log("err", "ОТВЕТ НЕ ПОЛУЧЕН ДО ОТПРАВКИ СЛЕДУЮЩЕГО ЗАПРОСА")
            self.is_transaction_active = False
            self.global_timeout_timer.stop()
        try:
            self.com_port_controller.model.send_data(full_packet)
            self._start_global_timeout_timer()
            self.port_logger_controller.write_log("out", full_packet.hex(" ").upper())
        except Exception as e:
            self.is_transaction_active = False
            self.global_timeout_timer.stop()
            self.port_logger_controller.write_log("err", f"ОШИБКА ОТПРАВКИ АВТООПРОСА: {e}")
            self.auto_polling_controller.handle_stop_execution()

    @pyqtSlot(str)
    def handle_auto_polling_dispatch(self, pattern_name: str):
        self.send_saved_command_by_name(pattern_name)

    def _dispatch_payload_to_structures_display(
        self,
        active_proto: str,
        sent_cmd: int,
        payload_bytes: bytes,
        sent_cmd_name: str = ""
    ):
        panel = self.main_window.cmd_data_view_pannel
        is_unsaved = panel.radio_new.isChecked() or panel.input_pattern_name.isVisible()

        if is_unsaved:
            override_cfg = self.set_cmd_data_view_controller.temp_in_memory_config
            current_mapping_name = ""
        else:
            override_cfg = None
            current_mapping_name = panel.combo_patterns.currentText()

        warning_msg = self.set_cmd_data_view_controller.display_math_controller.process_and_unpack_payload(
            active_proto=active_proto,
            current_pattern_name=current_mapping_name,
            command_code=sent_cmd,
            payload_bytes=payload_bytes,
            override_config=override_cfg,
            sent_cmd_name=sent_cmd_name
        )
        if warning_msg:
            self.port_logger_controller.write_log("err", warning_msg)