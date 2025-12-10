# config/yaml_config.py
from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)


@dataclass
class BackendConfig:
    address: str = "http://localhost:8000"
    login: str = "admin"


@dataclass
class COMConfig:
    port: str = "COM3"
    baud_rate: int = 9600
    bytesize: int = 8
    parity: str = "N"
    stop_bits: int = 1
    timeout: float = 1.0


@dataclass
class ScanConfig:
    com: COMConfig = field(default_factory=COMConfig)


@dataclass
class Config:
    backend: BackendConfig = field(default_factory=BackendConfig)
    enable_logs: bool = False
    scan: ScanConfig = field(default_factory=ScanConfig)

    loaded_from: Path = field(default_factory=lambda: Path("unknown.yaml"), init=False)

    @classmethod
    def load(cls, path: Path) -> "Config":
        logger.info(f"Загрузка конфига из: {path}")
        if not path.exists():
            logger.warning(f"Файл не найден → создаём новый: {path}")
            config = cls()
            config.loaded_from = path
            config.save()
            logger.info("Новый конфиг создан и сохранён")
            return config

        try:
            with path.open("r", encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
            logger.debug(f"Сырые данные из YAML: {raw}")

            # Backend
            backend_raw = raw.get("backend", {})
            backend = BackendConfig(
                address=backend_raw.get("address", "http://localhost:8000"),
                login=backend_raw.get("login", "admin"),
            )
            logger.debug(f"Загружено backend: address={backend.address}, login={backend.login}")

            # COM
            com_raw = raw.get("scan", {}).get("com", {}) or {}
            com = COMConfig(
                port=com_raw.get("port", "COM3"),
                baud_rate=int(com_raw.get("baud_rate", 9600)),
                bytesize=int(com_raw.get("bytesize", 8)),
                parity=com_raw.get("parity", "N"),
                stop_bits=int(com_raw.get("stop_bits", 1)),
                timeout=float(com_raw.get("timeout", 1.0)),
            )
            logger.debug(f"Загружено COM: {com}")

            # Scan mode
            scan_mode = raw.get("scan", {}).get("mode", "keyboard")
            if scan_mode not in ("com", "keyboard"):
                logger.warning(f"Недопустимый scan.mode: '{scan_mode}' → используем 'keyboard'")
                scan_mode = "keyboard"
            scan = ScanConfig(com=com)
            logger.info(f"Режим сканирования: {scan_mode}")

            # Общие настройки
            enable_logs = bool(raw.get("enable_logs", False))

            config = cls(
                backend=backend,
                enable_logs=enable_logs,
                scan=scan,
            )
            config.loaded_from = path
            logger.info(f"Конфиг успешно загружен из: {path}")
            return config

        except Exception as e:
            logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА при загрузке конфига: {e}", exc_info=True)
            backup = path.with_suffix(".corrupted")
            try:
                shutil.copy2(path, backup)
                logger.info(f"Повреждённый файл сохранён как: {backup}")
            except Exception as copy_err:
                logger.error(f"Не удалось сделать резервную копию: {copy_err}")
            config = cls()
            config.loaded_from = path
            logger.warning("Создан конфиг по умолчанию")
            return config

    def save(self, path: Path | None = None) -> None:
        if path is None:
            path = self.loaded_from

        logger.info(f"Начало сохранения конфига в: {path}")
        logger.debug(
            "Текущие значения:\n"
            f"  - backend.address: {self.backend.address}\n"
            f"  - backend.login: {self.backend.login}\n"
            f"  - scan.com: port={self.scan.com.port}, baud={self.scan.com.baud_rate}, "
            f"parity={self.scan.com.parity}, stop_bits={self.scan.com.stop_bits}, timeout={self.scan.com.timeout}\n"
            f"  - enable_logs: {self.enable_logs}"
        )

        data = {
            "backend": {
                "address": self.backend.address,
                "login": self.backend.login,
            },
            "enable_logs": self.enable_logs,
            "scan": {
                "com": {
                    "port": self.scan.com.port,
                    "baud_rate": self.scan.com.baud_rate,
                    "bytesize": self.scan.com.bytesize,
                    "parity": self.scan.com.parity,
                    "stop_bits": self.scan.com.stop_bits,
                    "timeout": self.scan.com.timeout,
                }
            }
        }

        tmp_path = path.with_suffix(".tmp")
        try:
            logger.debug(f"Запись во временный файл: {tmp_path}")
            with tmp_path.open("w", encoding="utf-8") as f:
                yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, indent=2)

            logger.debug(f"Копирование {tmp_path} → {path}")
            shutil.copy2(tmp_path, path)

            logger.info(f"Конфиг успешно сохранён: {path}")

        except Exception as e:
            logger.critical(f"ОШИБКА при сохранении конфига: {e}", exc_info=True)
            raise
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                    logger.debug(f"Временный файл удалён: {tmp_path}")
                except Exception as cleanup_err:
                    logger.warning(f"Не удалось удалить временный файл: {cleanup_err}")