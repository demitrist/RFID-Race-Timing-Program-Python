#!/usr/bin/env python3
"""
Test script to verify session restore functionality
"""

import sys
import os
import tempfile
import shutil
from pathlib import Path

# Add app directory to path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def test_session_restore():
    """Test that session restore works correctly"""
    print("=== Testing Session Restore Functionality ===")
    
    try:
        # Import required modules
        from core.services.session_restore_service import SessionRestoreService
        from core.services.session_manager import SessionManager
        
        # Get session list
        session_manager = SessionManager()
        sessions = session_manager.list_sessions()
        
        print(f"Found {len(sessions)} sessions:")
        for session in sessions[:3]:  # Show first 3
            print(f"  - {session.name} (ID: {session.id[:8]}...)")
            print(f"    Created: {session.created_at}")
            print(f"    Closed cleanly: {session.closed_cleanly}")
            print(f"    Participants: {session.participant_count}, Races: {session.race_count}")
        
        # Test restore of session with actual database
        target_session = None
        for session in sessions:
            session_db_path = Path(session_manager.get_sessions_dir()) / session.id / "database.sqlite"
            if session_db_path.exists():
                target_session = session
                break
                
        if target_session:
            print(f"\n=== Testing Restore of: {target_session.name} ===")
            
            restore_service = SessionRestoreService()
            result = restore_service.restore_session(target_session.id)
            
            if result.success:
                print(f"✅ Restore successful!")
                print(f"   Session name: {result.session_name}")
                print(f"   Database path: {result.db_path}")
                print(f"   Settings keys: {len(result.settings)}")
                print(f"   Clock state entries: {len(result.clock_state)}")
                print(f"   UI state keys: {len(result.ui_state)}")
                
                # Verify database exists and has data
                if result.db_path.exists():
                    import sqlite3
                    conn = sqlite3.connect(str(result.db_path))
                    cursor = conn.cursor()
                    
                    cursor.execute("SELECT COUNT(*) FROM participants")
                    participant_count = cursor.fetchone()[0]
                    
                    cursor.execute("SELECT COUNT(*) FROM races") 
                    race_count = cursor.fetchone()[0]
                    
                    print(f"   Database verification: {participant_count} participants, {race_count} races")
                    
                    # Check if this matches metadata
                    if participant_count == target_session.participant_count:
                        print("✅ Participant count matches metadata!")
                    else:
                        print(f"⚠️  Participant count mismatch: DB={participant_count}, Meta={target_session.participant_count}")
                    
                    conn.close()
                else:
                    print("❌ Database file not found!")
                    
            else:
                print(f"❌ Restore failed: {result.error_message}")
        else:
            print("No sessions found to test restore")
            
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_session_restore()
