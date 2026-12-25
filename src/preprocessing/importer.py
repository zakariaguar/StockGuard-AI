"""Module F1 : lecture CSV/Excel, validation, nettoyage et enregistrement transactionnel MySQL."""

from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Any, BinaryIO

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.database.connection import session_scope
from src.database.models import ImportRecord, Inventory, Product, PurchaseOrder, Sale, Supplier
from src.preprocessing.templates import get_import_schema
from src.utils.config import get_app_paths


@dataclass
class ImportValidationResult:
    """Résultat complet de validation et nettoyage avant enregistrement MySQL."""

    import_type: str
    rows_total: int
    rows_valid: int
    rows_rejected: int
    duplicates_removed: int
    missing_columns: list[str] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    cleaned_df: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def is_ready_to_commit(self) -> bool:
        """Indique si l'import est exploitable (aucune colonne manquante et >= 1 ligne valide)."""
        return not self.missing_columns and self.rows_valid > 0

    def to_report_dict(self) -> dict[str, Any]:
        """Retourne un dictionnaire synthétique sérialisable pour `imports.report_json`."""
        payload = asdict(self)
        payload.pop("cleaned_df", None)
        payload["errors_sample"] = payload["errors"][:25]
        return payload


@dataclass(frozen=True)
class ImportCommitResult:
    """Résumé d'un enregistrement transactionnel réussi en base MySQL."""

    import_id: int
    inserted_count: int
    updated_count: int
    rows_rejected: int


def read_tabular_file(source: Path | BinaryIO | bytes, filename: str | None = None) -> tuple[pd.DataFrame, str]:
    """Lit un fichier CSV ou Excel (`.xlsx`) et retourne `(DataFrame, format)`."""
    if isinstance(source, Path):
        resolved_name = filename or source.name
        raw_bytes = source.read_bytes()
    elif isinstance(source, bytes):
        resolved_name = filename or "upload.csv"
        raw_bytes = source
    else:
        resolved_name = filename or getattr(source, "name", "upload.csv")
        raw_bytes = source.read()

    ext = Path(resolved_name).suffix.lower()
    if ext == ".xlsx":
        df = pd.read_excel(BytesIO(raw_bytes), engine="openpyxl", dtype=str, keep_default_na=False)
        return df, ext.lstrip(".")

    if ext == ".csv":
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                text_data = raw_bytes.decode(encoding)
                df = pd.read_csv(BytesIO(text_data.encode("utf-8")), sep=None, engine="python", dtype=str, keep_default_na=False)
                return df, "csv"
            except Exception:
                continue
        raise ValueError(f"Impossible de décoder le fichier CSV '{resolved_name}'.")

    raise ValueError(f"Format de fichier non supporté : {ext!r}. Utilisez CSV ou Excel (.xlsx).")


def _is_blank(val: Any) -> bool:
    return val is None or pd.isna(val) or str(val).strip() == ""


def _parse_int(val: Any, min_val: int = 0, max_val: int | None = None) -> int:
    if _is_blank(val):
        raise ValueError("valeur entière manquante")
    num = float(val)
    if not num.is_integer():
        raise ValueError(f"valeur entière attendue, reçu {val!r}")
    iv = int(num)
    if iv < min_val or (max_val is not None and iv > max_val):
        raise ValueError(f"valeur hors plage [{min_val}, {max_val}] : {iv}")
    return iv


def _parse_float(val: Any, min_val: float = 0.0) -> float:
    if _is_blank(val):
        raise ValueError("valeur numérique manquante")
    num = float(val)
    if pd.isna(num) or num < min_val:
        raise ValueError(f"valeur numérique >= {min_val} attendue, reçu {val!r}")
    return num


def _parse_date(val: Any) -> date:
    if _is_blank(val):
        raise ValueError("date manquante")
    parsed = pd.to_datetime(val, errors="raise")
    return parsed.date()


