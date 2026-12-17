"""Script idempotent d'initialisation des tables MySQL et du magasin de démonstration."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database import check_connection, create_mysql_engine, initialize_database


def main() -> int:
    """Vérifie la connexion MySQL et initialise les tables manquantes + magasin démo."""
    engine = create_mysql_engine()
    ok, msg = check_connection(engine)
    print(msg)
    if not ok:
        return 1

    demo_store = initialize_database(engine)
    print(f"Base initialisée avec succès. Magasin démo : id={demo_store.id}, code={demo_store.code}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
