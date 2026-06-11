import sys
import os

if sys.platform == "darwin":
    os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-sandbox"
    os.environ["OBJC_DISABLE_INITIALIZE_FORK_SAFETY"] = "YES"
    if "--no-sandbox" not in sys.argv:
        sys.argv.append("--no-sandbox")

from PySide6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QMessageBox
from PySide6.QtCore import QUrl, Qt
if sys.platform != "darwin":
    try:
        from PySide6.QtWebEngineWidgets import QWebEngineView
        WEBENGINE_AVAILABLE = True
    except ImportError:
        WEBENGINE_AVAILABLE = False
else:
    WEBENGINE_AVAILABLE = False

from ui.core.brand import BrandColors
from utils.logger import Logger
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QPushButton, QLabel

class DeepLoreGraphWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("DeepLore Relationship Graph")
        self.resize(1100, 750)
        self.setMinimumSize(800, 600)
        self.setStyleSheet(f"background-color: {BrandColors.WINDOW_BG};")
        
        # Central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        if WEBENGINE_AVAILABLE:
            self.web_view = QWebEngineView()
            self.web_view.setStyleSheet("background-color: #0b0b14;")
            layout.addWidget(self.web_view)
        else:
            self.web_view = None
            layout.setAlignment(Qt.AlignCenter)
            lbl = QLabel("DeepLore Graph is available in your default browser.\\n(macOS Stability Feature)")
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(f"color: {BrandColors.TEXT_PRIMARY}; font-size: 16px;")
            self.browser_btn = QPushButton("Open Graph in Browser")
            self.browser_btn.setStyleSheet(f"background-color: {BrandColors.ACCENT}; color: {BrandColors.TEXT_PRIMARY}; font-weight: bold; padding: 10px 20px; border-radius: 6px;")
            layout.addWidget(lbl)
            layout.addWidget(self.browser_btn)
        
        # Retrieve active port from settings
        port = 7777
        try:
            # SettingsWindow parent has access to config_manager
            # Parent of SettingsWindow is usually the main controller or window
            settings_win = self.parent()
            if settings_win and hasattr(settings_win, "config_manager"):
                port = int(settings_win.config_manager.get_setting("network_settings", "port") or 7777)
        except Exception as e:
            Logger.warning(f"[DeepLore Graph] Could not retrieve server port from config: {e}. Falling back to 7777.")
            
        url_str = f"http://127.0.0.1:{port}/deeplore/graph/ui"
        Logger.info(f"[DeepLore Graph] Loading graph visualizer at {url_str}")
        
        # Load page
        if WEBENGINE_AVAILABLE:
            self.web_view.setUrl(QUrl(url_str))
        else:
            self.browser_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(url_str)))
        
    def closeEvent(self, event):
        # Clean up web view resources
        if WEBENGINE_AVAILABLE and self.web_view:
            self.web_view.setUrl(QUrl("about:blank"))
        super().closeEvent(event)
