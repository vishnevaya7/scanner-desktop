from enum import Enum
from typing import Optional, Tuple


class ColorEnum(Enum):
    SUCCESS_COLOR = "#2E7D32"
    ERROR_COLOR = "#C62828"
    IN_PROGRESS = "#21A1BB"


class ConnectionStatus(Enum):
    # Состояния для сканера
    SCANNER_CONNECTING = "Подключение к сканеру"
    SCANNER_ERROR = "Ошибка при подключении к сканеру"

    # Состояния для сервера
    SERVER_CONNECTING = "Подключение к серверу"
    SERVER_ERROR = "Ошибка при подключении к серверу"

    # Финальное состояние
    READY = "Готов к работе"

    @classmethod
    def get_color(cls, status: 'ConnectionStatus') -> str:
        """Возвращает цвет в зависимости от статуса."""
        color_map = {
            cls.SCANNER_CONNECTING: ColorEnum.IN_PROGRESS.value,
            cls.SERVER_CONNECTING: ColorEnum.IN_PROGRESS.value,
            cls.SCANNER_ERROR: ColorEnum.ERROR_COLOR.value,
            cls.SERVER_ERROR: ColorEnum.ERROR_COLOR.value,
            cls.READY: ColorEnum.SUCCESS_COLOR.value,
        }
        return color_map.get(status, ColorEnum.ERROR_COLOR.value)  # По умолчанию ошибка

    @classmethod
    def get_notification(cls, status: 'ConnectionStatus') -> Tuple[str, str]:
        """Полное уведомление: (text, color) для UI (color только для кружка)."""
        return status.value, cls.get_color(status)