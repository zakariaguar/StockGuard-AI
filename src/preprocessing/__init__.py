"""Module F1 : pipeline UCI Online Retail II, modèles CSV vides et importateur CSV/Excel."""

from src.preprocessing.importer import (
    ImportCommitResult,
    ImportValidationResult,
    commit_import_to_mysql,
    load_demo_uci_into_mysql,
    read_tabular_file,
    validate_and_clean_dataframe,
)
from src.preprocessing.templates import (
    IMPORT_SCHEMAS,
    ImportSchema,
    ensure_csv_templates,
    generate_empty_template_csv_bytes,
    get_import_schema,
)
from src.preprocessing.uci_pipeline import (
    CleaningReport,
    aggregate_daily_sales,
    build_product_daily_series,
    clean_uci_transactions,
    compute_eda_summary,
    generate_demo_parameters,
    load_uci_excel,
    save_processed_dataset,
    select_demo_products,
)

__all__ = [
    "CleaningReport",
    "IMPORT_SCHEMAS",
    "ImportCommitResult",
    "ImportSchema",
    "ImportValidationResult",
    "aggregate_daily_sales",
    "build_product_daily_series",
    "clean_uci_transactions",
    "commit_import_to_mysql",
    "compute_eda_summary",
    "ensure_csv_templates",
    "generate_demo_parameters",
    "generate_empty_template_csv_bytes",
    "get_import_schema",
    "load_demo_uci_into_mysql",
    "load_uci_excel",
    "read_tabular_file",
    "save_processed_dataset",
    "select_demo_products",
    "validate_and_clean_dataframe",
]
