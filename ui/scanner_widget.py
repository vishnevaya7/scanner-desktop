from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QHBoxLayout, QToolButton, QLineEdit)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPainter, QBrush, QColor

from color_and_status import ConnectionStatus  # Ваш enum


class StatusIndicator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 16)
        self.status = ConnectionStatus.SCANNER_CONNECTING  # Начальный синий

    def set_status(self, status: ConnectionStatus):
        if self.status != status:
            self.status = status
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Цвет только для кружка — из enum
        color = QColor(ConnectionStatus.get_color(self.status))
        painter.setBrush(QBrush(color))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(2, 2, 12, 12)


class ScannerWidget(QWidget):
    settings_requested = Signal()
    barcode_submitted = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Сканер штрихкодов")
        self._build_ui()
        # Начальный статус: синий ожидание сканера (обновится connect'ом)
        self.set_status(ConnectionStatus.SCANNER_CONNECTING)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(6)

        # Строка: статус + индикатор + кнопка
        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self.status_label = QLabel("")  # ← Убрал "Запуск..." — пустой, обновится set_status
        self.status_label.setStyleSheet("font-size: 14px; font-weight: bold;")  # Без цвета текста!
        top_row.addWidget(self.status_label)

        self.status_indicator = StatusIndicator()
        top_row.addWidget(self.status_indicator)
        top_row.addStretch()

        self.btn_settings = QToolButton()
        self.btn_settings.setText("Настройки")
        self.btn_settings.setFixedSize(74, 24)
        self.btn_settings.setToolTip("Открыть настройки")
        self.btn_settings.clicked.connect(self.settings_requested.emit)
        top_row.addWidget(self.btn_settings)

        layout.addLayout(top_row)

        # Поле ввода — ВСЕГДА ВИДНО
        self._input_field = QLineEdit()
        self._input_field.setPlaceholderText("Введите штрихкод и нажмите Enter")
        self._input_field.returnPressed.connect(self._on_return_pressed)
        layout.addWidget(self._input_field)

        # Фиксированный размер, подходящий для видимого поля
        self.setFixedSize(400, 100)

    def _on_return_pressed(self):
        text = self._input_field.text().strip()
        if text:
            self.barcode_submitted.emit(text)
            self._input_field.clear()

    # Совместимость
    def set_info(self, text: str):
        pass

    def set_status(self, status: ConnectionStatus):
        """Обновлён: только enum; текст без цвета."""
        text, _ = ConnectionStatus.get_notification(status)  # Только текст
        self.status_label.setText(text)  # Нет цвета в style!
        self.status_indicator.set_status(status)  # Цвет только в кружке