def _parse_bool(val: Any, default: bool = False) -> bool:
    if _is_blank(val):
        return default
    if isinstance(val, bool):
        return val
    text = str(val).strip().lower()
    if text in ("1", "true", "vrai", "oui", "yes"):
        return True
    if text in ("0", "false", "faux", "non", "no"):
        return False
    raise ValueError(f"booléen invalide : {val!r}")


def validate_and_clean_dataframe(df_raw: pd.DataFrame, import_type: str) -> ImportValidationResult:
    """Valide colonnes, types, contraintes métier et doublons d'un DataFrame importé."""
    schema = get_import_schema(import_type)
    df = df_raw.copy()
    df.columns = [str(col).strip().lower() for col in df.columns]
    df = df.replace(r"^\s*$", pd.NA, regex=True).dropna(how="all")

    missing_cols = [col for col in schema.required_columns if col not in df.columns]
    if missing_cols:
        return ImportValidationResult(
            import_type=import_type,
            rows_total=len(df),
            rows_valid=0,
            rows_rejected=len(df),
            duplicates_removed=0,
            missing_columns=missing_cols,
            errors=[{"row": None, "error": f"Colonnes obligatoires manquantes : {', '.join(missing_cols)}"}],
        )

    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    warnings: list[str] = []

    for idx, row in df.iterrows():
        line_no = int(idx) + 2  # Ligne 1 = en-tête
        try:
            cleaned = _clean_single_row(row, import_type)
            valid_rows.append(cleaned)
        except Exception as exc:
            errors.append({"row": line_no, "error": str(exc)})

    cleaned_df = pd.DataFrame(valid_rows)
    duplicates_removed = 0
    if not cleaned_df.empty:
        key_cols = list(schema.unique_key_columns)
        dup_mask = cleaned_df.duplicated(subset=key_cols, keep="first")
        duplicates_removed = int(dup_mask.sum())
        if duplicates_removed > 0:
            warnings.append(
                f"{duplicates_removed} doublon(s) détecté(s) sur la clé {key_cols} : seule la première ligne a été conservée."
            )
            cleaned_df = cleaned_df.loc[~dup_mask].reset_index(drop=True)

    rows_valid = len(cleaned_df)
    rows_rejected = len(df) - rows_valid
    return ImportValidationResult(
        import_type=import_type,
        rows_total=len(df),
        rows_valid=rows_valid,
        rows_rejected=rows_rejected,
        duplicates_removed=duplicates_removed,
        missing_columns=[],
        errors=errors,
        warnings=warnings,
        cleaned_df=cleaned_df,
    )


