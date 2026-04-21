import re
import os

def parse_mxtsessions(filepath):
    """
    Parse a MobaXterm .mxtsessions file and return a list of dicts:
      { name, protocol, host, port, username, folder }
    folder is a backslash-separated path string.
    """
    with open(filepath, "rb") as f:
        raw = f.read()

    # Try encodings
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue

    lines = text.replace("\r\n", "\n").split("\n")
    current_folder = ""
    sessions = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith("[Bookmarks"):
            continue
        if line.startswith("SubRep="):
            current_folder = line[7:]
            continue
        if line.startswith("ImgNum="):
            continue

        m = re.match(r"^(.+?)=#(\d+)#(.+)$", line)
        if not m:
            continue

        name = m.group(1)
        params_str = m.group(3)
        params = params_str.split("%")

        if len(params) >= 3:
            subproto = params[0]
            host = params[1].strip()
            port = params[2]
            username = params[3] if len(params) > 3 else ""
        else:
            subproto = "0"
            host = ""
            port = ""
            username = ""

        username = username.strip("[]!x")

        if subproto == "4":
            protocol = "RDP"
            if not port or port in ("", "-1"):
                port = "3389"
        else:
            protocol = "SSH"
            if not port or port in ("", "-1"):
                port = "22"

        try:
            port = int(port)
        except (ValueError, TypeError):
            port = 3389 if protocol == "RDP" else 22

        sessions.append({
            "name": name,
            "protocol": protocol,
            "host": host,
            "port": port,
            "username": username,
            "folder": current_folder,
        })

    return sessions


def import_to_db(filepath, db):
    """
    Import sessions from a .mxtsessions file into the database.
    db is the database module.
    Returns (folders_created, sessions_created).
    """
    sessions = parse_mxtsessions(filepath)

    folder_cache = {}  # path_string -> folder_id

    def get_or_create_folder(path):
        if not path:
            return None
        if path in folder_cache:
            return folder_cache[path]

        parts = path.split("\\")
        parent_id = None
        current_path = ""
        for part in parts:
            if not part:
                continue
            current_path = current_path + "\\" + part if current_path else part
            if current_path in folder_cache:
                parent_id = folder_cache[current_path]
            else:
                folder_id = db.create_folder(part, parent_id)
                folder_cache[current_path] = folder_id
                parent_id = folder_id

        return folder_cache.get(path)

    folders_created = 0
    sessions_created = 0

    for s in sessions:
        folder_id = get_or_create_folder(s["folder"])
        if s["folder"] and s["folder"] not in folder_cache:
            folders_created += 1

        db.create_session(
            name=s["name"],
            protocol=s["protocol"],
            host=s["host"],
            port=s["port"],
            username=s["username"],
            folder_id=folder_id,
        )
        sessions_created += 1

    return len(folder_cache), sessions_created
