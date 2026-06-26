"""
Main application coordinator for PC-based spectrum analyzer.
Integrates Red Pitaya interface, data acquisition, FFT processing, and visualization.
"""

import sys
import numpy as np
import threading
import time
from typing import Optional
import logging
from collections import deque

from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QStatusBar, QMessageBox, QProgressBar, QLabel
)
from PyQt6.QtGui import QFont

from config import ConfigManager
from red_pitaya_interface import RedPitayaInterface
from data_stream import UDPDataReceiver, TCPDataReceiver
from fft_processor import FFTEngine, SpectrogramBuffer, SignalMetrics
from visualization import SpectrumAnalyzerDashboard
from ui_controls import ControlPanel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataAcquisitionWorker(QThread):
    """
    Worker thread for continuous data acquisition from Red Pitaya.
    Emits signals when new data is available for processing.
    """
    
    data_available = pyqtSignal(np.ndarray)
    error_occurred = pyqtSignal(str)
    status_updated = pyqtSignal(str)
    
    def __init__(self, redpitaya: RedPitayaInterface, buffer_size: int = 4096):
        """
        Initialize acquisition worker.
        
        Args:
            redpitaya: Connected RedPitayaInterface instance
            buffer_size: Samples per acquisition
        """
        super().__init__()
        self.redpitaya = redpitaya
        self.buffer_size = buffer_size
        self.is_running = False
    
    def run(self) -> None:
        """Main acquisition loop (runs in separate thread)."""
        try:
            if not self.redpitaya.start_adc(self.buffer_size):
                self.error_occurred.emit("Failed to start ADC")
                return
            
            self.is_running = True
            self.status_updated.emit("Acquisition started")
            
            while self.is_running:
                # Read data from Red Pitaya
                data = self.redpitaya.read_adc_data(samples=self.buffer_size)
                
                if data:
                    self.data_available.emit(np.array(data))
                    self.status_updated.emit(f"Acquired {len(data)} samples")
                else:
                    time.sleep(0.01)  # Avoid busy-waiting
        
        except Exception as e:
            self.error_occurred.emit(f"Acquisition error: {str(e)}")
        
        finally:
            self.redpitaya.stop_adc()
            self.status_updated.emit("Acquisition stopped")
    
    def stop(self) -> None:
        """Stop acquisition loop."""
        self.is_running = False
        self.wait()  # Wait for thread to finish


class FFTProcessingWorker(QThread):
    """Worker thread for FFT computation and signal metrics calculation."""
    
    results_available = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)
    
    def __init__(
        self,
        fft_engine: FFTEngine,
        spectrogram_buffer: SpectrogramBuffer,
    ):
        """
        Initialize FFT processing worker.
        
        Args:
            fft_engine: FFTEngine instance
            spectrogram_buffer: SpectrogramBuffer instance
        """
        super().__init__()
        self.fft_engine = fft_engine
        self.spectrogram_buffer = spectrogram_buffer
        
        self.input_queue = deque(maxlen=10)
        self.is_running = False
    
    def add_data(self, samples: np.ndarray) -> None:
        """Queue data for FFT processing."""
        self.input_queue.append(samples)
    
    def run(self) -> None:
        """Main FFT processing loop."""
        self.is_running = True
        
        try:
            while self.is_running:
                if not self.input_queue:
                    time.sleep(0.01)
                    continue
                
                samples = self.input_queue.popleft()
                
                # Compute FFT
                frequencies, magnitude = self.fft_engine.compute_fft(samples)
                frequencies_hz, power_db = self.fft_engine.compute_power_spectrum(samples)
                frequencies_ph, phase = self.fft_engine.compute_phase(samples)
                
                # Add to spectrogram buffer
                self.spectrogram_buffer.add_frame(magnitude, power_db)
                
                # Compute metrics
                peaks = SignalMetrics.find_peak_frequency(frequencies, magnitude, num_peaks=1)
                total_power = SignalMetrics.total_power(magnitude, self.fft_engine.sample_rate)
                
                metrics = {
                    "peak_freq": peaks[0][0] if peaks else 0,
                    "peak_mag": peaks[0][1] if peaks else 0,
                    "total_power": total_power,
                }
                
                # Emit results
                results = {
                    "frequencies": frequencies,
                    "magnitude": magnitude,
                    "phase": phase,
                    "power_db": power_db,
                    "metrics": metrics,
                }
                
                self.results_available.emit(results)
        
        except Exception as e:
            self.error_occurred.emit(f"FFT processing error: {str(e)}")
    
    def stop(self) -> None:
        """Stop processing loop."""
        self.is_running = False
        self.wait()


