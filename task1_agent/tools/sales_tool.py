import sqlite3
from pathlib import Path


# Database file location
DB_PATH = Path(__file__).resolve().parents[1] / "data" / "sales.db"


def create_demo_database():
    """
    Create a demo sales database and insert sample data.
    This function is only for initial database setup.
    """

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT UNIQUE NOT NULL,
            amount REAL NOT NULL
        )
    """)

    demo_sales = [
        ("January", 350000),
        ("February", 410000),
        ("March", 482000),
        ("April", 520000),
        ("May", 465000)
    ]

    cursor.executemany(
        """
        INSERT OR IGNORE INTO sales (month, amount)
        VALUES (?, ?)
        """,
        demo_sales
    )

    connection.commit()

    connection.close()


def query_sales(month: str) -> float:
    """
    Retrieve sales amount for the requested month.
    The sales query uses a read-only database connection.
    """

    if not isinstance(month, str):
        raise ValueError("Month must be a string")

    month = month.strip()

    if not month:
        raise ValueError("Month cannot be empty")

    database_uri = DB_PATH.resolve().as_uri() + "?mode=ro"

    connection = sqlite3.connect(
        database_uri,
        uri=True
    )

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT amount FROM sales WHERE month = ?",
            (month,)
        )

        result = cursor.fetchone()

        if result is None:
            raise ValueError(f"No sales data found for {month}")

        return result[0]

    finally:
        connection.close()