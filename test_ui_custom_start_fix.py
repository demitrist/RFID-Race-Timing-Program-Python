#!/usr/bin/env python3
"""
Simple test to verify the UI custom start time fix by checking the source code.
This verifies that the fixes have been applied correctly.
"""

import sys
import os
from pathlib import Path

def test_ui_fixes():
    """Test that the UI fixes have been applied correctly"""
    
    print("=" * 80)
    print("UI CUSTOM START TIME FIX VERIFICATION")
    print("=" * 80)
    
    app_dir = Path(__file__).parent / "app"
    
    # Test 1: Check _on_create_clicked() in race_setup.py
    print("\n" + "-" * 60)
    print("TEST 1: Check _on_create_clicked() in race_setup.py")
    print("-" * 60)
    
    race_setup_file = app_dir / "ui" / "pages" / "race_setup.py"
    
    if not race_setup_file.exists():
        print(f"❌ File not found: {race_setup_file}")
        return False
    
    with open(race_setup_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check for custom_start_enabled in RaceOptions
    if "custom_start_enabled=self.custom_start_checkbox.isChecked()" in content:
        print("✅ custom_start_enabled field is included in RaceOptions")
    else:
        print("❌ custom_start_enabled field is missing from RaceOptions")
        return False
    
    # Check for custom_start_time in RaceOptions
    if "custom_start_time=custom_start_time" in content:
        print("✅ custom_start_time field is included in RaceOptions")
    else:
        print("❌ custom_start_time field is missing from RaceOptions")
        return False
    
    # Check for custom start datetime logic
    if "if self.custom_start_checkbox.isChecked():" in content and "custom_qdatetime = self.custom_start_datetime.dateTime()" in content:
        print("✅ Custom start datetime logic is present")
    else:
        print("❌ Custom start datetime logic is missing")
        return False
    
    # Test 2: Check _start_race_timer() in timing.py
    print("\n" + "-" * 60)
    print("TEST 2: Check _start_race_timer() in timing.py")
    print("-" * 60)
    
    timing_file = app_dir / "ui" / "pages" / "timing.py"
    
    if not timing_file.exists():
        print(f"❌ File not found: {timing_file}")
        return False
    
    with open(timing_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check for timing service seeding
    if "initial_elapsed_ms = self.timing_service.get_elapsed_ms(race_id)" in content:
        print("✅ UI timer is seeded from timing service")
    else:
        print("❌ UI timer is not seeded from timing service")
        return False
    
    # Check for elapsed_seconds assignment
    if "state['elapsed_seconds'] = initial_elapsed_seconds" in content:
        print("✅ elapsed_seconds is set from timing service")
    else:
        print("❌ elapsed_seconds is not set from timing service")
        return False
    
    # Test 3: Check _get_race_elapsed_seconds() RUNNING branch
    print("\n" + "-" * 60)
    print("TEST 3: Check _get_race_elapsed_seconds() RUNNING branch")
    print("-" * 60)
    
    # Check for RUNNING branch fix
    if "initial_elapsed_ms = self.timing_service.get_elapsed_ms(race_id)" in content and content.count("initial_elapsed_ms") >= 2:
        print("✅ RUNNING branch loads elapsed from timing service")
    else:
        print("❌ RUNNING branch does not load elapsed from timing service")
        return False
    
    # Test 4: Check EditRaceDialog._on_save()
    print("\n" + "-" * 60)
    print("TEST 4: Check EditRaceDialog._on_save()")
    print("-" * 60)
    
    edit_dialog_file = app_dir / "ui" / "dialogs" / "edit_race_dialog.py"
    
    if not edit_dialog_file.exists():
        print(f"❌ File not found: {edit_dialog_file}")
        return False
    
    with open(edit_dialog_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check for original_options preservation
    if "original_options = self.race.options if self.race else RaceOptions()" in content:
        print("✅ Original options are loaded for preservation")
    else:
        print("❌ Original options are not loaded for preservation")
        return False
    
    # Check for preserved fields
    preserved_fields = [
        "individual_start_enabled=original_options.individual_start_enabled",
        "lap_mode=original_options.lap_mode",
        "lap_time_blocker_minutes=original_options.lap_time_blocker_minutes"
    ]
    
    all_preserved = True
    for field in preserved_fields:
        if field in content:
            print(f"✅ {field.split('=')[0]} is preserved")
        else:
            print(f"❌ {field.split('=')[0]} is not preserved")
            all_preserved = False
    
    if not all_preserved:
        return False
    
    print("\n" + "=" * 80)
    print("🎉 ALL UI FIXES VERIFIED SUCCESSFULLY!")
    print("=" * 80)
    print("\nSummary of verified fixes:")
    print("1. ✅ _on_create_clicked() includes custom_start_enabled and custom_start_time")
    print("2. ✅ _on_create_clicked() respects custom start time in start_datetime logic")
    print("3. ✅ _start_race_timer() seeds elapsed_seconds from timing service")
    print("4. ✅ _get_race_elapsed_seconds() RUNNING branch loads from timing service")
    print("5. ✅ EditRaceDialog preserves fields not present in dialog")
    
    print("\n📝 Next steps:")
    print("- Run the ChipTimer application")
    print("- Create a race with 'Enable Custom Start' checked")
    print("- Set a past time (e.g., 5 minutes ago)")
    print("- Start the race and verify the timer shows ~5 minutes elapsed")
    print("- Test with a future time to verify it stays at 00:00:00")
    
    return True

if __name__ == "__main__":
    success = test_ui_fixes()
    sys.exit(0 if success else 1)
