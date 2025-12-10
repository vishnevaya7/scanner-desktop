# ui/scanner_widget.py

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QHBoxLayout, QToolButton, QLineEdit
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPainter, QBrush, QColor


class StatusIndicator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 16)
        self.status = "disconnected"

    def set_status(self, status: str):
        if self.status != status:
            self.status = status
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        colors = {
            "light": {
                "connected": "#4CAF50",
                "connecting": "#FF9800",
                "disconnected": "#9E9E9E",
                "error": "#F44336",
            },
            "dark": {
                "connected": "#66BB6A",
                "connecting": "#FFB74D",
                "disconnected": "#78909C",
                "error": "#EF5350",
            }
        }

        palette = colors["dark"] if self.palette().window().color().lightness() < 128 else colors["light"]
        color = QColor(palette.get(self.status, "#9E9E9E"))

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

        # Режим всё ещё можно хранить, но он НЕ влияет на видимость поля

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(6)

        # Строка: статус + индикатор + кнопка
        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self.status_label = QLabel("Запуск...")
        self.status_label.setStyleSheet("font-size: 14px; font-weight: bold;")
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
        self.setFixedSize(300, 100)

    def _on_return_pressed(self):
        text = self._input_field.text().strip()
        if text:
            self.barcode_submitted.emit(text)
            self._input_field.clear()


    # Совместимость
    def set_info(self, text: str):
        pass

    def set_status(self, text: str, color: str = None):
        self.status_label.setText(text)
        style = "font-size: 14px; font-weight: bold;"
        if color:
            style += f" color: {color};"
        self.status_label.setStyleSheet(style)

    def set_ws_status(self, status: str):
        self.status_indicator.set_status(status)
        tooltip = {
            "connected": "Подключено к серверу",
            "connecting": "Подключение...",
            "disconnected": "Нет соединения",
            "error": "Ошибка подключения"
        }.get(status, "Неизвестно")
        self.status_indicator.setToolTip(tooltip)