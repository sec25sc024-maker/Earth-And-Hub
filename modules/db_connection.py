import sqlite3
from pathlib import Path

# Find the main project folder
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Database file location
DB_PATH = PROJECT_ROOT / "database" / "scholarships.db"


def get_db_connection():
    connection = sqlite3.connect(DB_PATH)

    # Allows us to access database columns by their names
    connection.row_factory = sqlite3.Row

    # Enable foreign key checking
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


if __name__ == "__main__":
    connection = get_db_connection()

    print("Database connected successfully!")

    result = connection.execute(
        "SELECT COUNT(*) FROM scholarships"
    ).fetchone()

    print("Total scholarships:", result[0])

    connection.close()