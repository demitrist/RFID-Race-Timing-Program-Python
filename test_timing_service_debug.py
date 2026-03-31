#!/usr/bin/env python3
"""
Debug script to check what the timing service is actually returning for split seconds
"""

import logging
import sys
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def main():
    """Debug the timing service directly"""
    
    logger.info("Debugging timing service split seconds...")
    
    try:
        from core.app_context import app_context
        from core.services.timing_service import TimingService
        
        # Create timing service instance like the results sync service does
        timing_service = TimingService()
        
        # Test the exact race IDs from the logs
        test_races = [
            "fda0c3c3-7af2-4297-8e59-d97529b5bf76",  # 10km race
            "250972e7-0329-4f31-ab75-a7094ea5aafa",  # 42km race
            "3276ed9a-c041-4070-8d55-b1526db345bd",  # 21km race
        ]
        
        for race_id in test_races:
            logger.info(f"\n--- Testing race_id: {race_id} ---")
            
            # Call the exact same method as results sync service
            split_seconds = timing_service._get_race_split_seconds_setting(race_id)
            logger.info(f"Timing service split_seconds for {race_id}: {split_seconds}")
            
            # Also check if we can get race info
            try:
                if hasattr(app_context, 'race_service') and app_context.race_service:
                    race = app_context.race_service.get_race(race_id)
                    if race and hasattr(race, 'options'):
                        race_split_seconds = race.options.export_split_seconds
                        logger.info(f"Race options split_seconds for {race_id}: {race_split_seconds}")
                    else:
                        logger.info(f"Race {race_id} has no options")
                else:
                    logger.info(f"Race service not available")
            except Exception as e:
                logger.error(f"Error checking race info: {e}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error debugging timing service: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
