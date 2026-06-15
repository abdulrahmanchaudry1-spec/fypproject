#!/usr/bin/env python3
"""
Database Migration Script: Add Wholesale Price Columns to Products Table

This script adds wholesale_price_pack and wholesale_price_single columns to the products table.
It should be run after updating the Product model but before using the new wholesale price features.
"""

import sys
import os
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

def run_migration(database_url):
    """
    Run the migration to add wholesale price columns to the products table.
    
    Args:
        database_url (str): The database URL to connect to
    """
    try:
        # Create engine
        engine = create_engine(database_url)
        
        with engine.connect() as connection:
            # For SQLite, we'll try to add the columns and catch errors if they already exist
            # This is simpler than checking schema information which varies by database
            
            try:
                print("Adding wholesale_price_pack column...")
                connection.execute(text("""
                    ALTER TABLE products 
                    ADD COLUMN wholesale_price_pack FLOAT NOT NULL DEFAULT 0.0
                """))
                print("✓ Added wholesale_price_pack column")
            except SQLAlchemyError as e:
                if "duplicate column name" in str(e).lower() or "already exists" in str(e).lower():
                    print("✓ wholesale_price_pack column already exists")
                else:
                    raise e
            
            try:
                print("Adding wholesale_price_single column...")
                connection.execute(text("""
                    ALTER TABLE products 
                    ADD COLUMN wholesale_price_single FLOAT NOT NULL DEFAULT 0.0
                """))
                print("✓ Added wholesale_price_single column")
            except SQLAlchemyError as e:
                if "duplicate column name" in str(e).lower() or "already exists" in str(e).lower():
                    print("✓ wholesale_price_single column already exists")
                else:
                    raise e
            
            # Commit the changes
            connection.commit()
            print("\n✓ Migration completed successfully!")
            
    except SQLAlchemyError as e:
        print(f"❌ Database error during migration: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error during migration: {e}")
        sys.exit(1)

def main():
    """Main function to run the migration."""
    print("Database Migration: Adding Wholesale Price Columns")
    print("=" * 50)
    
    # Get database URL from environment or use MySQL default
    database_url = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss')
    
    print(f"Database URL: {database_url}")
    print("\nStarting migration...")
    
    run_migration(database_url)
    
    print("\nMigration Summary:")
    print("- Added wholesale_price_pack column (FLOAT, NOT NULL, DEFAULT 0.0)")
    print("- Added wholesale_price_single column (FLOAT, NOT NULL, DEFAULT 0.0)")
    print("\nThe wholesale price features are now ready to use!")

if __name__ == "__main__":
    main() 