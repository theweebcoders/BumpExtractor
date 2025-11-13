"""
Smart naming form dialog for bump extraction.

Provides dynamic form fields based on bump type selection with real-time validation.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QLineEdit, QComboBox, QRadioButton,
    QGroupBox, QButtonGroup, QFrame
)
from PyQt6.QtCore import Qt
from typing import Optional, Dict
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from core.NamingValidator import NamingValidator, BumpType


class NamingFormDialog(QDialog):
    """Smart naming form with dynamic fields based on bump type."""

    def __init__(self, parent, channel_name: str, validator: NamingValidator):
        """
        Initialize naming form dialog.

        Args:
            parent: Parent window
            channel_name: Pre-filled channel name
            validator: Naming validator instance
        """
        super().__init__(parent)

        self.result = None
        self.channel_name = channel_name
        self.validator = validator

        self.setWindowTitle("Bump Naming")
        self.setFixedSize(600, 550)
        self.setModal(True)

        # Field references for dynamic show/hide
        self.dynamic_widgets = {}

        self._build_ui()
        self._on_bump_type_changed()  # Initialize field visibility

        # Center on parent
        if parent:
            parent_geo = parent.geometry()
            x = parent_geo.x() + (parent_geo.width() - self.width()) // 2
            y = parent_geo.y() + (parent_geo.height() - self.height()) // 2
            self.move(x, y)

    def _build_ui(self):
        """Build form UI."""
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("Bump Naming Configuration")
        title_font = title.font()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)
        layout.addSpacing(15)

        # Form layout
        form_layout = QGridLayout()
        form_layout.setColumnStretch(1, 1)
        row = 0

        # Bump Type Selection
        bump_type_label = QLabel("Bump Type:")
        bump_type_label_font = bump_type_label.font()
        bump_type_label_font.setBold(True)
        bump_type_label.setFont(bump_type_label_font)
        form_layout.addWidget(bump_type_label, row, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)
        row += 1

        # Radio buttons for bump type
        type_layout = QHBoxLayout()
        self.bump_type_group = QButtonGroup()

        self.generic_radio = QRadioButton("Generic (no shows)")
        self.single_radio = QRadioButton("Single Show")
        self.double_radio = QRadioButton("Two Shows")
        self.triple_radio = QRadioButton("Three Shows")

        self.single_radio.setChecked(True)  # Default

        # Use integer IDs for button group
        self.bump_type_group.addButton(self.generic_radio, 0)
        self.bump_type_group.addButton(self.single_radio, 1)
        self.bump_type_group.addButton(self.double_radio, 2)
        self.bump_type_group.addButton(self.triple_radio, 3)

        # Map IDs to BumpType enum
        self.bump_type_map = {
            0: BumpType.GENERIC,
            1: BumpType.SINGLE,
            2: BumpType.DOUBLE,
            3: BumpType.TRIPLE
        }

        type_layout.addWidget(self.generic_radio)
        type_layout.addWidget(self.single_radio)
        type_layout.addWidget(self.double_radio)
        type_layout.addWidget(self.triple_radio)
        type_layout.addStretch()

        form_layout.addLayout(type_layout, row, 0, 1, 2)
        row += 1

        # Connect radio button changes
        self.bump_type_group.buttonClicked.connect(self._on_bump_type_changed)

        # Separator
        separator1 = QFrame()
        separator1.setFrameShape(QFrame.Shape.HLine)
        separator1.setFrameShadow(QFrame.Shadow.Sunken)
        form_layout.addWidget(separator1, row, 0, 1, 2)
        row += 1

        # Channel Name (read-only)
        form_layout.addWidget(QLabel("Channel:"), row, 0)
        channel_entry = QLineEdit(self.channel_name)
        channel_entry.setReadOnly(True)
        form_layout.addWidget(channel_entry, row, 1)
        row += 1

        # Toonami Version
        form_layout.addWidget(QLabel("Version:"), row, 0)
        self.version_combo = QComboBox()
        self.version_combo.addItems(self.validator.get_version_options())
        self.version_combo.setCurrentText("2 0")
        self.version_combo.currentTextChanged.connect(self._update_preview)
        form_layout.addWidget(self.version_combo, row, 1)
        row += 1

        # Special Name (Generic bumps only)
        self.special_label = QLabel("Special Name:")
        form_layout.addWidget(self.special_label, row, 0)

        self.special_entry = QLineEdit()
        self.special_entry.textChanged.connect(self._update_preview)
        form_layout.addWidget(self.special_entry, row, 1)

        self.dynamic_widgets['special'] = [self.special_label, self.special_entry]
        row += 1

        # Show 1
        self.show1_label = QLabel("Show 1:")
        form_layout.addWidget(self.show1_label, row, 0)

        self.show1_entry = QLineEdit()
        self.show1_entry.textChanged.connect(self._update_preview)
        form_layout.addWidget(self.show1_entry, row, 1)

        self.dynamic_widgets['show1'] = [self.show1_label, self.show1_entry]
        row += 1

        # Placement (Single show only)
        self.placement_label = QLabel("Placement:")
        form_layout.addWidget(self.placement_label, row, 0)

        self.placement_combo = QComboBox()
        self.placement_combo.addItems(self.validator.get_placement_options())
        self.placement_combo.setCurrentText("generic")
        self.placement_combo.currentTextChanged.connect(self._update_preview)
        form_layout.addWidget(self.placement_combo, row, 1)

        self.dynamic_widgets['placement'] = [self.placement_label, self.placement_combo]
        row += 1

        # Transition (Double show only)
        self.transition_label = QLabel("Transition:")
        form_layout.addWidget(self.transition_label, row, 0)

        self.transition_combo = QComboBox()
        self.transition_combo.addItems(self.validator.get_transition_options())
        self.transition_combo.setCurrentText("Next From")
        self.transition_combo.currentTextChanged.connect(self._update_preview)
        form_layout.addWidget(self.transition_combo, row, 1)

        self.dynamic_widgets['transition'] = [self.transition_label, self.transition_combo]
        row += 1

        # Show 2 (Double/Triple)
        self.show2_label = QLabel("Show 2:")
        form_layout.addWidget(self.show2_label, row, 0)

        self.show2_entry = QLineEdit()
        self.show2_entry.textChanged.connect(self._update_preview)
        form_layout.addWidget(self.show2_entry, row, 1)

        self.dynamic_widgets['show2'] = [self.show2_label, self.show2_entry]
        row += 1

        # Show 3 (Triple only)
        self.show3_label = QLabel("Show 3:")
        form_layout.addWidget(self.show3_label, row, 0)

        self.show3_entry = QLineEdit()
        self.show3_entry.textChanged.connect(self._update_preview)
        form_layout.addWidget(self.show3_entry, row, 1)

        self.dynamic_widgets['show3'] = [self.show3_label, self.show3_entry]
        row += 1

        # AD Version (optional)
        form_layout.addWidget(QLabel("AD Version (optional):"), row, 0)

        self.ad_version_entry = QLineEdit()
        self.ad_version_entry.textChanged.connect(self._update_preview)
        form_layout.addWidget(self.ad_version_entry, row, 1)
        row += 1

        # Color (optional)
        form_layout.addWidget(QLabel("Color (optional):"), row, 0)

        self.color_combo = QComboBox()
        self.color_combo.addItem('')  # Empty option
        self.color_combo.addItems(self.validator.get_color_options())
        self.color_combo.currentTextChanged.connect(self._update_preview)
        form_layout.addWidget(self.color_combo, row, 1)
        row += 1

        layout.addLayout(form_layout)

        # Preview section
        preview_group = QGroupBox("Filename Preview")
        preview_layout = QVBoxLayout()

        self.preview_label = QLabel("")
        self.preview_label.setStyleSheet("font-family: monospace;")
        self.preview_label.setWordWrap(True)
        preview_layout.addWidget(self.preview_label)

        self.validation_label = QLabel("")
        self.validation_label.setStyleSheet("font-size: 9pt;")
        preview_layout.addWidget(self.validation_label)

        preview_group.setLayout(preview_layout)
        layout.addWidget(preview_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        save_btn = QPushButton("Extract")
        save_btn.setMinimumWidth(100)
        save_btn.clicked.connect(self._on_save)
        save_btn.setDefault(True)
        btn_layout.addWidget(save_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setMinimumWidth(100)
        cancel_btn.clicked.connect(self._on_cancel)
        btn_layout.addWidget(cancel_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def _get_bump_type(self) -> BumpType:
        """Get currently selected bump type."""
        button_id = self.bump_type_group.checkedId()
        return self.bump_type_map[button_id]

    def _on_bump_type_changed(self):
        """Handle bump type selection change - show/hide relevant fields."""
        bump_type = self._get_bump_type()

        # Hide all dynamic widgets first
        for widgets in self.dynamic_widgets.values():
            for widget in widgets:
                widget.hide()

        # Show relevant widgets based on type
        if bump_type == BumpType.GENERIC:
            for widget in self.dynamic_widgets['special']:
                widget.show()

        elif bump_type == BumpType.SINGLE:
            for widget in self.dynamic_widgets['show1']:
                widget.show()
            for widget in self.dynamic_widgets['placement']:
                widget.show()

        elif bump_type == BumpType.DOUBLE:
            for widget in self.dynamic_widgets['show1']:
                widget.show()
            for widget in self.dynamic_widgets['transition']:
                widget.show()
            for widget in self.dynamic_widgets['show2']:
                widget.show()

        elif bump_type == BumpType.TRIPLE:
            for widget in self.dynamic_widgets['show1']:
                widget.show()
            for widget in self.dynamic_widgets['show2']:
                widget.show()
            for widget in self.dynamic_widgets['show3']:
                widget.show()

        self._update_preview()

    def _update_preview(self):
        """Update filename preview with real-time validation."""
        bump_type = self._get_bump_type()

        # Sanitize show names
        show1 = self.validator.sanitize_show_name(self.show1_entry.text())
        show2 = self.validator.sanitize_show_name(self.show2_entry.text())
        show3 = self.validator.sanitize_show_name(self.show3_entry.text())
        special = self.validator.sanitize_show_name(self.special_entry.text())

        # Generate filename
        filename = self.validator.generate_filename(
            bump_type=bump_type,
            network=self.channel_name,
            version=self.version_combo.currentText(),
            show1=show1 if show1 else None,
            show2=show2 if show2 else None,
            show3=show3 if show3 else None,
            special_name=special if special else None,
            placement=self.placement_combo.currentText() if bump_type == BumpType.SINGLE else None,
            transition=self.transition_combo.currentText() if bump_type == BumpType.DOUBLE else None,
            ad_version=self.ad_version_entry.text() if self.ad_version_entry.text() else None,
            color=self.color_combo.currentText() if self.color_combo.currentText() else None
        )

        # Add extension
        filename_with_ext = f"{filename}.mp4"

        # Update preview
        self.preview_label.setText(filename_with_ext)

        # Validate
        is_valid, error = self.validator.validate_filename(filename, bump_type)

        if is_valid:
            self.validation_label.setText("✓ Valid filename")
            self.validation_label.setStyleSheet("color: green; font-size: 9pt;")
        else:
            self.validation_label.setText(f"✗ {error}")
            self.validation_label.setStyleSheet("color: red; font-size: 9pt;")

    def _on_save(self):
        """Handle save button."""
        bump_type = self._get_bump_type()

        # Generate final filename
        show1 = self.validator.sanitize_show_name(self.show1_entry.text())
        show2 = self.validator.sanitize_show_name(self.show2_entry.text())
        show3 = self.validator.sanitize_show_name(self.show3_entry.text())
        special = self.validator.sanitize_show_name(self.special_entry.text())

        filename = self.validator.generate_filename(
            bump_type=bump_type,
            network=self.channel_name,
            version=self.version_combo.currentText(),
            show1=show1 if show1 else None,
            show2=show2 if show2 else None,
            show3=show3 if show3 else None,
            special_name=special if special else None,
            placement=self.placement_combo.currentText() if bump_type == BumpType.SINGLE else None,
            transition=self.transition_combo.currentText() if bump_type == BumpType.DOUBLE else None,
            ad_version=self.ad_version_entry.text() if self.ad_version_entry.text() else None,
            color=self.color_combo.currentText() if self.color_combo.currentText() else None
        )

        # Validate
        is_valid, error = self.validator.validate_filename(filename, bump_type)

        if not is_valid:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "Validation Error", error)
            return

        # Return result
        self.result = {
            'filename': f"{filename}.mp4",
            'bump_type': bump_type.value
        }

        self.accept()

    def _on_cancel(self):
        """Handle cancel button."""
        self.result = None
        self.reject()

    def get_result(self) -> Optional[Dict]:
        """
        Get dialog result after exec().

        Returns:
            Naming data dictionary or None if cancelled
        """
        return self.result
