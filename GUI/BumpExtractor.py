"""
Main GUI for Bump Extractor application.

Provides:
- Initial setup dialog for channel/output configuration
- Video player with timeline scrubber
- Mark start/end controls
- Smart naming form for bump extraction
- Extraction history tracking
"""

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLabel, QSlider, QTableWidget, QTableWidgetItem,
    QGroupBox, QLineEdit, QFileDialog, QMessageBox, QDialog,
    QMenu, QMenuBar, QStatusBar, QComboBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtGui import QAction
import threading
import os
from pathlib import Path
from typing import Optional, Dict
import sys
import vlc
import time

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from core.Database import Database
from core.VideoProcessor import VideoProcessor
from core.NamingValidator import NamingValidator, BumpType


class ExtractionWorker(QObject):
    """Worker for background extraction with signals."""
    finished = pyqtSignal(dict)  # Emits naming_data on success
    error = pyqtSignal(str)  # Emits error message on failure

    def __init__(self, video_processor, db, video_path, start_time, end_time,
                 output_path, session_id, naming_data):
        super().__init__()
        self.video_processor = video_processor
        self.db = db
        self.video_path = video_path
        self.start_time = start_time
        self.end_time = end_time
        self.output_path = output_path
        self.session_id = session_id
        self.naming_data = naming_data

    def run(self):
        """Run extraction in background thread."""
        try:
            print(f"Starting extraction: {self.start_time}s to {self.end_time}s")
            print(f"Output path: {self.output_path}")

            success = self.video_processor.extract_bump(
                self.video_path,
                self.start_time,
                self.end_time,
                self.output_path,
                copy_codec=True
            )

            print(f"Extraction finished, success={success}")

            if success:
                # Record in database
                self.db.add_extraction(
                    self.session_id,
                    self.start_time,
                    self.end_time,
                    self.naming_data['filename'],
                    self.output_path,
                    self.naming_data['bump_type']
                )

                print("Emitting finished signal")
                self.finished.emit(self.naming_data)
            else:
                print("Extraction returned False")
                self.error.emit("Extraction failed")

        except Exception as e:
            print(f"Extraction error: {e}")
            import traceback
            traceback.print_exc()
            self.error.emit(str(e))


