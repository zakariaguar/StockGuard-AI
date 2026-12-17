"""Assistant interactif local pour créer la base `stockguard_ai`, `stockguard_user` et `.env`.

À exécuter localement par l'utilisateur : les mots de passe sont saisis de façon masquée
(`getpass`) et ne sont jamais affichés ni versionnés sur GitHub.
"""

from getpass import getpass
from pathlib import Path
import sys

import pymysql

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    """Crée la base `stockguard_ai`, l'utilisateur dédié et le fichier `.env` local."""
    print("=== Configuration locale MySQL pour StockGuard AI ===")
    host = input("Hôte MySQL [localhost]: ").strip() or "localhost"
    port_raw = input("Port MySQL [3306]: ").strip() or "3306"
    port = int(port_raw)
    admin_user = input("Utilisateur administrateur MySQL [root]: ").strip() or "root"
    admin_password = getpass(f"Mot de passe MySQL pour '{admin_user}' (masqué) : ")

    app_user = input("Nom du nouvel utilisateur applicatif [stockguard_user]: ").strip() or "stockguard_user"
    app_password = getpass(f"Choisissez un mot de passe pour '{app_user}' (masqué) : ")
    app_password_confirm = getpass("Confirmez ce mot de passe (masqué) : ")

    if not app_password or app_password != app_password_confirm:
        print("Erreur : mot de passe vide ou différent lors de la confirmation.")
        return 1

    conn = pymysql.connect(host=host, port=port, user=admin_user, password=admin_password, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE DATABASE IF NOT EXISTS stockguard_ai "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
            )
            escaped_user = conn.escape(app_user)
            escaped_host = conn.escape(host if host not in ("127.0.0.1", "localhost") else "localhost")
            escaped_pwd = conn.escape(app_password)
            cur.execute(
                f"CREATE USER IF NOT EXISTS {escaped_user}@{escaped_host} IDENTIFIED BY {escaped_pwd};"
            )
            cur.execute(
                f"GRANT ALL PRIVILEGES ON stockguard_ai.* TO {escaped_user}@{escaped_host};"
            )
            cur.execute("FLUSH PRIVILEGES;")
    finally:
        conn.close()

    env_path = PROJECT_ROOT / ".env"
    env_content = (
        f"DB_HOST={host}\n"
        f"DB_PORT={port}\n"
        f"DB_USER={app_user}\n"
        f"DB_PASSWORD={app_password}\n"
        f"DB_NAME=stockguard_ai\n"
    )
    env_path.write_text(env_content, encoding="utf-8", newline="\n")
    print(f"Succès : base 'stockguard_ai', utilisateur '{app_user}' et fichier '{env_path.name}' configurés.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
