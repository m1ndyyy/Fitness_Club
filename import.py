import os
import re
from pathlib import Path

import pandas as pd
import pyodbc

SERVER = os.environ.get("DB_SERVER", r"(localdb)\MSSQLLocalDB")
DATABASE = os.environ.get("DB_NAME", "FitnessClub")

drivers = [d for d in pyodbc.drivers()
           if d.startswith("ODBC Driver") and "SQL Server" in d]
DRIVER = sorted(drivers)[-1] if drivers else "ODBC Driver 17 for SQL Server"

CONN_STR = (
    f"DRIVER={{{DRIVER}}};"
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

SOURCES = [
    ("Fitness_Users_Memberships_import.xlsx", "Users", "stg_Users",
     ["login", "email", "password_hash", "full_name", "phone", "role",
      "reg_date", "trainer_info", "membership_info", "membership_status"]),
    ("Fitness_Schedule_import.xlsx", "Schedule", "stg_Schedule",
     ["class_id", "title", "class_type", "description", "trainer", "trainer_spec",
      "hall", "hall_capacity", "booked", "free_places", "start_at", "duration",
      "photo_url", "avg_rating"]),
    ("Fitness_Bookings_Attendance_import.xlsx", "Bookings", "stg_Bookings",
     ["booking_id", "client", "email", "title", "trainer", "hall", "start_at",
      "membership", "charged", "status", "attendance", "marked_by", "created_at"]),
    ("Fitness_Reviews_import.xlsx", "Reviews", "stg_Reviews",
     ["review_id", "title", "class_type", "trainer", "hall", "author_login",
      "author_name", "rating", "review_text", "review_date"]),
]

BASE_DIR = Path(__file__).parent


def load_sheet(cursor, file, sheet, table, columns):
    """Читает лист Excel и загружает его как есть в staging-таблицу."""
    df = pd.read_excel(BASE_DIR / file, sheet_name=sheet, dtype=str)  
    df = df.iloc[:, :len(columns)]           
    df.columns = columns                     
    df = df.dropna(how="all")                 
    df = df.astype(object).where(df.notna(), None)  
    
    cursor.execute(f"DELETE FROM {table}")    
    placeholders = ", ".join("?" * len(columns))
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    cursor.executemany(sql, df.values.tolist())
    print(f"{table}: загружено строк - {len(df)}")


def run_sql_file(cursor, path):
    """Выполняет SQL-файл, разрезая его по строкам GO."""
    text = Path(path).read_text(encoding="utf-8-sig")   
    batches = re.split(r"^\s*GO\s*$", text, flags=re.MULTILINE | re.IGNORECASE)

    cursor.execute("SET NOCOUNT ON;")        
    for batch_number, batch in enumerate(batches, start=1):
        if not batch.strip():
            continue                         
        try:
            cursor.execute(batch)
        except pyodbc.Error as error:
            raise RuntimeError(
                f"Ошибка выполнения пакета {batch_number} из {Path(path).name}"
            ) from error


def main():
    conn = pyodbc.connect(CONN_STR)
    cursor = conn.cursor()
    cursor.fast_executemany = True            

    try:
       
        for file, sheet, table, columns in SOURCES:
            load_sheet(cursor, file, sheet, table, columns)

        
        run_sql_file(cursor, BASE_DIR / "normalize.sql")
        print("Нормализация выполнена")

        conn.commit()                         
    except Exception:
        conn.rollback()                       
        raise                               
    finally:
        conn.close()


if __name__ == "__main__":
    main()