def _clean_single_row(row: pd.Series, import_type: str) -> dict[str, Any]:
    """Valide et normalise une ligne selon `import_type`."""
    if import_type == "suppliers":
        code = str(row["code"]).strip().upper() if not _is_blank(row["code"]) else ""
        name = str(row["name"]).strip() if not _is_blank(row["name"]) else ""
        if not code or not name:
            raise ValueError("`code` et `name` sont obligatoires.")
        return {
            "code": code,
            "name": name[:150],
            "lead_time_days": _parse_int(row.get("lead_time_days"), min_val=0)
            if not _is_blank(row.get("lead_time_days"))
            else 7,
            "min_order_amount": round(_parse_float(row.get("min_order_amount"), min_val=0.0), 2)
            if not _is_blank(row.get("min_order_amount"))
            else 0.0,
            "contact_email": str(row.get("contact_email")).strip()
            if not _is_blank(row.get("contact_email"))
            else None,
        }

    if import_type == "products":
        sku = str(row["sku"]).strip().upper() if not _is_blank(row["sku"]) else ""
        name = str(row["name"]).strip() if not _is_blank(row["name"]) else ""
        if not sku or not name:
            raise ValueError("`sku` et `name` sont obligatoires.")
        unit_price = round(_parse_float(row["unit_price"], min_val=0.0), 2)
        purchase_cost = round(_parse_float(row["purchase_cost"], min_val=0.0), 2)
        max_qty = (
            _parse_int(row.get("max_order_qty"), min_val=0)
            if not _is_blank(row.get("max_order_qty"))
            else None
        )
        min_qty = (
            _parse_int(row.get("min_order_qty"), min_val=0)
            if not _is_blank(row.get("min_order_qty"))
            else 1
        )
        if max_qty is not None and max_qty < min_qty:
            raise ValueError("`max_order_qty` ne peut pas être inférieur à `min_order_qty`.")
        return {
            "sku": sku,
            "name": name[:255],
            "unit_price": unit_price,
            "purchase_cost": purchase_cost,
            "category": str(row.get("category")).strip() if not _is_blank(row.get("category")) else None,
            "supplier_code": str(row.get("supplier_code")).strip().upper()
            if not _is_blank(row.get("supplier_code"))
            else None,
            "lead_time_days": _parse_int(row.get("lead_time_days"), min_val=0)
            if not _is_blank(row.get("lead_time_days"))
            else 7,
            "safety_stock": _parse_int(row.get("safety_stock"), min_val=0)
            if not _is_blank(row.get("safety_stock"))
            else 0,
            "min_order_qty": min_qty,
            "max_order_qty": max_qty,
            "priority_level": _parse_int(row.get("priority_level"), min_val=1, max_val=5)
            if not _is_blank(row.get("priority_level"))
            else 2,
            "overstock_threshold_days": _parse_int(row.get("overstock_threshold_days"), min_val=1)
            if not _is_blank(row.get("overstock_threshold_days"))
            else None,
        }

    if import_type == "inventory":
        sku = str(row["sku"]).strip().upper() if not _is_blank(row["sku"]) else ""
        if not sku:
            raise ValueError("`sku` est obligatoire.")
        return {
            "sku": sku,
            "quantity_on_hand": _parse_int(row["quantity_on_hand"], min_val=0),
            "last_counted_at": _parse_date(row["last_counted_at"])
            if not _is_blank(row.get("last_counted_at")) else None,
            "quantity_reserved": _parse_int(row.get("quantity_reserved"), min_val=0)
            if not _is_blank(row.get("quantity_reserved"))
            else 0,
            "storage_capacity": _parse_int(row.get("storage_capacity"), min_val=0)
            if not _is_blank(row.get("storage_capacity"))
            else None,
        }

    if import_type == "sales":
        sku = str(row["sku"]).strip().upper() if not _is_blank(row["sku"]) else ""
        if not sku:
            raise ValueError("`sku` est obligatoire.")
        sale_date = _parse_date(row["sale_date"])
        qty = _parse_int(row["quantity_sold"], min_val=0)
        revenue = (
            round(_parse_float(row.get("revenue"), min_val=0.0), 2)
            if not _is_blank(row.get("revenue"))
            else 0.0
        )
        avg_price = (
            round(_parse_float(row.get("avg_unit_price"), min_val=0.0), 2)
            if not _is_blank(row.get("avg_unit_price"))
            else (round(revenue / qty, 2) if qty > 0 and revenue > 0 else 0.0)
        )
        return {
            "sku": sku,
            "sale_date": sale_date,
            "quantity_sold": qty,
            "revenue": revenue,
            "avg_unit_price": avg_price,
            "is_censored_stockout": _parse_bool(row.get("is_censored_stockout"), default=False),
        }

    if import_type == "purchase_orders":
        ref = str(row["order_reference"]).strip().upper() if not _is_blank(row["order_reference"]) else ""
        sku = str(row["sku"]).strip().upper() if not _is_blank(row["sku"]) else ""
        if not ref or not sku:
            raise ValueError("`order_reference` et `sku` sont obligatoires.")
        qty = _parse_int(row["quantity_ordered"], min_val=1)
        unit_cost = round(_parse_float(row["unit_cost"], min_val=0.0), 2)
        order_dt = _parse_date(row["order_date"])
        delivery_dt = _parse_date(row["expected_delivery_date"])
        if delivery_dt < order_dt:
            raise ValueError("`expected_delivery_date` doit être postérieure ou égale à `order_date`.")
        status = str(row.get("status")).strip().lower() if not _is_blank(row.get("status")) else "pending"
        if status not in ("recommended", "pending", "in_transit", "received", "cancelled"):
            raise ValueError(f"Statut commande invalide : {status!r}")
        return {
            "order_reference": ref,
            "sku": sku,
            "quantity_ordered": qty,
            "unit_cost": unit_cost,
            "order_date": order_dt,
            "expected_delivery_date": delivery_dt,
            "supplier_code": str(row.get("supplier_code")).strip().upper()
            if not _is_blank(row.get("supplier_code"))
            else None,
            "status": status,
        }

    raise ValueError(f"Type d'import non géré : {import_type!r}")


