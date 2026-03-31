def test_race_creation_in_app():
    """Test race creation within the running app"""
    import os
    from core.app_context import app_context
    from core.domain.models import Race, RaceOptions
    from datetime import datetime
    
    print("🔍 TESTING RACE CREATION IN APP")
    print("=" * 40)
    
    try:
        # Check if services are available
        if not app_context.race_service:
            print("❌ Race service not available")
            return False
        
        print("✅ Race service available")
        
        # Create a test race
        race = Race(
            name="Test Race - Debug",
            start_time=datetime.now(),
            options=RaceOptions(
                sms_enabled=False,
                laps_enabled=False,
                lap_count=1,
                export_split_seconds=False,
                waves_enabled=False
            )
        )
        
        print("✅ Race entity created")
        
        # Try to create race
        created_race = app_context.race_service.create_race(
            race.name,
            race.start_time,
            race.options
        )
        
        print(f"✅ Race created: {created_race.name} ({created_race.id})")
        
        # Try to list races
        races = app_context.race_service.list_races()
        print(f"✅ Found {len(races)} races")
        
        print("🎉 RACE CREATION IS WORKING!")
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

print("Race creation debug function loaded")
print("To run: from debug_race_creation import test_race_creation_in_app")
print("Then: test_race_creation_in_app()")
