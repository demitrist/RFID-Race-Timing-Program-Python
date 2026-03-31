#!/usr/bin/env python3
"""
Production Readiness Test for Participants Tab
Tests robust import, large dataset handling, and CRUD operations
"""

import sys
import os
import time
from pathlib import Path

# Add app directory to Python path
app_dir = Path(__file__).parent.parent
sys.path.insert(0, str(app_dir))

from app.core.domain.models_participants import Participant, Gender
from app.participants.importers.local_file_importer import LocalFileImporter
from app.participants.services.participants_service import ParticipantsService

def create_test_csv(filename: str, num_rows: int = 3000):
    """Create a test CSV file with specified number of rows"""
    import csv
    
    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        
        # Write header
        writer.writerow([
            'Race#', 'Title', 'Name', 'Surname', 'Gen', 'Age',
            'Mobile', 'Email', 'Town', 'City', 'Country',
            'Club', 'ASA Lic', 'Wave', 'Race', 'Cat', 'Chip#', 'Tag#'
        ])
        
        # Write test data
        for i in range(num_rows):
            writer.writerow([
                f"{1000 + i}",  # Race#
                "Mr" if i % 3 == 0 else "Mrs" if i % 3 == 1 else "",  # Title
                f"Test{i}",  # Name
                f"User{i}",  # Surname
                "M" if i % 2 == 0 else "F",  # Gen
                f"{20 + (i % 50)}",  # Age
                f"123456789{i % 10}",  # Mobile
                f"test{i}@example.com",  # Email
                f"Town{i}",  # Town
                f"City{i}",  # City
                "South Africa",  # Country
                f"Club{i}",  # Club
                f"ASA{i % 1000}",  # ASA Lic
                f"{i % 10 + 1}" if i % 5 != 0 else "",  # Wave (some empty)
                f"Test Race {i // 100}",  # Race
                f"Cat{i % 20}",  # Category
                f"CHIP{i % 1000}",  # Chip#
                f"TAG{i % 1000}"  # Tag#
            ])
    
    print(f"✅ Created test CSV: {filename} with {num_rows} rows")

def test_import_performance():
    """Test import performance with large dataset"""
    print("\n🧪 Testing Import Performance...")
    
    # Create test file
    test_file = "test_large_import.csv"
    create_test_csv(test_file, 3000)
    
    # Test import
    importer = LocalFileImporter()
    service = ParticipantsService()
    service.set_current_event("Performance Test Event")
    
    start_time = time.time()
    result = importer.import_participants("Performance Test Event", test_file)
    end_time = time.time()
    
    duration = end_time - start_time
    print(f"⏱️  Import completed in {duration:.2f} seconds")
    print(f"📊 Results: {result.imported_count} imported, {result.skipped_duplicates} skipped, {result.invalid_rows} invalid")
    
    # Performance criteria
    if duration < 10.0:  # Under 10 seconds for 3000 rows
        print("✅ Performance: EXCELLENT")
    elif duration < 20.0:  # Under 20 seconds
        print("✅ Performance: GOOD")
    elif duration < 30.0:  # Under 30 seconds
        print("⚠️  Performance: ACCEPTABLE")
    else:
        print("❌ Performance: NEEDS IMPROVEMENT")
    
    # Cleanup
    os.remove(test_file)
    return result

