#!/usr/bin/env python3
"""
Check exact column order
"""

import sys
import os
import sqlite3

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def check_column_order():
    """Check exact column order"""
    print("🔍 Checking Column Order...")
    
    try:
        from core.storage.session_db import SessionDatabaseManager
        
        db_manager = SessionDatabaseManager()
        print(f"Database path: {db_manager.db_path}")
        
        with db_manager.get_connection_context() as conn:
            # Get column info
            cursor = conn.execute("PRAGMA table_info(races)")
            columns = cursor.fetchall()
            
            print(f"Columns in races table:")
            for i, col in enumerate(columns):
                print(f"  {i}: {col[1]} (type: {col[2]})")
            
            print(f"Total columns: {len(columns)}")
        
        return True
        
    except Exception as e:
        print(f"❌ Column check failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Column Order Check")
    print("=" * 30)
    
    try:
        success = check_column_order()
        
        if success:
            print("\n" + "=" * 30)
            print("🎉 Column order check completed!")
        else:
            print("\n" + "=" * 30)
            print("❌ Column order check failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Check script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
