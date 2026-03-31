#!/usr/bin/env python3
"""
Debug script to check split seconds settings for races
"""

import logging
import sys
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def main():
    """Debug split seconds settings"""
    
    logger.info("Debugging split seconds settings...")
    
    try:
        from core.app_context import app_context
        from core.services.results_sync_service import ResultsExportService
        
        export_service = ResultsExportService()
        
        # Test the specific races from the logs
        test_races = [
            "fda0c3c3-7af2-4297-8e59-d97529b5bf76",  # 10km race (Victoria Olson, Adam Munoz)
            "250972e7-0329-4f31-ab75-a7094ea5aafa",  # 42km race (Michael Abbott)
            "3276ed9a-c041-4070-8d55-b1526db345bd",  # 21km race (Kirsten Perez)
        ]
        
        for race_id in test_races:
            logger.info(f"\n--- Testing race_id: {race_id} ---")
            
            # Get split seconds setting
            split_seconds = export_service._get_race_split_seconds_setting(race_id)
            logger.info(f"Split seconds setting: {split_seconds}")
            
            # Get race info
            if hasattr(app_context, 'race_service') and app_context.race_service:
                race = app_context.race_service.get_race(race_id)
                if race:
                    logger.info(f"Race name: {race.name}")
                    if hasattr(race, 'options') and race.options:
                        logger.info(f"Race options: {race.options}")
                        if hasattr(race.options, 'export_split_seconds'):
                            logger.info(f"Export split seconds: {race.options.export_split_seconds}")
                    else:
                        logger.info("Race has no options")
                else:
                    logger.info("Race not found")
            else:
                logger.info("Race service not available")
        
        logger.info("\n--- Test Results ---")
        
        # Test formatting with and without split seconds
        test_elapsed_ms = 31240  # Victoria Olson's time
        logger.info(f"Testing with elapsed_ms: {test_elapsed_ms}")
        
        # Test with split seconds = False (should show HH:MM:SS)
        formatted_no_split = export_service._format_elapsed_time(test_elapsed_ms, False)
        logger.info(f"Formatted without split seconds: {formatted_no_split}")
        
        # Test with split seconds = True (should show HH:MM:SS:CS)
        formatted_with_split = export_service._format_elapsed_time(test_elapsed_ms, True)
        logger.info(f"Formatted with split seconds: {formatted_with_split}")
        
        # Expected result from leaderboard screenshot: 00:00:31:24
        expected = "00:00:31:24"
        logger.info(f"Expected from leaderboard: {expected}")
        
        if formatted_with_split == expected:
            logger.info("✅ Split seconds formatting matches expected")
        else:
            logger.error(f"❌ Split seconds formatting mismatch: got {formatted_with_split}, expected {expected}")
        
        return formatted_with_split == expected
        
    except Exception as e:
        logger.error(f"❌ Error debugging split seconds: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
