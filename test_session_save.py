#!/usr/bin/env python3
"""
Test script to create a session, add participants, and verify save includes data
"""

import sys
import os
from pathlib import Path

# Add app directory to path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def test_session_save_with_data():
    """Test that session save includes participant data"""
    print("=== Testing Session Save with Participants ===")
    
    try:
        # Import required modules
        from core.services.session_manager import SessionManager
        from participants.services.participants_service import ParticipantsService
        from core.storage.session_db import get_session_db_manager
        from core.domain.models_participants import Participant
        from datetime import datetime
        
        # Create session manager
        session_manager = SessionManager()
        
        # Get database manager
        db_manager = get_session_db_manager()
        
        # Create fresh session
        if not db_manager.create_new_session_db():
            print("❌ Failed to create session database")
            return
        
        # Create participants service
        participants_service = ParticipantsService(db_manager=db_manager)
        
        # Create test participants
        test_participants = [
            Participant(
                id="test-1",
                race_nr="101",
                name="Test Runner 1",
                surname="Runner",
                title="Mr",
                gen="M",
                age=25,
                chip_number="CHIP001",
                event_name="Test Event"
            ),
            Participant(
                id="test-2", 
                race_nr="102",
                name="Test Runner 2",
                surname="Runner",
                title="Ms",
                gen="F",
                age=30,
                chip_number="CHIP002",
                event_name="Test Event"
            )
        ]
        
        # Add participants (this should trigger session save)
        print(f"Adding {len(test_participants)} test participants...")
        for participant in test_participants:
            participants_service.add_participant(participant)
        
        # Verify participants are in database
        all_participants = participants_service.get_all_participants()
        print(f"✅ Participants in database: {len(all_participants)}")
        
        # Force a session save
        session_manager._current_session_id = "test-save-session"
        session_manager._current_session_name = "Test Save Session"
        
        # CRITICAL: Set db_manager in app_context for save to work
        from core.app_context import app_context
        app_context.db_manager = db_manager
        
        print("Triggering session save...")
        success = session_manager.save_now()
        print(f"Session save result: {success}")
        
        # Check if session files were created with data
        if success:
            session_dir = session_manager.get_sessions_dir() / "test-save-session"
            if session_dir.exists():
                import sqlite3
                db_path = session_dir / "database.sqlite"
                if db_path.exists():
                    conn = sqlite3.connect(str(db_path))
                    cursor = conn.execute("SELECT COUNT(*) FROM participants")
                    count = cursor.fetchone()[0]
                    conn.close()
                    
                    if count > 0:
                        print(f"✅ SUCCESS: Saved session contains {count} participants")
                    else:
                        print(f"❌ FAILURE: Saved session contains 0 participants")
                else:
                    print("❌ FAILURE: No database file in saved session")
            else:
                print("❌ FAILURE: No session directory created")
        else:
            print("❌ FAILURE: Session save failed")
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_session_save_with_data()
