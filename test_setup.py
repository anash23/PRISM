#!/usr/bin/env python3
"""
Installation verification and simple test script for spectrum analyzer.
Run this before running main.py to ensure all dependencies are installed.
"""

import sys
import importlib


def check_imports():
    """Verify all required packages can be imported."""
    
    required_packages = {
        "numpy": "NumPy (numerical computing)",
        "scipy": "SciPy (signal processing)",
        "pyqtgraph": "PyQtGraph (plotting)",
        "PyQt6": "PyQt6 (GUI framework)",
        "paramiko": "Paramiko (SSH client)",
        "matplotlib": "Matplotlib (plotting utilities)",
    }
    
    print("=" * 60)
    print("Spectrum Analyzer - Dependency Check")
    print("=" * 60)
    
    all_ok = True
    
    for package, description in required_packages.items():
        try:
            mod = importlib.import_module(package)
            version = getattr(mod, "__version__", "unknown")
            print(f"✓ {package:15} v{version:15} – {description}")
        except ImportError as e:
            print(f"✗ {package:15} MISSING           – {description}")
            print(f"  Error: {e}")
            all_ok = False
    
    print("=" * 60)
    
    if all_ok:
        print("✓ All dependencies installed successfully!")
        print("\nYou can now run: python3 main.py")
        return 0
    else:
        print("✗ Some dependencies are missing!")
        print("\nInstall missing packages with:")
        print("  pip install -r requirements.txt")
        return 1


def test_local_modules():
    """Test importing local application modules."""
    
    print("\n" + "=" * 60)
    print("Local Module Check")
    print("=" * 60)
    
    modules = [
        "config",
        "red_pitaya_interface",
        "data_stream",
        "fft_processor",
        "visualization",
        "ui_controls",
        "main",
    ]
    
    all_ok = True
    
    for module_name in modules:
        try:
            importlib.import_module(module_name)
            print(f"✓ {module_name}.py")
        except Exception as e:
            print(f"✗ {module_name}.py – Error: {e}")
            all_ok = False
    
    print("=" * 60)
    
    if all_ok:
        print("✓ All application modules loaded successfully!")
        return 0
    else:
        print("✗ Some modules have errors. Check the output above.")
        return 1


def test_fft_engine():
    """Simple FFT functionality test."""
    
    print("\n" + "=" * 60)
    print("FFT Engine Test")
    print("=" * 60)
    
    try:
        import numpy as np
        from fft_processor import FFTEngine, SignalMetrics
        
        # Create simple test signal within Nyquist limit
        sample_rate = 1_000_000  # 1 MHz sample rate
        duration = 0.01  # 10 ms
        num_samples = int(sample_rate * duration)
        
        t = np.arange(num_samples) / sample_rate
        signal_freq = 100_000  # 100 kHz (below Nyquist for 1 MHz sample rate)
        test_signal = np.sin(2 * np.pi * signal_freq * t)
        
        # Initialize FFT engine
        fft_engine = FFTEngine(
            fft_size=4096,
            sample_rate=sample_rate,
            window_type="hann",
        )
        
        # Compute FFT
        frequencies, magnitude = fft_engine.compute_fft(test_signal[:4096])
        
        # Find peak
        peaks = SignalMetrics.find_peak_frequency(frequencies, magnitude, num_peaks=1)
        peak_freq, peak_mag = peaks[0]
        
        print(f"Test Signal: {signal_freq / 1e3:.1f} kHz sine wave")
        print(f"Sample Rate: {sample_rate / 1e6:.1f} MHz")
        print(f"FFT Size: 4096 points")
        print(f"Peak Detected: {peak_freq / 1e3:.3f} kHz")
        print(f"Peak Magnitude: {peak_mag:.3f} V")
        
        # Check if peak is within 5% of expected frequency
        freq_error = abs(peak_freq - signal_freq) / signal_freq * 100
        
        if freq_error < 5.0:
            print(f"✓ Peak detection accurate (error: {freq_error:.2f}%)")
            print("✓ FFT Engine functional!")
            return 0
        else:
            print(f"✗ Peak detection error too large: {freq_error:.2f}%")
            return 1
    
    except Exception as e:
        print(f"✗ FFT Engine test failed: {e}")
        return 1


def main():
    """Run all checks."""
    
    print("\n")
    print("╔" + "═" * 58 + "╗")
    print("║" + " PC-Based Spectrum Analyzer - Setup Verification".ljust(58) + "║")
    print("╚" + "═" * 58 + "╝")
    
    # Run checks
    result1 = check_imports()
    
    if result1 == 0:
        result2 = test_local_modules()
        result3 = test_fft_engine() if result2 == 0 else 1
    else:
        result2 = 1
        result3 = 1
    
    # Summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    
    all_passed = (result1 == 0) and (result2 == 0) and (result3 == 0)
    
    if all_passed:
        print("✓ All checks passed!")
        print("\nNext steps:")
        print("1. Connect Red Pitaya board to your network")
        print("2. Configure Red Pitaya IP address in the app (default: 192.168.1.100)")
        print("3. Run: python3 main.py")
        return 0
    else:
        print("✗ Some checks failed. Review errors above.")
        print("\nCommon fixes:")
        print("- Install dependencies: pip install -r requirements.txt")
        print("- Ensure Python 3.9+: python3 --version")
        print("- Check file permissions in current directory")
        return 1


if __name__ == "__main__":
    sys.exit(main())
