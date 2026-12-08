import argparse
import getpass
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from db import connect_db, hash_password


def main():
    parser = argparse.ArgumentParser(description="Create or update a supermarket admin user")
    parser.add_argument("username", nargs="?")
    args = parser.parse_args()

    username = args.username or input("Username: ").strip()
    password = getpass.getpass("Password: ")

    if not username or not password:
        raise SystemExit("Username and password are required.")

    con = connect_db()
    if con is None:
        raise SystemExit("Database connection failed.")

    try:
        cur = con.cursor()
        cur.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (%s, %s, 'admin')
            ON DUPLICATE KEY UPDATE password_hash=%s, password=NULL, role='admin'
            """,
            (username, hash_password(password), hash_password(password)),
        )
        con.commit()
        print("User '{}' was created or updated.".format(username))
    finally:
        con.close()


if __name__ == "__main__":
    main()
