import logging
import json
import serial.tools.list_ports
from PySide6.QtCore import QObject, Signal

from color_and_status import ConnectionStatus  # Ваш enum
from config.yaml_config import Config
from integration.websocket import ScannerWebSocket
from ui.settings_widget import SettingsDialog

logger = logging.getLogger(__name__)

class SettingsController(QObject):
    status_changed = Signal(ConnectionStatus)  # Enum напрямую

    def __init__(self, ui, config: Config, on_status_change=None):
        super().__init__()
        self.ui = ui
        self.config = config
        self._on_status_change = on_status_change or (lambda s: None)
        self.current_port = None

        # UI-события
        self.ui.settings_requested.connect(self.open_settings)

        # Последовательность: сначала сканер
        self._set_status(ConnectionStatus.SCANNER_CONNECTING)  # ← Начало: синий ожидание сканера
        self._apply_current_config()  # Проверка порта

        # Затем сервер
        self.ws = None
        self._setup_websocket()  # ← После сканера: синий ожидание сервера

    def _set_status(self, status: ConnectionStatus):
        """Обновление статуса через enum."""
        self.status_changed.emit(status)  # Эмит enum
        self._current_status = status
        # Передаем объект статуса, а не строку
        self._on_status_change(status)
        if hasattr(self.ui, 'set_status'):
            self.ui.set_status(status)

    def _apply_current_config(self):
        logger.info("Применение настроек из конфига...")
        # Режим и порт
        port = self.config.scan.com.port
        if self._is_port_available(port):
            logger.info(f"Открываем порт: {port}")
            self.current_port = port
            self._set_status(ConnectionStatus.READY)  # ← Порт OK — зелёный (пока, WS проверит позже)
        else:
            logger.warning(f"Порт {port} недоступен")
            self._set_status(ConnectionStatus.SCANNER_ERROR)  # ← Ошибка порта — красный

    def _setup_websocket(self):
        """Инициализация WebSocket (один раз, после сканера)."""
        if self.ws:
            logger.debug("WebSocket уже инициализирован — пропуск")
            return

        base = self.config.backend.address.strip()
        logger.debug(f"Настройка WebSocket: base={base}, login={self.config.backend.login}")
        self.ws = ScannerWebSocket(base, self.config.backend.login, type="WRITER")
        self.ws.connected.connect(self.on_ws_connected)
        self.ws.disconnected.connect(self.on_ws_disconnected)
        self.ws.message_received.connect(self.on_ws_message)
        self.ws.error_occurred.connect(self.on_ws_error)
        self.ws.registration_success.connect(self.on_ws_registration_success)
        self.ws.registration_failed.connect(self.on_ws_registration_failed)  # Обработка ошибок регистрации
        self._set_status(ConnectionStatus.SERVER_CONNECTING)  # ← Синий ожидание сервера
        self.ws.connect()  # Прямое подключение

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
        # Регистрация отправляется автоматически в WS после подключения

    def on_ws_registration_success(self, login: str):
        """Успех регистрации (первый шаг после подключения)."""
        logger.info(f"Регистрация успешна для {login}")
        self._set_status(ConnectionStatus.READY)  # ← Полный успех — зелёный
        self._update_status()  # Авто-отправка статуса

    def on_ws_registration_failed(self, error: str):
        """Обработка ошибки регистрации (WS фейл)."""
        logger.error(f"Ошибка регистрации WS: {error}")
        self._set_status(ConnectionStatus.SERVER_ERROR)  # ← Красный

    def on_ws_disconnected(self):
        logger.warning("WebSocket отключён")
        self._set_status(ConnectionStatus.SERVER_ERROR)  # ← Красный

    def on_ws_error(self, error: str):
        logger.error(f"Ошибка WebSocket: {error}")
        self._set_status(ConnectionStatus.SERVER_ERROR)  # ← Красный

    def on_ws_message(self, message: str):
        try:
            data = json.loads(message)
            event = data.get("event")
            if event == "status_request":  # Если бэкенд шлёт запрос статуса (адаптировать под события)
                logger.debug("Получен запрос статуса от сервера")
                self._update_status()
            elif event == "new_product":
                logger.info(f"Получен новый продукт: {data.get('product')}")
            elif event == "change_platform":
                logger.info(f"Смена платформы: {data.get('platform')}")
            # Другие события: scanner_connected, scanner_refused и т.д.
            else:
                logger.debug(f"Получено событие '{event}': {data}")
        except json.JSONDecodeError:
            logger.debug("Получено некорректное сообщение от сервера (не JSON)")

    def _update_status(self):
        if not self.ws or not self.ws.ws.isValid():
            logger.debug("WebSocket не подключён — пропуск отправки статуса")
            return

    def open_settings(self):
        logger.info("Открытие диалога настроек")
        old_base = self.config.backend.address
        old_login = self.config.backend.login
        if SettingsDialog.edit_settings(self.config, self.ui):
            logger.info("Настройки сохранены — переприменяем...")
            self.config.save()
            # Перезапуск последовательности: сканер → сервер
            self._set_status(ConnectionStatus.SCANNER_CONNECTING)  # ← Сброс на сканер
            self._apply_current_config()

            # ✅ ФИКС: Всегда реконфигурируем WS после сохранения (даже без изменений)
            # Это перезапустит подключение, если оно было разорвано
            self._reconfigure_websocket()

            # Удалите старый if-else, так как теперь всегда реконфигурируем
            # if (self.config.backend.address != old_base or self.config.backend.login != old_login):
            #     self._reconfigure_websocket()
        else:
            logger.debug("Настройки отменены")

    def close(self):
        logger.info("Закрытие SettingsController...")
        if self.ws:
            self.ws.close_connection()