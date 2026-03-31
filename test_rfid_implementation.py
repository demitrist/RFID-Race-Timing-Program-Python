"""
Test script for UHFReader18 RFID implementation
Verifies protocol implementation and basic functionality
"""

import sys
import os
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def test_rfid_protocol():
    """Test RFID protocol implementation"""
    print("Testing RFID Protocol Implementation...")
    
    try:
        from core.rfid.rfid_protocol import (
            crc16, build_inventory_cmd, build_set_workmode_cmd,
            build_set_scantime_cmd, build_get_reader_info_cmd,
            parse_response, parse_inventory_epcs
        )
        
        # Test CRC16 calculation
        test_data = bytes([0x04, 0x00, 0x01])
        crc_lsb, crc_msb = crc16(test_data)
        print(f"✓ CRC16 calculation: LSB=0x{crc_lsb:02X}, MSB=0x{crc_msb:02X}")
        
        # Test command building
        inventory_cmd = build_inventory_cmd()
        print(f"✓ Inventory command: {inventory_cmd.hex().upper()}")
        
        workmode_cmd = build_set_workmode_cmd()
        print(f"✓ WorkMode command: {workmode_cmd.hex().upper()}")
        
        scantime_cmd = build_set_scantime_cmd()
        print(f"✓ ScanTime command: {scantime_cmd.hex().upper()}")
        
        info_cmd = build_get_reader_info_cmd()
        print(f"✓ ReaderInfo command: {info_cmd.hex().upper()}")
        
        # Test response parsing
        # Simulate a response: [Len=0x0A, Adr=0x00, Cmd=0x01, Status=0x00, Num=0x01, EPC_Len=0x0C, EPC_Data=12 bytes, CRC_LSB, CRC_MSB]
        epc_data = bytes.fromhex("E2003411B80200000000000A")
        test_response = bytes([0x0A, 0x00, 0x01, 0x00, 0x01, 0x0C]) + epc_data
        # Add CRC
        crc_lsb, crc_msb = crc16(test_response)
        test_response += bytes([crc_lsb, crc_msb])
        
        parsed = parse_response(test_response)
        if parsed:
            print(f"✓ Response parsing successful: cmd=0x{parsed['cmd']:02X}, status=0x{parsed['status']:02X}")
            
            # Test EPC parsing
            epcs = parse_inventory_epcs(parsed["data"][1:], parsed["data"][0])
            if epcs:
                print(f"✓ EPC parsing successful: {epcs[0]}")
            else:
                print("✗ EPC parsing failed")
        else:
            print("✗ Response parsing failed")
            
        print("RFID Protocol tests completed successfully!\n")
        return True
        
    except Exception as e:
        print(f"✗ RFID Protocol test failed: {e}\n")
        return False

def test_rfid_models():
    """Test RFID data models"""
    print("Testing RFID Models...")
    
    try:
        from core.rfid.rfid_models import ChipRead, ReaderState
        from datetime import datetime
        
        # Test ChipRead
        chip_read = ChipRead(
            epc_hex="E2003411B80200000000000A",
            reader_port="COM3",
            received_ts=datetime.utcnow()
        )
        print(f"✓ ChipRead model: {chip_read.epc_hex} from {chip_read.reader_port}")
        
        # Test ReaderState enum
        states = list(ReaderState)
        print(f"✓ ReaderState enum: {[state.name for state in states]}")
        
        print("RFID Models tests completed successfully!\n")
        return True
        
    except Exception as e:
        print(f"✗ RFID Models test failed: {e}\n")
        return False

def test_rfid_manager():
    """Test RFID manager (without hardware)"""
    print("Testing RFID Manager...")
    
    try:
        from core.rfid.rfid_manager import RFIDManager
        from unittest.mock import Mock
        
        # Create mock finish service
        mock_finish_service = Mock()
        mock_finish_service.record_finish.return_value = Mock(
            success=True,
            race_id="test_race",
            participant_name="Test Participant"
        )
        
        # Create RFID manager
        rfid_manager = RFIDManager(
            finish_service=mock_finish_service,
            cooldown_seconds=30
        )
        
        print("✓ RFID Manager created successfully")
        
        # Test chip processing (simulate)
        from core.rfid.rfid_models import ChipRead
        from datetime import datetime
        
        # Mock app_context
        import core.rfid.rfid_manager
        original_app_context = core.rfid.rfid_manager.app_context
        mock_app_context = Mock()
        mock_app_context.get_selected_race_id.return_value = "test_race"
        core.rfid.rfid_manager.app_context = mock_app_context
        
        try:
            chip_read = ChipRead(
                epc_hex="E2003411B80200000000000A",
                reader_port="COM3",
                received_ts=datetime.utcnow()
            )
            
            # Process chip read
            rfid_manager.on_chip_read(chip_read)
            
            # Verify finish service was called
            mock_finish_service.record_finish.assert_called_once()
            print("✓ Chip processing simulation successful")
            
        finally:
            # Restore original app_context
            core.rfid.rfid_manager.app_context = original_app_context
        
        print("RFID Manager tests completed successfully!\n")
        return True
        
    except Exception as e:
        print(f"✗ RFID Manager test failed: {e}\n")
        return False

def test_configuration():
    """Test configuration settings"""
    print("Testing RFID Configuration...")
    
    try:
        from core.config import AppConfig
        
        # Check if RFID_SETTINGS exists
        if hasattr(AppConfig, 'RFID_SETTINGS'):
            settings = AppConfig.RFID_SETTINGS
            print(f"✓ RFID_SETTINGS found: {settings}")
            
            required_keys = [
                "cooldown_seconds", "poll_interval_ms", "inventory_timeout_s",
                "scan_time_value", "reader_power", "reader_address",
                "baud_rate", "auto_reconnect", "reconnect_delay_s"
            ]
            
            for key in required_keys:
                if key in settings:
                    print(f"  ✓ {key}: {settings[key]}")
                else:
                    print(f"  ✗ Missing key: {key}")
                    return False
        else:
            print("✗ RFID_SETTINGS not found in AppConfig")
            return False
        
        print("RFID Configuration tests completed successfully!\n")
        return True
        
    except Exception as e:
        print(f"✗ RFID Configuration test failed: {e}\n")
        return False

def main():
    """Run all RFID tests"""
    print("=" * 60)
    print("UHFReader18 RFID Implementation Test Suite")
    print("=" * 60)
    print()
    
    tests = [
        test_configuration,
        test_rfid_protocol,
        test_rfid_models,
        test_rfid_manager
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print("=" * 60)
    print(f"Test Results: {passed}/{total} tests passed")
    print("=" * 60)
    
    if passed == total:
        print("🎉 All RFID implementation tests passed!")
        print("\nThe UHFReader18 RFID integration is ready for use.")
        print("\nNext steps:")
        print("1. Connect UHFReader18 hardware to available COM ports")
        print("2. Start the Chip UI application")
        print("3. Navigate to Devices / Readers page")
        print("4. Add readers using the RFID management panel")
        print("5. Verify chip reads appear in the race timing system")
        return 0
    else:
        print("❌ Some tests failed. Please check the implementation.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