class SetupDialog(QDialog):
    """Initial setup dialog for channel and output folder configuration."""

    def __init__(self, parent=None):
        """Initialize setup dialog."""
        super().__init__(parent)
        self.result = None

        self.setWindowTitle("Bump Extractor - Setup")
        self.setFixedSize(500, 250)
        self.setModal(True)

        self._build_ui()
        self._load_previous_config()

        # Center on parent
        if parent:
            parent_geo = parent.geometry()
            x = parent_geo.x() + (parent_geo.width() - self.width()) // 2
            y = parent_geo.y() + (parent_geo.height() - self.height()) // 2
            self.move(x, y)

    def _build_ui(self):
        """Build dialog UI."""
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("Bump Extractor Configuration")
        title_font = title.font()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)
        layout.addSpacing(20)

        # Channel name
        channel_layout = QHBoxLayout()
        channel_layout.addWidget(QLabel("Channel Name:"))
        self.channel_entry = QLineEdit()
        self.channel_entry.setMinimumWidth(300)
        channel_layout.addWidget(self.channel_entry)
        channel_layout.addStretch()
        layout.addLayout(channel_layout)

        # Output folder
        output_layout = QHBoxLayout()
        output_layout.addWidget(QLabel("Output Folder:"))
        self.output_entry = QLineEdit()
        self.output_entry.setMinimumWidth(300)
        output_layout.addWidget(self.output_entry)

        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_output)
        output_layout.addWidget(browse_btn)
        output_layout.addStretch()
        layout.addLayout(output_layout)

        # Info label
        info = QLabel("A subfolder will be created for the channel name")
        info.setStyleSheet("color: gray; font-size: 9pt;")
        layout.addWidget(info)
        layout.addSpacing(20)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        ok_btn = QPushButton("OK")
        ok_btn.setMinimumWidth(100)
        ok_btn.clicked.connect(self._on_ok)
        ok_btn.setDefault(True)
        btn_layout.addWidget(ok_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setMinimumWidth(100)
        cancel_btn.clicked.connect(self._on_cancel)
        btn_layout.addWidget(cancel_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def _load_previous_config(self):
        """Load previous configuration if exists."""
        db = Database()
        channel = db.get_config('channel_name')
        output = db.get_config('output_folder')

        if channel:
            self.channel_entry.setText(channel)
        if output:
            self.output_entry.setText(output)

    def _browse_output(self):
        """Browse for output folder."""
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Output Folder",
            self.output_entry.text() or os.path.expanduser("~")
        )

        if folder:
            self.output_entry.setText(folder)

    def _on_ok(self):
        """Handle OK button."""
        channel = self.channel_entry.text().strip()
        output = self.output_entry.text().strip()

        # Validation
        if not channel:
            QMessageBox.critical(self, "Validation Error", "Please enter a channel name")
            return

        if not output:
            QMessageBox.critical(self, "Validation Error", "Please select an output folder")
            return

        if not os.path.exists(output):
            QMessageBox.critical(self, "Validation Error", "Output folder does not exist")
            return

        if not os.path.isdir(output):
            QMessageBox.critical(self, "Validation Error", "Output path is not a folder")
            return

        # Create channel subfolder
        channel_folder = os.path.join(output, channel)
        try:
            os.makedirs(channel_folder, exist_ok=True)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to create channel folder: {str(e)}")
            return

        # Save configuration
        db = Database()
        db.save_config('channel_name', channel)
        db.save_config('output_folder', output)

        self.result = {
            'channel_name': channel,
            'output_folder': output,
            'channel_folder': channel_folder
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
            Configuration dictionary or None if cancelled
        """
        return self.result


class BumpExtractorGUI(QMainWindow):
    """Main bump extractor GUI application."""

    def __init__(self):
        """Initialize main GUI."""
        super().__init__()

        self.setWindowTitle("Bump Extractor")
        self.setGeometry(100, 100, 1200, 800)

        # Initialize components
        self.db = Database()
        self.video_processor = VideoProcessor()
        self.naming_validator = NamingValidator()

        # State variables
        self.config = None
        self.current_video_path = None
        self.current_session_id = None
        self.video_info = None
        self.current_frame = None
        self.mark_start_time = None
        self.mark_end_time = None
        self.extractions = []

        # VLC player variables
        # Use platform-appropriate VLC options
        if sys.platform == 'darwin':
            # macOS-specific options
            self.vlc_instance = vlc.Instance('--quiet', '--no-video-title-show')
        elif sys.platform.startswith('linux'):
            self.vlc_instance = vlc.Instance('--no-xlib', '--quiet')
        else:
            # Windows
            self.vlc_instance = vlc.Instance('--quiet')

        self.vlc_player = self.vlc_instance.media_player_new()
        self.is_playing = False

        # Timeline update timer
        self.timeline_timer = QTimer()
        self.timeline_timer.timeout.connect(self._update_timeline_from_player)
        self.timeline_timer.setInterval(100)  # Update every 100ms

        # Show setup dialog
        if not self._run_setup():
            # User cancelled setup, close window
            QTimer.singleShot(0, self.close)
            return

        # Build UI
        self._build_ui()

        # Check FFmpeg
        self._check_ffmpeg()

        # Start timeline updater
        self.timeline_timer.start()

    def _run_setup(self) -> bool:
        """Run setup dialog."""
        setup = SetupDialog(self)
        result = setup.exec()

        if result == QDialog.DialogCode.Accepted:
            self.config = setup.get_result()
            return self.config is not None

        return False

    def _check_ffmpeg(self):
        """Check if FFmpeg is available."""
        try:
            # Test if FFmpeg is available
            self.video_processor.get_video_info
        except RuntimeError as e:
            QMessageBox.critical(self, "FFmpeg Not Found", str(e))
            self.close()

    def _build_ui(self):
        """Build main application UI."""
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(5, 5, 5, 5)
        central_widget.setLayout(main_layout)

        # Menu bar
        self._build_menu()

        # Video player section
        video_group = QGroupBox("Video Player")
        video_layout = QVBoxLayout()
        video_group.setLayout(video_layout)
        self._build_video_player(video_layout)
        main_layout.addWidget(video_group, stretch=1)

        # Timeline section
        timeline_group = QGroupBox("Timeline")
        timeline_layout = QVBoxLayout()
        timeline_group.setLayout(timeline_layout)
        self._build_timeline(timeline_layout)
        main_layout.addWidget(timeline_group)

        # Extraction list section
        list_group = QGroupBox("Extracted Bumps")
        list_layout = QVBoxLayout()
        list_group.setLayout(list_layout)
        self._build_extraction_list(list_layout)
        main_layout.addWidget(list_group, stretch=1)

        # Status bar
        self._build_status_bar()

    def _build_menu(self):
        """Build menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("File")

        open_action = QAction("Open Video...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self._open_video)
        file_menu.addAction(open_action)

        close_action = QAction("Close Video", self)
        close_action.triggered.connect(self._close_video)
        file_menu.addAction(close_action)

        file_menu.addSeparator()

        export_action = QAction("Export Session...", self)
        export_action.triggered.connect(self._export_session)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Edit menu
        edit_menu = menubar.addMenu("Edit")

        prefs_action = QAction("Preferences...", self)
        prefs_action.triggered.connect(self._show_preferences)
        edit_menu.addAction(prefs_action)

        # Help menu
        help_menu = menubar.addMenu("Help")

        about_action = QAction("About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _build_video_player(self, parent_layout):
        """Build video player display."""
        # Video display widget for VLC
        self.video_widget = QWidget()
        self.video_widget.setStyleSheet("background-color: black;")
        self.video_widget.setMinimumHeight(400)

        # Placeholder label
        placeholder_layout = QVBoxLayout()
        self.placeholder_label = QLabel("No video loaded\n\nFile → Open Video to begin")
        self.placeholder_label.setStyleSheet("color: white; font-size: 14pt;")
        self.placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder_layout.addWidget(self.placeholder_label)
        self.video_widget.setLayout(placeholder_layout)

        parent_layout.addWidget(self.video_widget)

        # Playback controls
        playback_layout = QHBoxLayout()
        playback_layout.addStretch()

        # Play/Pause button
        self.play_btn = QPushButton("▶ Play")
        self.play_btn.setMinimumWidth(100)
        self.play_btn.setEnabled(False)
        self.play_btn.clicked.connect(self._toggle_playback)
        playback_layout.addWidget(self.play_btn)

        # Skip buttons
        self.skip_buttons = []

        for label, seconds in [("+1s", 1), ("+5s", 5), ("+10s", 10), ("-1s", -1), ("-5s", -5)]:
            btn = QPushButton(label)
            btn.setEnabled(False)
            btn.clicked.connect(lambda checked, s=seconds: self._skip_time(s))
            playback_layout.addWidget(btn)
            self.skip_buttons.append(btn)

        # Playback speed control
        playback_layout.addWidget(QLabel("Speed:"))
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["0.25x", "0.5x", "0.75x", "1.0x", "1.25x", "1.5x", "2.0x"])
        self.speed_combo.setCurrentText("1.0x")
        self.speed_combo.setEnabled(False)
        self.speed_combo.currentTextChanged.connect(self._on_speed_changed)
        playback_layout.addWidget(self.speed_combo)

        playback_layout.addStretch()
        parent_layout.addLayout(playback_layout)

    def _build_timeline(self, parent_layout):
        """Build timeline scrubber and controls."""
        # Time display
        self.time_label = QLabel("00:00:00.000 / 00:00:00.000")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        parent_layout.addWidget(self.time_label)

        # Timeline slider
        self.timeline = QSlider(Qt.Orientation.Horizontal)
        self.timeline.setMinimum(0)
        self.timeline.setMaximum(100)
        self.timeline.setEnabled(False)
        self.timeline.valueChanged.connect(self._on_timeline_change)
        parent_layout.addWidget(self.timeline)

        # Control buttons
        control_layout = QHBoxLayout()
        control_layout.addStretch()

        self.mark_start_btn = QPushButton("Mark Start")
        self.mark_start_btn.setEnabled(False)
        self.mark_start_btn.clicked.connect(self._mark_start)
        control_layout.addWidget(self.mark_start_btn)

        self.mark_end_btn = QPushButton("Mark End")
        self.mark_end_btn.setEnabled(False)
        self.mark_end_btn.clicked.connect(self._mark_end)
        control_layout.addWidget(self.mark_end_btn)

        self.extract_btn = QPushButton("Extract Bump")
        self.extract_btn.setEnabled(False)
        self.extract_btn.clicked.connect(self._show_naming_form)
        control_layout.addWidget(self.extract_btn)

        self.clear_btn = QPushButton("Clear Markers")
        self.clear_btn.setEnabled(False)
        self.clear_btn.clicked.connect(self._clear_markers)
        control_layout.addWidget(self.clear_btn)

        control_layout.addStretch()
        parent_layout.addLayout(control_layout)

        # Marker indicators
        marker_layout = QGridLayout()

        marker_layout.addWidget(QLabel("Start:"), 0, 0)
        self.start_marker_label = QLabel("--:--:--.---")
        self.start_marker_label.setStyleSheet("color: green;")
        marker_layout.addWidget(self.start_marker_label, 0, 1)

        marker_layout.addWidget(QLabel("End:"), 0, 2)
        self.end_marker_label = QLabel("--:--:--.---")
        self.end_marker_label.setStyleSheet("color: red;")
        marker_layout.addWidget(self.end_marker_label, 0, 3)

        marker_layout.addWidget(QLabel("Duration:"), 0, 4)
        self.duration_label = QLabel("--:--:--.---")
        marker_layout.addWidget(self.duration_label, 0, 5)

        marker_layout.setColumnStretch(6, 1)
        parent_layout.addLayout(marker_layout)

    def _build_extraction_list(self, parent_layout):
        """Build extraction history list."""
        self.extraction_table = QTableWidget()
        self.extraction_table.setColumnCount(5)
        self.extraction_table.setHorizontalHeaderLabels(['Filename', 'Start Time', 'End Time', 'Duration', 'Bump Type'])

        # Column widths
        self.extraction_table.setColumnWidth(0, 400)
        self.extraction_table.setColumnWidth(1, 120)
        self.extraction_table.setColumnWidth(2, 120)
        self.extraction_table.setColumnWidth(3, 100)
        self.extraction_table.setColumnWidth(4, 100)

        self.extraction_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.extraction_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

        parent_layout.addWidget(self.extraction_table)

    def _build_status_bar(self):
        """Build status bar."""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.status_label = QLabel("Ready")
        self.status_bar.addWidget(self.status_label, stretch=1)

        channel_label = QLabel(f"Channel: {self.config['channel_name']}")
        self.status_bar.addPermanentWidget(channel_label)

    # Video loading and playback

    def _open_video(self):
        """Open video file dialog."""
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Open Video File",
            "",
            "Video files (*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.m4v *.webm);;All files (*.*)"
        )

        if filename:
            self._load_video(filename)

    def _load_video(self, video_path: str):
        """Load video file."""
        self.status_label.setText("Loading video...")

        try:
            # Validate video
            is_valid, error = self.video_processor.validate_video_file(video_path)

            if not is_valid:
                QMessageBox.critical(self, "Invalid Video", error)
                self.status_label.setText("Ready")
                return

            # Get video info
            self.video_info = self.video_processor.get_video_info(video_path)
            self.current_video_path = video_path

            # Create session
            self.current_session_id = self.db.create_session(
                video_path,
                self.config['channel_name'],
                self.config['output_folder']
            )

            # Update UI
            self.timeline.setMaximum(int(self.video_info['duration']))
            self.timeline.setEnabled(True)
            self.timeline.setValue(0)

            self.mark_start_btn.setEnabled(True)
            self.mark_end_btn.setEnabled(True)
            self.clear_btn.setEnabled(True)
            self.play_btn.setEnabled(True)
            self.speed_combo.setEnabled(True)
            for btn in self.skip_buttons:
                btn.setEnabled(True)

            # Set up VLC player (this will clear the placeholder)
            self._setup_vlc_player(video_path)

            # Clear previous extractions
            self.extraction_table.setRowCount(0)

            self.status_label.setText(f"Loaded: {os.path.basename(video_path)}")

        except Exception as e:
            QMessageBox.critical(self, "Error Loading Video", str(e))
            self.status_label.setText("Ready")

    def _setup_vlc_player(self, video_path: str):
        """Set up VLC player with video file."""
        # Stop any existing playback
        if self.vlc_player.is_playing():
            self.vlc_player.stop()

        # Just hide the placeholder - VLC will draw over the widget
        if hasattr(self, 'placeholder_label'):
            self.placeholder_label.hide()

        # Ensure the widget is visible and has a native window
        self.video_widget.show()
        self.video_widget.repaint()

        # Load media
        media = self.vlc_instance.media_new(video_path)
        self.vlc_player.set_media(media)

        # Embed VLC player in widget - ensure widget has valid window ID
        try:
            if sys.platform.startswith('linux'):
                self.vlc_player.set_xwindow(int(self.video_widget.winId()))
            elif sys.platform == 'win32':
                self.vlc_player.set_hwnd(int(self.video_widget.winId()))
            elif sys.platform == 'darwin':
                # On macOS, we need to ensure the widget is realized first
                self.video_widget.winId()  # Force native window creation
                self.vlc_player.set_nsobject(int(self.video_widget.winId()))
        except Exception as e:
            print(f"Warning: Failed to embed VLC player: {e}")

        # Set volume before playing
        self.vlc_player.audio_set_volume(100)

        # Start playback briefly then pause to load first frame
        self.vlc_player.play()

        # Wait for VLC to initialize
        timeout = 0
        while timeout < 20 and self.vlc_player.get_state() not in [vlc.State.Playing, vlc.State.Ended]:
            time.sleep(0.05)
            timeout += 1

        # Pause immediately
        self.vlc_player.pause()

        self.is_playing = False
        self.play_btn.setText("▶ Play")

    def _toggle_playback(self):
        """Toggle play/pause."""
        if self.is_playing:
            self.vlc_player.pause()
            self.is_playing = False
            self.play_btn.setText("▶ Play")
        else:
            self.vlc_player.play()
            self.is_playing = True
            self.play_btn.setText("⏸ Pause")

    def _skip_time(self, seconds: float):
        """Skip forward or backward by specified seconds."""
        if not self.current_video_path:
            return

        current_time = self.vlc_player.get_time() / 1000.0  # VLC uses milliseconds
        new_time = max(0, min(current_time + seconds, self.video_info['duration']))

        self.vlc_player.set_time(int(new_time * 1000))

        # Update timeline without triggering valueChanged
        self.timeline.blockSignals(True)
        self.timeline.setValue(int(new_time))
        self.timeline.blockSignals(False)

    def _on_speed_changed(self, speed_text: str):
        """Handle playback speed change."""
        if not self.current_video_path:
            return

        # Parse speed text (e.g., "1.5x" -> 1.5)
        try:
            speed = float(speed_text.rstrip('x'))
            self.vlc_player.set_rate(speed)
        except ValueError:
            print(f"Invalid speed value: {speed_text}")

    def _update_timeline_from_player(self):
        """Update timeline position from VLC player."""
        if self.vlc_player and self.current_video_path:
            if self.vlc_player.is_playing():
                current_time = self.vlc_player.get_time() / 1000.0  # Convert ms to seconds

                # Update timeline - block signals to prevent feedback loop
                self.timeline.blockSignals(True)
                self.timeline.setValue(int(current_time))
                self.timeline.blockSignals(False)

                # Update time display
                if self.video_info:
                    current_time_str = self.video_processor.format_time(current_time)
                    total_time_str = self.video_processor.format_time(self.video_info['duration'])
                    self.time_label.setText(f"{current_time_str} / {total_time_str}")

    def _on_timeline_change(self, value):
        """Handle timeline scrubber change."""
        time_seconds = float(value)

        if self.vlc_player and self.current_video_path:
            # Seek to position
            self.vlc_player.set_time(int(time_seconds * 1000))

            # Update time display
            if self.video_info:
                current_time_str = self.video_processor.format_time(time_seconds)
                total_time_str = self.video_processor.format_time(self.video_info['duration'])
                self.time_label.setText(f"{current_time_str} / {total_time_str}")

    def _close_video(self):
        """Close current video."""
        # Stop VLC player
        if self.vlc_player.is_playing():
            self.vlc_player.stop()

        self.is_playing = False
        self.play_btn.setText("▶ Play")

        if self.current_session_id:
            self.db.close_session(self.current_session_id)

        self.current_video_path = None
        self.current_session_id = None
        self.video_info = None
        self.current_frame = None

        self._clear_markers()

        self.timeline.setEnabled(False)
        self.mark_start_btn.setEnabled(False)
        self.mark_end_btn.setEnabled(False)
        self.extract_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        self.play_btn.setEnabled(False)
        self.speed_combo.setEnabled(False)
        self.speed_combo.setCurrentText("1.0x")  # Reset to normal speed
        for btn in self.skip_buttons:
            btn.setEnabled(False)

        # Restore placeholder
        if hasattr(self, 'placeholder_label'):
            self.placeholder_label.show()

        self.status_label.setText("Ready")

    # Marker controls

    def _mark_start(self):
        """Mark start point."""
        self.mark_start_time = float(self.timeline.value())
        self.start_marker_label.setText(
            self.video_processor.format_time(self.mark_start_time)
        )
        self._update_duration()
        self._update_extract_button()

    def _mark_end(self):
        """Mark end point."""
        self.mark_end_time = float(self.timeline.value())
        self.end_marker_label.setText(
            self.video_processor.format_time(self.mark_end_time)
        )
        self._update_duration()
        self._update_extract_button()

    def _clear_markers(self):
        """Clear start/end markers."""
        self.mark_start_time = None
        self.mark_end_time = None

        self.start_marker_label.setText("--:--:--.---")
        self.end_marker_label.setText("--:--:--.---")
        self.duration_label.setText("--:--:--.---")

        self._update_extract_button()

    def _update_duration(self):
        """Update duration display."""
        if self.mark_start_time is not None and self.mark_end_time is not None:
            duration = self.mark_end_time - self.mark_start_time
            if duration > 0:
                self.duration_label.setText(
                    self.video_processor.format_time(duration)
                )
            else:
                self.duration_label.setText("Invalid (end < start)")
        else:
            self.duration_label.setText("--:--:--.---")

    def _update_extract_button(self):
        """Enable/disable extract button based on markers."""
        if (self.mark_start_time is not None and
            self.mark_end_time is not None and
            self.mark_end_time > self.mark_start_time):
            self.extract_btn.setEnabled(True)
        else:
            self.extract_btn.setEnabled(False)

    # Naming form

    def _show_naming_form(self):
        """Show naming form dialog."""
        from .NamingForm import NamingFormDialog

        dialog = NamingFormDialog(
            self,
            self.config['channel_name'],
            self.naming_validator
        )

        result = dialog.exec()

        if result == QDialog.DialogCode.Accepted:
            naming_data = dialog.get_result()
            if naming_data:
                self._extract_bump(naming_data)

    def _extract_bump(self, naming_data: Dict):
        """Extract bump with given naming."""
        if not self.current_video_path or self.mark_start_time is None or self.mark_end_time is None:
            return

        # Build output path
        output_path = os.path.join(
            self.config['channel_folder'],
            naming_data['filename']
        )

        # Check if file already exists
        if os.path.exists(output_path):
            response = QMessageBox.question(
                self,
                "File Exists",
                f"File already exists:\n{naming_data['filename']}\n\nOverwrite?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if response == QMessageBox.StandardButton.No:
                return

        # Extract in background thread using Qt threading
        self.status_label.setText("Extracting bump...")

        # Create worker and thread
        from PyQt6.QtCore import QThread
        self.extraction_thread = QThread()
        self.extraction_worker = ExtractionWorker(
            self.video_processor,
            self.db,
            self.current_video_path,
            self.mark_start_time,
            self.mark_end_time,
            output_path,
            self.current_session_id,
            naming_data
        )

        # Move worker to thread
        self.extraction_worker.moveToThread(self.extraction_thread)

        # Connect signals
        self.extraction_worker.finished.connect(self._on_extraction_success)
        self.extraction_worker.error.connect(self._on_extraction_error)
        self.extraction_thread.started.connect(self.extraction_worker.run)

        # Clean up thread when done
        self.extraction_worker.finished.connect(self.extraction_thread.quit)
        self.extraction_worker.error.connect(self.extraction_thread.quit)
        self.extraction_thread.finished.connect(self.extraction_thread.deleteLater)

        # Start the thread
        self.extraction_thread.start()

    def _on_extraction_success(self, naming_data: Dict):
        """Handle successful extraction."""
        # Add to extraction table
        row_position = self.extraction_table.rowCount()
        self.extraction_table.insertRow(row_position)

        self.extraction_table.setItem(row_position, 0, QTableWidgetItem(naming_data['filename']))
        self.extraction_table.setItem(row_position, 1, QTableWidgetItem(
            self.video_processor.format_time(self.mark_start_time)
        ))
        self.extraction_table.setItem(row_position, 2, QTableWidgetItem(
            self.video_processor.format_time(self.mark_end_time)
        ))
        self.extraction_table.setItem(row_position, 3, QTableWidgetItem(
            self.video_processor.format_time(self.mark_end_time - self.mark_start_time)
        ))
        self.extraction_table.setItem(row_position, 4, QTableWidgetItem(naming_data['bump_type']))

        # Clear markers
        self._clear_markers()

        # Update status
        count = self.db.get_extraction_count(self.current_session_id)
        self.status_label.setText(f"Extraction complete! Total: {count} bumps")

        QMessageBox.information(
            self,
            "Success",
            f"Bump extracted successfully:\n{naming_data['filename']}"
        )

    def _on_extraction_error(self, error_message: str):
        """Handle extraction error."""
        self.status_label.setText("Extraction failed")

        QMessageBox.critical(
            self,
            "Extraction Error",
            f"Failed to extract bump:\n{error_message}"
        )

    # Menu handlers

    def _show_preferences(self):
        """Show preferences dialog."""
        setup = SetupDialog(self)
        result = setup.exec()

        if result == QDialog.DialogCode.Accepted:
            new_config = setup.get_result()
            if new_config:
                self.config = new_config
                self.status_label.setText("Configuration updated")

    def _export_session(self):
        """Export session to CSV."""
        if not self.current_session_id:
            QMessageBox.information(self, "No Session", "No active session to export")
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Session",
            "",
            "CSV files (*.csv);;All files (*.*)"
        )

        if filename:
            try:
                self.db.export_session_csv(self.current_session_id, filename)
                QMessageBox.information(self, "Success", "Session exported successfully")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to export: {str(e)}")

    def _show_about(self):
        """Show about dialog."""
        QMessageBox.information(
            self,
            "About Bump Extractor",
            "Bump Extractor v1.0\n\n"
            "A tool for extracting bumps from video files\n"
            "with intelligent naming assistance."
        )

    def keyPressEvent(self, event):
        """Handle keyboard shortcuts."""
        # Space bar for play/pause
        if event.key() == Qt.Key.Key_Space and self.current_video_path:
            self._toggle_playback()
        else:
            super().keyPressEvent(event)
