#!/usr/bin/env python3
"""
Bump Extractor - Main Entry Point

A GUI tool for manually extracting bumps from video files
with intelligent naming assistance.

Usage:
    python main.py
"""

import sys
from pathlib import Path
from PyQt6.QtWidgets import QApplication, QMessageBox

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from GUI.BumpExtractor import BumpExtractorGUI


def main():
    """Main application entry point."""
    # Check Python version
    if sys.version_info < (3, 8):
        # Create minimal app just for error dialog
        app = QApplication(sys.argv)
        QMessageBox.critical(
            None,
            "Python Version Error",
            f"Bump Extractor requires Python 3.8 or higher.\n"
            f"You are running Python {sys.version_info.major}.{sys.version_info.minor}"
        )
        sys.exit(1)

    # Create application
    app = QApplication(sys.argv)
    app.setApplicationName("Bump Extractor")

    # Initialize GUI
    try:
        window = BumpExtractorGUI()
        window.show()

        # Start event loop
        sys.exit(app.exec())

    except Exception as e:
        QMessageBox.critical(
            None,
            "Fatal Error",
            f"An unexpected error occurred:\n{str(e)}\n\nThe application will now exit."
        )
        raise


if __name__ == '__main__':
    main()
