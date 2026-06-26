# PC-Based Spectrum Analyzer with Red Pitaya STEM122-16

A Python-based real-time spectrum analyzer application that interfaces with a Red Pitaya STEM122-16 board for signal acquisition and performs FFT analysis on a PC/Mac.

## Overview

**Architecture:**
- **Red Pitaya STEM122-16**: Samples analog signals and converts to digital data (0–30 MHz)
- **PC/Mac Application**: Receives data, applies FFT with windowing, computes signal metrics, and displays spectrum, phase, and waterfall plots

**Key Features:**
- Real-time FFT processing with configurable windowing
- Live spectrum, phase, and spectrogram (waterfall) visualization
- Signal metrics: peak frequency, power, SNR, THD estimation
- Batch and streaming acquisition modes
- Data recording and playback
- Configurable frequency range and sampling parameters
- Red Pitaya connection management via SCPI TCP

## System Requirements

- **Hardware:**
  - Red Pitaya STEM122-16 board (or compatible model)
  - PC/Mac with Python 3.9+ and at least 4 GB RAM
  - Ethernet connection between Red Pitaya and PC (low-latency LAN recommended)

- **Software:**
  - Python 3.9 or higher
  - Dependencies listed in `requirements.txt`

## Installation

### 1. Set Up Python Environment

**Option A: Using venv (Recommended)**
```bash
cd "/Users/avinash/Desktop/PC-Based spectrum Analyzer"
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
# or on Windows: venv\Scripts\activate
```

