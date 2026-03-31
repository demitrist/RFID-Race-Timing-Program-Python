#!/usr/bin/env python3
"""
Diagnostic script to fix race data corruption issues
"""

import sys
import os
from datetime import datetime

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.domain.models import RaceOptions
from data.repositories.race_repository import RaceRepository
from core.services.race_service import RaceService

def diagnose_and_fix_race_data():
    """Diagnose and fix race data corruption issues"""
    print("🔧 Diagnosing and fixing race data...")
    
    # Create repositories and services with proper database manager
    from core.storage.session_db import SessionDatabaseManager
    db_manager = SessionDatabaseManager()
    race_repo = RaceRepository(db_manager)
    race_service = RaceService(race_repo)
    
    # Get all races
    races = race_service.list_races()
    print(f"Found {len(races)} races in database")
    
    fixed_races = []
    
    for race in races:
        print(f"\n--- Race: {race.name} (ID: {race.id}) ---")
        print(f"  laps_enabled: {race.options.laps_enabled}")
        print(f"  lap_mode: {race.options.lap_mode}")
        print(f"  lap_count: {race.options.lap_count} (type: {type(race.options.lap_count).__name__})")
        print(f"  lap_time_blocker_minutes: {race.options.lap_time_blocker_minutes}")
        
        # Check for data corruption
        needs_fix = False
        fixed_options = RaceOptions()
        
        # Fix lap_count if it's a string
        if isinstance(race.options.lap_count, str):
            print(f"  ❌ CORRUPTION: lap_count is string '{race.options.lap_count}' instead of integer")
            needs_fix = True
            
            # Determine correct lap_count
            if race.options.lap_mode == "fixed":
                fixed_options.lap_count = 1  # Default to 1 lap
            else:
                fixed_options.lap_count = 1  # Default to 1 lap
                
            print(f"  🔧 FIX: Setting lap_count to {fixed_options.lap_count}")
        else:
            fixed_options.lap_count = race.options.lap_count
        
        # Fix lap_time_blocker_minutes if needed
        if race.options.lap_time_blocker_minutes is None:
            print(f"  ❌ CORRUPTION: lap_time_blocker_minutes is None")
            needs_fix = True
            fixed_options.lap_time_blocker_minutes = 0
            print(f"  🔧 FIX: Setting lap_time_blocker_minutes to 0")
        else:
            fixed_options.lap_time_blocker_minutes = race.options.lap_time_blocker_minutes
        
        # Copy other fields
        fixed_options.sms_enabled = race.options.sms_enabled
        fixed_options.laps_enabled = race.options.laps_enabled
        fixed_options.lap_mode = race.options.lap_mode
        fixed_options.export_split_seconds = race.options.export_split_seconds
        fixed_options.waves_enabled = race.options.waves_enabled
        
        # Apply fix if needed
        if needs_fix:
            try:
                print(f"  💾 Applying fixes to race {race.name}...")
                updated_race = race_service.update_race(
                    race_id=race.id,
                    name=race.name,
                    start_time=race.start_time,
                    options=fixed_options
                )
                fixed_races.append(updated_race)
                print(f"  ✅ Successfully fixed race {race.name}")
                
                # Verify the fix
                print(f"  🔍 Verification:")
                print(f"    lap_count: {updated_race.options.lap_count} (type: {type(updated_race.options.lap_count).__name__})")
                print(f"    lap_time_blocker_minutes: {updated_race.options.lap_time_blocker_minutes}")
                
            except Exception as e:
                print(f"  ❌ FAILED to fix race {race.name}: {e}")
        else:
            print(f"  ✅ Race data is OK")
    
    print(f"\n📊 Summary:")
    print(f"  Total races: {len(races)}")
    print(f"  Races fixed: {len(fixed_races)}")
    
    if fixed_races:
        print(f"\n🎉 Fixed races:")
        for race in fixed_races:
            print(f"  - {race.name}: lap_count={race.options.lap_count}, lap_time_blocker_minutes={race.options.lap_time_blocker_minutes}")
    
    return len(fixed_races) > 0

if __name__ == "__main__":
    print("🚀 Race Data Diagnostic & Fix Tool")
    print("=" * 50)
    
    try:
        fixes_applied = diagnose_and_fix_race_data()
        
        if fixes_applied:
            print("\n" + "=" * 50)
            print("✅ Race data has been fixed! Please restart the application.")
        else:
            print("\n" + "=" * 50)
            print("✅ No race data issues found.")
        
    except Exception as e:
        print(f"\n❌ Diagnostic failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
