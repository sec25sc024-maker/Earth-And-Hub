import sqlite3
import json
import app

DB_PATH = "database/scholarships.db"

connection = sqlite3.connect(DB_PATH)
cursor = connection.cursor()

# Read all original scholarship records
scholarships = app.SCHOLARSHIPS_DB

for scholarship in scholarships:

    # Store the main English information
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

    # Store Tamil and Hindi translations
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

# Verify migration
main_count = cursor.execute(
    "SELECT COUNT(*) FROM scholarships"
).fetchone()[0]

translation_count = cursor.execute(
    "SELECT COUNT(*) FROM scholarship_translations"
).fetchone()[0]

connection.close()

print("Migration completed!")
print("Scholarships stored:", main_count)
print("Translations stored:", translation_count)