"""
Visualization module for spectrum analyzer.
Provides real-time plotting with PyQtGraph for spectrum, phase, waterfall, and metrics.
"""

import numpy as np
from typing import Optional, Tuple
import pyqtgraph as pg
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout
from PyQt6.QtGui import QFont
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SpectrumPlot(pg.PlotWidget):
    """Real-time spectrum magnitude plot."""
    
    def __init__(self, parent=None):
        """Initialize spectrum plot."""
        super().__init__(parent=parent)
        
        self.setLabel("bottom", "Frequency", units="Hz")
        self.setLabel("left", "Magnitude", units="V")
        self.setTitle("Spectrum")
        
        # Line for spectrum data
        self.spectrum_line = self.plot(pen=pg.mkPen(color="cyan", width=1))
        
        # Grid and styling
        self.showGrid(x=True, y=True, alpha=0.3)
        self.setBackground("k")
        
        # Peak marker
        self.peak_scatter = pg.ScatterPlotItem(size=10, brush=pg.mkBrush(color="red"))
        self.addItem(self.peak_scatter)
        
        self.frequencies = None
        self.magnitude = None
    
    def update_spectrum(self, frequencies: np.ndarray, magnitude: np.ndarray) -> None:
        """
        Update spectrum display.
        
        Args:
            frequencies: Frequency axis
            magnitude: Magnitude spectrum
        """
        self.frequencies = frequencies
        self.magnitude = magnitude
        
        # Update line
        self.spectrum_line.setData(frequencies / 1e6, magnitude)  # Convert to MHz
        
        # Find and mark peak
        if len(magnitude) > 0:
            peak_idx = np.argmax(magnitude)
            peak_freq = frequencies[peak_idx]
            peak_mag = magnitude[peak_idx]
            
            self.peak_scatter.setData([peak_freq / 1e6], [peak_mag])
    
    def set_frequency_range(self, f_min: float, f_max: float) -> None:
        """Set visible frequency range."""
        self.setXRange(f_min / 1e6, f_max / 1e6)


class PhasePlot(pg.PlotWidget):
    """Real-time phase spectrum plot."""
    
    def __init__(self, parent=None):
        """Initialize phase plot."""
        super().__init__(parent=parent)
        
        self.setLabel("bottom", "Frequency", units="Hz")
        self.setLabel("left", "Phase", units="radians")
        self.setTitle("Phase Spectrum")
        
        self.phase_line = self.plot(pen=pg.mkPen(color="yellow", width=1))
        
        self.showGrid(x=True, y=True, alpha=0.3)
        self.setBackground("k")
        
        self.frequencies = None
        self.phase = None
    
    def update_phase(self, frequencies: np.ndarray, phase: np.ndarray) -> None:
        """Update phase display."""
        self.frequencies = frequencies
        self.phase = phase
        
        self.phase_line.setData(frequencies / 1e6, phase)
    
    def set_frequency_range(self, f_min: float, f_max: float) -> None:
        """Set visible frequency range."""
        self.setXRange(f_min / 1e6, f_max / 1e6)


class WaterfallPlot(pg.PlotWidget):
    """Time-frequency waterfall plot (spectrogram)."""
    
    def __init__(self, parent=None):
        """Initialize waterfall plot."""
        super().__init__(parent=parent)
        
        self.setLabel("bottom", "Frequency", units="Hz")
        self.setLabel("left", "Time", units="s")
        self.setTitle("Spectrogram (Waterfall)")
        
        # Image item for spectrogram
        self.image_item = pg.ImageItem()
        self.addItem(self.image_item)
        
        self.showGrid(x=True, y=True, alpha=0.3)
        self.setBackground("k")
        
        # Color map for intensity
        colormap = pg.colormap.get("turbo", source="matplotlib")
        self.image_item.setColorMap(colormap)
        
        self.spectrogram_data = None
        self.time_axis = None
        self.frequency_axis = None
    
    def update_spectrogram(
        self,
        spectrogram: np.ndarray,
        time_axis: np.ndarray,
        frequency_axis: np.ndarray,
    ) -> None:
        """
        Update spectrogram display.
        
        Args:
            spectrogram: 2D array (time x frequency)
            time_axis: Time values
            frequency_axis: Frequency values
        """
        if spectrogram is None or len(spectrogram) == 0:
            return
        
        self.spectrogram_data = spectrogram
        self.time_axis = time_axis
        self.frequency_axis = frequency_axis
        
        # Transpose to (frequency x time) for display
        display_data = spectrogram.T
        
        # Normalize to 0-255 for colormapping
        if display_data.max() > display_data.min():
            display_data = (display_data - display_data.min()) / (display_data.max() - display_data.min())
        
        self.image_item.setImage(display_data, autoLevels=False)


class MetricsPanel(QWidget):
    """Display signal metrics and statistics."""
    
    def __init__(self, parent=None):
        """Initialize metrics panel."""
        super().__init__(parent=parent)
        
        layout = QVBoxLayout()
        
        # Create labels for each metric
        font = QFont()
        font.setPointSize(10)
        font.setFamily("Courier")
        
        self.metric_labels = {
            "peak_freq": QLabel("Peak Freq: --"),
            "peak_mag": QLabel("Peak Mag: --"),
            "total_power": QLabel("Total Power: --"),
        }
        
        for label in self.metric_labels.values():
            label.setFont(font)
            label.setStyleSheet("color: cyan; background-color: black; padding: 5px;")
            layout.addWidget(label)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def update_metrics(self, metrics: dict) -> None:
        """
        Update metrics display.
        
        Args:
            metrics: Dictionary of metric values
        """
        if "peak_freq" in metrics:
            self.metric_labels["peak_freq"].setText(
                f"Peak Freq: {metrics['peak_freq'] / 1e6:.3f} MHz"
            )
        
        if "peak_mag" in metrics:
            self.metric_labels["peak_mag"].setText(
                f"Peak Mag: {metrics['peak_mag']:.3f} V"
            )
        
        if "total_power" in metrics:
            self.metric_labels["total_power"].setText(
                f"Total Power: {metrics['total_power']:.3f} V²"
            )
        
    
    def clear_metrics(self) -> None:
        """Reset all metrics to default."""
        for label in self.metric_labels.values():
            label.setText(label.text().split(":")[0] + ": --")


