import hashlib
import hmac
import os
from pathlib import Path

import mysql.connector


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env_file(path=None):
    env_path = Path(path) if path else PROJECT_ROOT / ".env"
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_env_file()


def connect_db():
    try:
        return mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "supermarket"),
        )
    except (mysql.connector.Error, ValueError) as error:
        print("Database Error:", error)
        return None


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return "scrypt${}${}${}${}${}".format(
        2**14,
        8,
        1,
        salt.hex(),
        digest.hex(),
    )


def verify_password(password, encoded):
    if not encoded:
        return False

    try:
        parts = encoded.split("$")
        if len(parts) == 6 and parts[0] == "scrypt":
            _, n, r, p, salt_hex, digest_hex = parts
            candidate = hashlib.scrypt(
                password.encode("utf-8"),
                salt=bytes.fromhex(salt_hex),
                n=int(n),
                r=int(r),
                p=int(p),
                dklen=len(bytes.fromhex(digest_hex)),
            )
            return hmac.compare_digest(candidate, bytes.fromhex(digest_hex))
    except (ValueError, OverflowError):
        return False

    return False