def commit_import_to_mysql(
    session_factory: sessionmaker[Session],
    store_id: int,
    validation: ImportValidationResult,
    filename: str,
    file_format: str,
    uploaded_by: int | None = None,
    is_demo_generated: bool = False,
) -> ImportCommitResult:
    """Enregistre les données nettoyées dans MySQL en une transaction atomique idempotente."""
    if not validation.is_ready_to_commit:
        raise ValueError("Aucune ligne valide à enregistrer ou colonnes obligatoires manquantes.")

    inserted = 0
    updated = 0
    df = validation.cleaned_df

    with session_scope(session_factory) as session:
        import_rec = ImportRecord(
            store_id=store_id,
            uploaded_by=uploaded_by,
            filename=filename[:255],
            file_format=file_format[:20],
            import_type=validation.import_type,
            rows_total=validation.rows_total,
            rows_valid=validation.rows_valid,
            rows_rejected=validation.rows_rejected,
            status="completed",
            report_json=validation.to_report_dict(),
        )
        session.add(import_rec)
        session.flush()

        if validation.import_type == "suppliers":
            ins, upd = _upsert_suppliers(session, store_id, df, is_demo_generated)
        elif validation.import_type == "products":
            ins, upd = _upsert_products(session, store_id, df, is_demo_generated)
        elif validation.import_type == "inventory":
            ins, upd = _upsert_inventory(session, store_id, df, is_demo_generated)
        elif validation.import_type == "sales":
            ins, upd = _upsert_sales(session, store_id, df, import_rec.id)
        elif validation.import_type == "purchase_orders":
            ins, upd = _upsert_purchase_orders(session, store_id, df, source="csv_import")
        else:
            raise ValueError(f"Type d'import inconnu : {validation.import_type}")

        inserted += ins
        updated += upd
        import_id = import_rec.id

    return ImportCommitResult(
        import_id=import_id,
        inserted_count=inserted,
        updated_count=updated,
        rows_rejected=validation.rows_rejected,
    )


def _upsert_suppliers(session: Session, store_id: int, df: pd.DataFrame, is_demo: bool) -> tuple[int, int]:
    inserted, updated = 0, 0
    existing = {
        s.code: s for s in session.execute(select(Supplier).where(Supplier.store_id == store_id)).scalars().all()
    }
    for row in df.to_dict("records"):
        code = row["code"]
        if code in existing:
            sup = existing[code]
            sup.name = row["name"]
            sup.lead_time_days = int(row["lead_time_days"])
            sup.min_order_amount = Decimal(str(row["min_order_amount"]))
            sup.contact_email = row["contact_email"]
            sup.is_demo_generated = bool(row.get("is_demo_generated", is_demo))
            updated += 1
        else:
            sup = Supplier(
                store_id=store_id,
                code=code,
                name=row["name"],
                lead_time_days=int(row["lead_time_days"]),
                min_order_amount=Decimal(str(row["min_order_amount"])),
                contact_email=row["contact_email"],
                is_demo_generated=bool(row.get("is_demo_generated", is_demo)),
            )
            session.add(sup)
            existing[code] = sup
            inserted += 1
    session.flush()
    return inserted, updated


