"""
Configuration and settings management for PC-based spectrum analyzer.
Handles sampling parameters, presets, and UI preferences.
"""

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, Dict, Any


@dataclass
class ADCConfig:
    """ADC sampling configuration."""
    sample_rate: int = 1_000_000  # Hz (1 MHz default; Red Pitaya decimates from 125 MHz)
    buffer_size: int = 4096  # Samples per acquisition
    input_impedance: str = "1M"  # "1M" or "50"
    attenuation: float = 1.0  # Voltage divider: 1.0 (1x) or 10.0 (10x)


@dataclass
class FFTConfig:
    """FFT processing configuration."""
    window_type: str = "hann"  # "hann", "hamming", "blackman", "rectangular"
    fft_size: int = 4096  # Points for FFT (can be larger than buffer for zero-padding)
    overlap: float = 0.5  # Overlap ratio for real-time windowing (0-1)
    frequency_range_start: int = 0  # Hz
    frequency_range_end: int = 30_000_000  # Hz (30 MHz)


@dataclass
class StreamingConfig:
    """Real-time data streaming configuration."""
    mode: str = "batch"  # "batch" or "streaming"
    buffer_depth: int = 10  # Number of FFT frames to keep in memory
    update_rate: int = 30  # Hz (visualization refresh rate)


@dataclass
class VisualizationConfig:
    """Visualization and UI configuration."""
    plot_type: str = "magnitude"  # "magnitude", "power", "log"
    colormap: str = "viridis"  # For waterfall
    show_phase: bool = True
    show_waterfall: bool = True
    show_metrics: bool = True
    theme: str = "dark"  # "dark" or "light"


@dataclass
class RedPitayaConfig:
    """Red Pitaya board connection settings."""
    host: str = "192.168.1.100"  # IP address or hostname
    port: int = 22  # SSH port
    username: str = "root"
    password: Optional[str] = None
    use_key_file: bool = False
    key_file_path: Optional[str] = None
    connection_timeout: int = 10  # seconds


class ConfigManager:
    """
    Manages application configuration with preset support and persistence.
    
    Usage:
        config = ConfigManager()
        config.load_preset("audio_analysis")
        config.adc.sample_rate = 44100
        config.save_config("my_setup.json")
    """
    
    def __init__(self, config_dir: Optional[str] = None):
        """
        Initialize ConfigManager.
        
        Args:
            config_dir: Directory for saving configs. Defaults to ~/.spectrum_analyzer/
        """
        self.config_dir = Path(config_dir or Path.home() / ".spectrum_analyzer")
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize all config sections
        self.adc = ADCConfig()
        self.fft = FFTConfig()
        self.streaming = StreamingConfig()
        self.visualization = VisualizationConfig()
        self.redpitaya = RedPitayaConfig()
        
        self._presets = self._init_presets()
    
    def _init_presets(self) -> Dict[str, Dict[str, Any]]:
        """Initialize built-in presets."""
        return {
            "audio_analysis": {
                "adc": {"sample_rate": 44100, "buffer_size": 2048},
                "fft": {"fft_size": 2048, "frequency_range_end": 22050},
                "streaming": {"mode": "streaming"},
            },
            "rf_analysis": {
                "adc": {"sample_rate": 10_000_000, "buffer_size": 8192},
                "fft": {"fft_size": 8192, "frequency_range_end": 30_000_000},
                "streaming": {"mode": "streaming"},
            },
            "test_signal": {
                "adc": {"sample_rate": 1_000_000, "buffer_size": 4096},
                "fft": {"fft_size": 4096, "window_type": "hann"},
                "streaming": {"mode": "batch"},
            },
            "high_resolution": {
                "adc": {"sample_rate": 125_000, "buffer_size": 16384},
                "fft": {"fft_size": 16384, "overlap": 0.75},
                "streaming": {"mode": "streaming", "update_rate": 10},
            },
        }
    
    def load_preset(self, preset_name: str) -> None:
        """
        Load a built-in preset configuration.
        
        Args:
            preset_name: Name of preset ("audio_analysis", "rf_analysis", etc.)
            
        Raises:
            ValueError: If preset doesn't exist
        """
        if preset_name not in self._presets:
            raise ValueError(
                f"Unknown preset '{preset_name}'. "
                f"Available: {list(self._presets.keys())}"
            )
        
        preset = self._presets[preset_name]
        
        if "adc" in preset:
            for key, value in preset["adc"].items():
                setattr(self.adc, key, value)
        if "fft" in preset:
            for key, value in preset["fft"].items():
                setattr(self.fft, key, value)
        if "streaming" in preset:
            for key, value in preset["streaming"].items():
                setattr(self.streaming, key, value)
        if "visualization" in preset:
            for key, value in preset["visualization"].items():
                setattr(self.visualization, key, value)
    
    def save_config(self, filename: str) -> Path:
        """
        Save current configuration to JSON file.
        
        Args:
            filename: Name of config file (e.g., "my_setup.json")
            
        Returns:
            Path to saved file
        """
        filepath = self.config_dir / filename
        
        config_data = {
            "adc": asdict(self.adc),
            "fft": asdict(self.fft),
            "streaming": asdict(self.streaming),
            "visualization": asdict(self.visualization),
            "redpitaya": asdict(self.redpitaya),
        }
        
        with open(filepath, "w") as f:
            json.dump(config_data, f, indent=2)
        
        return filepath
    
    def load_config(self, filename: str) -> None:
        """
        Load configuration from JSON file.
        
        Args:
            filename: Name of config file in config directory
            
        Raises:
            FileNotFoundError: If file doesn't exist
        """
        filepath = self.config_dir / filename
        
        if not filepath.exists():
            raise FileNotFoundError(f"Config file not found: {filepath}")
        
        with open(filepath, "r") as f:
            config_data = json.load(f)
        
        if "adc" in config_data:
            for key, value in config_data["adc"].items():
                setattr(self.adc, key, value)
        if "fft" in config_data:
            for key, value in config_data["fft"].items():
                setattr(self.fft, key, value)
        if "streaming" in config_data:
            for key, value in config_data["streaming"].items():
                setattr(self.streaming, key, value)
        if "visualization" in config_data:
            for key, value in config_data["visualization"].items():
                setattr(self.visualization, key, value)
        if "redpitaya" in config_data:
            for key, value in config_data["redpitaya"].items():
                setattr(self.redpitaya, key, value)
    
    def list_saved_configs(self) -> list:
        """List all saved configuration files."""
        return [f.name for f in self.config_dir.glob("*.json")]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert current configuration to dictionary."""
        return {
            "adc": asdict(self.adc),
            "fft": asdict(self.fft),
            "streaming": asdict(self.streaming),
            "visualization": asdict(self.visualization),
            "redpitaya": asdict(self.redpitaya),
        }


if __name__ == "__main__":
    # Example usage
    cfg = ConfigManager()
    
    # Load and show presets
    print("Available presets:", list(cfg._presets.keys()))
    
    # Load audio preset
    cfg.load_preset("audio_analysis")
    print(f"Audio preset sample rate: {cfg.adc.sample_rate} Hz")
    
    # Modify and save
    cfg.adc.buffer_size = 1024
    cfg.save_config("audio_test.json")
    print(f"Config saved to {cfg.config_dir / 'audio_test.json'}")
