"""
Network data streaming and buffering for real-time signal acquisition.
Handles UDP/TCP reception, frame synchronization, and circular buffering.
"""

import socket
import threading
import numpy as np
from collections import deque
from typing import Optional, Callable
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class NetworkBuffer:
    """
    Thread-safe circular buffer for streaming data from Red Pitaya.
    Maintains a sliding window of acquisition data for real-time processing.
    """
    
    def __init__(self, buffer_depth: int = 10, frame_size: int = 4096):
        """
        Initialize circular buffer.
        
        Args:
            buffer_depth: Number of frames to keep in memory
            frame_size: Samples per frame
        """
        self.buffer_depth = buffer_depth
        self.frame_size = frame_size
        
        # Circular buffer: deque with maxlen enforces automatic oldest removal
        self.frames = deque(maxlen=buffer_depth)
        self.timestamps = deque(maxlen=buffer_depth)
        
        self.lock = threading.Lock()
        self.frame_count = 0
        self.dropped_frames = 0
    
    def add_frame(self, data: np.ndarray, timestamp: float) -> None:
        """
        Add a frame to the buffer.
        
        Args:
            data: Numpy array of samples (shape: (frame_size,))
            timestamp: Acquisition timestamp
        """
        with self.lock:
            if len(self.frames) == self.buffer_depth:
                self.dropped_frames += 1
            
            self.frames.append(data.copy())
            self.timestamps.append(timestamp)
            self.frame_count += 1
    
    def get_latest_frame(self) -> Optional[np.ndarray]:
        """Get the most recent frame without removing it."""
        with self.lock:
            return self.frames[-1].copy() if self.frames else None
    
    def get_all_frames(self) -> tuple:
        """
        Get all frames as continuous array.
        
        Returns:
            Tuple of (stacked_data, timestamps)
        """
        with self.lock:
            if not self.frames:
                return None, None
            
            data = np.concatenate(list(self.frames))
            timestamps = list(self.timestamps)
            return data, timestamps
    
    def get_statistics(self) -> dict:
        """Get buffer statistics."""
        with self.lock:
            return {
                "frames_in_buffer": len(self.frames),
                "total_frames_received": self.frame_count,
                "dropped_frames": self.dropped_frames,
                "buffer_capacity": self.buffer_depth,
            }


class UDPDataReceiver:
    """
    Receives ADC data from Red Pitaya via UDP and manages buffering.
    Supports frame synchronization with start/end markers.
    """
    
    # Frame format:
    # [MARKER (4 bytes)] [FRAME_ID (4 bytes)] [DATA (variable)] [CHECKSUM (4 bytes)]
    FRAME_START_MARKER = 0xDEADBEEF
    FRAME_END_MARKER = 0xCAFEBABE
    HEADER_SIZE = 8  # Marker + Frame ID
    
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 5000,
        buffer_depth: int = 10,
        frame_size: int = 4096,
    ):
        """
        Initialize UDP receiver.
        
        Args:
            host: Listen address
            port: Listen port
            buffer_depth: Frames to keep in memory
            frame_size: Samples per frame
        """
        self.host = host
        self.port = port
        self.buffer = NetworkBuffer(buffer_depth, frame_size)
        self.frame_size = frame_size
        
        self.socket: Optional[socket.socket] = None
        self.is_listening = False
        self.receiver_thread: Optional[threading.Thread] = None
        
        self.bytes_received = 0
        self.packets_received = 0
    
    def start(self) -> bool:
        """Start listening for data."""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind((self.host, self.port))
            self.socket.settimeout(5.0)
            
            self.is_listening = True
            self.receiver_thread = threading.Thread(target=self._receive_loop, daemon=True)
            self.receiver_thread.start()
            
            logger.info(f"UDP receiver started on {self.host}:{self.port}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start UDP receiver: {e}")
            self.is_listening = False
            return False
    
    def stop(self) -> None:
        """Stop listening."""
        self.is_listening = False
        
        if self.socket:
            self.socket.close()
        
        if self.receiver_thread:
            self.receiver_thread.join(timeout=2)
        
        logger.info("UDP receiver stopped")
    
    def _receive_loop(self) -> None:
        """Main receive loop (runs in separate thread)."""
        while self.is_listening:
            try:
                data, addr = self.socket.recvfrom(65536)  # Max UDP packet size
                self.packets_received += 1
                self.bytes_received += len(data)
                
                # Parse frame
                if self._parse_and_buffer_frame(data):
                    logger.debug(f"Frame received from {addr}")
                
            except socket.timeout:
                continue
            except Exception as e:
                if self.is_listening:
                    logger.error(f"Error in receive loop: {e}")
    
    def _parse_and_buffer_frame(self, raw_data: bytes) -> bool:
        """
        Parse incoming data and add to buffer if valid.
        
        Frame format (example):
        - Marker (4B): 0xDEADBEEF
        - Frame ID (4B): uint32
        - Sample count (4B): uint32
        - Data (variable): float32 samples
        - Checksum (4B): uint32
        
        Returns:
            True if frame valid and buffered
        """
        if len(raw_data) < 12:
            logger.warning("Packet too short")
            return False
        
        try:
            # Parse header
            marker = int.from_bytes(raw_data[0:4], "little")
            if marker != self.FRAME_START_MARKER:
                logger.warning(f"Invalid frame marker: {hex(marker)}")
                return False
            
            frame_id = int.from_bytes(raw_data[4:8], "little")
            sample_count = int.from_bytes(raw_data[8:12], "little")
            
            # Extract samples (assuming float32 format)
            samples_bytes = raw_data[12:12 + sample_count * 4]
            samples = np.frombuffer(samples_bytes, dtype=np.float32)
            
            if len(samples) != sample_count:
                logger.warning(f"Sample count mismatch: expected {sample_count}, got {len(samples)}")
                return False
            
            # Add to buffer
            import time
            self.buffer.add_frame(samples, time.time())
            
            return True
            
        except Exception as e:
            logger.error(f"Error parsing frame: {e}")
            return False
    
    def get_buffer(self) -> NetworkBuffer:
        """Get the data buffer."""
        return self.buffer
    
    def get_statistics(self) -> dict:
        """Get receiver statistics."""
        return {
            "packets_received": self.packets_received,
            "bytes_received": self.bytes_received,
            **self.buffer.get_statistics(),
        }


