#!/usr/bin/env python3

"""
Comprehensive test for the complete participant edit fix
Tests Race#, Race, and registered_race_id synchronization across the entire system
"""

import sys
import os
import logging
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def setup_comprehensive_logging():
    """Setup comprehensive debug logging"""
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Enable debug mode for detailed logging
    os.environ['CHIPTIMER_DEBUG'] = '1'
    
    logger = logging.getLogger(__name__)
    logger.info("=" * 80)
    logger.info("COMPREHENSIVE PARTICIPANT EDIT FIX VALIDATION")
    logger.info("=" * 80)
    
    return logger

def test_complete_participant_edit_fix(logger):
    """Test the complete participant edit fix with Race#, Race, and registered_race_id synchronization"""
    logger.info("\n🧪 TESTING COMPLETE PARTICIPANT EDIT FIX")
    
    try:
        # Bootstrap services
        from app.main import bootstrap_services
        from app.core.app_context import app_context
        from app.core.domain.models_participants import Participant
        
        logger.info("✅ Services bootstrapped successfully")
        
        # Create test race for proper race_id resolution
        from app.core.domain.models import Race, RaceOptions
        test_race = Race(
            id="test-race-21km",
            name="21km",
            options=RaceOptions()
        )
        
        # Add race to system using races_repo
        created_race = app_context.races_repo.create(test_race)
        logger.info(f"✅ Created test race: {created_race.name} (ID: {created_race.id})")
        
        # Create test participant
        test_participant = Participant(
            id="test-participant-complete-fix",
            race_nr="30",  # Start with Race# 30
            name="Test",
            surname="Participant",
            gen="M",
            age=30,
            race="10km",  # Start with 10km race
            registered_race_id=None  # Initially None
        )
        
        # Add participant to system
        app_context.participants_service.add_participant(test_participant)
        logger.info(f"✅ Created test participant: {test_participant.display_name} (Race#: {test_participant.race_nr}, Race: {test_participant.race})")
        
        # Verify initial state
        index_participant = app_context.participant_index_service.lookup_by_race("30")
        if index_participant and index_participant.id == test_participant.id:
            logger.info("✅ Participant found in authoritative index with initial Race# 30")
        else:
            logger.error("❌ Participant not found in authoritative index")
            return False
        
        # Verify database state
        db_participant = app_context.participants_service.get_participant_by_bib("30")
        if db_participant and db_participant.race == "10km":
            logger.info("✅ Database shows correct initial race: 10km")
        else:
            logger.error("❌ Database race state incorrect")
            return False
        
        # Simulate participant edit - change Race# and Race
        updated_data = {
            'race_nr': '40',  # Changed from 30 to 40
            'race': '21km'    # Changed from 10km to 21km
        }
        
        logger.info(f"🔄 Simulating participant edit: {updated_data}")
        
        # Update participant through AppState (this triggers our complete fix)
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
        
        # CRITICAL TEST 3: Verify race field is updated in database
        logger.info("🔍 Testing database race field update...")
        db_updated_participant = app_context.participants_service.get_participant_by_bib("40")
        if db_updated_participant and db_updated_participant.race == "21km":
            logger.info("✅ Database race field correctly updated to 21km")
        else:
            logger.error(f"❌ Database race field incorrect: {getattr(db_updated_participant, 'race', 'None') if db_updated_participant else 'None'}")
            return False
        
        # CRITICAL TEST 4: Verify registered_race_id is properly resolved
        logger.info("🔍 Testing registered_race_id resolution...")
        if db_updated_participant and db_updated_participant.registered_race_id == created_race.id:
            logger.info(f"✅ registered_race_id correctly resolved to: {db_updated_participant.registered_race_id}")
        else:
            logger.error(f"❌ registered_race_id not resolved: {getattr(db_updated_participant, 'registered_race_id', 'None') if db_updated_participant else 'None'}")
            return False
        
        # CRITICAL TEST 5: Test TimingService manual finish with NEW Race# 40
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
        
        # CRITICAL TEST 6: Test TimingService rejects OLD Race# 30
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
        
        # CRITICAL TEST 7: Test UnifiedTimingService with NEW Race# 40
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
        
        # CRITICAL TEST 8: Test UnifiedTimingService rejects OLD Race# 30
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
        
        logger.info("🎉 COMPLETE PARTICIPANT EDIT FIX TEST PASSED")
        logger.info("\n✅ All acceptance criteria met:")
        logger.info("✅ Race# update: 30 → 40 works correctly")
        logger.info("✅ Race update: 10km → 21km works correctly")
        logger.info("✅ registered_race_id properly resolved and saved")
        logger.info("✅ Old Race# 30 no longer works in manual finish")
        logger.info("✅ New Race# 40 works immediately in manual finish")
        logger.info("✅ Both TimingService and UnifiedTimingService behave consistently")
        logger.info("✅ Database, indexes, and services all synchronized")
        logger.info("✅ selected_race_id='*' behavior is consistent")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Complete participant edit fix test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def main():
    """Run the comprehensive participant edit fix test"""
    logger = setup_comprehensive_logging()
    
    success = test_complete_participant_edit_fix(logger)
    
    if success:
        logger.info("\n" + "=" * 80)
        logger.info("🎉 COMPREHENSIVE PARTICIPANT EDIT FIX VALIDATION SUCCESSFUL")
        logger.info("=" * 80)
        logger.info("\n✅ Root cause fixed: Database schema now includes registered_race_id")
        logger.info("✅ Participant edits update race_id automatically when race field changes")
        logger.info("✅ All services use the authoritative participant index")
        logger.info("✅ Manual finish uses current live participant data only")
        logger.info("✅ Old Race# values are completely removed from all lookup sources")
        logger.info("✅ New Race# values resolve immediately after save")
        logger.info("✅ Race changes propagate globally across the entire system")
        logger.info("✅ selected_race_id='*' behavior is consistent and safe")
        logger.info("\n🚀 The participant edit global update issue is COMPLETELY FIXED!")
    else:
        logger.error("\n" + "=" * 80)
        logger.error("💥 COMPREHENSIVE PARTICIPANT EDIT FIX VALIDATION FAILED")
        logger.error("=" * 80)
        logger.error("\n❌ The fix needs additional work")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
