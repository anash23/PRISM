"""
FFT processing and signal analysis module.
Handles windowing, FFT computation, spectrogram generation, and signal metrics.
"""

import numpy as np
from scipy import signal, fftpack
from collections import deque
from typing import Optional, Tuple
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FFTEngine:
    """
    Real-time FFT processing engine with windowing and overlap support.
    Supports both batch and streaming FFT computation.
    """
    
    WINDOW_TYPES = ["hann", "hamming", "blackman", "rectangular", "tukey"]
    
    def __init__(
        self,
        fft_size: int = 4096,
        sample_rate: int = 1_000_000,
        window_type: str = "hann",
        overlap: float = 0.5,        fft_mode: str = "real",    ):
        """
        Initialize FFT engine.
        
        Args:
            fft_size: FFT size (should be power of 2 for efficiency)
            sample_rate: Sample rate in Hz
            window_type: "hann", "hamming", "blackman", "rectangular", "tukey"
            overlap: Overlap ratio for streaming (0-1), 0.5 = 50% overlap
        """
        if window_type not in self.WINDOW_TYPES:
            raise ValueError(f"Invalid window type: {window_type}")
        
        self.fft_size = fft_size
        self.sample_rate = sample_rate
        self.window_type = window_type
        self.overlap = overlap
        
        # Precompute window function
        self.window = self._get_window(window_type, fft_size)
        
        # Calculate frequency axis
        self.frequencies = np.fft.rfftfreq(fft_size, d=1/sample_rate)
        
        # Normalize window for proper amplitude
        self.window_sum = np.sum(self.window)
        
        # For streaming: maintain circular buffer of samples
        self.hop_size = int(fft_size * (1 - overlap))
        self.sample_buffer = deque(maxlen=fft_size)
        
        # Statistics
        self.fft_count = 0
    
    @staticmethod
    def _get_window(window_type: str, size: int) -> np.ndarray:
        """Get window function."""
        if window_type == "hann":
            return np.hanning(size)
        elif window_type == "hamming":
            return np.hamming(size)
        elif window_type == "blackman":
            return np.blackman(size)
        elif window_type == "rectangular":
            return np.ones(size)
        elif window_type == "tukey":
            return signal.tukey(size, alpha=0.5)
        else:
            raise ValueError(f"Unknown window: {window_type}")
    
    def compute_fft(self, samples: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute FFT for a single frame.
        
        Args:
            samples: Input samples (length >= fft_size will be truncated)
            
        Returns:
            Tuple of (frequencies, magnitude_spectrum)
        """
        if len(samples) < self.fft_size:
            logger.warning(f"Input shorter than FFT size ({len(samples)} < {self.fft_size}), zero-padding")
            samples = np.pad(samples, (0, self.fft_size - len(samples)), mode="constant")
        
        # Apply window
        windowed = samples[:self.fft_size] * self.window
        
        # Compute FFT based on mode
        if self.fft_mode == "real":
            fft_result = np.fft.rfft(windowed)
        else:  # full
            fft_result = np.fft.fft(windowed)
        
        magnitude = np.abs(fft_result)
        
        # Normalize by window sum to preserve amplitude
        if self.window_sum > 0:
            magnitude = magnitude / self.window_sum
        
        self.fft_count += 1
        
        return self.frequencies, magnitude
    
    def compute_power_spectrum(self, samples: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute power spectral density (PSD) in dB.
        
        Args:
            samples: Input samples
            
        Returns:
            Tuple of (frequencies, power_db)
        """
        freqs, magnitude = self.compute_fft(samples)
        
        # Power = magnitude^2 / impedance (assuming 1 ohm impedance)
        power = magnitude ** 2
        
        # Convert to dB (20*log10 for amplitude, 10*log10 for power)
        # Use small epsilon to avoid log(0)
        power_db = 10 * np.log10(power + 1e-12)
        
        return freqs, power_db
    
    def compute_phase(self, samples: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute phase spectrum.
        
        Args:
            samples: Input samples
            
        Returns:
            Tuple of (frequencies, phase_radians)
        """
        if len(samples) < self.fft_size:
            samples = np.pad(samples, (0, self.fft_size - len(samples)), mode="constant")
        
        windowed = samples[:self.fft_size] * self.window
        fft_result = np.fft.rfft(windowed)
        
        phase = np.angle(fft_result)
        
        return self.frequencies, phase
    
    def add_streaming_sample(self, sample: float) -> Optional[Tuple[np.ndarray, np.ndarray]]:
        """
        Add a single sample to streaming buffer and compute FFT when buffer is full.
        
        Args:
            sample: Single sample value
            
        Returns:
            Tuple of (frequencies, magnitude) if FFT computed, None otherwise
        """
        self.sample_buffer.append(sample)
        
        # Compute FFT every hop_size samples
        if len(self.sample_buffer) == self.fft_size:
            samples_array = np.array(list(self.sample_buffer))
            return self.compute_fft(samples_array)
        
        return None
    
    def add_streaming_frame(self, samples: np.ndarray) -> list:
        """
        Add a frame of samples to streaming buffer.
        
        Returns FFT results for each completed window.
        
        Args:
            samples: Array of samples
            
        Returns:
            List of tuples (frequencies, magnitude) for each completed FFT window
        """
        results = []
        
        for sample in samples:
            result = self.add_streaming_sample(sample)
            if result is not None:
                results.append(result)
        
        return results


class SpectrogramBuffer:
    """
    Maintains a sliding buffer of FFT results for spectrogram generation.
    Enables time-frequency visualization (waterfall plots).
    """
    
    def __init__(self, max_frames: int = 100, frequency_resolution: float = 1000):
        """
        Initialize spectrogram buffer.
        
        Args:
            max_frames: Maximum number of FFT frames to keep
            frequency_resolution: For filtering frequency bins (Hz)
        """
        self.max_frames = max_frames
        self.frequency_resolution = frequency_resolution
        
        # Circular buffer of magnitude spectra
        self.magnitude_frames = deque(maxlen=max_frames)
        self.power_frames = deque(maxlen=max_frames)
        self.timestamps = deque(maxlen=max_frames)
        
        self.frame_count = 0
    
    def add_frame(
        self,
        magnitude: np.ndarray,
        power: Optional[np.ndarray] = None,
        timestamp: Optional[float] = None,
    ) -> None:
        """
        Add a spectrum frame to the buffer.
        
        Args:
            magnitude: Magnitude spectrum
            power: Power spectrum (optional)
            timestamp: Frame timestamp (defaults to frame count)
        """
        self.magnitude_frames.append(magnitude.copy())
        
        if power is not None:
            self.power_frames.append(power.copy())
        
        if timestamp is None:
            timestamp = self.frame_count
        
        self.timestamps.append(timestamp)
        self.frame_count += 1
    
    def get_spectrogram(self, use_power: bool = True) -> Tuple[np.ndarray, list, list]:
        """
        Get spectrogram as 2D array (time x frequency).
        
        Args:
            use_power: If True, use power spectrum; else magnitude
            
        Returns:
            Tuple of (spectrogram_matrix, time_axis, frequency_axis)
        """
        frames = self.power_frames if use_power else self.magnitude_frames
        
        if not frames:
            return None, None, None
        
        # Stack all frames (time x frequency)
        spectrogram = np.array(list(frames))
        
        # Frequency axis is implicit (columns)
        time_axis = list(self.timestamps)
        
        return spectrogram, time_axis, None  # frequency_axis handled by caller
    
    def get_statistics(self) -> dict:
        """Get buffer statistics."""
        return {
            "frames_buffered": len(self.magnitude_frames),
            "total_frames": self.frame_count,
            "capacity": self.max_frames,
        }


class SignalMetrics:
    """
    Compute signal metrics and statistical measures from frequency domain data.
    """
    
    @staticmethod
    def find_peak_frequency(
        frequencies: np.ndarray,
        magnitude: np.ndarray,
        num_peaks: int = 1,
    ) -> list:
        """
        Find peak frequencies in spectrum.
        
        Args:
            frequencies: Frequency axis
            magnitude: Magnitude spectrum
            num_peaks: Number of peaks to find
            
        Returns:
            List of (frequency, magnitude) tuples, sorted by magnitude (descending)
        """
        # Find peaks using scipy
        peaks, properties = signal.find_peaks(
            magnitude,
            height=np.max(magnitude) * 0.1,  # At least 10% of max
            distance=10,  # Minimum distance between peaks
        )
        
        if len(peaks) == 0:
            peak_idx = np.argmax(magnitude)
            peaks = np.array([peak_idx])
            properties = {"peak_heights": np.array([magnitude[peak_idx]])}
        
        # Sort by magnitude (descending)
        sorted_indices = np.argsort(-properties["peak_heights"])[:num_peaks]
        sorted_peaks = peaks[sorted_indices]
        
        peak_frequencies = frequencies[sorted_peaks]
        peak_magnitudes = magnitude[sorted_peaks]
        
        return list(zip(peak_frequencies, peak_magnitudes))
    
    @staticmethod
    def total_power(magnitude: np.ndarray, sample_rate: int) -> float:
        """
        Compute total power from magnitude spectrum.
        
        Args:
            magnitude: Magnitude spectrum
            sample_rate: Sample rate in Hz
            
        Returns:
            Total power (V^2 for voltage signals)
        """
        # Parseval's theorem: total power = sum(|fft|^2) / N
        power = np.sum(magnitude ** 2)
        return power
    
    @staticmethod
    def power_in_band(
        frequencies: np.ndarray,
        magnitude: np.ndarray,
        freq_min: float,
        freq_max: float,
    ) -> float:
        """
        Compute power within a frequency band.
        
        Args:
            frequencies: Frequency axis
            magnitude: Magnitude spectrum
            freq_min: Band lower frequency (Hz)
            freq_max: Band upper frequency (Hz)
            
        Returns:
            Power in band
        """
        mask = (frequencies >= freq_min) & (frequencies <= freq_max)
        magnitude_in_band = magnitude[mask]
        power = np.sum(magnitude_in_band ** 2)
        return power
    
    @staticmethod
    def estimate_snr(
        magnitude: np.ndarray,
        signal_freq_range: Tuple[float, float],
        noise_freq_ranges: list,
    ) -> float:
        """
        Estimate signal-to-noise ratio (rough estimate).
        
        Args:
            magnitude: Magnitude spectrum
            signal_freq_range: (f_min, f_max) of signal band
            noise_freq_ranges: List of (f_min, f_max) tuples for noise bands
            
        Returns:
            SNR in dB
        """
        # This is simplified; actual SNR estimation is complex
        # Assumes signal and noise are well-separated in frequency
        
        signal_power = np.sum(magnitude ** 2)  # Rough estimate
        
        if not noise_freq_ranges:
            noise_power = np.mean(magnitude ** 2)
        else:
            noise_power = np.mean(magnitude ** 2)  # Simplified
        
        snr_db = 10 * np.log10(signal_power / (noise_power + 1e-12))
        return snr_db
    
    @staticmethod
    def compute_thd(
        frequencies: np.ndarray,
        magnitude: np.ndarray,
        fundamental_freq: float,
        freq_tolerance: float = 100,
    ) -> float:
        """
        Estimate Total Harmonic Distortion (THD).
        
        Args:
            frequencies: Frequency axis
            magnitude: Magnitude spectrum
            fundamental_freq: Fundamental frequency
            freq_tolerance: Tolerance around harmonic frequencies (Hz)
            
        Returns:
            THD as percentage
        """
        # Find fundamental and harmonics within tolerance
        fundamental_idx = np.argmin(np.abs(frequencies - fundamental_freq))
        fundamental_mag = magnitude[fundamental_idx]
        
        harmonic_power = 0
        for harmonic_num in range(2, 20):  # Check up to 20th harmonic
            harmonic_freq = fundamental_freq * harmonic_num
            if harmonic_freq > frequencies[-1]:
                break
            
            harmonic_idx = np.argmin(np.abs(frequencies - harmonic_freq))
            harmonic_mag = magnitude[harmonic_idx]
            harmonic_power += harmonic_mag ** 2
        
        thd = 100 * np.sqrt(harmonic_power) / fundamental_mag
        return thd


if __name__ == "__main__":
    # Example usage: test FFT engine with synthetic signal
    sample_rate = 1_000_000  # 1 MHz
    fft_size = 4096
    duration = 0.01  # 10 ms
    
    # Create synthetic signal: 10 MHz sine wave
    num_samples = int(sample_rate * duration)
    t = np.linspace(0, duration, num_samples)
    signal_amplitude = 1.0
    signal_freq = 10_000_000  # 10 MHz
    
    samples = signal_amplitude * np.sin(2 * np.pi * signal_freq * t)
    
    # Compute FFT
    fft_engine = FFTEngine(fft_size=fft_size, sample_rate=sample_rate)
    freqs, magnitude = fft_engine.compute_fft(samples[:fft_size])
    
    print(f"Frequencies: {freqs.shape}")
    print(f"Magnitude: {magnitude.shape}")
    print(f"Max magnitude at {freqs[np.argmax(magnitude)] / 1e6:.2f} MHz")
    
    # Find peaks
    peaks = SignalMetrics.find_peak_frequency(freqs, magnitude, num_peaks=3)
    print(f"Top peaks: {[(f/1e6, m) for f, m in peaks]}")
