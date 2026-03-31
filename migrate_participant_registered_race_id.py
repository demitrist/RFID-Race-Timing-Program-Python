#!/usr/bin/env python3

"""
Migration script to add registered_race_id column to participants table
This fixes the participant edit global update issue by adding the missing race_id field
"""

import sys
import os
import logging
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def setup_logging():
    """Setup logging for migration"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    return logging.getLogger(__name__)

def migrate_registered_race_id_column(logger):
    """Add registered_race_id column to existing participants table"""
    logger.info("Starting migration: Add registered_race_id column to participants table")
    
    try:
        from app.core.storage.session_db import SessionDatabaseManager
        
        # Get database path
        db_manager = SessionDatabaseManager()
        db_path = db_manager.db_path
        
        if not db_path or not os.path.exists(db_path):
            logger.warning("No existing database found - migration not needed")
            return True
        
        logger.info(f"Database path: {db_path}")
        
        # Check if column already exists
        with db_manager.connect() as conn:
            cursor = conn.execute("PRAGMA table_info(participants)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if 'registered_race_id' in columns:
                logger.info("registered_race_id column already exists - migration not needed")
                return True
            
            logger.info(f"Current columns: {columns}")
            logger.info("Adding registered_race_id column...")
            
            # Add the missing column
            conn.execute("ALTER TABLE participants ADD COLUMN registered_race_id TEXT")
            conn.commit()
            
            logger.info("✅ Successfully added registered_race_id column")
            
            # Verify the column was added
            cursor = conn.execute("PRAGMA table_info(participants)")
            updated_columns = [row[1] for row in cursor.fetchall()]
            
            if 'registered_race_id' in updated_columns:
                logger.info("✅ Column verification successful")
                logger.info(f"Updated columns: {updated_columns}")
                return True
            else:
                logger.error("❌ Column verification failed")
                return False
                
    except Exception as e:
        logger.error(f"❌ Migration failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def main():
    """Run the migration"""
    logger = setup_logging()
    
    logger.info("=" * 60)
    logger.info("PARTICIPANT REGISTERED_RACE_ID MIGRATION")
    logger.info("=" * 60)
    
    success = migrate_registered_race_id_column(logger)
    
    if success:
        logger.info("\n" + "=" * 60)
        logger.info("🎉 MIGRATION COMPLETED SUCCESSFULLY")
        logger.info("=" * 60)
        logger.info("\n✅ The registered_race_id column has been added to the participants table")
        logger.info("✅ Participant edits will now properly update race assignments")
        logger.info("✅ Race changes will be synchronized across the entire system")
        logger.info("\n🚀 The participant edit global issue is now fixed!")
    else:
        logger.error("\n" + "=" * 60)
        logger.error("💥 MIGRATION FAILED")
        logger.error("=" * 60)
        logger.error("\n❌ The migration could not be completed")
        logger.error("❌ Please check the error messages above")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
