"""
NOT Django models — MongoDB has no schema of its own to migrate, so these
plain Python dataclasses are the closest thing this project has to a
schema definition for each compliance-document type. Their job is narrow
and specific: validate an incoming API payload's type-specific fields
BEFORE anything is written to MongoDB, and give IDE/type-checker
visibility into what each document type actually looks like. Read
core/mongo_client.py's docstrings and the README's MongoDB-vs-JSONB
section for why this data lives here instead of as nullable Postgres
columns or a JSONB blob.
"""

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import ClassVar

from bson.decimal128 import Decimal128


def _coerce_date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"'{value}' is not a valid ISO date (YYYY-MM-DD).")


def _coerce_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ValueError(f"'{value}' is not a valid decimal number.")


@dataclass
class FireSafetyCertificate:
    # ClassVar fields are metadata about the type itself, not data any
    # one instance carries — dataclasses exclude them from __init__ and
    # from asdict(), so they never accidentally end up as fields inside
    # the MongoDB document.
    document_type: ClassVar[str] = "fire_safety_certificate"
    expiry_field: ClassVar[str] = "next_inspection_due"

    inspection_date: date
    inspector_name: str
    certificate_number: str
    next_inspection_due: date
    pass_fail: str  # "pass" / "fail" / "conditional"
    notes: str = ""

    def __post_init__(self):
        self.inspection_date = _coerce_date(self.inspection_date)
        self.next_inspection_due = _coerce_date(self.next_inspection_due)
        if self.pass_fail not in {"pass", "fail", "conditional"}:
            raise ValueError("pass_fail must be one of: pass, fail, conditional.")


@dataclass
class InsurancePolicy:
    document_type: ClassVar[str] = "insurance_policy"
    expiry_field: ClassVar[str] = "policy_end"

    policy_number: str
    insurer: str
    coverage_amount: Decimal
    policy_start: date
    policy_end: date
    coverage_types: list = field(default_factory=list)  # list[str]

    def __post_init__(self):
        self.coverage_amount = _coerce_decimal(self.coverage_amount)
        self.policy_start = _coerce_date(self.policy_start)
        self.policy_end = _coerce_date(self.policy_end)
        if not isinstance(self.coverage_types, list):
            raise ValueError("coverage_types must be a list of strings.")


@dataclass
class InspectionReport:
    document_type: ClassVar[str] = "inspection_report"
    expiry_field: ClassVar[str] = "follow_up_due"

    inspector_id: str
    inspection_date: date
    findings: list = field(default_factory=list)  # list[{"area", "condition", "notes"}]
    overall_rating: str = ""
    follow_up_required: bool = False
    follow_up_due: date | None = None

    def __post_init__(self):
        self.inspection_date = _coerce_date(self.inspection_date)
        if self.follow_up_due:
            self.follow_up_due = _coerce_date(self.follow_up_due)
        for item in self.findings:
            if not isinstance(item, dict) or "area" not in item:
                raise ValueError("Each finding must be an object with at least an 'area' key.")


# Maps the document_type string the API/Postgres both use onto the
# dataclass that knows how to validate that type's own fields. Every
# document_type in ComplianceDocument.DocumentType (models.py) must have
# an entry here or uploads of that type would never validate.
DOCUMENT_TYPE_SCHEMAS = {
    FireSafetyCertificate.document_type: FireSafetyCertificate,
    InsurancePolicy.document_type: InsurancePolicy,
    InspectionReport.document_type: InspectionReport,
}


def _bson_safe(value):
    """
    MongoDB's wire format (BSON) has no bare "date" type — only a UTC
    datetime — and no native Python Decimal type, so both need converting
    before pymongo will accept them; inserting a raw `datetime.date` or
    `decimal.Decimal` raises `bson.errors.InvalidDocument` at insert time.
    date -> datetime (midnight UTC) for exact round-tripping through
    Mongo's own date type; Decimal -> Decimal128, Mongo's exact
    fixed-point type, so coverage_amount stays an exact value rather than
    a lossy float. Recurses into dicts/lists since findings (on
    InspectionReport) is a list of dicts.
    """
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    if isinstance(value, Decimal):
        return Decimal128(str(value))
    if isinstance(value, dict):
        return {k: _bson_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_bson_safe(v) for v in value]
    return value


def build_mongo_document(document_type, lease_id, company_id, extra_fields):
    """
    Validates extra_fields against the dataclass for document_type, then
    returns (mongo_document, expiry_date) — the full dict ready to
    insert into MongoDB (including the cross-database join keys and
    document_type itself), and the one expiry date Postgres needs to
    mirror onto ComplianceDocument.expiry_date for the deadline scanner.

    Raises ValueError if document_type is unrecognised or extra_fields
    don't match that type's required fields — the API layer
    (serializers.py) turns that into a 400 response, so a malformed
    upload never reaches either database.
    """
    schema_class = DOCUMENT_TYPE_SCHEMAS.get(document_type)
    if schema_class is None:
        raise ValueError(f"Unknown document_type '{document_type}'.")

    try:
        instance = schema_class(**extra_fields)
    except TypeError as exc:
        # dataclasses raise TypeError (not ValueError) for missing/unknown
        # keyword arguments — normalised to ValueError so callers only
        # need to catch one exception type.
        raise ValueError(str(exc))

    # expiry_date is read from the dataclass instance directly — a plain
    # date object, exactly what Django's DateField (ComplianceDocument.
    # expiry_date) expects — BEFORE the BSON conversion below turns dates
    # into datetimes for Mongo's sake.
    expiry_date = getattr(instance, schema_class.expiry_field)

    mongo_document = {k: _bson_safe(v) for k, v in asdict(instance).items()}
    mongo_document["document_type"] = schema_class.document_type
    mongo_document["lease_id"] = lease_id
    mongo_document["company_id"] = company_id

    return mongo_document, expiry_date
