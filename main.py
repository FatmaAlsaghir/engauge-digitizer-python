"""Application entry point. Run with: python main.py"""
import logging
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from src.main_window import APP_NAME, MainWindow

LOG_FILE = Path(__file__).parent / "app.log"


def handle_unexpected_error(error_type, error, traceback):
    """Last safety net: log the details and tell the user instead of crashing."""
    logging.critical("Unexpected error", exc_info=(error_type, error, traceback))
    QMessageBox.critical(None, APP_NAME,
                         f"An unexpected error occurred:\n{error}\n\nDetails: {LOG_FILE}")


def main():
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    app = QApplication(sys.argv)
    app.setOrganizationName("GraphStudio")
    app.setApplicationName(APP_NAME)
    sys.excepthook = handle_unexpected_error

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
