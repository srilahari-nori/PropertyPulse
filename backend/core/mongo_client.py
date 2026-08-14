from functools import lru_cache

from django.conf import settings
from pymongo import MongoClient
from pymongo.database import Database


@lru_cache(maxsize=1)
def get_mongo_client() -> MongoClient:
    """
    A single MongoClient, reused for the lifetime of the process.
    MongoClient manages its own internal connection pool and is documented
    by PyMongo as thread-safe, so creating a new one per request/task would
    only add connection-setup overhead with no safety benefit.
    lru_cache(maxsize=1) makes this function itself the singleton, instead
    of hand-rolling a module-level `_client = None` + if-not-set dance.
    """
    return MongoClient(settings.MONGO_URI)


def get_mongo_db() -> Database:
    """
    The one Mongo database compliance-document metadata lives in.
    Every other file that needs Mongo (apps/compliance/views.py,
    tasks/deadline_scanner.py) calls this — nothing outside this module
    ever calls MongoClient(...) directly, so the connection stays
    centralised in one place.
    """
    return get_mongo_client()[settings.MONGO_DB_NAME]


def get_compliance_collection():
    """
    The single collection all compliance-document metadata is stored in,
    regardless of document_type (fire safety certificate, insurance
    policy, inspection report — see apps/compliance/mongo_models.py).
    One collection, discriminated by a `document_type` field, is the
    standard MongoDB pattern here: it lets a query span every compliance
    document for a lease in one call, while each document type's own
    fields stay independently flexible — the schema flexibility the
    README's MongoDB-vs-JSONB justification is about.
    """
    return get_mongo_db()["compliance_documents"]


def ensure_indexes():
    """
    Idempotent — safe to call on every app startup (wired up in
    apps/compliance/apps.py's AppConfig.ready() in Step 15). MongoDB's
    create_index() is a no-op if an identical index already exists, so
    this doesn't slow down repeated restarts.

    Indexes support the queries this project actually runs: "documents
    for this lease" (document detail/list views), "documents for this
    company" (the isolation boundary, mirrored from Postgres), "documents
    of this type" (rendering the right fields for fire-safety vs.
    insurance vs. inspection), and the compound index supports the
    deadline scanner's per-company, per-type expiry scan.
    """
    collection = get_compliance_collection()
    collection.create_index("lease_id")
    collection.create_index("company_id")
    collection.create_index("document_type")
    collection.create_index([("company_id", 1), ("document_type", 1)])
