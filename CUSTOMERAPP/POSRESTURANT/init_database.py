#!/usr/bin/env python3
"""
Database Initialization Script

This script initializes the database by creating all tables and default data.
Run this before running the wholesale price migration.
"""

import sys
import os

# Add the src directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from models import Base, engine, initialize_database

def init_db():
    """Initialize the database with all tables and default data."""
    try:
        print("Creating database tables...")
        Base.metadata.create_all(bind=engine)
        print("✓ Database tables created successfully")
        
        print("Initializing default data...")
        initialize_database()
        print("✓ Default data initialized successfully")
        
        print("\n✓ Database initialization completed!")
        
    except Exception as e:
        print(f"❌ Error during database initialization: {e}")
        sys.exit(1)

if __name__ == "__main__":
    print("Database Initialization")
    print("=" * 30)
    init_db() 