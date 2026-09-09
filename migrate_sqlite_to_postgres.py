import sqlite3
import psycopg
from psycopg.rows import dict_row


SQLITE_DB = "database/bloomspace.db"

POSTGRES_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "bloom_space",
    "user": "postgres",
    "password": "bloom_password",
}


TABLES = [
    "users",
    "plant_library",
    "my_plants",
    "watering_schedule",
    "garden_journal",
    "notifications",
    "password_resets",
    "plant_requests",
    "request_votes",
]


def migrate():
    print("Connecting to SQLite...")
    sqlite_conn = sqlite3.connect(SQLITE_DB)
    sqlite_conn.row_factory = sqlite3.Row

    print("Connecting to PostgreSQL...")
    pg_conn = psycopg.connect(
        host=POSTGRES_CONFIG["host"],
        port=POSTGRES_CONFIG["port"],
        dbname=POSTGRES_CONFIG["dbname"],
        user=POSTGRES_CONFIG["user"],
        password=POSTGRES_CONFIG["password"],
    )

    try:
        with pg_conn.cursor() as pg_cursor:

            # Clear PostgreSQL tables before migration.
            # This is safe because this PostgreSQL database was
            # just created for the migration.
            print("\nClearing PostgreSQL tables...")
            pg_cursor.execute("""
                TRUNCATE TABLE
                    request_votes,
                    plant_requests,
                    password_resets,
                    notifications,
                    garden_journal,
                    watering_schedule,
                    my_plants,
                    plant_library,
                    users
                RESTART IDENTITY CASCADE;
            """)

            for table in TABLES:
                print(f"\nMigrating {table}...")

                rows = sqlite_conn.execute(
                    f"SELECT * FROM {table}"
                ).fetchall()

                if not rows:
                    print(f"  No records found.")
                    continue

                columns = rows[0].keys()

                column_list = ", ".join(columns)
                placeholders = ", ".join(["%s"] * len(columns))

                query = f"""
                    INSERT INTO {table} ({column_list})
                    VALUES ({placeholders})
                """

                for row in rows:
                    pg_cursor.execute(
                        query,
                        tuple(row[column] for column in columns)
                    )

                print(f"  Migrated {len(rows)} records.")

            # Update PostgreSQL identity sequences so future
            # INSERT operations don't reuse existing IDs.
            print("\nUpdating identity sequences...")

            identity_columns = {
                "users": "user_id",
                "my_plants": "plant_id",
                "plant_library": "library_id",
                "watering_schedule": "schedule_id",
                "garden_journal": "journal_id",
                "notifications": "notification_id",
                "plant_requests": "request_id",
                "request_votes": "vote_id",
            }

            for table, column in identity_columns.items():
                pg_cursor.execute(
                    f"""
                    SELECT setval(
                        pg_get_serial_sequence(%s, %s),
                        COALESCE(MAX({column}), 1),
                        MAX({column}) IS NOT NULL
                    )
                    FROM {table};
                    """,
                    (table, column)
                )

        pg_conn.commit()

        print("\n====================================")
        print("Migration completed successfully!")
        print("====================================")

    except Exception as e:
        pg_conn.rollback()
        print("\nMigration failed!")
        print("Error:", e)
        raise

    finally:
        sqlite_conn.close()
        pg_conn.close()


if __name__ == "__main__":
    migrate()