# controller/settings_controller.py — ИСПРАВЛЕНО (ФИКС ДВОЙНОЙ ИНИЦИАЛИЗАЦИИ И ОТПРАВКИ СТАТУСА)
import logging
import json
import serial.tools.list_ports
from PySide6.QtCore import QObject, Signal
from config.yaml_config import Config
from integration.websocket import ScannerWebSocket
from ui.settings_widget import SettingsDialog

logger = logging.getLogger(__name__)


class SettingsController(QObject):
    mode_changed = Signal(str)
    status_changed = Signal(str, str, str)  # text, status_key, color

    SUCCESS_COLOR = "#2E7D32"
    ERROR_COLOR = "#C62828"

    def __init__(self, ui, config: Config, on_status_change=None):
        super().__init__()
        self.ui = ui
        self.config = config
        self._on_status_change = on_status_change or (lambda s: None)
        self._current_status = "disconnected"
        self._mode = "keyboard"
        self.current_port = None

        # WebSocket: инициализируем один раз
        self.ws = None
        self._setup_websocket()

        # UI-события
        self.ui.settings_requested.connect(self.open_settings)

        # Применяем конфиг при старте (без пересоздания WS)
        self._apply_current_config()

    @property
    def mode(self) -> str:
        return self._mode

    @mode.setter
    def mode(self, value: str):
        if self._mode != value:
            self._mode = value
            logger.debug(f"Режим изменён на: {value}")
            self.mode_changed.emit(value)
            self._update_status()

    def _set_status(self, text: str, status: str = None, color: str = None):
        self.status_changed.emit(text, status or self._current_status, color)
        if status:
            self._current_status = status
        self._on_status_change(status)
        if hasattr(self.ui, 'set_ws_status'):
            self.ui.set_ws_status(status or self._current_status)

    def _apply_current_config(self):
        logger.info("Применение настроек из конфига...")
        # WebSocket НЕ пересоздаём — он уже создан в __init__
        # Если нужно обновить (например, новый base/login), вызовите _reconfigure_websocket() в open_settings после сохранения

        # Режим и порт
        port = self.config.scan.com.port
        if self._is_port_available(port):
            logger.info(f"Открываем порт: {port}")
            self.mode = "com"
            self.current_port = port
            self._set_status("Подключено", "connected", self.SUCCESS_COLOR)
        else:
            logger.warning(f"COM-порт недоступен: {port}")
            self.mode = "keyboard"
            self.current_port = None
            self._set_status("COM-порт недоступен", "error", self.ERROR_COLOR)
        self._update_status()

    def _setup_websocket(self):
        """Инициализация WebSocket (один раз)."""
        if self.ws:
            logger.debug("WebSocket уже инициализирован — пропуск")
            return

        base = self.config.backend.address.strip()
        logger.debug(f"Настройка WebSocket: base={base}, login={self.config.backend.login}")
        self.ws = ScannerWebSocket(base, self.config.backend.login)
        self.ws.connected.connect(self.on_ws_connected)
        self.ws.disconnected.connect(self.on_ws_disconnected)
        self.ws.message_received.connect(self.on_ws_message)
        self.ws.error_occurred.connect(self.on_ws_error)
        self.ws.login_success.connect(self.on_ws_login_success)  # Новый: для авто-отправки после логина
        self.ws.start_connection()  # Или login_and_connect(), если используете в websocket.py

    def _reconfigure_websocket(self):
        """Пересоздание WS при изменении настроек (base/login). Вызывать только при необходимости."""
        if self.ws:
            logger.debug("Закрытие существующего WebSocket перед реконфигурацией...")
            self.ws.close_connection()
            self.ws = None  # Очистка для _setup_websocket

        self._setup_websocket()

    def _is_port_available(self, port: str) -> bool:
        available = [p.device for p in serial.tools.list_ports.comports()]
        logger.debug(f"Доступные порты: {available}")
        return port in available

    def on_ws_connected(self):
        logger.info("WebSocket подключён")
        self.ui.set_ws_status("connected")
        text = "Готов к сканированию" if self.mode == "com" else "Готов к работе"
        color = self.SUCCESS_COLOR if self.mode == "com" else None
        self._set_status(text, "connected", color)
        # Авто-отправка начального статуса после подключения
        self._update_status()

    def on_ws_login_success(self, token: str):
        """Новый обработчик: успех логина (до подключения WS)."""
        logger.debug("Логин успешен — ждём подключения для отправки статуса")

    def on_ws_disconnected(self):
        logger.warning("WebSocket отключён")
        self._set_status("Нет связи с сервером", "disconnected", self.ERROR_COLOR)

    def on_ws_error(self, error: str):
        logger.error(f"Ошибка WebSocket: {error}")
        self._set_status("Ошибка подключения", "error", self.ERROR_COLOR)

    def on_ws_message(self, message: str):
        try:
            data = json.loads(message)
            if data.get("type") == "status_request":
                logger.debug("Получен запрос статуса от сервера")
                self._update_status()
        except json.JSONDecodeError:
            logger.debug("Получено некорректное сообщение от сервера (не JSON)")

    def _update_status(self):
        if not self.ws or not self.ws.ws.isValid():  # Проверка на валидность соединения
            logger.debug("WebSocket не подключён — пропуск отправки статуса")
            return
        port = self.current_port if self.mode == "com" else None
        logger.debug(f"Отправка статуса: mode={self.mode}, port={port}")
        self.ws.send_status(self.mode, port)

    def open_settings(self):
        logger.info("Открытие диалога настроек")
        old_base = self.config.backend.address
        old_login = self.config.backend.login
        if SettingsDialog.edit_settings(self.config, self.ui):
            logger.info("Настройки сохранены — переприменяем...")
            self.config.save()
            self._apply_current_config()
            # Проверяем, изменились ли backend-настройки — если да, реконфигурируем WS
            if (self.config.backend.address != old_base or
                self.config.backend.login != old_login):
                self._reconfigure_websocket()

    def close(self):
        logger.info("Закрытие SettingsController...")
        if self.ws:
            self.ws.close_connection()