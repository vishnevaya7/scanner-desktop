import logging
import json
from PySide6.QtCore import QObject, Signal

from device.port_reader import PortReader
from scann_manager import barcode_processing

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
            logger.debug("Подключение сканов к WebSocket")
        else:
            logger.warning("Settings не имеет ws — сканы не отправляются в сервер")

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
        if not hasattr(self.settings, 'ws') or not self.settings.ws:
            logger.warning("WS недоступен в settings — скан не отправлен")
            return

        ws = self.settings.ws
        registered = ws.registered  # Флаг успешной регистрации
        int_code = None

        # Проверяем, является ли code целым числом (или строкой, которую можно преобразовать в int)
        try:
            int_code = int(code)
            is_integer = True
        except (ValueError, TypeError):
            is_integer = False

        is_valid = ws.ws.isValid() and is_integer and registered
        has_code = bool(int_code) if is_integer else False  # bool(0) = False; если 0 валиден, замените на True

        try:
            if is_valid and has_code:
                data = barcode_processing(int_code)
                platform = data.get("platform")  # Платформа из обработки или дефолт
                product = data.get("product", int_code)  # Продукт из обработки или из кода
                ws.send_scan(product, platform)
                logger.debug(f"Скан отправлен в WS: product={product}, platform={platform} (registered: {registered}, valid: {is_valid})")
            else:
                logger.warning(f"WebSocket не готов для скана: registered={registered}, valid={is_valid}, code_len={len(code or '')}")
        except AttributeError as ex:
            logger.error(ex)

    def close(self):
        logger.debug("Закрытие ScannerController...")
        self.port_reader.stop()
        # Отключаем соединения
        if hasattr(self.ui, 'barcode_submitted'):
            self.ui.barcode_submitted.disconnect(self.handle_keyboard_scan)
        if hasattr(self.settings, 'ws') and self.settings.ws:
            self.scan_received.disconnect(self._send_to_websocket)