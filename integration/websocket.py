# websocket.py — ИСПРАВЛЕНО С АВТОРИЗАЦИЕЙ (ФИКС РЕКУРСИИ И ЛОГИНА)
import json
import logging
import requests  # Для HTTP-запросов
from PySide6.QtWebSockets import QWebSocket
from PySide6.QtCore import QUrl, Signal, QObject

logger = logging.getLogger(__name__)


class ScannerWebSocket(QObject):
    connected = Signal()
    disconnected = Signal()
    message_received = Signal(str)
    error_occurred = Signal(str)
    login_success = Signal(str)  # Успех логина с токеном
    login_failed = Signal(str)  # Ошибка логина

    def __init__(self, base_url: str, login: str):
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.login = login
        self.token = None  # Токен после логина
        self.url = f"{self.base_url}/ws"  # Базовый URL

        logger.debug(f"Инициализация WebSocket: base_url={self.base_url}, login='{self.login}'")

        self.ws = QWebSocket()
        self.ws.connected.connect(self.on_connected)
        self.ws.disconnected.connect(self.on_disconnected)
        self.ws.textMessageReceived.connect(self.on_message)
        self.ws.errorOccurred.connect(self.on_error)

    def login_and_connect(self):
        """Логин через REST + подключение к WS (основной метод для вызова)."""
        if self.token:
            logger.info("Токен уже получен, подключаемся к WebSocket.")
            self._open_ws()  # Внутренний метод для открытия
            return

        self.perform_login()

    def perform_login(self):
        """Выполнение логина и получение токена."""
        login_url = f"http://{self.base_url}/api/login"
        login_data = {"login": self.login}

        try:
            logger.info(f"Отправка логина на {login_url} с данными: {login_data}")
            response = requests.post(login_url, json=login_data, timeout=10)  # Добавлен timeout
            response.raise_for_status()

            result = response.json()
            self.token = result.get("access_token")
            if not self.token:
                raise ValueError("Токен не получен в ответе")

            logger.info(f"Логин успешен, токен получен: {self.token[:20]}...")
            self.login_success.emit(self.token)

            # Подключаемся к WS
            self._open_ws()

        except requests.exceptions.RequestException as e:
            error_msg = f"HTTP-ошибка при логине: {e}"
            logger.error(error_msg)
            self.login_failed.emit(error_msg)
        except ValueError as e:
            error_msg = f"Ошибка обработки ответа: {e}"
            logger.error(error_msg)
            self.login_failed.emit(error_msg)
        except Exception as e:
            error_msg = f"Неожиданная ошибка при логине: {e}"
            logger.error(error_msg)
            self.login_failed.emit(error_msg)

    def _open_ws(self):
        """Внутренний метод: открытие WS с токеном (без рекурсии)."""
        if not self.token:
            logger.warning("Токен не получен, подключение невозможно.")
            return

        ws_url_with_token = f"ws://{self.base_url}/ws?token={self.token}"  # Исправлен URL (ws://base/ws)
        logger.info(f"Подключение к WebSocket: {ws_url_with_token}")
        self.ws.open(QUrl(ws_url_with_token))

    def start_connection(self):
        """Устаревший метод: перенаправляет на login_and_connect() (для совместимости)."""
        logger.debug("Вызван start_connection() — перенаправление на login_and_connect()")
        self.login_and_connect()  # Теперь безопасно, без рекурсии

    def close_connection(self):
        logger.info("Закрытие WebSocket...")
        if self.ws.isValid():
            self.ws.close()

    def send_status(self, mode: str, port: str | None = None):
        if not self.ws.isValid():
            logger.warning("WebSocket не подключен, статус не отправлен.")
            return
        data = {"type": "status", "mode": mode, "port": port}
        try:
            msg = json.dumps(data, ensure_ascii=False)
            logger.debug(f"Отправка статуса: {msg}")
            self.ws.sendTextMessage(msg)
        except Exception as e:
            logger.error(f"Ошибка отправки статуса: {e}")

    def send_scan(self, code: str):
        if not self.ws.isValid():
            logger.warning("WebSocket не подключен, штрихкод не отправлен.")
            return
        data = {"type": "scan", "code": code}
        try:
            msg = json.dumps(data, ensure_ascii=False)
            logger.debug(f"Отправка штрихкода: {msg}")
            self.ws.sendTextMessage(msg)
        except Exception as e:
            logger.error(f"Ошибка отправки штрихкода: {e}")

    def on_connected(self):
        logger.info("WebSocket: подключено успешно!")
        self.connected.emit()
        # Опционально: отправить начальный статус после подключения
        # self.send_status("com", "COM2")  # Раскомментировать, если нужно

    def on_disconnected(self):
        logger.warning("WebSocket: отключено")
        self.disconnected.emit()

    def on_message(self, message: str):
        logger.debug(f"Сообщение от сервера: {message}")
        self.message_received.emit(message)

    def on_error(self, error):
        error_str = str(error)
        logger.error(f"WebSocket ошибка: {error_str}")
        self.error_occurred.emit(error_str)