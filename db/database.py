import sqlite3
import os
import json

DB_PATH = os.path.expanduser("~/.benderremote/benderremote.db")

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            parent_id INTEGER,
            FOREIGN KEY (parent_id) REFERENCES folders(id)
        );

        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            protocol TEXT NOT NULL,
            host TEXT NOT NULL,
            port INTEGER NOT NULL,
            username TEXT,
            password TEXT,
            private_key TEXT,
            folder_id INTEGER,
            extra TEXT,
            FOREIGN KEY (folder_id) REFERENCES folders(id)
        );
    """)
    conn.commit()
    conn.close()

# ── Folders ──────────────────────────────────────────────

def get_all_folders():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, name, parent_id FROM folders ORDER BY name")
    rows = c.fetchall()
    conn.close()
    return rows

def create_folder(name, parent_id=None):
    conn = get_connection()
    c = conn.cursor()
    c.execute("INSERT INTO folders (name, parent_id) VALUES (?, ?)", (name, parent_id))
    folder_id = c.lastrowid
    conn.commit()
    conn.close()
    return folder_id

def rename_folder(folder_id, new_name):
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE folders SET name=? WHERE id=?", (new_name, folder_id))
    conn.commit()
    conn.close()

def delete_folder(folder_id):
    conn = get_connection()
    c = conn.cursor()
    # Delete child sessions and folders recursively
    def _delete(fid):
        c.execute("SELECT id FROM folders WHERE parent_id=?", (fid,))
        for (child_id,) in c.fetchall():
            _delete(child_id)
        c.execute("DELETE FROM sessions WHERE folder_id=?", (fid,))
        c.execute("DELETE FROM folders WHERE id=?", (fid,))
    _delete(folder_id)
    conn.commit()
    conn.close()

# ── Sessions ─────────────────────────────────────────────

def get_sessions_in_folder(folder_id):
    conn = get_connection()
    c = conn.cursor()
    if folder_id is None:
        c.execute("SELECT id, name, protocol, host, port, username FROM sessions WHERE folder_id IS NULL ORDER BY name")
    else:
        c.execute("SELECT id, name, protocol, host, port, username FROM sessions WHERE folder_id=? ORDER BY name", (folder_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_session(session_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, name, protocol, host, port, username, password, private_key, folder_id, extra FROM sessions WHERE id=?", (session_id,))
    row = c.fetchone()
    conn.close()
    return row

def create_session(name, protocol, host, port, username, password="", private_key="", folder_id=None, extra=None):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO sessions (name, protocol, host, port, username, password, private_key, folder_id, extra) VALUES (?,?,?,?,?,?,?,?,?)",
        (name, protocol, host, port, username, password, private_key, folder_id, json.dumps(extra or {}))
    )
    session_id = c.lastrowid
    conn.commit()
    conn.close()
    return session_id

def update_session(session_id, name, protocol, host, port, username, password="", private_key="", folder_id=None, extra=None):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE sessions SET name=?, protocol=?, host=?, port=?, username=?, password=?, private_key=?, folder_id=?, extra=? WHERE id=?",
        (name, protocol, host, port, username, password, private_key, folder_id, json.dumps(extra or {}), session_id)
    )
    conn.commit()
    conn.close()

def delete_session(session_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM sessions WHERE id=?", (session_id,))
    conn.commit()
    conn.close()

def search_sessions(query):
    conn = get_connection()
    c = conn.cursor()
    like = f"%{query}%"
    c.execute("SELECT id, name, protocol, host, port, username, folder_id FROM sessions WHERE name LIKE ? OR host LIKE ? OR username LIKE ? ORDER BY name", (like, like, like))
    rows = c.fetchall()
    conn.close()
    return rows
