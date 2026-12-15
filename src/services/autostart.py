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

Registers the background service to start when the user logs in, so continuous
searches keep running after a restart even if the app is never opened:
    Linux   -> ~/.config/autostart/shopwise2-background.desktop (XDG autostart file)
    macOS   -> ~/Library/LaunchAgents/com.shopwise2.background.plist (launchd file)
    Windows -> a value in HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\
               CurrentVersion\\Run (the per-user "run at login" registry key)
The entry is enabled while at least one continuous search exists and removed when the
last one is deleted (or when the service finds none left).
"""

import os
import plistlib
import subprocess
import sys
from pathlib import Path

from src.services import launcher

_WINDOWS_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _entry_name():
    """The login entry's name. The tests set SHOPWISE2_AUTOSTART_NAME so they never
    touch the real entry of the person running them."""
    return os.environ.get("SHOPWISE2_AUTOSTART_NAME") or "shopwise2-background"


def _mac_label():
    return "com." + _entry_name().replace("-", ".")


def _windows_value():
    return _entry_name()


def _file_path():
    if sys.platform == "darwin":
        return Path.home() / "Library" / "LaunchAgents" / f"{_mac_label()}.plist"
    config = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config) / "autostart" / f"{_entry_name()}.desktop"


def _desktop_quote(value):
    """Quotes an argument for the Exec line of a .desktop file."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    escaped = escaped.replace("`", "\\`").replace("$", "\\$")
    return f'"{escaped}"'


def _file_content():
    command = launcher.service_command()
    if sys.platform == "darwin":
        return plistlib.dumps(
            {
                "Label": _mac_label(),
                "ProgramArguments": command,
                "WorkingDirectory": str(launcher.PROJECT_ROOT),
                "RunAtLoad": True,
            }
        ).decode()
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=ShopWise2 Background Search\n"
        "Comment=Keeps running ShopWise2 continuous searches\n"
        f"Path={launcher.PROJECT_ROOT}\n"
        f"Exec={' '.join(_desktop_quote(part) for part in command)}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


def _windows_command():
    return subprocess.list2cmdline(launcher.service_command())


def enable():
    try:
        if sys.platform.startswith("win"):
            import winreg

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _WINDOWS_RUN_KEY) as key:
                winreg.SetValueEx(
                    key, _windows_value(), 0, winreg.REG_SZ, _windows_command()
                )
            return
        path = _file_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        content = _file_content()
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
    except OSError as exc:
        print(f"[!] Could not register the background service at login: {exc!r}")


def disable():
    try:
        if sys.platform.startswith("win"):
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, _WINDOWS_RUN_KEY, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, _windows_value())
            return
        _file_path().unlink(missing_ok=True)
    except FileNotFoundError:
        pass  # nothing registered
    except OSError as exc:
        print(f"[!] Could not remove the background service login entry: {exc!r}")


def is_enabled():
    if sys.platform.startswith("win"):
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _WINDOWS_RUN_KEY) as key:
                value, _kind = winreg.QueryValueEx(key, _windows_value())
        except OSError:
            return False
        return value == _windows_command()
    return _file_path().exists()
