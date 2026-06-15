import pymysql
import sys

try:
    print("Connecting to MySQL...")
    connection = pymysql.connect(
        host='localhost',
        user='root',
        password='Usman5666!!',
        database='pos_ss',
        cursorclass=pymysql.cursors.DictCursor
    )
    print("Connected!")
    
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) as count FROM fast_food_menu_items")
        result = cursor.fetchone()
        print(f"Items count: {result['count']}")
        
    connection.close()
    
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
