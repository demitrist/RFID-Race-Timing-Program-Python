"""
UHFReader18 RFID protocol implementation
Handles CRC calculation, frame building, and response parsing
"""

import logging
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)

# CRC-16 constants
PRESET_VALUE = 0xFFFF
POLYNOMIAL = 0x8408


def crc16(data: bytes) -> tuple[int, int]:
    """
    Calculate CRC-16 for UHFReader18 protocol
    
    Args:
        data: Bytes to calculate CRC over
        
    Returns:
        Tuple of (LSB, MSB) CRC bytes
    """
    crc = PRESET_VALUE
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ POLYNOMIAL
            else:
                crc >>= 1
    return crc & 0xFF, (crc >> 8) & 0xFF


def build_inventory_cmd(adr: int = 0x00) -> bytes:
    """
    Build inventory command frame for multi-tag EPC scanning
    
    Args:
        adr: Reader address (default 0x00)
        
    Returns:
        Complete command frame with CRC
    """
    payload = bytes([0x04, adr, 0x01])  # Len=4, Adr, Cmd=0x01
    lsb, msb = crc16(payload)
    return payload + bytes([lsb, msb])


def build_set_workmode_cmd(adr: int = 0x00) -> bytes:
    """
    Build SetWorkMode command with optimal race-timing configuration
    
    Configuration:
    - Answer Mode (host-polled)
    - RS232/RS485 output with beeper
    - Inventory Multiple EPC
    - No single-tag delay
    
    Args:
        adr: Reader address (default 0x00)
        
    Returns:
        Complete command frame with CRC
    """
    read_mode = 0x00          # Answer Mode (host polls)
    mode_state = 0b00000110   # Bit1=1 RS232/RS485 output, Bit2=1 beep on read
    mem_inven = 0x04          # Inventory Multiple EPC
    first_adr = 0x00          # Start from word 0
    word_num = 0x01           # Read 1 word (EPC only)
    tag_time = 0x00           # No delay between single-tag reads

    data = bytes([read_mode, mode_state, mem_inven, first_adr, word_num, tag_time])
    payload = bytes([len(data) + 4, adr, 0x76]) + data
    lsb, msb = crc16(payload)
    return payload + bytes([lsb, msb])


def build_set_scantime_cmd(adr: int = 0x00, scantime: int = 0x03) -> bytes:
    """
    Build SetScanTime command for minimum scan window
    
    Args:
        adr: Reader address (default 0x00)
        scantime: Scan time value (0x03 = 300ms minimum)
        
    Returns:
        Complete command frame with CRC
    """
    data = bytes([scantime])
    payload = bytes([len(data) + 4, adr, 0x25]) + data
    lsb, msb = crc16(payload)
    return payload + bytes([lsb, msb])


def build_get_reader_info_cmd(adr: int = 0x00) -> bytes:
    """
    Build GetReaderInfo command
    
    Args:
        adr: Reader address (default 0x00)
        
    Returns:
        Complete command frame with CRC
    """
    payload = bytes([0x04, adr, 0x21])
    lsb, msb = crc16(payload)
    return payload + bytes([lsb, msb])


def parse_response(raw: bytes) -> Optional[Dict[str, Any]]:
    """
    Parse response frame from reader
    
    Args:
        raw: Raw response bytes
        
    Returns:
        Dict with parsed data or None on CRC error
    """
    if len(raw) < 5:  # Minimum frame size: Len + Adr + Cmd + Status + 2 CRC
        logger.debug(f"Response too short: {len(raw)} bytes")
        return None
    
    # Extract frame components
    length = raw[0]
    if len(raw) != length + 1:  # Length byte + data bytes
        logger.debug(f"Length mismatch: expected {length+1}, got {len(raw)}")
        return None
    
    # Verify CRC
    calculated_lsb, calculated_msb = crc16(raw[:-2])
    received_lsb, received_msb = raw[-2], raw[-1]
    
    if calculated_lsb != received_lsb or calculated_msb != received_msb:
        logger.debug(f"CRC mismatch: calculated {calculated_lsb:02X}{calculated_msb:02X}, "
                    f"received {received_lsb:02X}{received_msb:02X}")
        return None
    
    return {
        "cmd": raw[2],
        "status": raw[3],
        "data": raw[4:-2],
        "address": raw[1]
    }


def parse_inventory_epcs(response_data: bytes, num_tags: int) -> List[str]:
    """
    Parse EPC list from inventory response data
    
    Args:
        response_data: Data payload after Num byte
        num_tags: Number of tags returned
        
    Returns:
        List of uppercase hex EPC strings
    """
    epcs = []
    offset = 0
    
    for _ in range(num_tags):
        if offset >= len(response_data):
            break
            
        epc_len = response_data[offset]
        offset += 1
        
        if offset + epc_len > len(response_data):
            logger.warning(f"EPC length exceeds data bounds: {epc_len}")
            break
            
        epc_bytes = response_data[offset:offset + epc_len]
        offset += epc_len
        
        # Convert to uppercase hex string
        epc_hex = epc_bytes.hex().upper()
        epcs.append(epc_hex)
    
    return epcs
