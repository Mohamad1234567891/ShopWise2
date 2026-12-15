"""
This file is part of ShopWise2, an open-source multi-region, multi-store
price-comparison and product-search engine.

Copyright (c) 2026 Muhammed Bekiroğlu and the ShopWise2 contributors.

Original ShopWise2 repository: https://github.com/Mohamad1234567891/ShopWise2

Muhammed Bekiroğlu (ShopWise2 team leader and top contributor) YouTube channel:
    https://www.youtube.com/@ALShajaraComputerScienceInstit

Licensed under the Mozilla Public License 2.0 with Additional Attribution
Terms — see the LICENSE file.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core import settings


class SettingsDialog(QDialog):
    """Settings panel: one field per value of src/core/settings.py. 'Save' stores the
    edits (the caller saves them in the database), 'Cancel' discards them and
    'Restore defaults' fills in the default values (still needs Save)."""

    def __init__(self, values=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ShopWise2 Settings")
        self.setModal(True)
        self.resize(560, 620)
        self.fields = {}

        self.setStyleSheet("""
            QDialog { background-color: #0f172a; }
            QLabel { color: #e2e8f0; font-size: 12px; background: transparent; }
            QLabel#SettingsTitle { font-size: 18px; font-weight: 800; color: #f8fafc; }
            QLabel#SettingDescription { color: #94a3b8; font-size: 10px; }
            QSpinBox, QDoubleSpinBox {
                background-color: #1e293b; color: #f8fafc; border: 1px solid #334155;
                border-radius: 6px; padding: 4px 6px; min-width: 120px;
            }
            QCheckBox { color: #e2e8f0; }
            QPushButton {
                background-color: #1e293b; color: #e2e8f0; border: 1px solid #334155;
                border-radius: 8px; padding: 7px 16px; font-weight: 600;
            }
            QPushButton:hover { border: 1px solid #38bdf8; }
            QPushButton#SaveButton { background-color: #0284c7; color: #ffffff; }
            QPushButton#SaveButton:hover { background-color: #38bdf8; color: #0f172a; }
            QScrollArea { border: none; background: transparent; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel("Settings")
        title.setObjectName("SettingsTitle")
        layout.addWidget(title)

        form_widget = QWidget()
        form_widget.setStyleSheet("background: transparent;")
        form = QFormLayout(form_widget)
        form.setLabelAlignment(Qt.AlignLeft)
        form.setVerticalSpacing(10)
        for info in settings.SETTINGS_INFO:
            field = self._make_field(info)
            self.fields[info["name"]] = field

            label = QLabel(info["label"])
            label.setToolTip(info["description"])
            field.setToolTip(info["description"])
            description = QLabel(info["description"])
            description.setObjectName("SettingDescription")
            description.setWordWrap(True)

            column = QVBoxLayout()
            column.setSpacing(2)
            column.addWidget(field)
            column.addWidget(description)
            form.addRow(label, column)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(form_widget)
        layout.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        self.defaults_button = QPushButton("Restore defaults")
        self.cancel_button = QPushButton("Cancel")
        self.save_button = QPushButton("Save")
        self.save_button.setObjectName("SaveButton")
        self.save_button.setDefault(True)
        buttons.addWidget(self.defaults_button)
        buttons.addStretch()
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons)

        self.defaults_button.clicked.connect(lambda: self.set_values(settings.DEFAULTS))
        self.cancel_button.clicked.connect(self.reject)
        self.save_button.clicked.connect(self._on_save)

        self.set_values(values if values is not None else settings.current_values())

    @staticmethod
    def _make_field(info):
        kind = info["kind"]
        if kind == "bool":
            return QCheckBox()
        if kind == "float":
            field = QDoubleSpinBox()
            field.setDecimals(2)
            field.setSingleStep(0.05)
            field.setRange(info["min"], info["max"])
            return field
        field = QSpinBox()
        if kind == "optional_int":
            # The value just below the minimum stands for None (no limit).
            field.setRange(info["min"] - 1, info["max"])
            field.setSpecialValueText("No limit")
        else:
            field.setRange(info["min"], info["max"])
        return field

    def set_values(self, values):
        for name, value in values.items():
            field = self.fields.get(name)
            info = settings.SETTINGS_BY_NAME.get(name)
            if field is None:
                continue
            if info["kind"] == "bool":
                field.setChecked(bool(value))
            elif info["kind"] == "optional_int" and value is None:
                field.setValue(field.minimum())
            else:
                field.setValue(value)

    def values(self):
        result = {}
        for name, field in self.fields.items():
            info = settings.SETTINGS_BY_NAME[name]
            if info["kind"] == "bool":
                result[name] = field.isChecked()
            elif info["kind"] == "optional_int" and field.value() == field.minimum():
                result[name] = None
            else:
                result[name] = field.value()
        return result

    def _on_save(self):
        try:
            for name, value in self.values().items():
                settings.validate(name, value)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid setting", str(exc))
            return
        self.accept()