class SpectrumAnalyzerDashboard(QWidget):
    """
    Main dashboard combining all visualization components.
    Displays spectrum, phase, and metrics in a vertical layout.
    """
    
    # Signal to indicate new data available for visualization
    data_ready = pyqtSignal(dict)
    
    def __init__(self, parent=None):
        """Initialize dashboard."""
        super().__init__(parent=parent)
        
        self.setWindowTitle("PC-Based Spectrum Analyzer")
        self.setGeometry(100, 100, 1400, 900)
        
        # Create layout
        main_layout = QGridLayout()
        main_layout.setSpacing(10)
        
        # Create plot widgets
        self.spectrum_plot = SpectrumPlot()
        self.phase_plot = PhasePlot()
        self.metrics_panel = MetricsPanel()
        
        # Stack plots vertically so spectrum appears first, then phase
        main_layout.addWidget(self.spectrum_plot, 0, 0)
        main_layout.addWidget(self.phase_plot, 1, 0)
        main_layout.addWidget(self.metrics_panel, 2, 0)
        
        # Set size policy
        main_layout.setColumnStretch(0, 1)
        main_layout.setRowStretch(0, 2)
        main_layout.setRowStretch(1, 2)
        main_layout.setRowStretch(2, 1)
        
        self.setLayout(main_layout)
        
        # Style
        self.setStyleSheet("background-color: black;")
        
        # Data update handler
        self.data_ready.connect(self._on_data_ready)
        self.update_timer = QTimer()
        self.update_timer.setSingleShot(True)
    
    def update_display(self, display_data: dict) -> None:
        """
        Queue data for display update (thread-safe).
        
        Args:
            display_data: Dict with keys:
                - frequencies: Frequency axis
                - magnitude: Magnitude spectrum
                - phase: Phase spectrum
                - spectrogram: 2D spectrogram (time x freq)
                - time_axis: Time axis for spectrogram
                - frequency_axis: Frequency axis for spectrogram
                - metrics: Dict of signal metrics
        """
        self.data_ready.emit(display_data)
    
    def _on_data_ready(self, display_data: dict) -> None:
        """Handle incoming display data (runs in GUI thread)."""
        # Update spectrum
        if "frequencies" in display_data and "magnitude" in display_data:
            self.spectrum_plot.update_spectrum(
                display_data["frequencies"],
                display_data["magnitude"],
            )
        
        # Update phase
        if "frequencies" in display_data and "phase" in display_data:
            self.phase_plot.update_phase(
                display_data["frequencies"],
                display_data["phase"],
            )
        
        # Update metrics
        if "metrics" in display_data:
            self.metrics_panel.update_metrics(display_data["metrics"])
    
    def set_frequency_range(self, f_min: float, f_max: float) -> None:
        """Set frequency range for all plots."""
        self.spectrum_plot.set_frequency_range(f_min, f_max)
        self.phase_plot.set_frequency_range(f_min, f_max)
    
    def clear_display(self) -> None:
        """Clear all display elements."""
        self.spectrum_plot.clear()
        self.phase_plot.clear()
        self.metrics_panel.clear_metrics()


if __name__ == "__main__":
    # Example usage: test dashboard with synthetic data
    from PyQt6.QtWidgets import QApplication
    import sys
    
    app = QApplication(sys.argv)
    
    dashboard = SpectrumAnalyzerDashboard()
    dashboard.show()
    
    # Simulate data updates
    def update_data():
        sample_rate = 1_000_000
        fft_size = 4096
        duration = 0.01
        
        num_samples = int(sample_rate * duration)
        t = np.linspace(0, duration, num_samples)
        
        # Synthetic signal: 10 MHz sine + noise
        signal = np.sin(2 * np.pi * 10e6 * t) + 0.1 * np.random.randn(num_samples)
        
        # Simple FFT
        fft_result = np.fft.rfft(signal[:fft_size])
        magnitude = np.abs(fft_result)
        phase = np.angle(fft_result)
        frequencies = np.fft.rfftfreq(fft_size, d=1/sample_rate)
        
        # Random spectrogram
        spectrogram = np.random.rand(50, len(frequencies))
        time_axis = np.linspace(0, 0.05, 50)
        
        display_data = {
            "frequencies": frequencies,
            "magnitude": magnitude,
            "phase": phase,
            "spectrogram": spectrogram,
            "time_axis": time_axis,
            "frequency_axis": frequencies,
            "metrics": {
                "peak_freq": frequencies[np.argmax(magnitude)],
                "peak_mag": np.max(magnitude),
                "total_power": np.sum(magnitude ** 2),
                "snr": 20.0,
                "thd": 5.0,
                "frame_count": 1,
            },
        }
        
        dashboard.update_display(display_data)
    
    # Timer for periodic updates
    timer = QTimer()
    timer.timeout.connect(update_data)
    timer.start(100)  # Update every 100 ms
    
    sys.exit(app.exec())
