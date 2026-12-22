import sys
import threading
from typing import Union, Optional
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, Qt

try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False

if sys.platform.startswith("win"):
    import winreg

class ComPortModel(QObject):
    """
    Транспортный уровень последовательного интерфейса (PyQt6 Model).
    Генерирует сигналы при поступлении байт или при возникновении аппаратных сбоев.
    """
    data_received = pyqtSignal(bytes)
    # ИСПРАВЛЕНО: Добавлен сигнал для отправки текстового описания причины ошибки связи
    error_occurred = pyqtSignal(str)

    _session_data = pyqtSignal(object, bytes)
    _session_error = pyqtSignal(object, str)

    def __init__(self):
        super().__init__()
        self.serial_connection = None
        self.read_thread: Optional[threading.Thread] = None
        self.is_reading: bool = False
        self._stop_event = None
        self._session_data.connect(self._deliver_data, Qt.ConnectionType.QueuedConnection)
        self._session_error.connect(self._deliver_error, Qt.ConnectionType.QueuedConnection)

    @pyqtSlot(object, bytes)
    def _deliver_data(self, session, data):
        if session is self._stop_event and not session.is_set():
            self.data_received.emit(data)

    @pyqtSlot(object, str)
    def _deliver_error(self, session, message):
        if session is self._stop_event and not session.is_set():
            session.set()
            self.is_reading = False
            self.error_occurred.emit(message)

    @staticmethod
    def get_available_ports() -> list[str]:
        """
        Сканирует как физические PnP-порты, так и виртуальные COM-порты
        (через реестр Windows SERIALCOMM и символические ссылки).
        """
        found_ports = set()

        # 1. Стандартный поиск pyserial (включая символические ссылки)
        if SERIAL_AVAILABLE:
            try:
                ports = serial.tools.list_ports.comports(include_links=True)
                for port in ports:
                    if port.device:
                        found_ports.add(port.device)
            except Exception as e:
                print(f"[ComPortModel] Ошибка pyserial.comports: {e}")

        # 2. Прямое чтение ветки реестра Windows (находит com0com, VSPD и нестандартные порты)
        if sys.platform.startswith("win"):
            reg_path = r"HARDWARE\DEVICEMAP\SERIALCOMM"
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path) as key:
                    i = 0
                    while True:
                        try:
                            _, port_name, _ = winreg.EnumValue(key, i)
                            if port_name:
                                found_ports.add(str(port_name))
                            i += 1
                        except OSError:
                            # Достигнут конец списка значений в ключе реестра
                            break
            except FileNotFoundError:
                pass
            except Exception as e:
                print(f"[ComPortModel] Ошибка чтения реестра SERIALCOMM: {e}")

        # 3. Естественная сортировка (COM2 идет перед COM10)
        def _port_sort_key(name: str):
            digits = "".join(filter(str.isdigit, name))
            prefix = "".join(filter(str.isalpha, name))
            return (prefix, int(digits) if digits else 0, name)

        return sorted(found_ports, key=_port_sort_key)

    def open_port(self, port_name: str, baud_rate: int = 9600, timeout_sec: float = 0.5,
                  bytesize: int = 8, parity: str = "None", stopbits: float = 1.0,
                  flow_control: str = "None") -> bool:
        self.close_port()
        if not port_name:
            raise ValueError("Имя порта не задано.")

        if not SERIAL_AVAILABLE:
            raise RuntimeError("Библиотека pyserial не установлена. Работа с портами невозможна.")

        parity_map = {
            "none": serial.PARITY_NONE, "even": serial.PARITY_EVEN,
            "odd": serial.PARITY_ODD, "mark": getattr(serial, 'PARITY_MARK', 'M'),
            "space": getattr(serial, 'PARITY_SPACE', 'S')
        }
        pyserial_parity = parity_map.get(parity.lower(), serial.PARITY_NONE)

        stopbits_map = {1.0: serial.STOPBITS_ONE, 1.5: serial.STOPBITS_ONE_POINT_FIVE, 2.0: serial.STOPBITS_TWO}
        try:
            sb_val = float(stopbits)
        except ValueError:
            sb_val = 1.0
        pyserial_stopbits = stopbits_map.get(sb_val, serial.STOPBITS_ONE)

        xonxoff = "xon" in flow_control.lower()
        rtscts = "rts" in flow_control.lower()

        self.serial_connection = serial.Serial(
            port=port_name, baudrate=baud_rate, bytesize=bytesize,
            parity=pyserial_parity, stopbits=pyserial_stopbits,
            xonxoff=xonxoff, rtscts=rtscts, timeout=timeout_sec, write_timeout=1.0,
        )

        if not self.serial_connection.is_open:
            self.close_port()
            return False

        connection = self.serial_connection
        stop_event = threading.Event()
        self._stop_event = stop_event
        self.is_reading = True
        self.read_thread = threading.Thread(
            target=self._read_loop, args=(connection, stop_event), daemon=True
        )
        try:
            self.read_thread.start()
        except Exception:
            self.close_port()
            raise
        return True

    def close_port(self) -> None:
        """Останавливает текущую сессию; не теряет ссылку на живой поток."""
        self.is_reading = False
        if self._stop_event is not None:
            self._stop_event.set()
        connection = self.serial_connection
        thread = self.read_thread
        if thread is not None and thread.is_alive():
            cancel = getattr(connection, "cancel_read", None)
            if cancel is not None:
                try:
                    cancel()
                except Exception:
                    pass  # Порт мог быть физически отключён.
            thread.join(timeout=1.0)
        if thread is not None and thread.is_alive():
            # Не закрываем дескриптор под работающим потоком и не открываем новый.
            raise RuntimeError("Поток чтения COM-порта не завершился. Повторите закрытие.")
        if connection is not None:
            connection.close()
        self.serial_connection = None
        self.read_thread = None
        self._stop_event = None

    def is_connected(self) -> bool:
        return self.serial_connection is not None and self.serial_connection.is_open

    def send_data(self, data: Union[bytes, bytearray, str]) -> int:
        if not self.is_connected() or self._stop_event is None or self._stop_event.is_set():
            raise RuntimeError("Физический порт закрыт. Отправка невозможна.")

        bytes_data = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        bytes_written = self.serial_connection.write(bytes_data)
        self.serial_connection.flush()
        return bytes_written

    def _read_loop(self, connection, stop_event):
        """Читает только порт своей сессии, не обращаясь к новому соединению."""
        try:
            while not stop_event.is_set():
                if not connection.is_open:
                    raise RuntimeError("COM-порт неожиданно закрыт.")
                waiting = connection.in_waiting
                if waiting > 0:
                    raw_bytes = connection.read(waiting)
                    if raw_bytes and not stop_event.is_set():
                        self._session_data.emit(stop_event, raw_bytes)
                else:
                    stop_event.wait(0.01)
        except Exception as err:
            if not stop_event.is_set():
                self._session_error.emit(stop_event, str(err) or
                    "Физический разрыв линии или аппаратный сбой USB")
