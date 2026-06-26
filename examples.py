#!/usr/bin/env python3
"""
Example: Using spectrum analyzer components programmatically.
Shows how to:
- Generate test signals
- Perform FFT analysis
- Compute signal metrics
- Create custom analysis workflows
"""

import numpy as np
import matplotlib.pyplot as plt
from fft_processor import FFTEngine, SignalMetrics, SpectrogramBuffer
from config import ConfigManager


def example_1_simple_fft():
    """Example 1: Basic FFT of a single sine wave."""
    
    print("\n" + "="*60)
    print("Example 1: Simple FFT of 100 kHz Sine Wave")
    print("="*60)
    
    # Configuration
    sample_rate = 1_000_000  # 1 MHz
    duration = 0.01  # 10 ms
    signal_freq = 100_000  # 100 kHz (below Nyquist for 1 MHz sample rate)
    
    # Generate test signal
    num_samples = int(sample_rate * duration)
    t = np.arange(num_samples) / sample_rate
    signal = np.sin(2 * np.pi * signal_freq * t)
    
    # Create FFT engine
    fft_engine = FFTEngine(
        fft_size=4096,
        sample_rate=sample_rate,
        window_type="hann",
    )
    
    # Compute FFT
    frequencies, magnitude = fft_engine.compute_fft(signal[:4096])
    
    # Find peak
    peaks = SignalMetrics.find_peak_frequency(frequencies, magnitude, num_peaks=1)
    peak_freq, peak_mag = peaks[0]
    
    # Display results
    print(f"Signal: {signal_freq / 1e3:.1f} kHz sine wave")
    print(f"Sample Rate: {sample_rate / 1e6:.1f} MHz")
    print(f"Duration: {duration * 1000:.1f} ms")
    print(f"FFT Size: 4096 points")
    print(f"Frequency Resolution: {sample_rate / 4096 / 1000:.2f} kHz/bin")
    print()
    print(f"Detected Peak Frequency: {peak_freq / 1e3:.3f} kHz")
    print(f"Detected Peak Magnitude: {peak_mag:.3f} V")
    print(f"Peak Error: {abs(peak_freq - signal_freq) / signal_freq * 100:.2f}%")


def example_2_multi_frequency():
    """Example 2: Signal with multiple frequency components."""
    
    print("\n" + "="*60)
    print("Example 2: Multi-Frequency Signal (1, 5, 15 MHz)")
    print("="*60)
    
    sample_rate = 50_000_000  # 50 MHz
    duration = 0.001  # 1 ms
    
    num_samples = int(sample_rate * duration)
    t = np.linspace(0, duration, num_samples)
    
    # Signal with 3 frequency components
    signal = (
        1.0 * np.sin(2 * np.pi * 1e6 * t) +      # 1 MHz, amplitude 1.0
        0.5 * np.sin(2 * np.pi * 5e6 * t) +      # 5 MHz, amplitude 0.5
        0.2 * np.sin(2 * np.pi * 15e6 * t)       # 15 MHz, amplitude 0.2
    )
    
    # FFT analysis
    fft_engine = FFTEngine(
        fft_size=4096,
        sample_rate=sample_rate,
        window_type="hann",
    )
    
    frequencies, magnitude = fft_engine.compute_fft(signal[:4096])
    
    # Find top 3 peaks
    peaks = SignalMetrics.find_peak_frequency(frequencies, magnitude, num_peaks=3)
    
    print("Components and Detected Peaks:")
    print()
    
    expected_freqs = [1e6, 5e6, 15e6]
    expected_mags = [1.0, 0.5, 0.2]
    
    for i, ((peak_freq, peak_mag), expected_freq, expected_mag) in enumerate(
        zip(peaks, expected_freqs, expected_mags)
    ):
        print(f"Component {i+1}:")
        print(f"  Expected: {expected_freq / 1e6:.1f} MHz, magnitude {expected_mag:.1f}")
        print(f"  Detected: {peak_freq / 1e6:.3f} MHz, magnitude {peak_mag:.3f}")
        print(f"  Error: {abs(peak_freq - expected_freq) / expected_freq * 100:.2f}%")
        print()


def example_3_power_spectrum():
    """Example 3: Power Spectral Density (PSD) analysis."""
    
    print("\n" + "="*60)
    print("Example 3: Power Spectral Density (PSD)")
    print("="*60)
    
    sample_rate = 1_000_000  # 1 MHz
    duration = 0.01  # 10 ms
    
    num_samples = int(sample_rate * duration)
    t = np.linspace(0, duration, num_samples)
    
    # Signal with noise
    signal = np.sin(2 * np.pi * 100e3 * t) + 0.1 * np.random.randn(num_samples)
    
    fft_engine = FFTEngine(
        fft_size=4096,
        sample_rate=sample_rate,
        window_type="hann",
    )
    
    frequencies, power_db = fft_engine.compute_power_spectrum(signal[:4096])
    
    print(f"Signal: 100 kHz sine + noise (SNR ~10 dB)")
    print(f"Sample Rate: {sample_rate / 1e6:.1f} MHz")
    print()
    
    # Statistics
    max_power_idx = np.argmax(power_db)
    peak_power_freq = frequencies[max_power_idx]
    peak_power = power_db[max_power_idx]
    
    # Noise floor (average of frequencies away from peak)
    noise_floor = np.mean(power_db[power_db < peak_power - 10])
    
    print(f"Peak Power Frequency: {peak_power_freq / 1e3:.1f} kHz")
    print(f"Peak Power (dB): {peak_power:.1f} dB")
    print(f"Estimated Noise Floor: {noise_floor:.1f} dB")
    print(f"Estimated SNR: {peak_power - noise_floor:.1f} dB")


