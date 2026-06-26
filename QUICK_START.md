# Quick Start Guide

## 1. Installation (5 minutes)

```bash
# Navigate to project directory
cd "/Users/avinash/Desktop/PC-Based spectrum Analyzer"

# Create Python virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Verify setup
python3 test_setup.py
```

Expected output: "✓ All checks passed!"

## 2. Red Pitaya Setup

### Find Red Pitaya IP Address

Option A: Check your router's DHCP client list
Option B: Use network scan:
```bash
# On macOS/Linux
nmap -sn 192.168.1.0/24 | grep -i "red\|pitaya"

# Or connect directly with default IP (if on same subnet)
ping 192.168.1.100
```

### SSH into Red Pitaya (optional, for debugging)

```bash
ssh root@192.168.1.100
# Password: root (default)
```

## 3. Launch the Application

```bash
python3 main.py
```

### First-Time Setup

1. **Red Pitaya Tab**
   - Enter IP: `192.168.1.100`
   - Username: `root`
   - Password: `root`
   - Click **Connect**
   - Status: "Connected to Red Pitaya..."

2. **Acquisition Tab**
   - Mode: Select **Streaming**
   - Click **▶ Start**
   - Wait for dashboard to show data

3. **FFT Tab** (optional)
   - Window: **hann** (default)
   - FFT Size: **4096** (good for most signals)
   - Overlap: **50%** (balance between speed and resolution)

4. **Frequency Tab**
   - Presets: Click **RF (0-30MHz)**
   - Or manually set start/end frequencies

5. **Observe Results**
   - Spectrum plot (top-left): Shows magnitude vs frequency
   - Phase plot (top-right): Shows phase spectrum
   - Waterfall (bottom-left): Time-frequency representation
   - Metrics (bottom-right): Peak frequency, power, etc.

## 4. Common Tasks

### Analyze a Specific Signal

1. Apply input signal to Red Pitaya ADC input
2. Adjust frequency range to focus on signal band
3. Adjust FFT size:
   - **Larger (8192+)**: Better frequency resolution
   - **Smaller (256-1024)**: Faster updates
4. Change window type if seeing spectral leakage:
   - **Hann/Hamming**: General purpose
   - **Blackman**: Best sidelobe attenuation
   - **Rectangular**: Narrowest main lobe (use carefully)

### Record Data

1. Click **Recording & File** tab
2. Enter filename (e.g., "test_signal")
3. Click **● Record**
4. Let acquisition run (saves to memory)
5. Click **⏹ Stop Record**
6. Click **Save** to write to disk (future: HDF5 format)

### Test with Synthetic Signal

If you don't have a real signal:
1. Use a signal generator connected to Red Pitaya input
2. Or modify `fft_processor.py` test code to generate synthetic waveforms

Example: 10 MHz sine + noise
```python
import numpy as np
t = np.linspace(0, 0.01, 10000)
signal = np.sin(2 * np.pi * 10e6 * t) + 0.1 * np.random.randn(10000)
```

## 5. Troubleshooting

### "Connection Failed" Error

**Problem:** Can't reach Red Pitaya
- **Solution 1:** Check IP address (ping 192.168.1.100)
- **Solution 2:** Check SSH is enabled on Red Pitaya
- **Solution 3:** Try power cycling the board

### No Data in Dashboard

**Problem:** Application runs but no spectrum shown
- **Solution 1:** Verify ADC is receiving signal (check input voltage)
- **Solution 2:** Lower sample rate (try 1 MHz first)
- **Solution 3:** Check Red Pitaya ADC configuration in application logs

### Slow Performance

**Problem:** Freezing or laggy updates
- **Solution 1:** Reduce FFT size (4096 → 2048)
- **Solution 2:** Disable spectrogram plot temporarily
- **Solution 3:** Lower visualization update rate

### High CPU Usage

**Problem:** Application consuming excessive CPU
- **Solution 1:** Reduce FFT overlap (50% → 25%)
- **Solution 2:** Disable phase plot if not needed
- **Solution 3:** Reduce spectrogram buffer depth

## 6. Key Controls Reference

| Component | Function |
|-----------|----------|
| **Spectrum Plot** | Magnitude response (V vs Hz) |
| **Phase Plot** | Phase angle (radians vs Hz) |
| **Waterfall** | 3D time-frequency (spectrogram) |
| **Metrics** | Peak freq, power, SNR, THD |
| **Start/Stop** | Begin/end data acquisition |
| **Mode** | Streaming (real-time) or Batch |
| **FFT Size** | Resolution vs update speed tradeoff |
| **Window** | Spectral leakage reduction |
| **Frequency Range** | Zoom in/out on spectrum |

## 7. Next Steps

- Explore FFT window types for your signal
- Experiment with different frequency ranges
- Try recording and comparing different test signals
- Read `README.md` for detailed documentation

## Advanced: Custom Presets

Edit `config.py` to add custom presets:

```python
self._presets["my_test"] = {
    "adc": {"sample_rate": 5_000_000, "buffer_size": 8192},
    "fft": {"fft_size": 8192, "window_type": "blackman"},
    "streaming": {"mode": "streaming", "update_rate": 20},
}
```

Then load with:
```python
config.load_preset("my_test")
```

---

**Questions?** Refer to README.md or Red Pitaya documentation.
