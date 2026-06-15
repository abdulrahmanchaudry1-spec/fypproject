import sqlite3
import os

DB_PATH = os.path.join("instance", "app.db")

def create_table():
    if not os.path.exists(DB_PATH):
        print("Database not found.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS item_size (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                menu_item_id INTEGER NOT NULL,
                name VARCHAR(50) NOT NULL,
                price FLOAT NOT NULL,
                FOREIGN KEY(menu_item_id) REFERENCES menu_item(id)
            )
        """)
        conn.commit()
        print("Successfully created 'item_size' table.")
    except sqlite3.OperationalError as e:
        print(f"Error creating table: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    create_table()
