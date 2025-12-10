# logging_config.py
import logging
import sys
from datetime import datetime

# Цвета ANSI
COLORS = {
    'DEBUG':    '\033[36m',
    'INFO':     '\033[32m',
    'WARN':     '\033[33m',     # ← используем WARN как ключ
    'ERROR':    '\033[31m',
    'CRITICAL': '\033[35m',
}
RESET = '\033[0m'


class SpringLikeFormatter(logging.Formatter):
    def format(self, record):
        # Время с миллисекундами
        asctime = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S')
        msec = int(record.msecs)
        timestamp = f"{asctime}.{msec:03d}"

        # Преобразуем уровень: WARNING → WARN, остальное — усекаем до 5 символов
        level = record.levelname
        if level == "WARNING":
            level_display = "WARN "
        else:
            level_display = level[:5].ljust(5)  # "INFO ", "DEBUG", "ERROR"

        # Применяем цвет, если нужно
        color = COLORS.get("WARN" if level == "WARNING" else level, "")
        if color:
            level_display = f"{color}{level_display}{RESET}"

        # Имя логгера: укорачиваем до двух частей (config.yaml_config → config.yaml)
        name = record.name
        if name == "__main__":
            name = "main"
        elif name.count('.') >= 2:
            parts = name.split('.')
            name = '.'.join(parts[:2])
        logger_name = name[:25].ljust(25)

        # Формат в стиле Spring Boot
        message = record.getMessage()
        return f"{timestamp}  {level_display} --- {logger_name} : {message}"


def setup_logging(level=logging.INFO, use_color=True):
    # Отключаем цвета при записи в файл или в CI
    formatter = SpringLikeFormatter()
    if not use_color:
        # Убираем ANSI-цвета: временно очищаем словарь
        global COLORS
        original_colors = COLORS.copy()
        COLORS.clear()
        COLORS.update({k: "" for k in original_colors})

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    if not root_logger.handlers:
        root_logger.addHandler(handler)