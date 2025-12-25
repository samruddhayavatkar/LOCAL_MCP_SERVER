from fastmcp import FastMCP
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "expenses.db")


mcp = FastMCP("ExpenseTracker")

def init_db():
    with sqlite3.connect(DB_PATH) as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT '',
                note TEXT DEFAULT ''
            )
        """)

init_db()

@mcp.tool()
#this adds a new entry to the database
def add_expense(date, amount, category, subcategory="", note=""):
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            "INSERT INTO expenses(date, amount, category, subcategory, note) VALUES (?,?,?,?,?)",
            (date, amount, category, subcategory, note)
        )
        return {"status": "ok", "id": cur.lastrowid}

@mcp.tool()
def list_expenses(start_date, end_date):
    """
    List expense entries within an inclusive date range.
    """

    # Connect to SQLite database using DB_PATH
    with sqlite3.connect(DB_PATH) as c:

        # Execute SQL query to fetch expenses between two dates
        cur = c.execute(
            """
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY id ASC
            """,
            (start_date, end_date)
        )

        # Extract column names from cursor description
        cols = [d[0] for d in cur.description]

        # Convert each row into a dictionary and return list of dictionaries
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@mcp.tool()
def summarize(start_date, end_date, category=None):
    """
    Summarize expenses by category within an inclusive date range.
    Optionally filter by a specific category.
    """

    # Connect to the SQLite database
    with sqlite3.connect(DB_PATH) as c:

        # Base SQL query to calculate total amount per category
        query = """
        SELECT category, SUM(amount) AS total_amount
        FROM expenses
        WHERE date BETWEEN ? AND ?
        """

        # Parameters for the SQL query
        params = [start_date, end_date]

        # If category filter is provided, add it to query
        if category:
            query += " AND category = ?"
            params.append(category)

        # Group results by category and sort alphabetically
        query += " GROUP BY category ORDER BY category ASC"

        # Execute the query with parameters
        cur = c.execute(query, params)

        # Extract column names from cursor metadata
        cols = [d[0] for d in cur.description]

        # Convert rows into list of dictionaries and return
        return [dict(zip(cols, r)) for r in cur.fetchall()]


# Start MCP server when file is executed directly
if __name__ == "__main__":
    mcp.run()



