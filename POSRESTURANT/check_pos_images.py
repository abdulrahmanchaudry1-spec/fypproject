import pymysql
import sys
import os

try:
    print("Connecting to MySQL...")
    connection = pymysql.connect(
        host='127.0.0.1',
        port=3309,
        user='root',
        password='Usman5666!!',
        database='pos_ss',
        cursorclass=pymysql.cursors.DictCursor
    )
    print("Connected!")
    
    with connection.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM fast_food_menu_items")
        columns = cursor.fetchall()
        print("Columns:")
        for col in columns:
            print(f"- {col['Field']}")
            
        cursor.execute("SELECT id, name, image_path FROM fast_food_menu_items LIMIT 1")
        print("\nTest Select Success!")
        
    connection.close()
    
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
