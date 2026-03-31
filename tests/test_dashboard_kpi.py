#!/usr/bin/env python3
"""
Test script for dashboard KPI updates
"""

import sys
import os
import time

# Add project root to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

def test_dashboard_kpi():
    """Test dashboard KPI functionality"""
    print("🧪 Testing Dashboard KPI Updates")
    
    try:
        # Import required modules
        from app.core.domain.models_participants import Participant, Gender
        from app.participants.services.participants_service import ParticipantsService
        from app.core.services.stats_service import StatsService, StatsSnapshot
        from app.core.app_context import app_context
        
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
        
        # Create mock stats service
        stats_service = StatsService(
            participants_service=participants_service,
            results_service=None,
            devices_service=None
        )
        
        # Test initial stats
        initial_stats = stats_service.get_current_stats()
        print(f"📊 Initial Stats: participants={initial_stats.participants_total}, finishes={initial_stats.finishes_total}, warnings={initial_stats.warnings_total}")
        
        # Test stats change signal
        def on_stats_changed(stats: StatsSnapshot):
            print(f"🔄 Stats Updated: participants={stats.participants_total}, finishes={stats.finishes_total}, warnings={stats.warnings_total}")
        
        stats_service.stats_changed.connect(on_stats_changed)
        
        # Trigger recompute
        stats_service._schedule_recompute()
        
        # Wait for recompute
        time.sleep(0.2)
        
        updated_stats = stats_service.get_current_stats()
        print(f"📊 Updated Stats: participants={updated_stats.participants_total}, finishes={updated_stats.finishes_total}, warnings={updated_stats.warnings_total}")
        
        print("✅ Dashboard KPI test completed successfully!")
        print("📝 Now you can:")
        print("   1. Start the application and navigate to Dashboard")
        print("   2. Import participants and watch KPI tiles update in real-time")
        print("   3. Create races and start timing")
        print("   4. Record finishes and watch counts update")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_dashboard_kpi()
    sys.exit(0 if success else 1)
