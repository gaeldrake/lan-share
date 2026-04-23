#!/usr/bin/env python3
"""Entry point for LAN Share application."""

import sys
from PySide6.QtWidgets import QApplication
from lan_share.main import LanShare
from lan_share.constants import STYLE


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = LanShare()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
