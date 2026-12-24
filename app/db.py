import os
import time
import pymysql
from pymysql.cursors import DictCursor


def get_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "mysql"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", "rootpass"),
        database=os.getenv("DB_NAME", "visitor_db"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
    )


def init_db(retries=15, delay=2):
    last_error = None
    for _ in range(retries):
        try:
            conn = get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS visitor_cards (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            full_name VARCHAR(255) DEFAULT '',
                            job_title VARCHAR(255) DEFAULT '',
                            company VARCHAR(255) DEFAULT '',
                            phone VARCHAR(255) DEFAULT '',
                            email VARCHAR(255) DEFAULT '',
                            website VARCHAR(255) DEFAULT '',
                            address TEXT,
                            raw_text TEXT,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                        """
                    )
                return
            finally:
                conn.close()
        except Exception as exc:
            last_error = exc
            time.sleep(delay)

    raise RuntimeError(f"Could not connect to MySQL: {last_error}")


def insert_card(data: dict) -> dict:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO visitor_cards
                    (full_name, job_title, company, phone, email, website, address, raw_text)
                VALUES
                    (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    data.get("full_name", ""),
                    data.get("job_title", ""),
                    data.get("company", ""),
                    data.get("phone", ""),
                    data.get("email", ""),
                    data.get("website", ""),
                    data.get("address", ""),
                    data.get("raw_text", ""),
                ),
            )
            new_id = cur.lastrowid
            cur.execute("SELECT * FROM visitor_cards WHERE id = %s", (new_id,))
            row = cur.fetchone()
            if row and row.get("created_at"):
                row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M:%S")
            return row
    finally:
        conn.close()


def get_all_cards(search: str = "") -> list:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if search.strip():
                like = f"%{search.strip()}%"
                cur.execute(
                    """
                    SELECT * FROM visitor_cards
                    WHERE full_name LIKE %s
                       OR company LIKE %s
                       OR phone LIKE %s
                       OR email LIKE %s
                       OR job_title LIKE %s
                    ORDER BY id DESC
                    """,
                    (like, like, like, like, like),
                )
            else:
                cur.execute("SELECT * FROM visitor_cards ORDER BY id DESC")

            rows = cur.fetchall()
            for r in rows:
                if r.get("created_at"):
                    r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M:%S")
            return rows
    finally:
        conn.close()


def delete_card(card_id: int) -> bool:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            affected = cur.execute("DELETE FROM visitor_cards WHERE id = %s", (card_id,))
            return affected > 0
    finally:
        conn.close()