def example_4_spectrogram():
    """Example 4: Time-frequency analysis (spectrogram/waterfall)."""
    
    print("\n" + "="*60)
    print("Example 4: Spectrogram (Time-Frequency)")
    print("="*60)
    
    sample_rate = 1_000_000  # 1 MHz
    duration = 0.1  # 100 ms
    
    num_samples = int(sample_rate * duration)
    t = np.linspace(0, duration, num_samples)
    
    # Frequency-swept signal (chirp)
    start_freq = 100e3  # 100 kHz
    end_freq = 500e3    # 500 kHz
    
    freq_sweep = np.linspace(start_freq, end_freq, num_samples)
    phase = 2 * np.pi * np.cumsum(freq_sweep) / sample_rate
    signal = np.sin(phase)
    
    # FFT with overlap for spectrogram
    fft_engine = FFTEngine(
        fft_size=4096,
        sample_rate=sample_rate,
        window_type="hann",
        overlap=0.75,
    )
    
    spectrogram_buffer = SpectrogramBuffer(max_frames=50)
    
    # Process signal frame by frame
    hop_size = fft_engine.hop_size
    frame_count = 0
    
    for i in range(0, len(signal) - 4096, hop_size):
        frame = signal[i:i+4096]
        freqs, magnitude = fft_engine.compute_fft(frame)
        spectrogram_buffer.add_frame(magnitude, timestamp=i / sample_rate)
        frame_count += 1
    
    print(f"Signal: Frequency sweep from 100 kHz to 500 kHz")
    print(f"Duration: {duration * 1000:.1f} ms")
    print(f"FFT Size: 4096, Overlap: 75%")
    print(f"Frames processed: {frame_count}")
    print()
    
    stats = spectrogram_buffer.get_statistics()
    print(f"Spectrogram Buffer Statistics:")
    print(f"  Frames in buffer: {stats['frames_buffered']}")
    print(f"  Total frames processed: {stats['total_frames']}")
    print(f"  Buffer capacity: {stats['capacity']}")


def example_5_thd_estimation():
    """Example 5: THD (Total Harmonic Distortion) estimation."""
    
    print("\n" + "="*60)
    print("Example 5: THD Estimation")
    print("="*60)
    
    sample_rate = 1_000_000  # 1 MHz
    duration = 0.01  # 10 ms
    
    num_samples = int(sample_rate * duration)
    t = np.linspace(0, duration, num_samples)
    
    # Fundamental + harmonics (simulating distorted waveform)
    fundamental_freq = 100e3  # 100 kHz
    signal = (
        1.0 * np.sin(2 * np.pi * fundamental_freq * t) +         # 100 kHz
        0.1 * np.sin(2 * np.pi * 2 * fundamental_freq * t) +     # 2nd harmonic
        0.05 * np.sin(2 * np.pi * 3 * fundamental_freq * t)      # 3rd harmonic
    )
    
    fft_engine = FFTEngine(
        fft_size=4096,
        sample_rate=sample_rate,
        window_type="hann",
    )
    
    frequencies, magnitude = fft_engine.compute_fft(signal[:4096])
    
    # Estimate THD
    thd = SignalMetrics.estimate_thd(
        frequencies,
        magnitude,
        fundamental_freq=fundamental_freq,
        freq_tolerance=1000,  # 1 kHz tolerance
    )
    
    print(f"Fundamental: 100 kHz with 10% 2nd + 5% 3rd harmonic")
    print(f"Estimated THD: {thd:.2f}%")
    print(f"(Theoretical: ~11.2%)")


def example_6_using_config():
    """Example 6: Using configuration presets."""
    
    print("\n" + "="*60)
    print("Example 6: Configuration Presets")
    print("="*60)
    
    cfg = ConfigManager()
    
    print("\nAvailable presets:")
    for preset_name in cfg._presets.keys():
        print(f"  - {preset_name}")
    
    # Load RF preset
    cfg.load_preset("rf_analysis")
    
    print(f"\nLoaded 'rf_analysis' preset:")
    print(f"  Sample Rate: {cfg.adc.sample_rate / 1e6:.1f} MHz")
    print(f"  Buffer Size: {cfg.adc.buffer_size} samples")
    print(f"  FFT Size: {cfg.fft.fft_size}")
    print(f"  FFT Window: {cfg.fft.window_type}")
    print(f"  Frequency Range: 0 – {cfg.fft.frequency_range_end / 1e6:.1f} MHz")
    
    # Modify and save
    cfg.adc.sample_rate = 5_000_000  # 5 MHz
    cfg.save_config("custom_rf.json")
    
    print(f"\nModified and saved as 'custom_rf.json'")


def main():
    """Run all examples."""
    
    print("\n")
    print("╔" + "═" * 58 + "╗")
    print("║" + " Spectrum Analyzer - Programmatic Examples".ljust(58) + "║")
    print("╚" + "═" * 58 + "╝")
    
    try:
        example_1_simple_fft()
        example_2_multi_frequency()
        example_3_power_spectrum()
        example_4_spectrogram()
        example_5_thd_estimation()
        example_6_using_config()
        
        print("\n" + "="*60)
        print("All examples completed successfully!")
        print("="*60)
        print("\nNext: Run the full GUI application with: python3 main.py")
    
    except Exception as e:
        print(f"\nError running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