class SpectrumAnalyzerApp(QMainWindow):
    """
    Main application window integrating all components.
    Coordinates Red Pitaya acquisition, FFT processing, and visualization.
    """
    
    def __init__(self):
        """Initialize application."""
        super().__init__()
        
        self.setWindowTitle("PC-Based Spectrum Analyzer")
        self.setGeometry(50, 50, 1600, 1000)
        
        # Configuration
        self.config = ConfigManager()
        
        # Load default preset
        self.config.load_preset("rf_analysis")
        
        # Red Pitaya interface
        self.redpitaya: Optional[RedPitayaInterface] = None
        
        # Data acquisition worker
        self.acq_worker: Optional[DataAcquisitionWorker] = None
        
        # FFT components
        self.fft_engine = FFTEngine(
            fft_size=self.config.fft.fft_size,
            sample_rate=self.config.adc.sample_rate,
            window_type=self.config.fft.window_type,
            overlap=self.config.fft.overlap,
        )
        
        self.spectrogram_buffer = SpectrogramBuffer(max_frames=100)
        
        # FFT processing worker
        self.fft_worker = FFTProcessingWorker(self.fft_engine, self.spectrogram_buffer)
        self.fft_worker.results_available.connect(self._on_fft_results)
        self.fft_worker.error_occurred.connect(self._on_fft_error)
        self.fft_worker.start()
        
        # Data receiver (UDP for streaming)
        self.data_receiver: Optional[UDPDataReceiver] = None
        
        # Create UI
        self._create_ui()
        
        # Connection state
        self.is_connected = False
        self.is_acquiring = False
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("Ready")
        self.status_bar.addWidget(self.status_label)
        
        # Connect signals
        self._connect_signals()
    
    def _create_ui(self) -> None:
        """Create main UI layout."""
        main_widget = QWidget()
        main_layout = QHBoxLayout()
        
        # Left: Control panel
        self.control_panel = ControlPanel()
        main_layout.addWidget(self.control_panel, stretch=0)
        
        # Right: Dashboard (visualization)
        self.dashboard = SpectrumAnalyzerDashboard()
        main_layout.addWidget(self.dashboard, stretch=1)
        
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)
    
    def _connect_signals(self) -> None:
        """Connect UI signals to application logic."""
        # Acquisition control
        self.control_panel.acquisition.mode_changed.connect(self._on_mode_changed)
        self.control_panel.acquisition.start_clicked.connect(self._on_start_acquisition)
        self.control_panel.acquisition.stop_clicked.connect(self._on_stop_acquisition)
        
        # FFT settings
        self.control_panel.fft_settings.window_changed.connect(self._on_window_changed)
        self.control_panel.fft_settings.fft_size_changed.connect(self._on_fft_size_changed)
        self.control_panel.fft_settings.overlap_changed.connect(self._on_overlap_changed)
        self.control_panel.fft_settings.fft_mode_changed.connect(self._on_fft_mode_changed)
        
        # Frequency control
        self.control_panel.frequency_control.freq_range_changed.connect(
            self._on_frequency_range_changed
        )
        
        # Recording control
        self.control_panel.recording.record_clicked.connect(self._on_record)
        self.control_panel.recording.stop_record_clicked.connect(self._on_stop_record)
        self.control_panel.recording.save_clicked.connect(self._on_save)
        self.control_panel.recording.load_clicked.connect(self._on_load)
        
        # Red Pitaya control
        self.control_panel.redpitaya.connect_clicked.connect(self._on_connect_redpitaya)
        self.control_panel.redpitaya.disconnect_clicked.connect(self._on_disconnect_redpitaya)
    
    def _on_mode_changed(self, mode: str) -> None:
        """Handle acquisition mode change."""
        if mode == "Streaming":
            self.config.streaming.mode = "streaming"
        else:
            self.config.streaming.mode = "batch"
        
        logger.info(f"Mode changed to: {mode}")
    
    def _on_connect_redpitaya(self) -> None:
        """Connect to Red Pitaya board."""
        try:
            host = self.control_panel.redpitaya.host_input.text()
            port = self.control_panel.redpitaya.port_spin.value()
            username = self.control_panel.redpitaya.username_input.text()
            password = self.control_panel.redpitaya.password_input.text()
            
            self.redpitaya = RedPitayaInterface(
                host=host,
                port=port,
                username=username,
                password=password,
            )
            
            if self.redpitaya.connect():
                if self.redpitaya.test_connection():
                    self.is_connected = True
                    self.control_panel.redpitaya.set_connected(True)
                    self.status_label.setText(f"Connected to Red Pitaya at {host}")
                    self._show_message("Success", "Connected to Red Pitaya")
                else:
                    self._show_error("Connection Test Failed", "Could not verify Red Pitaya connection")
            else:
                self._show_error("Connection Failed", "Failed to connect to Red Pitaya")
        
        except Exception as e:
            self._show_error("Connection Error", str(e))
    
    def _on_disconnect_redpitaya(self) -> None:
        """Disconnect from Red Pitaya board."""
        if self.is_acquiring:
            self._on_stop_acquisition()
        
        if self.redpitaya:
            self.redpitaya.disconnect()
        
        self.is_connected = False
        self.control_panel.redpitaya.set_connected(False)
        self.status_label.setText("Disconnected from Red Pitaya")
    
    def _on_start_acquisition(self) -> None:
        """Start data acquisition."""
        if not self.is_connected:
            self._show_error("Error", "Not connected to Red Pitaya")
            return
        
        try:
            # Configure ADC
            sample_rate = self.control_panel.redpitaya.sample_rate_spin.value()
            
            if not self.redpitaya.configure_adc(
                sample_rate=sample_rate,
                input_impedance="1M",
                attenuation=1.0,
            ):
                self._show_error("Configuration Failed", "Could not configure Red Pitaya ADC")
                return
            
            # Update FFT engine with new sample rate
            self.fft_engine.sample_rate = sample_rate
            self.fft_engine.frequencies = np.fft.rfftfreq(
                self.fft_engine.fft_size,
                d=1/sample_rate,
            )
            
            # Start acquisition worker
            self.acq_worker = DataAcquisitionWorker(
                self.redpitaya,
                buffer_size=self.config.adc.buffer_size,
            )
            self.acq_worker.data_available.connect(self._on_data_received)
            self.acq_worker.error_occurred.connect(self._on_acq_error)
            self.acq_worker.status_updated.connect(self._update_status)
            self.acq_worker.start()
            
            self.is_acquiring = True
            self.control_panel.acquisition.set_running(True)
            self.status_label.setText("Acquiring data...")
        
        except Exception as e:
            self._show_error("Acquisition Error", str(e))
    
    def _on_stop_acquisition(self) -> None:
        """Stop data acquisition."""
        if self.acq_worker:
            self.acq_worker.stop()
        
        self.is_acquiring = False
        self.control_panel.acquisition.set_running(False)
        self.status_label.setText("Acquisition stopped")
    
    def _on_window_changed(self, window_type: str) -> None:
        """Handle FFT window type change."""
        self.fft_engine.window_type = window_type
        self.fft_engine.window = self.fft_engine._get_window(window_type, self.fft_engine.fft_size)
        logger.info(f"FFT window changed to: {window_type}")
    
    def _on_fft_size_changed(self, size: int) -> None:
        """Handle FFT size change."""
        # Reinitialize FFT engine with new size
        self.fft_engine = FFTEngine(
            fft_size=size,
            sample_rate=self.fft_engine.sample_rate,
            window_type=self.fft_engine.window_type,
            overlap=self.fft_engine.overlap,
        )
        logger.info(f"FFT size changed to: {size}")
    
    def _on_overlap_changed(self, ratio: float) -> None:
        """Handle overlap change."""
        self.fft_engine.overlap = ratio
        logger.info(f"FFT overlap changed to: {ratio}")
    
    def _on_fft_mode_changed(self, mode: str) -> None:
        """Handle FFT mode change (real vs full)."""
        # Recreate FFT engine with new mode
        self.fft_engine = FFTEngine(
            fft_size=self.fft_engine.fft_size,
            sample_rate=self.fft_engine.sample_rate,
            window_type=self.fft_engine.window_type,
            overlap=self.fft_engine.overlap,
            fft_mode=mode,
        )
        logger.info(f"FFT mode changed to: {mode}")
    
    def _on_frequency_range_changed(self, f_min: float, f_max: float) -> None:
        """Handle frequency range change."""
        self.dashboard.set_frequency_range(f_min, f_max)
        logger.info(f"Frequency range changed to: {f_min/1e6:.2f} - {f_max/1e6:.2f} MHz")
    
    def _on_data_received(self, samples: np.ndarray) -> None:
        """Handle new data from acquisition worker."""
        # Queue for FFT processing
        self.fft_worker.add_data(samples)
    
    def _on_fft_results(self, results: dict) -> None:
        """Handle FFT results from processing worker."""
        # Update visualization
        self.dashboard.update_display(results)
    
    def _on_record(self) -> None:
        """Start recording data."""
        logger.info("Recording started")
        self.control_panel.recording.set_recording(True)
        self.status_label.setText("Recording data...")
    
    def _on_stop_record(self) -> None:
        """Stop recording data."""
        logger.info("Recording stopped")
        self.control_panel.recording.set_recording(False)
        self.status_label.setText("Recording stopped")
    
    def _on_save(self, filename: str) -> None:
        """Save configuration."""
        if not filename:
            self._show_error("Error", "Please enter a filename")
            return
        
        try:
            self.config.save_config(f"{filename}.json")
            self._show_message("Success", f"Configuration saved to {filename}.json")
        except Exception as e:
            self._show_error("Save Error", str(e))
    
    def _on_load(self, filename: str) -> None:
        """Load configuration."""
        if not filename:
            self._show_error("Error", "Please enter a filename")
            return
        
        try:
            self.config.load_config(f"{filename}.json")
            self._show_message("Success", f"Configuration loaded from {filename}.json")
        except Exception as e:
            self._show_error("Load Error", str(e))
    
    def _on_acq_error(self, error: str) -> None:
        """Handle acquisition error."""
        self._show_error("Acquisition Error", error)
        self._on_stop_acquisition()
    
    def _on_fft_error(self, error: str) -> None:
        """Handle FFT processing error."""
        logger.error(f"FFT Error: {error}")
        self._show_error("FFT Error", error)
    
    def _update_status(self, message: str) -> None:
        """Update status bar message."""
        self.status_label.setText(message)
    
    def _show_message(self, title: str, message: str) -> None:
        """Show information message."""
        QMessageBox.information(self, title, message)
    
    def _show_error(self, title: str, message: str) -> None:
        """Show error message."""
        QMessageBox.critical(self, title, message)
    
    def closeEvent(self, event) -> None:
        """Handle application close."""
        try:
            if self.is_acquiring:
                self._on_stop_acquisition()
            
            if self.is_connected:
                self._on_disconnect_redpitaya()
            
            if self.fft_worker:
                self.fft_worker.stop()
        
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
        
        event.accept()


def main():
    """Application entry point."""
    app = QApplication(sys.argv)
    
    # Set dark theme
    app.setStyle("Fusion")
    
    window = SpectrumAnalyzerApp()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
