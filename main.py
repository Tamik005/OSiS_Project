"""Точка входа графического приложения склада."""

import sys


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("Не найден PySide6. Установите зависимости: python -m pip install -r requirements.txt", file=sys.stderr)
        return 1
    from gui.window import WarehouseWindow

    app = QApplication(sys.argv)
    window = WarehouseWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