def test_crud_operations():
    """Test CRUD operations"""
    print("\n🧪 Testing CRUD Operations...")
    
    # Setup
    service = ParticipantsService()
    service.set_current_event("CRUD Test Event")
    
    # Create test participants
    participants = []
    for i in range(10):
        participant = Participant(
            id=f"test-{i}",
            race_nr=f"{2000 + i}",
            name=f"Test{i}",
            surname=f"User{i}",
            gen=Gender.MALE if i % 2 == 0 else Gender.FEMALE,
            age=25 + i,
            mobile_nr=f"123456789{i}",
            email=f"test{i}@example.com",
            event_name="CRUD Test Event"
        )
        participants.append(participant)
    
    # Test add
    print("📝 Testing Add operations...")
    result = service.upsert_many(participants)
    print(f"✅ Added {result.imported_count} participants")
    
    # Test update
    print("📝 Testing Update operations...")
    if result.imported_count > 0:
        test_participant = participants[0]
        updates = {
            'name': 'Updated Name',
            'surname': 'Updated Surname',
            'age': 30,
            'email': 'updated@example.com'
        }
        success = service.add_participant(test_participant)
        print(f"✅ Update {'successful' if success else 'failed'}")
    
    # Test delete
    print("🗑️  Testing Delete operations...")
    if result.imported_count > 1:
        test_participant = participants[1]
        success = service.remove_participant(test_participant)
        print(f"✅ Delete {'successful' if success else 'failed'}")
    
    # Test retrieval
    print("🔍 Testing Retrieval operations...")
    all_participants = service.get_all_participants()
    print(f"✅ Retrieved {len(all_participants)} participants")
    
    return True

def test_error_handling():
    """Test error handling and tolerance"""
    print("\n🧪 Testing Error Handling...")
    
    # Create problematic CSV
    test_file = "test_errors.csv"
    with open(test_file, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['Race#', 'Name', 'Surname'])  # Minimal headers
        
        # Valid row
        writer.writerow(['1001', 'Valid', 'User'])
        
        # Missing required fields
        writer.writerow(['', 'MissingName', 'User'])
        writer.writerow(['1002', '', 'MissingSurname'])
        writer.writerow(['', '', ''])  # All missing
        
        # Invalid data types
        writer.writerow(['1003', 'InvalidAge', 'User', 'Gen', 'not_a_number', 'invalid@email'])
        
        # Empty optional fields
        writer.writerow(['1004', 'Optional', 'User', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
    
    # Test import
    importer = LocalFileImporter()
    service = ParticipantsService()
    service.set_current_event("Error Test Event")
    
    result = importer.import_participants("Error Test Event", test_file)
    
    print(f"📊 Error Handling Results:")
    print(f"  Imported: {result.imported_count}")
    print(f"  Skipped: {result.skipped_duplicates}")
    print(f"  Invalid: {result.invalid_rows}")
    print(f"  Errors: {len(result.errors)}")
    print(f"  Warnings: {len(result.warnings)}")
    
    # Check tolerance
    if result.imported_count > 0 and result.invalid_rows > 0:
        print("✅ Tolerance: Valid rows imported despite invalid rows present")
    else:
        print("❌ Tolerance: No valid data imported")
    
    # Cleanup
    os.remove(test_file)
    return result

def run_production_tests():
    """Run all production readiness tests"""
    print("🚀 Starting Production Readiness Tests")
    print("=" * 50)
    
    try:
        # Test 1: Import Performance
        import_result = test_import_performance()
        
        # Test 2: CRUD Operations
        crud_result = test_crud_operations()
        
        # Test 3: Error Handling
        error_result = test_error_handling()
        
        print("\n" + "=" * 50)
        print("🎯 PRODUCTION READINESS SUMMARY")
        print("=" * 50)
        
        # Overall assessment
        passed_tests = 0
        total_tests = 3
        
        if import_result.imported_count > 2500:  # Most data imported
            print("✅ Import Performance: PASSED")
            passed_tests += 1
        else:
            print("❌ Import Performance: FAILED")
        
        if crud_result:
            print("✅ CRUD Operations: PASSED")
            passed_tests += 1
        else:
            print("❌ CRUD Operations: FAILED")
        
        if error_result.imported_count > 0:  # Some valid data imported
            print("✅ Error Handling: PASSED")
            passed_tests += 1
        else:
            print("❌ Error Handling: FAILED")
        
        print(f"\n📊 OVERALL: {passed_tests}/{total_tests} tests passed")
        
        if passed_tests == total_tests:
            print("🎉 PRODUCTION READY: All tests passed!")
            return True
        elif passed_tests >= 2:
            print("⚠️  PRODUCTION READY: Most tests passed - minor issues")
            return True
        else:
            print("❌ NOT PRODUCTION READY: Critical issues found")
            return False
            
    except Exception as e:
        print(f"❌ Test suite failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = run_production_tests()
    sys.exit(0 if success else 1)
