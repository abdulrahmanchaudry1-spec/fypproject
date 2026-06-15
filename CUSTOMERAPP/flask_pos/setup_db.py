#!/usr/bin/env python3
"""Create database and user"""

from sqlalchemy import create_engine, text

# Connect as root to create database and user
root_url = 'mysql+pymysql://root:admin123@localhost:3306/mysql'
engine = create_engine(root_url)

with engine.connect() as conn:
    # Create database if not exists
    conn.execute(text("CREATE DATABASE IF NOT EXISTS pos_ss"))
    print("Database 'pos_ss' created or already exists.")

    # Create user if not exists
    conn.execute(text("CREATE USER IF NOT EXISTS 'admin'@'localhost' IDENTIFIED BY 'admin123'"))
    print("User 'admin' created or already exists.")

    # Grant privileges
    conn.execute(text("GRANT ALL PRIVILEGES ON pos_ss.* TO 'admin'@'localhost'"))
    conn.execute(text("FLUSH PRIVILEGES"))
    print("Privileges granted to 'admin' on 'pos_ss'.")

print("Database and user setup complete.")