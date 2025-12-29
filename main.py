# main.py
import logging
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtCore import Qt, QTimer

from config.log_config import setup_logging
from config.yaml_config import Config
from controller.setting_controller import SettingsController
from ui.scanner_widget import ScannerWidget
from controller.scanner_controller import ScannerController
from color_and_status import ColorEnum, ConnectionStatus

# Вызовите это в самом начале main()
setup_logging(level=logging.DEBUG)

CONFIG_PATH = Path(__file__).with_name("application.yaml")
logging.info(f"[MAIN] Конфиг: {CONFIG_PATH.resolve()}")

def create_tray_icon(status: str = "disconnected") -> QIcon:
    """Генерирует иконку с цветом в зависимости от статуса."""
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.transparent)

    # Соответствие статусов цветам из ColorEnum
    status_colors = {
        "connected": ColorEnum.SUCCESS_COLOR.value,
        "connecting": ColorEnum.IN_PROGRESS.value,
        "disconnected": "#9E9E9E",  # Серый по умолчанию
        "error": ColorEnum.ERROR_COLOR.value,
    }
    
    # Получаем цвет из статуса соединения, если передан объект ConnectionStatus
    if hasattr(status, 'value') and hasattr(status, 'get_color'):
        color = QColor(status.get_color(status))
    else:
        # Или используем цвет по умолчанию для строкового статуса
        color = QColor(status_colors.get(status, "#9E9E9E"))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(color)
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(6, 6, 20, 20)  # кружок
    painter.end()

    return QIcon(pixmap)

def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # Создаём UI и показываем его сразу (пустым, но отрисованным)
    ui = ScannerWidget()
    ui.show()

    # Принудительно обновляем события и перерисовываем UI, чтобы избежать "белого" экрана
    app.processEvents()
    ui.repaint()
    app.processEvents()  # Дополнительный вызов для гарантии отрисовки

    # Создаём трей
    tray_icon = QSystemTrayIcon(parent=app)
    tray_icon.setIcon(create_tray_icon(ConnectionStatus.SCANNER_CONNECTING))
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

    def update_tray_icon(status):
        """Обновляет иконку в трее в зависимости от статуса.
        Принимает как строковый статус, так и объект ConnectionStatus.
        """
        tray_icon.setIcon(create_tray_icon(status))

    config = Config.load(CONFIG_PATH)
    settings_controller = SettingsController(ui=ui, config=config, on_status_change=update_tray_icon)
    controller_ref = [None]  # для перезапуска

    def restart_controller():
        if controller_ref[0]:
            # Здесь можно добавить логику остановки старого контроллера, если нужно
            pass
        controller_ref[0] = ScannerController(
            ui=ui, settings_controller=settings_controller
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

    # Отложенная инициализация контроллера (подключение) после отрисовки UI
    def init_controller():
        logging.info("[MAIN] Инициализация контроллера...")
        controller_ref[0] = ScannerController(ui=ui, settings_controller=settings_controller)
        logging.info("[MAIN] Контроллер инициализирован.")
    init_controller()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()