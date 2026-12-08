import sqlite3
from datetime import datetime

DB_NAME = "database.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


# Крок 1. Створення таблиць
def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS countries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            region TEXT,
            capital TEXT,
            population INTEGER,
            gdp REAL,
            inflation REAL,
            life REAL,
            data_year INTEGER,
            note TEXT DEFAULT '',
            saved_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            found INTEGER,
            searched_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# Крок 2. Збереження країни (повторно та сама країна не додається)
def add_country(data):
    conn = get_connection()
    old = conn.execute("SELECT id FROM countries WHERE code = ?", (data["code"],)).fetchone()
    if old:
        conn.close()
        return None
    cur = conn.execute("""
        INSERT INTO countries (code, name, region, capital, population, gdp, inflation, life, data_year, note, saved_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data["code"], data["name"], data.get("region"), data.get("capital"),
          data.get("population"), data.get("gdp"), data.get("inflation"), data.get("life"),
          data.get("data_year"), data.get("note", ""), now()))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


# Крок 3. Список збережених країн з пошуком, фільтром і сортуванням (засобами SQL)
SORTS = {
    "name": "name ASC",
    "population": "population DESC",
    "gdp": "gdp DESC",
    "life": "life DESC",
    "saved": "saved_at DESC",
}


def get_countries(q="", region="", sort="name"):
    sql = "SELECT * FROM countries WHERE 1 = 1"
    params = []
    if q:
        sql += " AND (name LIKE ? OR code LIKE ?)"
        params += ["%" + q + "%", "%" + q + "%"]
    if region:
        sql += " AND region = ?"
        params.append(region)
    sql += " ORDER BY " + SORTS.get(sort, SORTS["name"])
    conn = get_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_regions():
    conn = get_connection()
    rows = conn.execute("SELECT DISTINCT region FROM countries WHERE region IS NOT NULL ORDER BY region").fetchall()
    conn.close()
    return [r["region"] for r in rows]


def get_country(country_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM countries WHERE id = ?", (country_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_country_by_code(code):
    conn = get_connection()
    row = conn.execute("SELECT * FROM countries WHERE code = ?", (code,)).fetchone()
    conn.close()
    return dict(row) if row else None


# Крок 4. Зміна переданих полів
EDIT_FIELDS = ["name", "region", "capital", "population", "gdp", "inflation", "life", "data_year", "note"]


def update_country(country_id, data):
    fields = [f for f in EDIT_FIELDS if f in data]
    if not fields:
        return
    sql = "UPDATE countries SET " + ", ".join(f + " = ?" for f in fields) + " WHERE id = ?"
    params = [data[f] for f in fields] + [country_id]
    conn = get_connection()
    conn.execute(sql, params)
    conn.commit()
    conn.close()


def delete_country(country_id):
    conn = get_connection()
    cur = conn.execute("DELETE FROM countries WHERE id = ?", (country_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


# Крок 5. Історія пошуку
def add_history(query, found):
    conn = get_connection()
    conn.execute("INSERT INTO search_history (query, found, searched_at) VALUES (?, ?, ?)",
                 (query, found, now()))
    conn.commit()
    conn.close()


def get_history(limit=5):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM search_history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# Крок 6. Статистика за збереженими країнами
def get_stats():
    conn = get_connection()
    row = conn.execute("""
        SELECT COUNT(*) AS total, AVG(gdp) AS avg_gdp, AVG(life) AS avg_life, MAX(population) AS max_pop
        FROM countries
    """).fetchone()
    conn.close()
    return dict(row)
