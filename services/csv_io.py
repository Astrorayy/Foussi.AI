"""Import et export de transactions (CSV / Excel).

Module pur : le parsing et la validation ne touchent pas la base.
L'import est volontairement strict (dates, montants, types) et rapporte chaque
ligne en erreur avec son numéro, sans interrompre les autres lignes.
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Iterable, Sequence

import pandas as pd

from services.finance_engine import ValidationError, validate_transaction_input
from services.money import to_decimal_string

MAX_IMPORT_ROWS = 1000
MAX_ERRORS = 20
REQUIRED_COLUMNS = ("date", "montant")
HEADER_ALIASES = {
    "date": {"date", "date operation", "date_operation", "jour"},
    "montant": {"montant", "amount", "somme", "valeur"},
    "type": {"type", "sens", "nature"},
    "categorie": {"categorie", "category", "rubrique"},
    "description": {"description", "libelle", "nom", "label", "memo"},
    "compte": {"compte", "account"},
    "mode": {"mode", "mode de paiement", "paiement", "payment", "payment_method"},
    "statut": {"statut", "status"},
    "tags": {"tags", "etiquettes"},
}


@dataclass(frozen=True)
class ImportError:
    line: int
    message: str


@dataclass
class ImportResult:
    rows: list[dict] = field(default_factory=list)
    errors: list[ImportError] = field(default_factory=list)
    total_lines: int = 0
    truncated: bool = False

    @property
    def ok_count(self) -> int:
        return len(self.rows)

    @property
    def error_count(self) -> int:
        return len(self.errors)


def _normalize_header(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", text.strip().lower().replace("_", " "))


def _header_map(fieldnames: Sequence[str]) -> dict[str, str]:
    mapping = {}
    for original in fieldnames:
        normalized = _normalize_header(original)
        for canonical, aliases in HEADER_ALIASES.items():
            if normalized in aliases:
                mapping[canonical] = original
                break
    return mapping


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Impossible de lire le fichier : encodage non reconnu.")


def _parse_date(value: str) -> date | None:
    text = (value or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_signed_amount(value: str) -> tuple[Decimal | None, bool]:
    """Retourne (montant absolu, est_negatif). Accepte « -120,50 », « 1 250,00 € »."""
    text = (value or "").strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    text = text.replace("MAD", "").replace("EUR", "").replace("USD", "").replace("€", "").replace("$", "")
    negative = text.startswith("-") or (text.startswith("(") and text.endswith(")"))
    text = text.strip("()").lstrip("+-").replace(",", ".")
    if not text:
        return None, negative
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None, negative
    if amount != amount.quantize(Decimal("0.01")) or amount > Decimal("100000000"):
        return None, negative
    return abs(amount), negative


def _parse_type(value: str, negative: bool) -> str | None:
    text = _normalize_header(value)
    if text in {"revenu", "income", "credit", "entree", "recette"}:
        return "income"
    if text in {"depense", "expense", "debit", "sortie", "charge"}:
        return "expense"
    if not text:
        return "expense" if negative else "income"
    return None


def parse_transactions_csv(
    data: bytes,
    profile: str,
    *,
    today: date | None = None,
    known_accounts: Iterable[str] = (),
) -> ImportResult:
    """Analyse un CSV et prépare des lignes prêtes à insérer.

    Colonnes reconnues : date, montant (obligatoires), type, categorie, description,
    compte, mode, statut, tags. Le type peut être déduit du signe du montant.
    """
    today = today or date.today()
    text = _decode(data)
    reader = csv.DictReader(io.StringIO(text), delimiter=";")
    if reader.fieldnames and len(reader.fieldnames) <= 1:
        reader = csv.DictReader(io.StringIO(text), delimiter=",")
    if not reader.fieldnames:
        return ImportResult(errors=[ImportError(0, "Fichier vide ou en-têtes manquants.")])

    mapping = _header_map(reader.fieldnames)
    missing = [name for name in REQUIRED_COLUMNS if name not in mapping]
    if missing:
        return ImportResult(errors=[ImportError(
            1,
            "Colonnes obligatoires manquantes : " + ", ".join(missing)
            + ". En-têtes attendus : date;montant;type;categorie;description.",
        )])

    accounts = {_normalize_header(name): name for name in known_accounts}
    result = ImportResult()
    for index, raw in enumerate(reader, start=2):
        if index - 1 > MAX_IMPORT_ROWS:
            result.truncated = True
            break
        result.total_lines += 1
        if result.error_count >= MAX_ERRORS:
            continue
        if not any((value or "").strip() for value in raw.values()):
            continue

        def value(name: str) -> str:
            key = mapping.get(name)
            return (raw.get(key) or "").strip() if key else ""

        row_date = _parse_date(value("date"))
        if row_date is None:
            result.errors.append(ImportError(index, "Date illisible (formats acceptés : AAAA-MM-JJ ou JJ/MM/AAAA)."))
            continue
        amount, negative = _parse_signed_amount(value("montant"))
        if amount is None:
            result.errors.append(ImportError(index, "Montant illisible."))
            continue
        tx_type = _parse_type(value("type"), negative)
        if tx_type is None:
            result.errors.append(ImportError(index, "Type inconnu : utilisez revenu ou depense."))
            continue
        category = value("categorie") or ("Autres revenus" if tx_type == "income" else "Autres dépenses")
        account_label = value("compte")
        account_name = accounts.get(_normalize_header(account_label)) if account_label else None
        status = "pending" if _normalize_header(value("statut")) in {"en attente", "pending", "attente"} else "confirmed"
        tags = [tag.strip() for tag in re.split(r"[,;|]", value("tags")) if tag.strip()][:10]
        try:
            clean = validate_transaction_input(
                tx_type, f"{amount:.2f}", category, row_date, value("description"), today=today
            )
        except ValidationError as exc:
            result.errors.append(ImportError(index, str(exc)))
            continue
        result.rows.append({
            "type": clean[0],
            "amount_cents": clean[1],
            "category": clean[2],
            "occurred_on": clean[3],
            "description": clean[4],
            "account_name": account_name,
            "payment_method": value("mode")[:40],
            "status": status,
            "tags": tags,
        })
    if result.error_count >= MAX_ERRORS:
        result.errors.append(ImportError(0, "Trop d'erreurs : seules les 20 premières sont affichées."))
    return result


def transactions_frame(
    transactions: Sequence, tags_by_tx: dict[int, list[str]] | None = None,
    account_names: dict[int, str] | None = None,
) -> pd.DataFrame:
    """Tableau d'export, montants en unité monétaire exacte (chaîne décimale)."""
    tags_by_tx = tags_by_tx or {}
    account_names = account_names or {}

    def account_label(value) -> str:
        if value is None:
            return ""
        return account_names.get(value, f"Compte #{value}")

    return pd.DataFrame([
        {
            "date": t.occurred_on.isoformat(),
            "type": {"income": "revenu", "expense": "depense", "transfer": "transfert"}.get(t.type, t.type),
            "categorie": t.category,
            "description": t.description,
            "montant": to_decimal_string(t.amount_cents),
            "compte": account_label(getattr(t, "account_id", None)),
            "compte_destination": account_label(getattr(t, "transfer_account_id", None)),
            "mode_paiement": getattr(t, "payment_method", ""),
            "statut": "en attente" if getattr(t, "status", "confirmed") == "pending" else "confirmee",
            "tiers": getattr(t, "counterparty", ""),
            "tags": ", ".join(tags_by_tx.get(t.id, [])),
        }
        for t in transactions
    ])


def to_excel_bytes(frame: pd.DataFrame) -> bytes:
    """Export Excel en mémoire. Nécessite openpyxl."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="Transactions")
    return buffer.getvalue()
