# ui/settings_widget.py
import logging
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QTabWidget, QWidget, QFormLayout, QLineEdit,
    QComboBox, QCheckBox, QDialogButtonBox, QLabel, QGroupBox,
    QHBoxLayout, QPushButton, QMessageBox, QDoubleSpinBox
)
from PySide6.QtGui import QPalette
from PySide6.QtCore import Qt
import serial.tools.list_ports
import serial  # требуется для STOPBITS_ONE_POINT_FIVE

logger = logging.getLogger(__name__)


class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        logger.debug("Инициализация диалога настроек...")
        self.setWindowTitle("Настройки приложения")
        self.setModal(True)
        self.resize(560, 520)

        self.config = config
        self.parent_widget = parent

        self._build_ui()
        self._load_values()
        logger.debug("Диалог настроек инициализирован.")

    def _create_label(self, text: str) -> QLabel:
        label = QLabel(text)
        palette = self.palette()
        text_color = palette.color(QPalette.ColorRole.WindowText)
        label.setStyleSheet(f"color: {text_color.name()};")
        return label

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_backend_tab(), "Сервер")
        self.tabs.addTab(self._build_com_tab(), "COM-порт")
        layout.addWidget(self.tabs)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _build_backend_tab(self) -> QWidget:
        w = QWidget()
        layout = QFormLayout(w)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.addr_input = QLineEdit()
        self.addr_input.setPlaceholderText("Например: localhost:8000 или server.company.com")
        layout.addRow(self._create_label("Адрес сервера:"), self.addr_input)

        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("Токен / логин")
        layout.addRow(self._create_label("Токен:"), self.token_input)

        return w

    def _build_com_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        group = QGroupBox("Параметры COM-порта")
        form = QFormLayout(group)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.port_combo = QComboBox()
        self.port_combo.setEditable(True)
        self.port_combo.setMinimumWidth(200)
        self._refresh_ports()
        form.addRow(self._create_label("Порт:"), self.port_combo)

        self.baud_combo = QComboBox()
        for b in [9600, 19200, 38400, 57600, 115200, 128000, 256000]:
            self.baud_combo.addItem(str(b), b)
        form.addRow(self._create_label("Скорость:"), self.baud_combo)

        self.bytesize_combo = QComboBox()
        for s in [7, 8]:
            self.bytesize_combo.addItem(str(s), s)
        form.addRow(self._create_label("Биты данных:"), self.bytesize_combo)

        self.parity_combo = QComboBox()
        self.parity_combo.addItem("None (N)", "N")
        self.parity_combo.addItem("Even (E)", "E")
        self.parity_combo.addItem("Odd (O)", "O")
        form.addRow(self._create_label("Чётность:"), self.parity_combo)

        self.stopbits_combo = QComboBox()
        # Используем корректные значения для pyserial
        self.stopbits_combo.addItem("1", 1)
        self.stopbits_combo.addItem("1.5", serial.STOPBITS_ONE_POINT_FIVE)
        self.stopbits_combo.addItem("2", 2)
        form.addRow(self._create_label("Стоп-биты:"), self.stopbits_combo)

        self.timeout_spin = QDoubleSpinBox()
        self.timeout_spin.setRange(0.1, 10.0)
        self.timeout_spin.setSingleStep(0.1)
        self.timeout_spin.setDecimals(2)
        form.addRow(self._create_label("Таймаут (сек):"), self.timeout_spin)

        refresh_btn = QPushButton("Обновить порты")
        refresh_btn.clicked.connect(self._refresh_ports)
        form.addRow(QLabel(""), refresh_btn)

        layout.addWidget(group)
        layout.addStretch()
        return w


    def _refresh_ports(self):
        logger.debug("Обновление списка COM-портов...")
        current = self.port_combo.currentText()
        self.port_combo.clear()
        ports = [p.device for p in serial.tools.list_ports.comports()]
        if not ports:
            logger.warning("COM-порты не найдены.")
            ports = ["Нет доступных портов"]
        self.port_combo.addItems(ports)
        if current in ports:
            self.port_combo.setCurrentText(current)
        logger.debug(f"Доступные порты: {ports}")

    def _load_values(self):
        logger.debug("Загрузка значений из конфигурации...")
        cfg = self.config

        # Бэкенд
        self.addr_input.setText(cfg.backend.address)
        self.token_input.setText(cfg.backend.login or "")
        logger.debug(f"Загружено: backend.address={cfg.backend.address}, login={cfg.backend.login}")

        # COM
        com = cfg.scan.com
        self.port_combo.setCurrentText(com.port)
        self.baud_combo.setCurrentText(str(com.baud_rate))
        self.bytesize_combo.setCurrentText(str(com.bytesize))
        self.parity_combo.setCurrentText(com.parity)
        self.stopbits_combo.setCurrentText(str(com.stop_bits))
        self.timeout_spin.setValue(com.timeout)
        logger.debug(f"Загружено COM: {com.port}, {com.baud_rate}, parity={com.parity}, stop_bits={com.stop_bits}, timeout={com.timeout}")


    def _on_theme_changed(self, index):
        theme = "light" if index == 0 else "dark"
        if self.parent_widget and hasattr(self.parent_widget, "apply_theme"):
            logger.debug(f"Применение темы из настроек: {theme}")
            self.parent_widget.apply_theme(theme)

    def accept(self):
        try:
            logger.info("Попытка сохранения настроек...")
            cfg = self.config

            # Бэкенд
            addr = self.addr_input.text().strip()
            if not addr:
                addr = "localhost:8000"
            cfg.backend.address = addr
            cfg.backend.login = self.token_input.text().strip()
            logger.debug(f"Сохранено: backend.address={addr}, login={cfg.backend.login}")

            # COM
            port = self.port_combo.currentText()
            if "Нет" in port:
                port = "COM1"
            cfg.scan.com.port = port
            cfg.scan.com.baud_rate = self.baud_combo.currentData()
            cfg.scan.com.bytesize = self.bytesize_combo.currentData()
            cfg.scan.com.parity = self.parity_combo.currentData()  # ✅ currentData!
            cfg.scan.com.stop_bits = self.stopbits_combo.currentData()  # ✅ корректное значение
            cfg.scan.com.timeout = self.timeout_spin.value()

            logger.debug(f"Сохранено COM: port={port}, baud={cfg.scan.com.baud_rate}, "
                         f"parity={cfg.scan.com.parity}, stop_bits={cfg.scan.com.stop_bits}, "
                         f"timeout={cfg.scan.com.timeout}")


            cfg.save()
            logger.info("Настройки успешно сохранены.")
            super().accept()
        except Exception as e:
            logger.exception("Критическая ошибка при сохранении настроек:")
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить настройки:\n{e}")

    @staticmethod
    def edit_settings(config, parent=None) -> bool:
        logger.debug("Открытие модального диалога настроек...")
        dialog = SettingsDialog(config, parent)
        result = dialog.exec() == QDialog.Accepted
        logger.debug(f"Диалог настроек закрыт. Результат: {'Принято' if result else 'Отменено'}")
        return result