class TCPDataReceiver:
    """
    Receives ADC data from Red Pitaya via TCP (for batch transfers).
    More reliable than UDP, suitable for long captures without loss.
    """
    
    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 5001,
        buffer_depth: int = 10,
        frame_size: int = 4096,
    ):
        """
        Initialize TCP receiver.
        
        Args:
            host: Listen address
            port: Listen port
            buffer_depth: Frames to keep in memory
            frame_size: Samples per frame
        """
        self.host = host
        self.port = port
        self.buffer = NetworkBuffer(buffer_depth, frame_size)
        self.frame_size = frame_size
        
        self.server_socket: Optional[socket.socket] = None
        self.client_socket: Optional[socket.socket] = None
        self.is_listening = False
        self.receiver_thread: Optional[threading.Thread] = None
    
    def start(self) -> bool:
        """Start listening for TCP connections."""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(1)
            self.server_socket.settimeout(5.0)
            
            self.is_listening = True
            self.receiver_thread = threading.Thread(target=self._accept_and_receive, daemon=True)
            self.receiver_thread.start()
            
            logger.info(f"TCP receiver started on {self.host}:{self.port}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start TCP receiver: {e}")
            self.is_listening = False
            return False
    
    def stop(self) -> None:
        """Stop listening."""
        self.is_listening = False
        
        if self.client_socket:
            self.client_socket.close()
        if self.server_socket:
            self.server_socket.close()
        
        if self.receiver_thread:
            self.receiver_thread.join(timeout=2)
        
        logger.info("TCP receiver stopped")
    
    def _accept_and_receive(self) -> None:
        """Accept connection and receive data in loop."""
        while self.is_listening:
            try:
                self.client_socket, addr = self.server_socket.accept()
                logger.info(f"TCP connection from {addr}")
                
                self.client_socket.settimeout(10)
                while self.is_listening:
                    data = self.client_socket.recv(65536)
                    if not data:
                        break
                    
                    # Parse and buffer
                    self._parse_and_buffer_frame(data)
                
            except socket.timeout:
                continue
            except Exception as e:
                if self.is_listening:
                    logger.error(f"Error in TCP receive: {e}")
            finally:
                if self.client_socket:
                    self.client_socket.close()
    
    def _parse_and_buffer_frame(self, raw_data: bytes) -> bool:
        """Parse and buffer incoming frame."""
        try:
            samples = np.frombuffer(raw_data, dtype=np.float32)
            
            import time
            self.buffer.add_frame(samples, time.time())
            
            return True
        except Exception as e:
            logger.error(f"Error parsing TCP data: {e}")
            return False
    
    def get_buffer(self) -> NetworkBuffer:
        """Get the data buffer."""
        return self.buffer


if __name__ == "__main__":
    # Example: Start UDP receiver and print statistics
    receiver = UDPDataReceiver(port=5000, buffer_depth=5, frame_size=4096)
    
    if receiver.start():
        import time
        try:
            for i in range(10):
                time.sleep(1)
                stats = receiver.get_statistics()
                print(f"Stats: {stats}")
        finally:
            receiver.stop()
