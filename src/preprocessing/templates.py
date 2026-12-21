"""Définition des schémas d'importation F1 et génération des modèles CSV vides."""

from dataclasses import dataclass
from pathlib import Path

from src.utils.config import get_app_paths


@dataclass(frozen=True)
class ImportSchema:
    """Schéma déclaratif d'un type d'import CSV/Excel."""

    import_type: str
    label_fr: str
    template_filename: str
    required_columns: tuple[str, ...]
    optional_columns: tuple[str, ...]
    unique_key_columns: tuple[str, ...]

    @property
    def all_columns(self) -> tuple[str, ...]:
        """Retourne toutes les colonnes ordonnées pour le modèle CSV."""
        return self.required_columns + self.optional_columns


IMPORT_SCHEMAS: dict[str, ImportSchema] = {
    "products": ImportSchema(
        import_type="products",
        label_fr="Produits",
        template_filename="produits_template.csv",
        required_columns=("sku", "name", "unit_price", "purchase_cost"),
        optional_columns=(
            "category",
            "supplier_code",
            "lead_time_days",
            "safety_stock",
            "min_order_qty",
            "max_order_qty",
            "priority_level",
            "overstock_threshold_days",
        ),
        unique_key_columns=("sku",),
    ),
    "sales": ImportSchema(
        import_type="sales",
        label_fr="Ventes",
        template_filename="ventes_template.csv",
        required_columns=("sku", "sale_date", "quantity_sold"),
        optional_columns=("revenue", "avg_unit_price", "is_censored_stockout"),
        unique_key_columns=("sku", "sale_date"),
    ),
    "inventory": ImportSchema(
        import_type="inventory",
        label_fr="Stocks",
        template_filename="stocks_template.csv",
        required_columns=("sku", "quantity_on_hand"),
        optional_columns=("quantity_reserved", "storage_capacity", "last_counted_at"),
        unique_key_columns=("sku",),
    ),
    "suppliers": ImportSchema(
        import_type="suppliers",
        label_fr="Fournisseurs",
        template_filename="fournisseurs_template.csv",
        required_columns=("code", "name"),
        optional_columns=("lead_time_days", "min_order_amount", "contact_email"),
        unique_key_columns=("code",),
    ),
    "purchase_orders": ImportSchema(
        import_type="purchase_orders",
        label_fr="Commandes en cours",
        template_filename="commandes_en_cours_template.csv",
        required_columns=(
            "order_reference",
            "sku",
            "quantity_ordered",
            "unit_cost",
            "order_date",
            "expected_delivery_date",
        ),
        optional_columns=("supplier_code", "status"),
        unique_key_columns=("order_reference", "sku"),
    ),
}


def get_import_schema(import_type: str) -> ImportSchema:
    """Retourne le schéma correspondant à `import_type`."""
    if import_type not in IMPORT_SCHEMAS:
        raise ValueError(f"Type d'import inconnu : {import_type!r}")
    return IMPORT_SCHEMAS[import_type]


def generate_empty_template_csv_bytes(import_type: str) -> bytes:
    """Génère le contenu UTF-8 d'un modèle CSV vide (en-têtes uniquement)."""
    schema = get_import_schema(import_type)
    header_line = ",".join(schema.all_columns) + "\n"
    return header_line.encode("utf-8")


def ensure_csv_templates(templates_dir: Path | None = None) -> list[Path]:
    """Écrit les 5 modèles CSV vides dans `data/templates/` et retourne leurs chemins."""
    target = templates_dir or get_app_paths().data_templates
    target.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for import_type, schema in IMPORT_SCHEMAS.items():
        path = target / schema.template_filename
        path.write_bytes(generate_empty_template_csv_bytes(import_type))
        written.append(path)
    return written
