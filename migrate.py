import sqlite3
import os

DB_PATH = os.path.join('database', 'bloomspace.db')

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"Database {DB_PATH} not found.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        # Check if date_added column already exists
        cursor.execute("PRAGMA table_info(my_plants)")
        columns = [row[1] for row in cursor.fetchall()]
        if 'date_added' not in columns:
            print("Adding date_added column to my_plants table...")
            cursor.execute("ALTER TABLE my_plants ADD COLUMN date_added TEXT")
            conn.commit()
            print("Column date_added added successfully.")
        else:
            print("Column date_added already exists.")

        # Backfill date_added for existing rows
        print("Backfilling date_added values...")
        cursor.execute("""
            UPDATE my_plants
            SET date_added = COALESCE(last_watered_date, date('now'))
            WHERE date_added IS NULL
        """)
        conn.commit()
        print("Backfill complete.")

        # Clean up duplicate pending watering schedule tasks
        print("Cleaning up duplicate Pending watering_schedule rows...")
        cursor.execute("""
            DELETE FROM watering_schedule
            WHERE schedule_id NOT IN (
                SELECT MIN(schedule_id) FROM watering_schedule
                WHERE status = 'Pending'
                GROUP BY plant_id
            ) AND status = 'Pending'
        """)
        conn.commit()
        print("Cleanup complete.")

    except Exception as e:
        print(f"Migration error: {e}")
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
