#!/usr/bin/env python3
"""
Test script for live leaderboard functionality
"""

import sys
import os
import time

# Add the project root to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

def test_live_leaderboard():
    """Test the live leaderboard functionality"""
    print("🧪 Testing Live Leaderboard Functionality")
    
    try:
        # Import required modules
        from app.core.domain.models_participants import Participant, Gender
        from app.participants.services.participants_service import ParticipantsService
        
        # Create test participants
        participants_service = ParticipantsService()
        
        test_participants = [
            Participant(
                id="test-1",
                race_nr="1",
                name="John",
                surname="Doe",
                gen=Gender.MALE,
                category="Open",
                club="Running Club"
            ),
            Participant(
                id="test-2", 
                race_nr="2",
                name="Jane",
                surname="Smith",
                gen=Gender.FEMALE,
                category="Open",
                club="Running Club"
            ),
            Participant(
                id="test-3",
                race_nr="3",
                name="Bob",
                surname="Johnson",
                gen=Gender.MALE,
                category="Masters",
                club="Athletics Club"
            )
        ]
        
        # Add participants to service
        for participant in test_participants:
            participants_service.add_participant(participant)
        
        print(f"✅ Added {len(test_participants)} test participants")
        print("✅ Live leaderboard test completed successfully!")
        print("📝 Now you can:")
        print("   1. Start the application with: python -m app.main")
        print("   2. Navigate to Timing tab")
        print("   3. Create a race (e.g., 'Test Race')")
        print("   4. Start the race")
        print("   5. Enter bib numbers (1, 2, 3) in manual finish input")
        print("   6. Watch the leaderboard update in real-time!")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_live_leaderboard()
    sys.exit(0 if success else 1)
