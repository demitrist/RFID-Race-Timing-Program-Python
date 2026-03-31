"""
Test script to assign chip numbers to existing participants
This will help test the RFID chip processing
"""

import sys
import os
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def main():
    """Assign chip numbers to participants for testing"""
    print("Assigning chip numbers to participants...")
    
    try:
        # Import required modules
        from core.app_context import app_context
        from core.domain.models_participants import Participant
        from participants.services.participants_service import get_participants_service
        
        # Get participants service
        participants_service = get_participants_service()
        
        # Get all participants
        participants = participants_service.get_all_participants()
        print(f"Found {len(participants)} participants")
        
        if not participants:
            print("No participants found. Please import some participants first.")
            return
        
        # Assign chip numbers to first few participants using the EPC format we detected
        test_chips = [
            "4C5231120210000000000743",
            "4C5231120210000000000755", 
            "4C5231120210000000000786",
            "4C5231120210000000000779",
            "4C5231120210000000000792"
        ]
        
        updated_count = 0
        for i, participant in enumerate(participants[:len(test_chips)]):
            if not participant.chip_number:  # Only update if no chip number exists
                participant.chip_number = test_chips[i]
                participants_service.add_participant(participant)
                print(f"Assigned chip {test_chips[i]} to participant {participant.race_nr}: {participant.display_name}")
                updated_count += 1
            else:
                print(f"Participant {participant.race_nr} already has chip: {participant.chip_number}")
        
        print(f"Updated {updated_count} participants with chip numbers")
        
        # Rebuild participant index
        if app_context.participant_index_service:
            app_context.participant_index_service.rebuild_index(participants)
            print("Participant index rebuilt")
            
            # Show index statistics
            stats = app_context.participant_index_service.get_statistics()
            print(f"Index stats: {stats}")
        
        print("Chip assignment complete!")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