def _upsert_products(session: Session, store_id: int, df: pd.DataFrame, is_demo: bool) -> tuple[int, int]:
    inserted, updated = 0, 0
    suppliers = {
        s.code: s.id for s in session.execute(select(Supplier).where(Supplier.store_id == store_id)).scalars().all()
    }
    existing = {
        p.sku: p for p in session.execute(select(Product).where(Product.store_id == store_id)).scalars().all()
    }
    for row in df.to_dict("records"):
        sup_code = row.get("supplier_code")
        sup_id = None
        if sup_code:
            if sup_code not in suppliers:
                raise ValueError(f"Fournisseur '{sup_code}' introuvable pour ce magasin (SKU {row['sku']}).")
            sup_id = suppliers[sup_code]

        sku = row["sku"]
        demo_flag = bool(row.get("is_demo_generated", is_demo))
        if sku in existing:
            prod = existing[sku]
            prod.name = row["name"]
            prod.category = row.get("category")
            prod.supplier_id = sup_id
            prod.unit_price = Decimal(str(row["unit_price"]))
            prod.purchase_cost = Decimal(str(row["purchase_cost"]))
            prod.lead_time_days = int(row["lead_time_days"])
            prod.safety_stock = int(row["safety_stock"])
            prod.min_order_qty = int(row["min_order_qty"])
            prod.max_order_qty = None if pd.isna(row.get("max_order_qty")) else int(row["max_order_qty"])
            prod.priority_level = int(row["priority_level"])
            prod.overstock_threshold_days = (
                None if pd.isna(row.get("overstock_threshold_days")) else int(row["overstock_threshold_days"])
            )
            prod.is_demo_generated = demo_flag
            updated += 1
        else:
            prod = Product(
                store_id=store_id,
                supplier_id=sup_id,
                sku=sku,
                name=row["name"],
                category=row.get("category"),
                unit_price=Decimal(str(row["unit_price"])),
                purchase_cost=Decimal(str(row["purchase_cost"])),
                lead_time_days=int(row["lead_time_days"]),
                safety_stock=int(row["safety_stock"]),
                min_order_qty=int(row["min_order_qty"]),
                max_order_qty=None if pd.isna(row.get("max_order_qty")) else int(row["max_order_qty"]),
                priority_level=int(row["priority_level"]),
                overstock_threshold_days=(
                    None if pd.isna(row.get("overstock_threshold_days")) else int(row["overstock_threshold_days"])
                ),
                is_demo_generated=demo_flag,
            )
            session.add(prod)
            existing[sku] = prod
            inserted += 1
    session.flush()
    return inserted, updated


def _upsert_inventory(session: Session, store_id: int, df: pd.DataFrame, is_demo: bool) -> tuple[int, int]:
    inserted, updated = 0, 0
    products = {
        p.sku: p.id for p in session.execute(select(Product).where(Product.store_id == store_id)).scalars().all()
    }
    existing = {
        inv.product_id: inv
        for inv in session.execute(select(Inventory).where(Inventory.store_id == store_id)).scalars().all()
    }
    for row in df.to_dict("records"):
        sku = row["sku"]
        if sku not in products:
            raise ValueError(f"Produit '{sku}' introuvable dans ce magasin pour la mise à jour du stock.")
        pid = products[sku]
        demo_flag = bool(row.get("is_demo_generated", is_demo))
        counted = row.get("last_counted_at")
        cap = None if pd.isna(row.get("storage_capacity")) else int(row["storage_capacity"])
        if pid in existing:
            inv = existing[pid]
            if not _is_blank(counted):
                inv.last_counted_at = pd.Timestamp(counted).to_pydatetime()
            inv.quantity_on_hand = int(row["quantity_on_hand"])
            inv.quantity_reserved = int(row["quantity_reserved"])
            inv.storage_capacity = cap
            inv.is_demo_generated = demo_flag
            updated += 1
        else:
            inv = Inventory(
                store_id=store_id,
                product_id=pid,
                quantity_on_hand=int(row["quantity_on_hand"]),
                quantity_reserved=int(row["quantity_reserved"]),
                storage_capacity=cap,
                last_counted_at=None if _is_blank(counted) else pd.Timestamp(counted).to_pydatetime(),
                is_demo_generated=demo_flag,
            )
            session.add(inv)
            existing[pid] = inv
            inserted += 1
    session.flush()
    return inserted, updated


