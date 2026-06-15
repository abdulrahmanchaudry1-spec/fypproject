#!/usr/bin/env python3
"""
Migration Script: Add additional_charges column to sales table

This script adds the additional_charges column to the sales table in MySQL database.
It checks if the column already exists before attempting to add it.
"""

import sys
import os
import logging
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.exc import SQLAlchemyError

# Add the src directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost/pos_ss')

def check_column_exists(engine, table_name, column_name):
    """Check if a column exists in a table."""
    try:
        inspector = inspect(engine)
        columns = inspector.get_columns(table_name)
        column_names = [col['name'] for col in columns]
        return column_name in column_names
    except Exception as e:
        logger.error(f"Error checking if column {column_name} exists in table {table_name}: {e}")
        return False

def add_additional_charges_column():
    """Add additional_charges column to sales table if it doesn't exist."""
    try:
        # Create database engine
        engine = create_engine(DATABASE_URL, echo=False)
        
        # Check if the column already exists
        if check_column_exists(engine, 'sales', 'additional_charges'):
            logger.info("✅ Column 'additional_charges' already exists in 'sales' table")
            return True
        
        # Add the column
        with engine.connect() as conn:
            # Start a transaction
            trans = conn.begin()
            try:
                # Add the additional_charges column
                alter_query = text("""
                    ALTER TABLE sales 
                    ADD COLUMN additional_charges FLOAT NOT NULL DEFAULT 0.0 
                    COMMENT 'Additional charges/surcharges'
                """)
                
                conn.execute(alter_query)
                trans.commit()
                
                logger.info("✅ Successfully added 'additional_charges' column to 'sales' table")
                return True
                
            except Exception as e:
                trans.rollback()
                logger.error(f"❌ Error adding 'additional_charges' column: {e}")
                raise
                
    except SQLAlchemyError as e:
        logger.error(f"❌ Database error: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        return False

def verify_migration():
    """Verify that the migration was successful."""
    try:
        engine = create_engine(DATABASE_URL, echo=False)
        
        if check_column_exists(engine, 'sales', 'additional_charges'):
            logger.info("✅ Migration verification successful: 'additional_charges' column exists")
            return True
        else:
            logger.error("❌ Migration verification failed: 'additional_charges' column not found")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error during migration verification: {e}")
        return False

def main():
    """Main migration function."""
    logger.info("🚀 Starting migration: Add additional_charges column to sales table")
    
    try:
        # Run the migration
        if add_additional_charges_column():
            # Verify the migration
            if verify_migration():
                logger.info("🎉 Migration completed successfully!")
                logger.info("💡 The 'additional_charges' column has been added to the 'sales' table")
                logger.info("💡 Default value is set to 0.0 for all existing records")
                return True
            else:
                logger.error("💥 Migration verification failed")
                return False
        else:
            logger.error("💥 Migration failed")
            return False
            
    except Exception as e:
        logger.error(f"💥 Migration failed with error: {e}")
        return False

if __name__ == "__main__":
    success = main()
    if not success:
        sys.exit(1)
    print("\n✅ Migration completed successfully!")
    print("The additional_charges column is now available in the sales table.")
