#!/usr/bin/env python3
"""
Test the session picker and restore flow
"""

import sys
import os
from pathlib import Path

# Add app directory to path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def test_session_picker_logic():
    """Test session picker list functionality"""
    print("=== Testing Session Picker Logic ===")
    
    try:
        from core.services.session_manager import SessionManager
        from core.services.session_restore_service import SessionRestoreService
        
        # Get session list (what the picker would show)
        session_manager = SessionManager()
        sessions = session_manager.list_sessions()
        
        print(f"Session picker would show {len(sessions)} sessions:")
        
        # Separate clean and dirty sessions
        clean_sessions = [s for s in sessions if s.closed_cleanly]
        dirty_sessions = [s for s in sessions if not s.closed_cleanly]
        
        print(f"  Clean sessions: {len(clean_sessions)}")
        print(f"  Dirty sessions (crashed): {len(dirty_sessions)}")
        
        # Show dirty sessions (these would show recovery banner)
        if dirty_sessions:
            print("\nSessions that would show recovery banner:")
            for session in dirty_sessions[:3]:
                print(f"  🔄 {session.name} - crashed at {session.last_saved_at}")
        
        # Test restore of a dirty session that actually has a database
        target_session = None
        for session in dirty_sessions:
            db_path = Path(session_manager.get_sessions_dir()) / session.id / "database.sqlite"
            if db_path.exists():
                target_session = session
                break
                
        if not target_session and clean_sessions:
            # If no dirty session has DB, try a clean one
            for session in clean_sessions:
                db_path = Path(session_manager.get_sessions_dir()) / session.id / "database.sqlite"
                if db_path.exists():
                    target_session = session
                    break
        
        if target_session:
            print(f"\n=== Testing Restore of Session: {target_session.name} (closed_cleanly={target_session.closed_cleanly}) ===")
            
            restore_service = SessionRestoreService()
            result = restore_service.restore_session(target_session.id)
            
            if result.success:
                print(f"✅ Restore service can read the session")
                print(f"   Database file exists: {result.db_path.exists()}")
                
                # Check database contents
                import sqlite3
                conn = sqlite3.connect(str(result.db_path))
                cursor = conn.cursor()
                
                try:
                    cursor.execute("SELECT COUNT(*) FROM participants")
                    participant_count = cursor.fetchone()[0]
                    cursor.execute("SELECT COUNT(*) FROM races")
                    race_count = cursor.fetchone()[0]
                    
                    print(f"   Database contents: {participant_count} participants, {race_count} races")
                    
                    # This is the key test: does the restored database have data?
                    if participant_count > 0:
                        print("✅ RESTORED DATABASE HAS DATA - Session restore should work!")
                    else:
                        print("❌ RESTORED DATABASE EMPTY - This explains why restore shows 0 participants")
                        
                except Exception as e:
                    print(f"❌ Error reading restored database: {e}")
                finally:
                    conn.close()
            else:
                print(f"❌ Restore failed: {result.error_message}")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_session_picker_logic()
