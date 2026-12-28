@'
import sqlite3
import json
import sys
from pathlib import Path

# Locate the main project folder
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Import original scholarship data
import app

DB_PATH = PROJECT_ROOT / "database" / "scholarships.db"


def migrate_scholarships():

    print("Starting migration...")

    scholarships = app.SCHOLARSHIPS_DB
    print("Original scholarships found:", len(scholarships))

    connection = sqlite3.connect(DB_PATH)
    cursor = connection.cursor()

    try:
        for scholarship in scholarships:

            cursor.execute("""
                INSERT OR IGNORE INTO scholarships (
                    id,
                    scholarship_name,
                    scholarship_type,
                    income_limit,
                    minimum_marks,
                    caste_allowed,
                    scholarship_amount,
                    documents,
                    application_location,
                    raw_data
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                scholarship["id"],
                scholarship["name"]["en"],
                scholarship["type"]["en"],
                scholarship["max_income"],
                scholarship["min_marks"],
                json.dumps(scholarship["caste_allowed"]),
                scholarship["value"]["en"],
                scholarship["documents"]["en"],
                scholarship["where"]["en"],
                json.dumps(scholarship, ensure_ascii=False)
            ))

            for language in ["ta", "hi"]:

                cursor.execute("""
                    INSERT OR IGNORE INTO scholarship_translations (
                        scholarship_id,
                        language,
                        translated_name,
                        translated_type,
                        translated_amount,
                        translated_documents,
                        translated_location
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    scholarship["id"],
                    language,
                    scholarship["name"][language],
                    scholarship["type"][language],
                    scholarship["value"][language],
                    scholarship["documents"][language],
                    scholarship["where"][language]
                ))

        connection.commit()

        main_count = cursor.execute(
            "SELECT COUNT(*) FROM scholarships"
        ).fetchone()[0]

        translation_count = cursor.execute(
            "SELECT COUNT(*) FROM scholarship_translations"
        ).fetchone()[0]

        print("\nMigration completed!")
        print("Scholarships stored:", main_count)
        print("Translations stored:", translation_count)

    except Exception as error:
        connection.rollback()
        print("Migration failed:", error)

    finally:
        connection.close()


if __name__ == "__main__":
    migrate_scholarships()
'@ | Set-Content -Encoding UTF8 modules\migrate_scholarships.py