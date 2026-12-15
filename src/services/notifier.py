"""
This file is part of ShopWise2, an open-source multi-region, multi-store
price-comparison and product-search engine.

Copyright (c) 2026 Muhammed Bekiroğlu and the ShopWise2 contributors.

Original ShopWise2 repository: https://github.com/Mohamad1234567891/ShopWise2

Muhammed Bekiroğlu (ShopWise2 team leader and top contributor) YouTube channel:
    https://www.youtube.com/@ALShajaraComputerScienceInstit

Licensed under the Mozilla Public License 2.0 with Additional Attribution
Terms — see the LICENSE file.
-------------------------------------------------------------------------------------------------------------------------------

Desktop notifications and the tray icon of the background service, written in Python
with Qt (PySide6), so they work the same way on Linux, macOS and Windows:

    1. Qt's system tray icon message (QSystemTrayIcon.showMessage): a Windows toast,
       a macOS notification, or a freedesktop notification on Linux desktops that
       have a tray (KDE, Cinnamon, XFCE, Ubuntu's GNOME, ...).
    2. Linux without a tray (plain GNOME): the XDG desktop portal notification,
       called over D-Bus with QtDBus.
    3. Last resort on Linux: the notify-send program, if it is installed.

Every notification is also stored in the database by the background service, so the
app can still show it (the dot in the left sidebar) when the system could not.
"""

import shutil
import subprocess
import sys

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

APP_NAME = "ShopWise2"
MESSAGE_DURATION_MS = 15000


def _portal_notify(title, message):
    """Sends a notification through org.freedesktop.portal.Notification (Linux)."""
    try:
        from PySide6.QtDBus import QDBusConnection, QDBusMessage
    except ImportError:
        return False
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False
    call = QDBusMessage.createMethodCall(
        "org.freedesktop.portal.Desktop",
        "/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.Notification",
        "AddNotification",
    )
    call.setArguments(["shopwise2-alert", {"title": title, "body": message}])
    reply = bus.call(call)
    return reply.type() == QDBusMessage.MessageType.ReplyMessage


def _notify_send(title, message):
    if not shutil.which("notify-send"):
        return False
    try:
        result = subprocess.run(
            ["notify-send", "--app-name", APP_NAME, title, message],
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


class Notifier:
    """Owns the tray icon (when the desktop has a tray) and shows notifications.
    Needs a running QApplication."""

    def __init__(self, icon, on_open_app=None, on_stop=None):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip(f"{APP_NAME} - continuous searches are running")
        self.menu = QMenu()
        if on_open_app is not None:
            open_action = QAction(f"Open {APP_NAME}", self.menu)
            open_action.triggered.connect(on_open_app)
            self.menu.addAction(open_action)
        if on_stop is not None:
            stop_action = QAction("Stop background search", self.menu)
            stop_action.triggered.connect(on_stop)
            self.menu.addAction(stop_action)
        self.tray.setContextMenu(self.menu)
        self.tray.show()

    def notify(self, title, message):
        """Shows a desktop notification. Returns True if one could be sent."""
        if self.tray is not None and QSystemTrayIcon.supportsMessages():
            self.tray.showMessage(
                title, message, QSystemTrayIcon.Information, MESSAGE_DURATION_MS
            )
            return True
        if sys.platform.startswith("linux"):
            return _portal_notify(title, message) or _notify_send(title, message)
        return False

    def hide(self):
        if self.tray is not None:
            self.tray.hide()
