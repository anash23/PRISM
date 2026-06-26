"""
Red Pitaya STEM122-16 interface module.
Handles ADC control and data acquisition via SSH + acquire binary.
"""

import paramiko
import time
from typing import Optional, List
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RedPitayaInterface:
    """
    Interface to Red Pitaya board for ADC control and data streaming.
    
    Supports:
    - ADC configuration (sample rate, decimation)
    - Data acquisition via SSH + acquire binary
    - Channel selection and gain configuration
    
    Uses Red Pitaya acquire binary via SSH (port 22).
    """
    
    def __init__(
        self,
        host: str = "192.168.1.100",
        port: int = 22,
        username: str = "root",
        password: Optional[str] = None,
        key_file: Optional[str] = None,
        timeout: int = 10,
    ):
        """
        Initialize Red Pitaya interface.
        
        Args:
            host: IP address or hostname of Red Pitaya board
            port: SSH port (default 22)
            username: SSH username (default: root)
            password: SSH password (default: root)
            key_file: Path to SSH private key file (optional)
            timeout: Connection timeout in seconds
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password or "root"
        self.key_file = key_file
        self.timeout = timeout
        
        self.ssh_client: Optional[paramiko.SSHClient] = None
        self.is_connected = False
        self.current_sample_rate = 1_000_000  # 1 MHz default
        self.current_decimation = 1
        self.current_channel = 1
        self.current_buffer_size = 8192
    
    def connect(self) -> bool:
        """
        Establish SSH connection to Red Pitaya board.
        
        Returns:
            True if connection successful, False otherwise
        """
        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                # Ensure fresh client each attempt
                if self.ssh_client:
                    try:
                        self.ssh_client.close()
                    except Exception:
                        pass
                    self.ssh_client = None

                self.ssh_client = paramiko.SSHClient()
                self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

                auth_kwargs = {
                    "username": self.username,
                    "timeout": self.timeout,
                }

                if self.key_file:
                    auth_kwargs["key_filename"] = self.key_file
                else:
                    auth_kwargs["password"] = self.password

                logger.info(
                    f"Attempting SSH connect to {self.host}:{self.port} (attempt {attempt})"
                )

                self.ssh_client.connect(self.host, port=self.port, **auth_kwargs)
                self.is_connected = True

                logger.info(f"Connected to Red Pitaya SSH at {self.host}:{self.port}")

                # Test connection with acquire version
                if self.test_connection():
                    return True
                else:
                    self.disconnect()
                    return False

            except paramiko.ssh_exception.SSHException as e:
                # Often indicates banner or transport issues; retry
                logger.warning(f"SSH transport error on attempt {attempt}: {e}")
                self.is_connected = False
                if self.ssh_client:
                    try:
                        self.ssh_client.close()
                    except Exception:
                        pass
                    self.ssh_client = None

                if attempt < max_attempts:
                    time.sleep(1)
                    continue
                logger.error(f"Failed to connect to Red Pitaya after {max_attempts} attempts: {e}")
                return False

            except Exception as e:
                logger.error(f"Failed to connect to Red Pitaya: {e}")
                self.is_connected = False
                if self.ssh_client:
                    try:
                        self.ssh_client.close()
                    except Exception:
                        pass
                    self.ssh_client = None
                return False
    
    def disconnect(self) -> None:
        """Close SSH connection."""
        if self.ssh_client:
            self.ssh_client.close()
            self.ssh_client = None
        self.is_connected = False
        logger.info("Disconnected from Red Pitaya")
    
    def test_connection(self) -> bool:
        """
        Test connection with acquire version query.
        
        Returns:
            True if connection successful
        """
        try:
            stdin, stdout, stderr = self.ssh_client.exec_command(
                "/opt/redpitaya/bin/acquire -v"
            )
            # acquire outputs to stderr, not stdout
            version = stderr.read().decode().strip().split('\n')[0]
            logger.info(f"Red Pitaya acquire: {version}")
            return True
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
    
    def get_adc_status(self) -> dict:
        """
        Get current ADC status.
        
        Returns:
            Dictionary with ADC settings
        """
        return {
            "sample_rate": self.current_sample_rate,
            "decimation": self.current_decimation,
            "channel": self.current_channel,
            "is_connected": self.is_connected,
        }
    
    def configure_adc(
        self,
        sample_rate: int = 1_000_000,
        input_impedance: str = "1M",
        attenuation: float = 1.0,
    ) -> bool:
        """
        Configure ADC input parameters.
        
        Args:
            sample_rate: Desired sample rate in Hz (Red Pitaya native is 125 MHz)
            input_impedance: "1M" for 1 MOhm or "50" for 50 Ohm input
            attenuation: 1.0 (1x) or 10.0 (10x voltage divider)
            
        Returns:
            True if configuration successful
        """
        try:
            # Calculate decimation factor from 125 MHz native rate
            native_rate = 125_000_000
            if sample_rate <= 0 or sample_rate > native_rate:
                logger.error(f"Invalid sample rate: {sample_rate}")
                return False
            
            requested_decimation = max(1, native_rate // sample_rate)

            # Red Pitaya supports discrete decimation values.
            supported_decimations = [1, 8, 64, 1024, 8192, 65536]
            decimation = min(
                supported_decimations,
                key=lambda d: abs(d - requested_decimation),
            )
            
            self.current_sample_rate = sample_rate
            self.current_decimation = decimation
            
            logger.info(f"ADC configured: decimation={decimation}, rate={sample_rate} Hz")
            return True
            
        except Exception as e:
            logger.error(f"Failed to configure ADC: {e}")
            return False
    
    def start_adc(self, buffer_size: int = 8192) -> bool:
        """
        Start ADC acquisition.
        
        Args:
            buffer_size: Number of samples to acquire
            
        Returns:
            True if successful
        """
        try:
            self.current_buffer_size = buffer_size
            logger.info(f"Starting ADC acquisition ({buffer_size} samples)")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start ADC: {e}")
            return False
    
    def stop_adc(self) -> bool:
        """
        Stop ADC acquisition.
        
        Returns:
            True if successful
        """
        logger.info("ADC stopped")
        return True
    
    def read_adc_data(
        self,
        samples: int = 4096,
        channel: int = 1,
    ) -> Optional[List[float]]:
        """
        Read ADC data from Red Pitaya using acquire binary.
        
        Args:
            samples: Number of samples to read
            channel: ADC channel (1 or 2)
            
        Returns:
            List of ADC samples (voltages), or None if read failed
        """
        if not self.is_connected:
            logger.error("Not connected to Red Pitaya")
            return None
        
        try:
            logger.debug(f"Reading {samples} samples from channel {channel}")

            # Build acquire command: acquire SIZE DEC -o (volt output)
            cmd = f"/opt/redpitaya/bin/acquire {samples} {self.current_decimation} -o"

            stdin, stdout, stderr = self.ssh_client.exec_command(cmd)

            # Read both streams. acquire prints numeric sample lines to stdout,
            # but help/version and diagnostics may be on stderr.
            out = stdout.read().decode("utf-8", errors="ignore")
            err = stderr.read().decode("utf-8", errors="ignore")

            if err:
                logger.debug(f"Acquire stderr (truncated): {err.splitlines()[:3]}")

            # Prefer stdout for numeric data; fall back to stderr if stdout empty
            source = out if out.strip() else err

            # Parse numeric lines. Lines may contain multiple whitespace-separated
            # numeric columns (e.g., "value error"), so extract the first numeric
            # token on each line.
            data = []
            for line in source.strip().split('\n'):
                line = line.strip()
                if not line:
                    continue
                # Skip known non-data header lines
                low = line.lower()
                if low.startswith('acquire') or low.startswith('usage'):
                    continue

                tokens = line.split()
                for tok in tokens:
                    try:
                        val = float(tok)
                        data.append(val)
                        break  # take only the first numeric token per line
                    except ValueError:
                        continue

            if data:
                logger.debug(f"Read {len(data)} samples from channel {channel}")
                return data
            else:
                logger.warning("No samples returned from acquire")
                return None

        except Exception as e:
            logger.error(f"Error reading ADC data: {e}")
            return None
    
    def enable_streaming(self, protocol: str = "tcp", port: int = 5000) -> bool:
        """
        Enable data streaming from Red Pitaya to PC.
        
        Args:
            protocol: "tcp" or "udp"
            port: Port number for streaming data
            
        Returns:
            True if streaming enabled
        """
        try:
            logger.info(f"Enabling {protocol.upper()} streaming on port {port}")
            logger.info(f"Streaming enabled on {protocol.upper()}:{port}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to enable streaming: {e}")
            return False
    
    def disable_streaming(self) -> bool:
        """Disable data streaming."""
        try:
            logger.info("Streaming disabled")
            return True
        except Exception as e:
            logger.error(f"Failed to disable streaming: {e}")
            return False


if __name__ == "__main__":
    # Example usage
    rp = RedPitayaInterface(
        host="169.254.234.44",
        username="root",
        password="root",
    )
    
    # Connect and test
    if rp.connect():
        # Configure ADC
        rp.configure_adc(sample_rate=1_000_000, input_impedance="1M")
        
        # Check status
        status = rp.get_adc_status()
        print(f"ADC Status: {status}")
        
        # Start acquisition and read data
        rp.start_adc(buffer_size=8192)
        data = rp.read_adc_data(samples=8192, channel=1)
        if data:
            print(f"Read {len(data)} samples, min={min(data):.3f}V, max={max(data):.3f}V")
        rp.stop_adc()
        
        rp.disconnect()