def _upsert_sales(session: Session, store_id: int, df: pd.DataFrame, import_id: int) -> tuple[int, int]:
    inserted, updated = 0, 0
    products = {
        p.sku: p.id for p in session.execute(select(Product).where(Product.store_id == store_id)).scalars().all()
    }
    existing = {
        (s.product_id, s.sale_date): s
        for s in session.execute(select(Sale).where(Sale.store_id == store_id)).scalars().all()
    }
    for row in df.to_dict("records"):
        sku = row["sku"]
        if sku not in products:
            raise ValueError(f"Produit '{sku}' introuvable dans ce magasin pour l'importation des ventes.")
        pid = products[sku]
        s_date = pd.to_datetime(row["sale_date"]).date()
        key = (pid, s_date)
        if key in existing:
            sale = existing[key]
            sale.quantity_sold = int(row["quantity_sold"])
            sale.revenue = Decimal(str(round(float(row["revenue"]), 2)))
            sale.avg_unit_price = Decimal(str(round(float(row["avg_unit_price"]), 2)))
            sale.is_censored_stockout = bool(row.get("is_censored_stockout", False))
            sale.import_id = import_id
            updated += 1
        else:
            sale = Sale(
                store_id=store_id,
                product_id=pid,
                import_id=import_id,
                sale_date=s_date,
                quantity_sold=int(row["quantity_sold"]),
                revenue=Decimal(str(round(float(row["revenue"]), 2))),
                avg_unit_price=Decimal(str(round(float(row["avg_unit_price"]), 2))),
                is_censored_stockout=bool(row.get("is_censored_stockout", False)),
            )
            session.add(sale)
            existing[key] = sale
            inserted += 1
    session.flush()
    return inserted, updated


def _upsert_purchase_orders(
    session: Session, store_id: int, df: pd.DataFrame, source: str
) -> tuple[int, int]:
    inserted, updated = 0, 0
    products = {
        p.sku: p.id for p in session.execute(select(Product).where(Product.store_id == store_id)).scalars().all()
    }
    suppliers = {
        s.code: s.id for s in session.execute(select(Supplier).where(Supplier.store_id == store_id)).scalars().all()
    }
    existing = {
        (po.order_reference, po.product_id): po
        for po in session.execute(select(PurchaseOrder).where(PurchaseOrder.store_id == store_id)).scalars().all()
    }
    for row in df.to_dict("records"):
        sku = row["sku"]
        if sku not in products:
            raise ValueError(f"Produit '{sku}' introuvable dans ce magasin pour la commande {row['order_reference']}.")
        pid = products[sku]
        sup_code = row.get("supplier_code")
        sup_id = suppliers.get(sup_code) if sup_code else None
        if sup_code and sup_id is None:
            raise ValueError(f"Fournisseur '{sup_code}' introuvable pour la commande {row['order_reference']}.")

        qty = int(row["quantity_ordered"])
        unit_cost = round(float(row["unit_cost"]), 2)
        total_cost = round(qty * unit_cost, 2)
        key = (row["order_reference"], pid)
        order_dt = pd.to_datetime(row["order_date"]).date()
        deliv_dt = pd.to_datetime(row["expected_delivery_date"]).date()

        if key in existing:
            po = existing[key]
            po.supplier_id = sup_id
            po.quantity_ordered = qty
            po.unit_cost = Decimal(str(unit_cost))
            po.total_cost = Decimal(str(total_cost))
            po.status = row["status"]
            po.order_date = order_dt
            po.expected_delivery_date = deliv_dt
            po.source = row.get("source", source)
            updated += 1
        else:
            po = PurchaseOrder(
                store_id=store_id,
                product_id=pid,
                supplier_id=sup_id,
                order_reference=row["order_reference"],
                quantity_ordered=qty,
                unit_cost=Decimal(str(unit_cost)),
                total_cost=Decimal(str(total_cost)),
                status=row["status"],
                order_date=order_dt,
                expected_delivery_date=deliv_dt,
                source=row.get("source", source),
            )
            session.add(po)
            existing[key] = po
            inserted += 1
    session.flush()
    return inserted, updated


