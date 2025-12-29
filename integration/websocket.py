import json
import logging
from PySide6.QtWebSockets import QWebSocket
from PySide6.QtCore import QUrl, Signal, QObject

logger = logging.getLogger(__name__)

class ScannerWebSocket(QObject):
    connected = Signal()
    disconnected = Signal()
    message_received = Signal(str)
    error_occurred = Signal(str)
    registration_success = Signal(str)  # Успех регистрации (с логином для подтверждения)
    registration_failed = Signal(str)  # Ошибка регистрации

    def __init__(self, base_url: str, login: str, type: str):
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.login = login
        self.type = type
        self.ws_url = f"ws://{self.base_url}/ws"  # Простой URL без токена
        self.registered = False  # Флаг успешной регистрации
        logger.debug(f"Инициализация WebSocket: base_url={self.base_url}, login='{self.login}', type={self.type}")
        self.ws = QWebSocket()
        self.ws.connected.connect(self.on_connected)
        self.ws.disconnected.connect(self.on_disconnected)
        self.ws.textMessageReceived.connect(self.on_message)
        self.ws.errorOccurred.connect(self.on_error)

    def connect(self):
        """Основной метод: подключение к WS с автоматической регистрацией."""
        logger.info(f"Подключение к WebSocket: {self.ws_url}")
        self.ws.open(QUrl(self.ws_url))

    def _send_registration(self):
        """Внутренний метод: отправка регистрации как первого сообщения."""
        if self.registered:
            logger.warning("Регистрация уже выполнена, пропуск.")
            return
        register_data = {
            "event": "register",
            "login": self.login,
            "type": self.type
        }
        try:
            msg = json.dumps(register_data, ensure_ascii=False)
            logger.info(f"Отправка регистрации: {msg}")
            self.ws.sendTextMessage(msg)
        except Exception as e:
            error_msg = f"Ошибка отправки регистрации: {e}"
            logger.error(error_msg)
            self.registration_failed.emit(error_msg)
            self.error_occurred.emit(error_msg)

    def send_scan(self, product: int, platform: int = None):
        """Отправка сканирования (new_pair). product — ID продукта (int), platform опционально."""
        if not self.ws.isValid():
            logger.warning("WebSocket не подключен, new_pair не отправлен.")
            return
        data = {
            "event": "new_pair",
            "platform": platform,
            "product": product
        }
        try:
            msg = json.dumps(data, ensure_ascii=False)
            logger.info(f"Отправка new_pair: {msg}")
            self.ws.sendTextMessage(msg)
        except Exception as e:
            logger.error(f"Ошибка отправки new_pair: {e}")


    def close_connection(self):
        logger.info("Закрытие WebSocket...")
        if self.ws.isValid():
            self.ws.close()

    def on_connected(self):
        logger.info("WebSocket: подключено успешно!")
        self._send_registration()  # Автоматическая регистрация после подключения
        self.connected.emit()

    def on_disconnected(self):
        logger.warning("WebSocket: отключено")
        self.registered = False  # Сброс флага
        self.disconnected.emit()

    def on_message(self, message: str):
        logger.info(f"Сообщение от сервера: {message}")
        try:
            data = json.loads(message)
            event = data.get("event")
            if event == "register_success":
                self.registered = True  # ФИКС: Устанавливаем флаг
                self.registration_success.emit(self.login)
                logger.info(f"Регистрация подтверждена для {self.login}")
            elif event == "register_error":
                error_msg = data.get("error", "Неизвестная ошибка регистрации")
                self.registration_failed.emit(error_msg)
                self.error_occurred.emit(error_msg)
                self.registered = False
            self.message_received.emit(message)  # Emit полного сообщения для обработки
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка парсинга JSON от сервера: {e}")
            self.message_received.emit(message)  # Emit raw, если нужно

    def on_error(self, error):
        error_str = str(error)
        logger.error(f"WebSocket ошибка: {error_str}")
        self.error_occurred.emit(error_str)
        self.registration_failed.emit(error_str)  # Если ошибка на регистрации, это сканнер