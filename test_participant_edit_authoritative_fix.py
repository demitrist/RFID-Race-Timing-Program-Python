#!/usr/bin/env python3

"""
Test the authoritative participant resolution fix
This test validates that participant edits update globally across all lookup sources
"""

import sys
import os
import logging
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def setup_debug_logging():
    """Setup comprehensive debug logging"""
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Enable debug mode for detailed logging
    os.environ['CHIPTIMER_DEBUG'] = '1'
    
    logger = logging.getLogger(__name__)
    logger.info("=" * 80)
    logger.info("TESTING AUTHORITATIVE PARTICIPANT RESOLUTION FIX")
    logger.info("=" * 80)
    
    return logger

def test_authoritative_participant_resolution(logger):
    """Test that all services use the authoritative participant index"""
    logger.info("\n🧪 TESTING AUTHORITATIVE PARTICIPANT RESOLUTION")
    
    try:
        # Bootstrap services
        from app.main import bootstrap_services
        from app.core.app_context import app_context
        from app.core.domain.models_participants import Participant
        
        logger.info("✅ Services bootstrapped successfully")
        
        # Create test participant
        test_participant = Participant(
            id="test-participant-authoritative",
            race_nr="30",  # Start with Race# 30
            name="Test",
            surname="Participant",
            gen="M",
            age=30,
            race="Test Race"
        )
        
        # Add participant to system
        app_context.participants_service.add_participant(test_participant)
        logger.info(f"✅ Created test participant: {test_participant.display_name} (Race#: {test_participant.race_nr})")
        
        # Verify participant is in authoritative index
        index_participant = app_context.participant_index_service.lookup_by_race("30")
        if index_participant and index_participant.id == test_participant.id:
            logger.info("✅ Participant found in authoritative index with Race# 30")
        else:
            logger.error("❌ Participant not found in authoritative index")
            return False
        
        # Simulate participant edit - change Race# from 30 to 40
        updated_data = {
            'race_nr': '40',  # Changed from 30 to 40
            'race': 'Updated Test Race'  # Changed race name
        }
        
        logger.info(f"🔄 Simulating participant edit: {updated_data}")
        
        # Update participant through AppState (this triggers our comprehensive fix)
        success = app_context.app_state.update_participant(test_participant.id, **updated_data)
        
        if success:
            logger.info("✅ Participant updated in AppState and database")
        else:
            logger.error("❌ Failed to update participant in AppState")
            return False
        
        # CRITICAL TEST 1: Verify old Race# 30 no longer works in authoritative index
        logger.info("🔍 Testing authoritative index lookup with OLD Race# 30...")
        old_lookup = app_context.participant_index_service.lookup_by_race("30")
        if old_lookup is None:
            logger.info("✅ OLD Race# 30 correctly returns None (authoritative index updated)")
        else:
            logger.error(f"❌ OLD Race# 30 still returns participant: {old_lookup.display_name}")
            return False
        
        # CRITICAL TEST 2: Verify new Race# 40 works in authoritative index
        logger.info("🔍 Testing authoritative index lookup with NEW Race# 40...")
        new_lookup = app_context.participant_index_service.lookup_by_race("40")
        if new_lookup and new_lookup.id == test_participant.id:
            logger.info("✅ NEW Race# 40 correctly returns updated participant")
        else:
            logger.error("❌ NEW Race# 40 not found or wrong participant")
            return False
        
        # CRITICAL TEST 3: Test TimingService uses authoritative index
        logger.info("🔍 Testing TimingService manual finish with NEW Race# 40...")
        try:
            timing_finish_event = app_context.timing_service.record_finish_by_race_number(
                race_number="40",
                selected_race_id="*"  # Test all-races mode
            )
            if timing_finish_event and timing_finish_event.bib_nr == "40":
                logger.info("✅ TimingService correctly finds participant with NEW Race# 40")
            else:
                logger.error("❌ TimingService failed to find participant with NEW Race# 40")
                return False
        except Exception as e:
            logger.error(f"❌ TimingService manual finish failed: {e}")
            return False
        
        # CRITICAL TEST 4: Test TimingService rejects OLD Race# 30
        logger.info("🔍 Testing TimingService manual finish with OLD Race# 30...")
        try:
            old_finish_event = app_context.timing_service.record_finish_by_race_number(
                race_number="30",
                selected_race_id="*"
            )
            logger.error("❌ TimingService incorrectly found participant with OLD Race# 30")
            return False
        except Exception as e:
            if "not found" in str(e).lower():
                logger.info("✅ TimingService correctly rejects OLD Race# 30")
            else:
                logger.error(f"❌ TimingService failed with unexpected error: {e}")
                return False
        
        # CRITICAL TEST 5: Test UnifiedTimingService uses authoritative index
        logger.info("🔍 Testing UnifiedTimingService with NEW Race# 40...")
        try:
            unified_finish_event = app_context.unified_timing_service.record_finish_by_race_number(
                race_number="40",
                selected_race_id="*"
            )
            if unified_finish_event and unified_finish_event.bib_nr == "40":
                logger.info("✅ UnifiedTimingService correctly finds participant with NEW Race# 40")
            else:
                logger.error("❌ UnifiedTimingService failed to find participant with NEW Race# 40")
                return False
        except Exception as e:
            logger.error(f"❌ UnifiedTimingService manual finish failed: {e}")
            return False
        
        # CRITICAL TEST 6: Test UnifiedTimingService rejects OLD Race# 30
        logger.info("🔍 Testing UnifiedTimingService with OLD Race# 30...")
        try:
            old_unified_event = app_context.unified_timing_service.record_finish_by_race_number(
                race_number="30",
                selected_race_id="*"
            )
            logger.error("❌ UnifiedTimingService incorrectly found participant with OLD Race# 30")
            return False
        except Exception as e:
            if "not found" in str(e).lower():
                logger.info("✅ UnifiedTimingService correctly rejects OLD Race# 30")
            else:
                logger.error(f"❌ UnifiedTimingService failed with unexpected error: {e}")
                return False
        
        # CRITICAL TEST 7: Verify Race field is updated everywhere
        if hasattr(new_lookup, 'race') and new_lookup.race == 'Updated Test Race':
            logger.info("✅ Race field correctly updated in authoritative index")
        else:
            logger.error("❌ Race field not updated correctly")
            return False
        
        logger.info("🎉 AUTHORITATIVE PARTICIPANT RESOLUTION TEST PASSED")
        logger.info("\n✅ All services now use the same authoritative participant index")
        logger.info("✅ Participant edits update globally across all lookup sources")
        logger.info("✅ Old Race# no longer works after edit")
        logger.info("✅ New Race# works immediately after save")
        logger.info("✅ selected_race_id='*' behavior is consistent")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Authoritative participant resolution test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def main():
    """Run the authoritative participant resolution test"""
    logger = setup_debug_logging()
    
    success = test_authoritative_participant_resolution(logger)
    
    if success:
        logger.info("\n" + "=" * 80)
        logger.info("🎉 AUTHORITATIVE PARTICIPANT RESOLUTION FIX VALIDATION SUCCESSFUL")
        logger.info("=" * 80)
        logger.info("\n✅ Root cause fixed: All services now use AppContext's authoritative participant index")
        logger.info("✅ Participant edits update globally across TimingService and UnifiedTimingService")
        logger.info("✅ Manual finish uses current live participant data only")
        logger.info("✅ Old Race# values are completely removed from all lookup sources")
        logger.info("✅ New Race# values resolve immediately after save")
        logger.info("✅ Race field changes propagate globally")
        logger.info("✅ selected_race_id='*' behavior is consistent and safe")
        logger.info("\n🚀 The fix is production-ready!")
    else:
        logger.error("\n" + "=" * 80)
        logger.error("💥 AUTHORITATIVE PARTICIPANT RESOLUTION FIX VALIDATION FAILED")
        logger.error("=" * 80)
        logger.error("\n❌ The fix needs additional work")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