**Option B: Using conda**
```bash
conda create -n spectrum-analyzer python=3.11
conda activate spectrum-analyzer
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Verify Installation

Test that all modules load correctly:
```bash
python3 -c "import numpy, scipy, pyqtgraph; print('Dependencies OK')"
```

## Usage

### Starting the Application

```bash
python3 main.py
```

This opens the main GUI window with controls and visualization dashboard.

### Workflow

1. **Connect to Red Pitaya**
   - Go to "Red Pitaya" tab
   - Enter board IP address (default: 192.168.1.100)
   - Enter SCPI port (default: 5000)
   - Click "Connect"
   - Status bar shows connection status

2. **Configure Acquisition**
   - Go to "Acquisition" tab
   - Select mode: "Streaming" (real-time) or "Batch" (fixed capture)
   - Set sample rate in "Red Pitaya" tab
   - Adjust FFT settings: window type, FFT size, overlap

3. **Set Frequency Range**
   - Go to "Frequency" tab
   - Use presets or manually set start/end frequencies
   - Affects zoom level on spectrum plot

4. **Start Acquisition**
   - Click "▶ Start" button in "Acquisition" tab
   - Dashboard updates with live spectrum, phase, and waterfall plots
   - Metrics panel shows signal statistics

5. **Record Data (Optional)**
   - Click "● Record" in "Recording & File" tab
   - Data is buffered in memory
   - Click "⏹ Stop Record" to finish
   - Use "Save" to write to file (HDF5 format, future enhancement)

6. **Stop and Disconnect**
   - Click "⏹ Stop" to end acquisition
   - Click "Disconnect" to close Red Pitaya connection

## Configuration

### Built-in Presets

Presets are available for common use cases:

- **audio_analysis**: 44.1 kHz sample rate, optimized for audio signals
- **rf_analysis**: 10 MHz sample rate, for RF signals up to 30 MHz
- **test_signal**: 1 MHz rate, good for synthetic test signals
- **high_resolution**: 125 kHz rate with 75% FFT overlap for high frequency resolution

Load a preset programmatically:
```python
from config import ConfigManager
cfg = ConfigManager()
cfg.load_preset("rf_analysis")
```

### Custom Configuration

Edit `config.py` to modify:
- Default ADC parameters (sample rate, impedance, attenuation)
- FFT window type and size
- Visualization settings (color schemes, plot types)
- Red Pitaya connection defaults

Or save/load configurations from the "Recording & File" tab.

## Red Pitaya Setup

### Prerequisites on Red Pitaya

1. **SCPI Access**
   - Red Pitaya provides a SCPI TCP endpoint (typically port 5000)
   - Configure host IP and SCPI port in the app
   - IP address: Check your network or DHCP settings

2. **ADC Application**
   - Red Pitaya has built-in acquisition applications
   - This tool uses SCPI commands or the `rp.py` Python library
   - Ensure Red Pitaya firmware is updated

3. **Data Streaming**
   - For real-time streaming, Red Pitaya needs to send data via Ethernet
   - Configure UDP (low-latency) or TCP (reliable) reception in the app
   - Default UDP port: 5000, TCP port: 5001

### Red Pitaya Configuration Commands

Example SCPI connectivity check:
```bash
# Verify SCPI port is reachable
nc -vz 192.168.1.100 5000
```

### SCPI Command Reference

The application sends SCPI commands to configure the ADC:

- `:ACQ:START` – Start acquisition
- `:ACQ:STOP` – Stop acquisition
- `:ACQ:SOUR1:DATA?` – Read channel 1 data
- `:ACQ:SAMP:RATE?` – Query sample rate

Refer to Red Pitaya's official documentation for complete SCPI command set.

## Module Overview

- **main.py** – Application entry point; coordinates all components
- **red_pitaya_interface.py** – SSH communication with Red Pitaya, ADC control
- **data_stream.py** – UDP/TCP data reception and buffering
- **config.py** – Configuration management with presets
- **fft_processor.py** – FFT computation, windowing, spectrogram generation
- **visualization.py** – PyQtGraph-based real-time plotting (spectrum, phase, waterfall)
- **ui_controls.py** – Control widgets (tabs, buttons, input fields)

## Performance Considerations

### Sample Rate & Decimation

- Red Pitaya's native ADC rate: 125 MHz
- Data rate: 125 MHz × 16-bit = ~250 MB/s (exceeds typical Ethernet bandwidth)
- **Solution**: Use Red Pitaya's on-board decimation filter
  - 1 MHz: ~30 MB/s (manageable over LAN)
  - 10 MHz: ~300 MB/s (requires low-latency setup)

### Real-Time Latency

- FFT computation latency: ~10–50 ms at typical settings
- Visualization update rate: 30 Hz (adjustable in "Acquisition" tab)
- For latency-critical applications, reduce FFT size or sample rate

### Memory Usage

- Spectrogram buffer (100 frames × 2048 bins): ~800 KB
- Circular buffer (10 frames × 4096 samples): ~160 KB
- Total: Minimal overhead for typical setups

## Troubleshooting

### Connection Issues

**"Failed to connect to Red Pitaya"**
- Check IP address and SSH port
- Verify Red Pitaya is on the same network
- Test: `ping 192.168.1.100`
- Try resetting Red Pitaya power

**"Connection test failed"**
- Ensure SSH credentials are correct
- Check firewall settings
- Test manual SSH: `ssh root@192.168.1.100`

### Data Acquisition Issues

**"No data displayed after Start"**
- Verify Red Pitaya ADC is running (check logs)
- Check sample rate doesn't exceed available bandwidth
- Try lower sample rate (e.g., 1 MHz) first

**"FFT computation errors"**
- Ensure FFT size is a power of 2
- Check that sample buffer has enough data
- Review FFT window type selection

### Performance Issues

**"Freezing or slow updates"**
- Reduce FFT size or spectrogram buffer depth
- Lower visualization update rate
- Reduce sample rate for faster processing

**"High CPU usage"**
- Disable spectrogram plot if not needed
- Reduce overlay percentage (less window computation)
- Lower display refresh rate

## Future Enhancements

- [ ] HDF5 file I/O for data recording/playback
- [ ] Averaging modes for noise reduction
- [ ] Peak hold and min/max display modes
- [ ] Marker tracking for frequency measurements
- [ ] Export spectrum to CSV
- [ ] Multi-channel analysis (if Red Pitaya has multiple ADCs)
- [ ] Hardware calibration support

## License

This project is provided as-is for educational and research purposes.

## Support

For Red Pitaya-specific issues, refer to:
- [Red Pitaya Official Documentation](https://redpitaya.com/documentation/)
- [Red Pitaya Community Forum](https://forum.redpitaya.com/)

For Python/PyQt issues:
- [PyQtGraph Documentation](http://www.pyqtgraph.org/)
- [PyQt6 Documentation](https://www.riverbankcomputing.com/static/Docs/PyQt6/)

---

**Author**: Created for PC-Based Spectrum Analysis  
**Date**: April 2026  
**Version**: 1.0.0
