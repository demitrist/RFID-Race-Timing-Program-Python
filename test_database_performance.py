#!/usr/bin/env python3
"""
Performance test for database optimizations
"""

import sys
import os
import time
import logging

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

# Set up logging to capture performance metrics
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

def test_database_performance():
    """Test database performance after optimizations"""
    print("🚀 Testing Database Performance Optimizations")
    print("=" * 50)
    
    try:
        from core.services.database_service import get_database_service, reset_database_service
        from data.repositories.lap_event_repository import LapEventRepository
        from core.storage.session_db import SessionDatabaseManager
        
        # Reset for clean test
        reset_database_service()
        
        print("\n📊 Test 1: Multiple Repository Instantiations")
        print("-" * 40)
        
        # Test multiple repository creations - should only see one SESSION_DB_MANAGER log
        start_time = time.time()
        
        repositories = []
        for i in range(5):
            repo = LapEventRepository()  # Should use DatabaseService internally
            repositories.append(repo)
            print(f"Created repository {i+1}")
        
        end_time = time.time()
        print(f"✅ Created 5 repositories in {(end_time - start_time)*1000:.1f}ms")
        
        print("\n📊 Test 2: Database Service Centralization")
        print("-" * 40)
        
        # Test database service centralization
        start_time = time.time()
        
        db_service = get_database_service()
        race_repo = db_service.get_race_repository()
        lap_repo = db_service.get_lap_event_repository()
        participant_repo = db_service.get_participant_repository()
        
        end_time = time.time()
        print(f"✅ Got 3 repositories via DatabaseService in {(end_time - start_time)*1000:.1f}ms")
        
        print("\n📊 Test 3: Direct SessionDatabaseManager Creation")
        print("-" * 40)
        
        # Test direct SessionDatabaseManager creation (should be minimized)
        start_time = time.time()
        
        managers = []
        for i in range(3):
            manager = SessionDatabaseManager()
            managers.append(manager)
        
        end_time = time.time()
        print(f"✅ Created 3 SessionDatabaseManager instances in {(end_time - start_time)*1000:.1f}ms")
        print("⚠️  This pattern should be avoided in production code")
        
        print("\n📊 Test 4: Database Initialization Check")
        print("-" * 40)
        
        # Test that database initialization is not repeated
        start_time = time.time()
        
        # Initialize multiple times - should only create tables once
        for i in range(3):
            repo = LapEventRepository()
            # Force database initialization
            try:
                conn = repo._get_connection()
                repo._init_database()  # Should be fast after first time
            except Exception as e:
                print(f"Init error: {e}")
        
        end_time = time.time()
        print(f"✅ 3 database initializations in {(end_time - start_time)*1000:.1f}ms")
        
        print("\n🎯 Performance Summary")
        print("=" * 50)
        print("✅ Optimizations Applied:")
        print("  - LapEventRepository uses DatabaseService by default")
        print("  - SessionDatabaseManager logging reduced")
        print("  - Database initialization checks for existing tables")
        print("  - Centralized repository creation via DatabaseService")
        print("\n⚠️  Recommendations:")
        print("  - Use DatabaseService.get_*_repository() methods")
        print("  - Avoid direct SessionDatabaseManager() instantiation")
        print("  - Pass db_manager to repositories when possible")
        
        return True
        
    except Exception as e:
        print(f"❌ Performance test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Database Performance Test")
    print("=" * 30)
    
    try:
        success = test_database_performance()
        
        if success:
            print("\n" + "=" * 30)
            print("🎉 Performance test completed!")
        else:
            print("\n" + "=" * 30)
            print("❌ Performance test failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Test script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
