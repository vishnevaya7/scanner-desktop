import logging
import serial
from threading import Thread
from time import sleep
from PySide6.QtCore import QObject, Signal

from config.yaml_config import COMConfig

# Настройка логгера для этого модуля
logger = logging.getLogger(__name__)
# Уровень будет задаваться глобально в main.py — здесь не трогаем


class PortReader(QObject):
    data_received = Signal(str)
    port_lost = Signal()

    def __init__(self):
        super().__init__()
        self.ser = None
        self.running = False
        logger.debug("Инициализирован")

    def set_port(
        self,
        config: COMConfig
    ):
        logger.info(
            "Открываем COM-порт: %s (baud=%d, %d%s%d)",
            config.port, config.baud_rate, config.bytesize, config.parity, config.stop_bits
        )
        self.stop()

        try:
            self.ser = serial.Serial(
                port=config.port,
                baudrate=config.baud_rate,
                bytesize=config.bytesize,
                parity=config.parity[0],
                stopbits=config.stop_bits,
                timeout=config.timeout,
                xonxoff=False,
                rtscts=False,
                dsrdtr=False
            )
            self.running = True
            Thread(target=self._read_loop, daemon=True, name=f"PortReader-{config.port}").start()
            self.data_received.emit(f"[INFO] Порт {config.port} открыт")

        except serial.SerialException as e:
            msg = f"[ERROR] SerialException при открытии {config.port}: {e}"
            logger.error(msg)
            self.data_received.emit(msg)
            self._reset()

        except PermissionError:
            msg = f"[ERROR] Порт {config.port} занят или доступ запрещён"
            logger.error(msg)
            self.data_received.emit(msg)
            self._reset()

        except Exception as e:
            msg = f"[ERROR] Неожиданная ошибка при открытии {config.port}: {e}"
            logger.exception("Исключение в set_port")  # ← с трейсбэком
            self.data_received.emit(msg)
            self._reset()

    def _reset(self):
        self.ser = None
        self.running = False

    def stop(self):
        if self.running:
            logger.debug("Остановка чтения порта")
        self.running = False
        if self.ser and self.ser.is_open:
            try:
                self.ser.close()
                logger.debug("Порт закрыт")
            except Exception as e:
                logger.warning("Ошибка при закрытии порта: %s", e)
        self.ser = None

    def _read_loop(self):
        logger.debug("Запущен фоновый цикл чтения")
        while self.running and self.ser and self.ser.is_open:
            try:
                if self.ser.in_waiting > 0:
                    raw = self.ser.read(self.ser.in_waiting)
                    logger.debug("Получено байт: %d → %r", len(raw), raw)

                    # Попытка декодировать
                    try:
                        decoded = raw.decode('utf-8', errors='replace').strip()
                        if decoded:
                            logger.info("Принята строка: %r", decoded)
                            self.data_received.emit(decoded)
                        else:
                            logger.debug("Пустая строка после декодирования")
                    except Exception as decode_err:
                        logger.warning("Ошибка декодирования: %s (сырые данные: %r)", decode_err, raw)
                else:
                    sleep(0.01)
            except (serial.SerialException, OSError, ValueError) as e:
                logger.error("Ошибка в цикле чтения: %s", e)
                break
            except Exception as e:
                logger.exception("Неожиданное исключение в _read_loop")

        logger.warning("Цикл чтения завершён (running=%s, порт открыт=%s)",
                       self.running, self.ser and self.ser.is_open)
        self.running = False
        self.port_lost.emit()