import sqlite3
import os

DB_PATH = os.path.join("instance", "app.db")

def add_column():
    if not os.path.exists(DB_PATH):
        print("Database not found.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("ALTER TABLE `user` ADD COLUMN address VARCHAR(255)")
        conn.commit()
        print("Successfully added 'address' column to 'user' table.")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e):
            print("Column 'address' already exists in 'user' table.")
        else:
            print(f"Error adding column: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    add_column()
