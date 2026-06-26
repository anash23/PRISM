"""
UI Control widgets for spectrum analyzer.
Provides controls for acquisition mode, FFT settings, frequency range, and recording.
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QComboBox,
    QPushButton, QSpinBox, QDoubleSpinBox, QSlider, QCheckBox,
    QLineEdit, QFormLayout, QTabWidget, QStatusBar
)
from PyQt6.QtGui import QFont
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AcquisitionControl(QGroupBox):
    """Control for data acquisition mode and parameters."""
    
    # Signals
    mode_changed = pyqtSignal(str)
    start_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    
    def __init__(self, parent=None):
        """Initialize acquisition control."""
        super().__init__("Acquisition Control", parent=parent)
        
        layout = QVBoxLayout()
        
        # Mode selection
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Mode:"))
        
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Batch", "Streaming"])
        self.mode_combo.setCurrentText("Streaming")
        self.mode_combo.currentTextChanged.connect(self._on_mode_changed)
        mode_layout.addWidget(self.mode_combo)
        layout.addLayout(mode_layout)
        
        # Start/Stop buttons
        button_layout = QHBoxLayout()
        
        self.start_button = QPushButton("▶ Start")
        self.start_button.setMinimumHeight(40)
        self.start_button.clicked.connect(self.start_clicked.emit)
        self.start_button.setStyleSheet("background-color: green; color: white; font-weight: bold;")
        button_layout.addWidget(self.start_button)
        
        self.stop_button = QPushButton("⏹ Stop")
        self.stop_button.setMinimumHeight(40)
        self.stop_button.clicked.connect(self.stop_clicked.emit)
        self.stop_button.setEnabled(False)
        self.stop_button.setStyleSheet("background-color: red; color: white; font-weight: bold;")
        button_layout.addWidget(self.stop_button)
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def _on_mode_changed(self, mode: str) -> None:
        """Handle mode change."""
        self.mode_changed.emit(mode)
        logger.info(f"Acquisition mode changed to: {mode}")
    
    def set_running(self, is_running: bool) -> None:
        """Update button states based on acquisition status."""
        self.start_button.setEnabled(not is_running)
        self.stop_button.setEnabled(is_running)
        
        if is_running:
            self.start_button.setStyleSheet("background-color: gray; color: white;")
            self.stop_button.setStyleSheet("background-color: red; color: white; font-weight: bold;")
        else:
            self.start_button.setStyleSheet("background-color: green; color: white; font-weight: bold;")
            self.stop_button.setStyleSheet("background-color: gray; color: white;")


class FFTSettings(QGroupBox):
    """FFT configuration controls."""
    
    # Signals
    window_changed = pyqtSignal(str)
    fft_size_changed = pyqtSignal(int)
    overlap_changed = pyqtSignal(float)
    fft_mode_changed = pyqtSignal(str)
    
    def __init__(self, parent=None):
        """Initialize FFT settings."""
        super().__init__("FFT Settings", parent=parent)
        
        layout = QFormLayout()
        
        # Window type
        self.window_combo = QComboBox()
        self.window_combo.addItems(["hann", "hamming", "blackman", "rectangular", "tukey"])
        self.window_combo.setCurrentText("hann")
        self.window_combo.currentTextChanged.connect(self.window_changed.emit)
        layout.addRow("Window:", self.window_combo)
        
        # FFT size
        self.fft_size_spin = QSpinBox()
        self.fft_size_spin.setMinimum(256)
        self.fft_size_spin.setMaximum(65536)
        self.fft_size_spin.setValue(4096)
        self.fft_size_spin.setSingleStep(256)
        self.fft_size_spin.valueChanged.connect(self.fft_size_changed.emit)
        layout.addRow("FFT Size:", self.fft_size_spin)
        
        # Overlap
        self.overlap_slider = QSlider(Qt.Orientation.Horizontal)
        self.overlap_slider.setMinimum(0)
        self.overlap_slider.setMaximum(90)
        self.overlap_slider.setValue(50)
        self.overlap_slider.valueChanged.connect(self._on_overlap_changed)
        
        overlap_layout = QHBoxLayout()
        overlap_layout.addWidget(self.overlap_slider)
        self.overlap_label = QLabel("50%")
        overlap_layout.addWidget(self.overlap_label)
        layout.addRow("Overlap:", overlap_layout)
        
        # FFT Mode (Real vs Full)
        self.fft_mode_check = QCheckBox("Full FFT (with negative freqs)")
        self.fft_mode_check.setChecked(False)
        self.fft_mode_check.stateChanged.connect(self._on_fft_mode_changed)
        layout.addRow("FFT Mode:", self.fft_mode_check)
        
        self.setLayout(layout)
    
    def _on_overlap_changed(self, value: int) -> None:
        """Handle overlap change."""
        ratio = value / 100.0
        self.overlap_label.setText(f"{value}%")
        self.overlap_changed.emit(ratio)
    
    def _on_fft_mode_changed(self, state) -> None:
        """Handle FFT mode change."""
        mode = "full" if self.fft_mode_check.isChecked() else "real"
        self.fft_mode_changed.emit(mode)


class FrequencyControl(QGroupBox):
    """Frequency range and resolution controls."""
    
    # Signals
    freq_range_changed = pyqtSignal(float, float)
    
    def __init__(self, parent=None):
        """Initialize frequency control."""
        super().__init__("Frequency Range", parent=parent)
        
        layout = QFormLayout()
        
        # Start frequency
        self.freq_start_spin = QDoubleSpinBox()
        self.freq_start_spin.setMinimum(0)
        self.freq_start_spin.setMaximum(30e6)
        self.freq_start_spin.setValue(0)
        self.freq_start_spin.setSuffix(" Hz")
        self.freq_start_spin.setSingleStep(100e3)
        self.freq_start_spin.valueChanged.connect(self._on_freq_changed)
        layout.addRow("Start (Hz):", self.freq_start_spin)
        
        # End frequency
        self.freq_end_spin = QDoubleSpinBox()
        self.freq_end_spin.setMinimum(0)
        self.freq_end_spin.setMaximum(30e6)
        self.freq_end_spin.setValue(30e6)
        self.freq_end_spin.setSuffix(" Hz")
        self.freq_end_spin.setSingleStep(100e3)
        self.freq_end_spin.valueChanged.connect(self._on_freq_changed)
        layout.addRow("End (Hz):", self.freq_end_spin)
        
        # Preset buttons
        preset_layout = QHBoxLayout()
        
        for label, (f_start, f_end) in [
            ("Audio (20Hz-20kHz)", (20, 20000)),
            ("RF (0-30MHz)", (0, 30e6)),
            ("1MHz", (0, 1e6)),
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(lambda checked, fs=f_start, fe=f_end: self._set_range(fs, fe))
            preset_layout.addWidget(btn)
        
        layout.addRow("Presets:", preset_layout)
        
        self.setLayout(layout)
    
    def _on_freq_changed(self) -> None:
        """Handle frequency range change."""
        f_start = self.freq_start_spin.value()
        f_end = self.freq_end_spin.value()
        
        if f_start < f_end:
            self.freq_range_changed.emit(f_start, f_end)
    
    def _set_range(self, f_start: float, f_end: float) -> None:
        """Set frequency range."""
        self.freq_start_spin.setValue(f_start)
        self.freq_end_spin.setValue(f_end)


class RecordingControl(QGroupBox):
    """Data recording and file management."""
    
    # Signals
    record_clicked = pyqtSignal()
    stop_record_clicked = pyqtSignal()
    save_clicked = pyqtSignal(str)
    load_clicked = pyqtSignal(str)
    
    def __init__(self, parent=None):
        """Initialize recording control."""
        super().__init__("Recording & File", parent=parent)
        
        layout = QVBoxLayout()
        
        # Recording buttons
        record_layout = QHBoxLayout()
        
        self.record_button = QPushButton("● Record")
        self.record_button.setMinimumHeight(35)
        self.record_button.setStyleSheet("background-color: darkred; color: white;")
        self.record_button.clicked.connect(self.record_clicked.emit)
        record_layout.addWidget(self.record_button)
        
        self.stop_record_button = QPushButton("⏹ Stop Record")
        self.stop_record_button.setMinimumHeight(35)
        self.stop_record_button.setEnabled(False)
        self.stop_record_button.clicked.connect(self.stop_record_clicked.emit)
        record_layout.addWidget(self.stop_record_button)
        
        layout.addLayout(record_layout)
        
        # File operations
        file_layout = QHBoxLayout()
        
        self.filename_input = QLineEdit()
        self.filename_input.setPlaceholderText("Filename (without extension)")
        file_layout.addWidget(self.filename_input)
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(lambda: self.save_clicked.emit(self.filename_input.text()))
        file_layout.addWidget(save_btn)
        
        load_btn = QPushButton("Load")
        load_btn.clicked.connect(lambda: self.load_clicked.emit(self.filename_input.text()))
        file_layout.addWidget(load_btn)
        
        layout.addLayout(file_layout)
        
        self.setLayout(layout)
    
    def set_recording(self, is_recording: bool) -> None:
        """Update button states."""
        self.record_button.setEnabled(not is_recording)
        self.stop_record_button.setEnabled(is_recording)


class RedPitayaSettings(QGroupBox):
    """Red Pitaya board connection settings."""
    
    # Signals
    connect_clicked = pyqtSignal()
    disconnect_clicked = pyqtSignal()
    
    def __init__(self, parent=None):
        """Initialize Red Pitaya settings."""
        super().__init__("Red Pitaya Connection", parent=parent)
        
        layout = QFormLayout()
        
        # Host/IP
        self.host_input = QLineEdit()
        self.host_input.setText("192.168.1.100")
        self.host_input.setPlaceholderText("IP address or hostname")
        layout.addRow("Host:", self.host_input)
        
        # Port
        self.port_spin = QSpinBox()
        self.port_spin.setValue(22)
        self.port_spin.setMinimum(1)
        self.port_spin.setMaximum(65535)
        layout.addRow("SSH Port:", self.port_spin)
        
        # Username
        self.username_input = QLineEdit()
        self.username_input.setText("root")
        layout.addRow("Username:", self.username_input)
        
        # Password
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setText("root")
        layout.addRow("Password:", self.password_input)
        
        # Sample rate
        self.sample_rate_spin = QSpinBox()
        self.sample_rate_spin.setMinimum(1000)
        self.sample_rate_spin.setMaximum(125_000_000)
        self.sample_rate_spin.setValue(1_000_000)
        self.sample_rate_spin.setSuffix(" Hz")
        self.sample_rate_spin.setSingleStep(100_000)
        layout.addRow("Sample Rate:", self.sample_rate_spin)
        
        # Connection buttons
        button_layout = QHBoxLayout()
        
        self.connect_button = QPushButton("Connect")
        self.connect_button.setStyleSheet("background-color: green; color: white;")
        self.connect_button.clicked.connect(self.connect_clicked.emit)
        button_layout.addWidget(self.connect_button)
        
        self.disconnect_button = QPushButton("Disconnect")
        self.disconnect_button.setEnabled(False)
        self.disconnect_button.clicked.connect(self.disconnect_clicked.emit)
        button_layout.addWidget(self.disconnect_button)
        
        layout.addRow("Control:", button_layout)
        
        self.setLayout(layout)
    
    def set_connected(self, is_connected: bool) -> None:
        """Update connection button states."""
        self.connect_button.setEnabled(not is_connected)
        self.disconnect_button.setEnabled(is_connected)
        
        if is_connected:
            self.connect_button.setStyleSheet("background-color: gray;")
            self.disconnect_button.setStyleSheet("background-color: red; color: white;")
        else:
            self.connect_button.setStyleSheet("background-color: green; color: white;")
            self.disconnect_button.setStyleSheet("background-color: gray;")


class ControlPanel(QWidget):
    """
    Main control panel combining all UI controls.
    Organized in tabs for organization.
    """
    
    def __init__(self, parent=None):
        """Initialize control panel."""
        super().__init__(parent=parent)
        
        layout = QVBoxLayout()
        
        # Tab widget for different control sections
        tabs = QTabWidget()
        
        # Acquisition tab
        acq_widget = QWidget()
        acq_layout = QVBoxLayout()
        self.acquisition = AcquisitionControl()
        acq_layout.addWidget(self.acquisition)
        acq_layout.addStretch()
        acq_widget.setLayout(acq_layout)
        tabs.addTab(acq_widget, "Acquisition")
        
        # FFT tab
        fft_widget = QWidget()
        fft_layout = QVBoxLayout()
        self.fft_settings = FFTSettings()
        fft_layout.addWidget(self.fft_settings)
        fft_layout.addStretch()
        fft_widget.setLayout(fft_layout)
        tabs.addTab(fft_widget, "FFT")
        
        # Frequency tab
        freq_widget = QWidget()
        freq_layout = QVBoxLayout()
        self.frequency_control = FrequencyControl()
        freq_layout.addWidget(self.frequency_control)
        freq_layout.addStretch()
        freq_widget.setLayout(freq_layout)
        tabs.addTab(freq_widget, "Frequency")
        
        # Recording tab
        rec_widget = QWidget()
        rec_layout = QVBoxLayout()
        self.recording = RecordingControl()
        rec_layout.addWidget(self.recording)
        rec_layout.addStretch()
        rec_widget.setLayout(rec_layout)
        tabs.addTab(rec_widget, "Recording")
        
        # Red Pitaya tab
        rp_widget = QWidget()
        rp_layout = QVBoxLayout()
        self.redpitaya = RedPitayaSettings()
        rp_layout.addWidget(self.redpitaya)
        rp_layout.addStretch()
        rp_widget.setLayout(rp_layout)
        tabs.addTab(rp_widget, "Red Pitaya")
        
        layout.addWidget(tabs)
        
        self.setLayout(layout)


if __name__ == "__main__":
    from PyQt6.QtWidgets import QApplication
    import sys
    
    app = QApplication(sys.argv)
    
    panel = ControlPanel()
    panel.show()
    
    sys.exit(app.exec())
