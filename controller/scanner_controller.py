import logging
from PySide6.QtCore import QObject, Signal
from device.port_reader import PortReader

logger = logging.getLogger(__name__)


class ScannerController(QObject):
    scan_received = Signal(str)  # Сигнал для внутренних обработчиков (UI, etc.)

    def __init__(self, ui, settings_controller):
        super().__init__()
        self.ui = ui
        self.settings = settings_controller

        self.port_reader = PortReader()
        self.port_reader.data_received.connect(self.handle_com_scan)

        # Подключение клавиатурного ввода: используем существующий сигнал UI (всегда активно)
        if hasattr(self.ui, 'barcode_submitted'):
            self.ui.barcode_submitted.connect(self.handle_keyboard_scan)
            logger.debug("Клавиатурный ввод подключён через barcode_submitted")
        else:
            logger.warning("UI не имеет сигнала barcode_submitted — клавиатурный ввод не подключен")

        # Подключаем отправку скана в WebSocket (если WS доступен)
        if hasattr(self.settings, 'ws') and self.settings.ws:
            self.scan_received.connect(self._send_to_websocket)

        # Инициализируем COM-порт (всегда)
        self._init_com_port()

    def _init_com_port(self):
        """Инициализация COM-порта (всегда активен)."""
        com_config = self.settings.config.scan.com
        self.port_reader.set_port(com_config)

    def handle_keyboard_scan(self, data: str):
        """Обработка скана из клавиатуры (Enter в QLineEdit)."""
        self._process_scan(data.strip())  # Убираем пробелы

    def handle_com_scan(self, data: str):
        """Обработка скана из COM-порта."""
        if not data.startswith("[Ошибка") and not data.startswith("[INFO]"):
            # Фильтр: игнорируем системные сообщения вроде "[INFO] Порт COM2 открыт"
            self._process_scan(data.strip())

    def _process_scan(self, data: str):
        """Общая обработка скана: лог + эмит + отправка в WS."""
        if not data:  # Игнорируем пустые
            return
        logger.info(f"Получен скан: {data}")
        self.scan_received.emit(data)  # Для UI/других

    def _send_to_websocket(self, code: str):
        """Отправка скана в WebSocket (если подключен)."""
        if hasattr(self.settings, 'ws') and self.settings.ws:
            ws = self.settings.ws
            if ws.token and ws.ws.isValid() and code:  # Проверяем токен, соединение и непустой код
                ws.send_scan(code)
                logger.debug(f"Скан отправлен в WS: {code[:20]}...")
            else:
                logger.warning("WebSocket не готов или код пуст — скан не отправлен")

    def close(self):
        logger.debug("Закрытие ScannerController...")
        self.port_reader.stop()
        # Отключаем соединения
        if hasattr(self.ui, 'barcode_submitted'):
            self.ui.barcode_submitted.disconnect(self.handle_keyboard_scan)
        if hasattr(self.settings, 'ws') and self.settings.ws:
            self.scan_received.disconnect(self._send_to_websocket)