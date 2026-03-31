"""
UHFReader18 RFID reader worker thread
Handles serial communication, configuration, and polling for a single reader
"""

import logging
import time
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal
import serial

from .rfid_models import ChipRead, ReaderState
from .rfid_protocol import (
    build_inventory_cmd,
    build_set_workmode_cmd,
    build_set_scantime_cmd,
    build_get_reader_info_cmd,
    parse_response,
    parse_inventory_epcs
)

logger = logging.getLogger(__name__)

# Polling configuration
POLL_INTERVAL_MS = 50  # Poll every 50ms = ~20 reads/sec per reader
INVENTORY_TIMEOUT_S = 0.4  # Serial read timeout per poll
RECONNECT_DELAY_S = 2.0
WATCHDOG_TIMEOUT_S = 60.0  # If no inventory response for 60s, assume port is dead


class ReaderWorker(QThread):
    """Thread worker for a single UHFReader18 RFID reader"""
    
    # Signals
    chip_read = pyqtSignal(ChipRead)  # Emitted for every new EPC
    state_changed = pyqtSignal(str, ReaderState)  # port, new_state
    error = pyqtSignal(str, str)  # port, error_message
    
    def __init__(self, port: str):
        """
        Initialize reader worker
        
        Args:
            port: Serial port (e.g. "COM3" or "/dev/ttyUSB0")
        """
        super().__init__()
        self.port = port
        self._running = False
        self._paused = False
        self._pause_poll_interval = 0.1  # seconds to sleep per loop iteration while paused
        self._serial: Optional[serial.Serial] = None
        self._permission_denied = False
        self._serial_error_flag = False
        self._last_successful_read: float = 0.0
        
    def stop(self):
        """Signal the thread to stop and unblock any in-progress serial read."""
        self._running = False
        self._paused = False   # Release pause gate if stuck there
        # Closing the serial port unblocks any pending self._serial.read() call
        if self._serial is not None:
            try:
                if self._serial.is_open:
                    self._serial.close()
            except Exception as e:
                logger.debug(f"ReaderWorker.stop: serial close error: {e}")
    
    def pause(self) -> None:
        """Suspend chip read processing. Serial connection stays open."""
        self._paused = True
        logger.info(f"Reader {self.port} paused")

    def resume(self) -> None:
        """Resume chip read processing."""
        self._paused = False
        logger.info(f"Reader {self.port} resumed")

    def is_paused(self) -> bool:
        return self._paused
    
    def _read_frame(self, timeout: float) -> Optional[bytes]:
        """
        Read a complete frame from the serial port
        
        Args:
            timeout: Read timeout in seconds
            
        Returns:
            Complete frame bytes or None on timeout/error
        """
        try:
            # Read length byte first
            length_bytes = self._serial.read(1)
            if not length_bytes:
                return None
            
            length = length_bytes[0]
            if length == 0 or length > 255:
                logger.debug(f"Invalid length byte: {length}")
                return None
            
            # Read remaining bytes
            remaining = self._serial.read(length)
            if len(remaining) != length:
                logger.debug(f"Incomplete frame: expected {length}, got {len(remaining)}")
                return None
            
            return length_bytes + remaining
            
        except serial.SerialException as e:
            logger.error(f"Serial read error on {self.port}: {e}")
            self._serial_error_flag = True
            return None
    
    def _configure_reader(self) -> bool:
        """
        Configure the reader with optimal race-timing settings
        
        Returns:
            True if configuration successful, False otherwise
        """
        try:
            # Get reader info
            self._serial.write(build_get_reader_info_cmd())
            self._serial.flush()
            response = self._read_frame(timeout=1.0)
            if response:
                parsed = parse_response(response)
                if parsed and parsed["status"] == 0x00:
                    logger.info(f"Reader {self.port} info: {parsed['data'].hex()}")
                else:
                    logger.warning(f"Reader {self.port} info query failed")
            
            # Set work mode
            self._serial.write(build_set_workmode_cmd())
            self._serial.flush()
            response = self._read_frame(timeout=1.0)
            if response:
                parsed = parse_response(response)
                if not (parsed and parsed["status"] == 0x00):
                    logger.error(f"Reader {self.port} work mode configuration failed")
                    return False
            
            # Set scan time
            self._serial.write(build_set_scantime_cmd())
            self._serial.flush()
            response = self._read_frame(timeout=1.0)
            if response:
                parsed = parse_response(response)
                if not (parsed and parsed["status"] == 0x00):
                    logger.error(f"Reader {self.port} scan time configuration failed")
                    return False
            
            logger.info(f"Reader {self.port} configured successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error configuring reader {self.port}: {e}")
            return False
    
    def _connect_and_configure(self) -> bool:
        """
        Connect to serial port and configure reader
        
        Returns:
            True if successful, False otherwise
        """
        try:
            self._serial = serial.Serial(
                port=self.port,
                baudrate=57600,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.5,
                xonxoff=False,
                rtscts=False,
                dsrdtr=False
            )
            
            if not self._serial.is_open:
                logger.error(f"Failed to open serial port {self.port}")
                return False
            
            logger.info(f"Connected to reader on {self.port}")
            
            # Configure the reader
            if not self._configure_reader():
                self._serial.close()
                return False
            
            return True
            
        except serial.SerialException as e:
            # Detect PermissionError (port locked by another process)
            if isinstance(e.args[0] if e.args else None, PermissionError) or \
               'PermissionError' in str(e) or 'Access is denied' in str(e) or \
               (hasattr(e, '__context__') and isinstance(e.__context__, PermissionError)):
                logger.error(f"Port {self.port} is locked by another process: {e}")
                self._permission_denied = True
            else:
                logger.error(f"Failed to connect to reader {self.port}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error connecting to reader {self.port}: {e}")
            return False
    
    def run(self):
        """Main reader thread loop"""
        self._running = True
        reconnect_delay = RECONNECT_DELAY_S
        MAX_RECONNECT_DELAY_S = 60.0  # Cap at 1 minute
        self._permission_denied = False
        
        while self._running:
            try:
                # Connect and configure
                self.state_changed.emit(self.port, ReaderState.CONNECTING)
                self._permission_denied = False  # Reset before each attempt
                
                if not self._connect_and_configure():
                    self.state_changed.emit(self.port, ReaderState.ERROR)
                    self.error.emit(self.port, "Failed to connect or configure reader")

                    if self._permission_denied:
                        # Port locked — wait much longer, log only once per long interval
                        logger.warning(
                            f"Reader {self.port}: port locked (PermissionError). "
                            f"Retrying in {MAX_RECONNECT_DELAY_S:.0f}s. "
                            "Close any other application using this port."
                        )
                        # Sleep in smaller chunks to check _running flag
                        for _ in range(int(MAX_RECONNECT_DELAY_S * 10)):
                            if not self._running:
                                break
                            time.sleep(0.1)
                        if not self._running:
                            break
                    else:
                        # Transient error — use exponential backoff
                        # Sleep in smaller chunks to check _running flag
                        for _ in range(int(reconnect_delay * 10)):
                            if not self._running:
                                break
                            time.sleep(0.1)
                        if not self._running:
                            break
                        reconnect_delay = min(reconnect_delay * 1.5, MAX_RECONNECT_DELAY_S)
                    continue
                
                # Connected successfully — reset backoff and error flag
                reconnect_delay = RECONNECT_DELAY_S
                self._permission_denied = False
                self._serial_error_flag = False
                self._last_successful_read = time.monotonic()
                self.state_changed.emit(self.port, ReaderState.SCANNING)
                logger.info(f"Reader {self.port} entering scanning mode")
                
                # Main polling loop
                while self._running:
                    # Pause gate: sleep and skip inventory when paused
                    if self._paused:
                        # Sleep in smaller chunks to check _running flag
                        for _ in range(int(self._pause_poll_interval * 10)):
                            if not self._running:
                                break
                            time.sleep(0.1)
                        continue
                    
                    loop_start = time.monotonic()
                    
                    try:
                        # Send inventory command
                        self._serial.write(build_inventory_cmd())
                        self._serial.flush()
                        
                        # Read response
                        response_raw = self._read_frame(timeout=INVENTORY_TIMEOUT_S)
                        
                        if response_raw:
                            parsed = parse_response(response_raw)
                            if parsed and parsed["status"] in (0x00, 0x01, 0x02, 0xFB):
                                # Any valid response (tags found, no tags, etc.) = port is alive
                                self._last_successful_read = time.monotonic()
                                if parsed["status"] in (0x00, 0x01, 0x02):
                                    # Extract number of tags and EPCs
                                    if parsed["data"]:
                                        num_tags = parsed["data"][0]
                                        if num_tags > 0:
                                            epcs = parse_inventory_epcs(parsed["data"][1:], num_tags)
                                            for epc in epcs:
                                                read = ChipRead(
                                                    epc_hex=epc,
                                                    reader_port=self.port,
                                                    received_ts=datetime.utcnow()
                                                )
                                                self.chip_read.emit(read)
                                elif parsed["status"] == 0xFB:
                                    # No tag in field - normal
                                    pass
                                else:
                                    logger.debug(f"Reader {self.port} status {parsed['status']:02X} with no data")
                            elif parsed:
                                logger.debug(f"Reader {self.port} unexpected status: {parsed['status']:02X}")
                        
                        # Check for serial error flag and trigger reconnect if set
                        if self._serial_error_flag:
                            logger.warning(f"Reader {self.port}: serial error flagged during polling — reconnecting")
                            self._serial_error_flag = False
                            break
                        
                        # Watchdog check: if no successful inventory response for too long, reconnect
                        if self._last_successful_read > 0:  # Only check after first successful read
                            silence_seconds = time.monotonic() - self._last_successful_read
                            if silence_seconds > WATCHDOG_TIMEOUT_S:
                                    logger.warning(
                                        f"Reader {self.port}: no inventory response for {silence_seconds:.0f}s "
                                        f"— port may be dead, forcing reconnect"
                                    )
                                    break  # triggers reconnect
                        
                        # Maintain consistent poll rate
                        elapsed = time.monotonic() - loop_start
                        sleep_time = max(0, POLL_INTERVAL_MS/1000 - elapsed)
                        if sleep_time > 0:
                            # Sleep in smaller chunks to check _running flag
                            for _ in range(int(sleep_time * 10)):
                                if not self._running:
                                    break
                                time.sleep(0.1)
                            
                    except serial.SerialException as e:
                        logger.error(f"Serial error during polling on {self.port}: {e}")
                        break
                    except Exception as e:
                        logger.error(f"Unexpected error during polling on {self.port}: {e}")
                        break
                
                # If we get here, we need to reconnect
                if self._serial and self._serial.is_open:
                    try:
                        self._serial.close()
                    except:
                        pass
                
                if not self._running:
                    break
                    
                self.state_changed.emit(self.port, ReaderState.ERROR)
                self.error.emit(self.port, "Connection lost, attempting to reconnect")
                # Sleep in smaller chunks to check _running flag
                for _ in range(int(RECONNECT_DELAY_S * 10)):
                    if not self._running:
                        break
                    time.sleep(0.1)
                
            except Exception as e:
                logger.error(f"Critical error in reader thread {self.port}: {e}")
                self.state_changed.emit(self.port, ReaderState.ERROR)
                self.error.emit(self.port, f"Critical error: {e}")
                # Sleep in smaller chunks to check _running flag
                for _ in range(int(RECONNECT_DELAY_S * 10)):
                    if not self._running:
                        break
                    time.sleep(0.1)
        
        logger.info(f"Reader thread {self.port} stopped")
