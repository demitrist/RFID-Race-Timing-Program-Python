"""
Serial Port Manager Service
Handles robust serial port detection, connection, and monitoring for Windows 10/11
"""

import logging
import platform
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict, Any
from PyQt6.QtCore import QObject, pyqtSignal, QTimer, QThread, pyqtSlot
from PyQt6.QtSerialPort import QSerialPort, QSerialPortInfo


logger = logging.getLogger(__name__)


class ConnectionState(Enum):
    """Connection state enumeration"""
    DISCONNECTED = "Disconnected"
    CONNECTING = "Connecting..."
    CONNECTED = "Connected"
    BUSY = "Busy"
    ERROR = "Error"


@dataclass
class PortInfo:
    """Port information dataclass"""
    name: str
    description: str = ""
    manufacturer: str = ""
    serial_number: str = ""
    is_busy: bool = False
    is_connected: bool = False
    last_error: Optional[str] = None
    vendor_id: Optional[int] = None
    product_id: Optional[int] = None
    
    def __post_init__(self):
        """Post-initialization processing"""
        # Ensure name is uppercase for Windows COM ports
        if platform.system() == "Windows" and self.name.upper().startswith("COM"):
            self.name = self.name.upper()


class SerialManager(QObject):
    """
    Robust serial port management service
    Handles scanning, connecting, monitoring, and error recovery
    """
    
    # Signals
    ports_updated = pyqtSignal("QVariantList")  # List of PortInfo objects
    connection_state_changed = pyqtSignal(str, str, str)  # port, state, message
    data_received = pyqtSignal(str, bytes)  # port, data
    log_event = pyqtSignal(str, str)  # level, message
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.setObjectName("serial_manager")
        
        # State management
        self._ports: Dict[str, PortInfo] = {}
        self._active_connections: Dict[str, QSerialPort] = {}
        self._connection_cooldowns: Dict[str, QTimer] = {}
        
        # Timers
        self._scan_timer = QTimer(self)
        self._scan_timer.timeout.connect(self._scan_ports)
        self._scan_timer.setInterval(3000)  # Scan every 3 seconds
        
        # Configuration
        self._default_baud_rate = 115200
        self._connection_timeout = 5000  # 5 seconds
        self._cooldown_duration = 2000  # 2 seconds between connection attempts
        
        # Start initial scan
        QTimer.singleShot(100, self._scan_ports)
        self._scan_timer.start()
        
        self._log_diagnostics()
        logger.info("SerialManager initialized")
    
    def _log_diagnostics(self) -> None:
        """Log system diagnostics for troubleshooting"""
        try:
            import sys
            os_info = platform.platform()
            python_version = sys.version.split()[0]
            
            self.log_event.emit("INFO", f"OS: {os_info}")
            self.log_event.emit("INFO", f"Python: {python_version}")
            self.log_event.emit("INFO", f"Qt SerialPort available: True")
            
        except Exception as e:
            logger.error(f"Failed to log diagnostics: {e}")
    
    @pyqtSlot()
    def _scan_ports(self) -> None:
        """Scan for available serial ports"""
        try:
            current_ports = {}
            port_infos = QSerialPortInfo.availablePorts()
            
            for port_info in port_infos:
                port_name = port_info.portName()
                if platform.system() == "Windows" and not port_name.upper().startswith("COM"):
                    continue  # Skip non-COM ports on Windows
                
                # Check if port is currently connected
                is_connected = port_name in self._active_connections
                
                # Check if port might be busy (basic heuristic)
                is_busy = self._is_port_likely_busy(port_info)
                
                # Create PortInfo object
                port_data = PortInfo(
                    name=port_name,
                    description=port_info.description() or "Unknown device",
                    manufacturer=port_info.manufacturer() or "Unknown manufacturer",
                    serial_number=port_info.serialNumber() or "",
                    is_busy=is_busy,
                    is_connected=is_connected,
                    vendor_id=port_info.vendorIdentifier(),
                    product_id=port_info.productIdentifier()
                )
                
                current_ports[port_name] = port_data
            
            # Detect removed ports
            removed_ports = set(self._ports.keys()) - set(current_ports.keys())
            for removed_port in removed_ports:
                if removed_port in self._active_connections:
                    self._disconnect_port_internal(removed_port, "Device removed")
                self.log_event.emit("INFO", f"Port removed: {removed_port}")
            
            # Update ports dictionary
            old_ports = self._ports.copy()
            self._ports = current_ports
            
            # Emit updated ports list
            ports_list = list(self._ports.values())
            self.ports_updated.emit(ports_list)
            
            # Log changes
            if len(ports_list) > 0:
                port_names = [p.name for p in ports_list]
                self.log_event.emit("INFO", f"Found ports: {port_names}")
            
        except Exception as e:
            logger.error(f"Error scanning ports: {e}")
            self.log_event.emit("ERROR", f"Port scan failed: {e}")
    
    def _is_port_likely_busy(self, port_info: QSerialPortInfo) -> bool:
        """Check if port is likely busy using heuristics"""
        try:
            # On Windows, try to determine if port is in use
            if platform.system() == "Windows":
                # Basic check: if we can get detailed info, port is likely accessible
                # This is a simple heuristic - real busy detection would require attempting to open
                return False  # Assume not busy for now, will detect on actual connection attempt
            return False
        except Exception:
            return False
    
    @pyqtSlot(str)
    def connect_port(self, port_name: str) -> bool:
        """Connect to a serial port"""
        if port_name not in self._ports:
            self.log_event.emit("ERROR", f"Port not found: {port_name}")
            return False
        
        if port_name in self._active_connections:
            self.log_event.emit("INFO", f"Port already connected: {port_name}")
            return True
        
        # Check cooldown
        if port_name in self._connection_cooldowns:
            self.log_event.emit("WARNING", f"Connection cooldown active for {port_name}")
            return False
        
        # Disconnect any existing connection (single connection policy)
        if self._active_connections:
            existing_port = next(iter(self._active_connections.keys()))
            self._disconnect_port_internal(existing_port, "Connecting to different port")
        
        self.connection_state_changed.emit(port_name, ConnectionState.CONNECTING.value, "Establishing connection...")
        self.log_event.emit("INFO", f"Connecting to {port_name}...")
        
        try:
            # Create serial port instance
            serial_port = QSerialPort(port_name, self)
            serial_port.setBaudRate(self._default_baud_rate)
            serial_port.setDataBits(QSerialPort.DataBits.Data8)
            serial_port.setParity(QSerialPort.Parity.NoParity)
            serial_port.setStopBits(QSerialPort.StopBits.OneStop)
            serial_port.setFlowControl(QSerialPort.FlowControl.NoFlowControl)
            
            # Connect signals
            serial_port.errorOccurred.connect(
                lambda error: self._on_serial_error(port_name, error)
            )
            serial_port.readyRead.connect(
                lambda: self._on_data_ready(port_name)
            )
            
            # Attempt to open port
            if serial_port.open(QSerialPort.OpenModeFlag.ReadWrite):
                self._active_connections[port_name] = serial_port
                self._ports[port_name].is_connected = True
                self._ports[port_name].last_error = None
                
                self.connection_state_changed.emit(port_name, ConnectionState.CONNECTED.value, "Connection established")
                self.log_event.emit("INFO", f"Connected to {port_name}")
                
                # Emit updated ports list
                self.ports_updated.emit(list(self._ports.values()))
                return True
            else:
                error = serial_port.error()
                error_msg = self._get_error_message(error)
                self._handle_connection_failure(port_name, error_msg)
                return False
                
        except Exception as e:
            error_msg = f"Connection failed: {e}"
            self._handle_connection_failure(port_name, error_msg)
            return False
    
    @pyqtSlot(str)
    def disconnect_port(self, port_name: str) -> bool:
        """Disconnect from a serial port"""
        return self._disconnect_port_internal(port_name, "User requested disconnect")
    
    def _disconnect_port_internal(self, port_name: str, reason: str) -> bool:
        """Internal disconnect method"""
        if port_name not in self._active_connections:
            self.log_event.emit("WARNING", f"Port not connected: {port_name}")
            return False
        
        try:
            serial_port = self._active_connections[port_name]
            
            # Disconnect signals
            try:
                serial_port.errorOccurred.disconnect()
                serial_port.readyRead.disconnect()
            except Exception:
                pass  # Signals may already be disconnected
            
            # Close and cleanup
            if serial_port.isOpen():
                serial_port.close()
            
            serial_port.deleteLater()
            del self._active_connections[port_name]
            
            # Update port info
            if port_name in self._ports:
                self._ports[port_name].is_connected = False
            
            self.connection_state_changed.emit(port_name, ConnectionState.DISCONNECTED.value, reason)
            self.log_event.emit("INFO", f"Disconnected from {port_name}: {reason}")
            
            # Emit updated ports list
            self.ports_updated.emit(list(self._ports.values()))
            return True
            
        except Exception as e:
            logger.error(f"Error disconnecting port {port_name}: {e}")
            self.log_event.emit("ERROR", f"Disconnect error for {port_name}: {e}")
            return False
    
    def _handle_connection_failure(self, port_name: str, error_msg: str) -> None:
        """Handle connection failure with cooldown"""
        # Update port info
        if port_name in self._ports:
            self._ports[port_name].last_error = error_msg
            if "busy" in error_msg.lower() or "access denied" in error_msg.lower():
                self._ports[port_name].is_busy = True
                self.connection_state_changed.emit(port_name, ConnectionState.BUSY.value, error_msg)
            else:
                self.connection_state_changed.emit(port_name, ConnectionState.ERROR.value, error_msg)
        
        self.log_event.emit("ERROR", f"Connection failed for {port_name}: {error_msg}")
        
        # Set cooldown
        self._set_connection_cooldown(port_name)
        
        # Emit updated ports list
        self.ports_updated.emit(list(self._ports.values()))
    
    def _set_connection_cooldown(self, port_name: str) -> None:
        """Set connection cooldown to prevent rapid retry attempts"""
        if port_name in self._connection_cooldowns:
            self._connection_cooldowns[port_name].stop()
        
        cooldown_timer = QTimer(self)
        cooldown_timer.setSingleShot(True)
        cooldown_timer.timeout.connect(
            lambda: self._clear_connection_cooldown(port_name)
        )
        cooldown_timer.start(self._cooldown_duration)
        self._connection_cooldowns[port_name] = cooldown_timer
    
    def _clear_connection_cooldown(self, port_name: str) -> None:
        """Clear connection cooldown"""
        if port_name in self._connection_cooldowns:
            del self._connection_cooldowns[port_name]
    
    @pyqtSlot(str, QSerialPort.SerialPortError)
    def _on_serial_error(self, port_name: str, error: QSerialPort.SerialPortError) -> None:
        """Handle serial port errors"""
        if error == QSerialPort.SerialPortError.NoError:
            return
        
        error_msg = self._get_error_message(error)
        logger.error(f"Serial error on {port_name}: {error_msg}")
        
        # Handle specific error types
        if error in [QSerialPort.SerialPortError.ResourceError, 
                     QSerialPort.SerialPortError.PermissionError]:
            # Port likely became busy or was unplugged
            if port_name in self._ports:
                self._ports[port_name].is_busy = True
                self._ports[port_name].last_error = error_msg
            
            self._disconnect_port_internal(port_name, f"Port error: {error_msg}")
            self.connection_state_changed.emit(port_name, ConnectionState.BUSY.value, error_msg)
        else:
            # Other errors
            if port_name in self._ports:
                self._ports[port_name].last_error = error_msg
            
            self.connection_state_changed.emit(port_name, ConnectionState.ERROR.value, error_msg)
        
        self.log_event.emit("ERROR", f"Port error {port_name}: {error_msg}")
        self.ports_updated.emit(list(self._ports.values()))
    
    @pyqtSlot(str)
    def _on_data_ready(self, port_name: str) -> None:
        """Handle incoming data"""
        if port_name not in self._active_connections:
            return
        
        try:
            serial_port = self._active_connections[port_name]
            data = serial_port.readAll()
            if data:
                self.data_received.emit(port_name, data)
        except Exception as e:
            logger.error(f"Error reading data from {port_name}: {e}")
    
    def _get_error_message(self, error: QSerialPort.SerialPortError) -> str:
        """Convert error enum to user-friendly message"""
        error_messages = {
            QSerialPort.SerialPortError.NoError: "No error",
            QSerialPort.SerialPortError.DeviceNotFoundError: "Device not found or unplugged",
            QSerialPort.SerialPortError.PermissionError: "Access denied - port is in use by another application",
            QSerialPort.SerialPortError.OpenError: "Failed to open port - check device drivers",
            QSerialPort.SerialPortError.ParityError: "Parity error - check communication settings",
            QSerialPort.SerialPortError.FramingError: "Framing error - check baud rate and data format",
            QSerialPort.SerialPortError.BreakConditionError: "Break condition detected",
            QSerialPort.SerialPortError.WriteError: "Write error - failed to send data",
            QSerialPort.SerialPortError.ReadError: "Read error - failed to receive data",
            QSerialPort.SerialPortError.ResourceError: "Resource error - port may be disconnected",
            QSerialPort.SerialPortError.UnsupportedOperationError: "Unsupported operation",
            QSerialPort.SerialPortError.TimeoutError: "Operation timeout",
            QSerialPort.SerialPortError.NotOpenError: "Port is not open"
        }
        return error_messages.get(error, f"Unknown error ({error})")
    
    def get_ports(self) -> List[PortInfo]:
        """Get current list of port information"""
        return list(self._ports.values())
    
    def get_connected_ports(self) -> List[str]:
        """Get list of currently connected port names"""
        return list(self._active_connections.keys())
    
    def is_port_connected(self, port_name: str) -> bool:
        """Check if a port is currently connected"""
        return port_name in self._active_connections
    
    def refresh_ports(self) -> None:
        """Manually trigger port refresh"""
        self._scan_ports()
    
    def get_serial_diagnostics() -> Dict[str, Any]:
        """Get serial port diagnostics for troubleshooting"""
        try:
            import sys
            from PyQt6.QtCore import QT_VERSION_STR
            
            diagnostics = {
                "os": platform.platform(),
                "python_version": sys.version.split()[0],
                "qt_version": QT_VERSION_STR,
                "qt_serialport_available": True,
                "available_ports": []
            }
            
            # Get detailed port information
            for port_info in QSerialPortInfo.availablePorts():
                if platform.system() == "Windows" and not port_info.portName().upper().startswith("COM"):
                    continue
                    
                port_data = {
                    "name": port_info.portName(),
                    "description": port_info.description() or "Unknown",
                    "manufacturer": port_info.manufacturer() or "Unknown",
                    "serial_number": port_info.serialNumber() or "Unknown",
                    "vendor_id": port_info.vendorIdentifier(),
                    "product_id": port_info.productIdentifier(),
                    "is_busy": False  # Basic check
                }
                diagnostics["available_ports"].append(port_data)
            
            return diagnostics
            
        except Exception as e:
            return {
                "error": str(e),
                "os": platform.platform(),
                "qt_serialport_available": False
            }
    
    def shutdown(self) -> None:
        """Cleanup and shutdown the manager"""
        logger.info("SerialManager shutting down...")
        
        # Stop scan timer
        self._scan_timer.stop()
        
        # Disconnect all active connections
        for port_name in list(self._active_connections.keys()):
            self._disconnect_port_internal(port_name, "Application shutdown")
        
        # Clear cooldowns
        for timer in self._connection_cooldowns.values():
            timer.stop()
        self._connection_cooldowns.clear()
        
        logger.info("SerialManager shutdown complete")