def load_demo_uci_into_mysql(
    session_factory: sessionmaker[Session], store_id: int, processed_dir: Path | None = None
) -> dict[str, int]:
    """Charge le sous-ensemble démo UCI préparé dans `data/processed/` de façon idempotente."""
    pdir = processed_dir or get_app_paths().data_processed
    required_files = [
        pdir / "uci_demo_suppliers.parquet",
        pdir / "uci_demo_products.parquet",
        pdir / "uci_demo_inventory.parquet",
        pdir / "uci_demo_daily_sales.parquet",
        pdir / "uci_demo_purchase_orders.parquet",
    ]
    missing = [f.name for f in required_files if not f.exists()]
    if missing:
        raise FileNotFoundError(
            f"Fichiers préparés manquants dans {pdir} : {', '.join(missing)}. "
            "Exécutez d'abord `python scripts/prepare_uci_data.py`."
        )

    suppliers_df = pd.read_parquet(pdir / "uci_demo_suppliers.parquet")
    products_df = pd.read_parquet(pdir / "uci_demo_products.parquet")
    inventory_df = pd.read_parquet(pdir / "uci_demo_inventory.parquet")
    sales_df = pd.read_parquet(pdir / "uci_demo_daily_sales.parquet")
    po_df = pd.read_parquet(pdir / "uci_demo_purchase_orders.parquet")

    suppliers_df["contact_email"] = None
    inventory_df["quantity_reserved"] = inventory_df.get("quantity_reserved", 0)
    sales_df["is_censored_stockout"] = False

    with session_scope(session_factory) as session:
        sup_ins, sup_upd = _upsert_suppliers(session, store_id, suppliers_df, is_demo=True)
        prod_ins, prod_upd = _upsert_products(session, store_id, products_df, is_demo=True)
        inv_ins, inv_upd = _upsert_inventory(session, store_id, inventory_df, is_demo=True)

        imp = ImportRecord(
            store_id=store_id,
            filename="uci_online_retail_II_demo_35.parquet",
            file_format="uci_script",
            import_type="mixed",
            rows_total=len(sales_df) + len(products_df),
            rows_valid=len(sales_df) + len(products_df),
            rows_rejected=0,
            status="completed",
            report_json={
                "source": "UCI Online Retail II (ventes réelles) + paramètres démo (is_demo_generated=True)",
                "products_count": len(products_df),
                "sales_rows": len(sales_df),
            },
        )
        session.add(imp)
        session.flush()

        sales_ins, sales_upd = _upsert_sales(session, store_id, sales_df, import_id=imp.id)
        po_ins, po_upd = _upsert_purchase_orders(session, store_id, po_df, source="demo_generated")

    return {
        "suppliers_total": sup_ins + sup_upd,
        "products_total": prod_ins + prod_upd,
        "inventory_total": inv_ins + inv_upd,
        "sales_total": sales_ins + sales_upd,
        "purchase_orders_total": po_ins + po_upd,
    }
