"""Script reproductible de téléchargement du dataset officiel UCI Online Retail II.

Source : https://archive.ics.uci.edu/dataset/502/online+retail+ii
Licence : Creative Commons Attribution 4.0 International (CC BY 4.0)
Les fichiers bruts sont stockés dans `data/raw/` (exclus de Git).
"""

import argparse
import hashlib
from pathlib import Path
import sys
import zipfile

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.utils.config import get_app_paths

UCI_DATASET_PAGE = "https://archive.ics.uci.edu/dataset/502/online+retail+ii"
UCI_DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"


def sha256_file(path: Path) -> str:
    """Calcule l'empreinte SHA-256 d'un fichier local."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_uci_online_retail_ii(raw_dir: Path | None = None, force: bool = False) -> Path:
    """Télécharge et extrait UCI Online Retail II dans `data/raw/`.

    Retourne le chemin du fichier Excel extrait (`online_retail_II.xlsx`).
    """
    target_dir = raw_dir or get_app_paths().data_raw
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "online_retail_ii.zip"

    if force or not zip_path.exists():
        print(f"Téléchargement depuis {UCI_DOWNLOAD_URL} ...")
        with requests.get(UCI_DOWNLOAD_URL, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            with zip_path.open("wb") as out:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        out.write(chunk)
        print(f"Archive enregistrée : {zip_path} ({zip_path.stat().st_size / (1024 * 1024):.2f} Mo)")
    else:
        print(f"Archive déjà présente : {zip_path}")

    extracted_files: list[Path] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            member_name = Path(member.filename).name
            dest = target_dir / member_name
            if force or not dest.exists():
                with zf.open(member, "r") as src, dest.open("wb") as dst:
                    dst.write(src.read())
            extracted_files.append(dest)

    xlsx_candidates = [p for p in extracted_files if p.suffix.lower() in (".xlsx", ".xls")]
    if not xlsx_candidates:
        raise FileNotFoundError(f"Aucun fichier Excel trouvé dans {zip_path}")

    dataset_path = xlsx_candidates[0]
    print(f"Fichier extrait : {dataset_path} ({dataset_path.stat().st_size / (1024 * 1024):.2f} Mo)")
    print(f"SHA-256 : {sha256_file(dataset_path)}")
    return dataset_path


def main() -> int:
    """Point d'entrée CLI du script de téléchargement."""
    parser = argparse.ArgumentParser(description="Télécharge le dataset UCI Online Retail II.")
    parser.add_argument("--force", action="store_true", help="Forcer le re-téléchargement.")
    args = parser.parse_args()
    download_uci_online_retail_ii(force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
