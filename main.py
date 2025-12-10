# main.py
import logging
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtCore import Qt

from config.log_config import setup_logging
from config.yaml_config import Config
from controller.setting_controller import SettingsController
from ui.scanner_widget import ScannerWidget
from controller.scanner_controller import ScannerController



# Вызовите это в самом начале main()
setup_logging(level=logging.DEBUG)

CONFIG_PATH = Path(__file__).with_name("application.yaml")
logging.info(f"[MAIN] Конфиг: {CONFIG_PATH.resolve()}")


def create_tray_icon(status: str = "disconnected") -> QIcon:
    """Генерирует иконку с цветом в зависимости от статуса."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.transparent)

    # Цвета статуса
    status_colors = {
        "connected": "#4CAF50",
        "connecting": "#FF9800",
        "disconnected": "#9E9E9E",
        "error": "#F44336",
    }
    color = QColor(status_colors.get(status, "#9E9E9E"))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(6, 6, 20, 20)  # кружок
    painter.end()

    return QIcon(pixmap)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    config = Config.load(CONFIG_PATH)

    ui = ScannerWidget()
    ui.show()

    # Создаём трей
    tray_icon = QSystemTrayIcon(parent=app)
    tray_icon.setIcon(create_tray_icon("disconnected"))
    tray_icon.show()

    # Меню
    tray_menu = QMenu()
    show_action = tray_menu.addAction("Показать")
    settings_action = tray_menu.addAction("Настройки")
    restart_action = tray_menu.addAction("Перезапустить")
    quit_action = tray_menu.addAction("Выход")

    def show_window():
        ui.show()
        ui.activateWindow()

    def open_settings():
        ui.settings_requested.emit()
    def update_tray_icon(status: str):
        tray_icon.setIcon(create_tray_icon(status))
    settings_controller= SettingsController(ui=ui, config=config, on_status_change=update_tray_icon)
    controller_ref = [None]  # для перезапуска

    def restart_controller():
        ScannerController(
            ui=ui,settings_controller=settings_controller
        )



    show_action.triggered.connect(show_window)
    settings_action.triggered.connect(open_settings)
    restart_action.triggered.connect(restart_controller)
    quit_action.triggered.connect(app.quit)

    # ЛКМ → показать окно
    tray_icon.activated.connect(
        lambda reason: show_window() if reason == QSystemTrayIcon.Trigger else None
    )
    tray_icon.setContextMenu(tray_menu)

    def on_close(event):
        ui.hide()
        event.ignore()

    ui.closeEvent = on_close



    controller_ref[0] = ScannerController(ui=ui, settings_controller=settings_controller)

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
